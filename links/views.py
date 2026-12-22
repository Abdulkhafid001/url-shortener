import json
import random
import re
import string

from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from .models import URL

DUPLICATE_MSG = "This URL has already been shortened. Please use a different URL."
ALIAS_TAKEN_MSG = "That alias is already taken. Please choose another."
ALIAS_RE = re.compile(r"^[A-Za-z0-9_-]{3,30}$")
RESERVED = {"admin", "login", "logout", "register", "health", "v1", "static"}


def health(request):
    return JsonResponse({"status": "ok"})


def new_code(length=4):
    return "".join(random.choices(string.ascii_letters + string.digits, k=length))


def serialize(u, request):
    return {
        "code": u.short_code,
        "alias": u.custom_alias,
        "long_url": u.long_url,
        "clicks": u.clicks,
        "expiry": u.expiry.isoformat(),
        "short_url": request.build_absolute_uri(f"/{u.custom_alias or u.short_code}/"),
    }


def clean(data):
    """Validate JSON input. Returns (long_url, alias, error)."""
    long_url = str(data.get("long_url") or "").strip()
    alias = str(data.get("alias") or "").strip() or None
    try:
        URLValidator(schemes=["http", "https"])(long_url)
    except ValidationError:
        return None, None, "Enter a valid http(s) URL."
    if alias and (not ALIAS_RE.match(alias) or alias.lower() in RESERVED):
        return None, None, "Alias must be 3-30 letters, numbers, - or _ and not a reserved word."
    return long_url, alias, None


def read_json(request):
    try:
        data = json.loads(request.body)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def conflict_message(long_url, alias, exclude_pk=None):
    others = URL.objects.exclude(pk=exclude_pk)
    if others.filter(long_url=long_url).exists():
        return DUPLICATE_MSG
    if alias and others.filter(Q(custom_alias=alias) | Q(short_code=alias)).exists():
        return ALIAS_TAKEN_MSG
    return None


@login_required
def dashboard(request):
    return render(request, "dashboard.html")


@login_required
@require_http_methods(["GET", "POST"])
def urls_collection(request):
    if request.method == "GET":
        qs = URL.objects.filter(owner=request.user).order_by("-id")
        return JsonResponse({"urls": [serialize(u, request) for u in qs]})

    data = read_json(request)
    if data is None:
        return JsonResponse({"error": "Invalid request."}, status=400)
    long_url, alias, err = clean(data)
    if err:
        return JsonResponse({"error": err}, status=400)
    msg = conflict_message(long_url, alias)
    if msg:
        return JsonResponse({"error": msg}, status=409)

    for _ in range(5):  # retry if the random short code collides
        try:
            with transaction.atomic():
                u = URL.objects.create(owner=request.user, long_url=long_url,
                                       custom_alias=alias, short_code=new_code())
            return JsonResponse(serialize(u, request), status=201)
        except IntegrityError:
            msg = conflict_message(long_url, alias)
            if msg:
                return JsonResponse({"error": msg}, status=409)
    return JsonResponse({"error": "Please try again."}, status=503)


@login_required
@require_http_methods(["PATCH", "DELETE"])
def url_detail(request, shortcode):
    u = get_object_or_404(URL, short_code=shortcode, owner=request.user)
    if request.method == "DELETE":
        u.delete()
        return HttpResponse(status=204)

    data = read_json(request)
    if data is None:
        return JsonResponse({"error": "Invalid request."}, status=400)
    long_url, alias, err = clean(data)
    if err:
        return JsonResponse({"error": err}, status=400)
    msg = conflict_message(long_url, alias, exclude_pk=u.pk)
    if msg:
        return JsonResponse({"error": msg}, status=409)
    u.long_url, u.custom_alias = long_url, alias
    u.save()
    return JsonResponse(serialize(u, request))


def visit_url(request, shortcode):
    u = URL.objects.filter(Q(short_code=shortcode) | Q(custom_alias=shortcode)).first()
    if not u:
        return render(request, "message.html", {
            "title": "Link not found", "text": "This short link does not exist."}, status=404)
    if u.expiry < timezone.now():
        return render(request, "message.html", {
            "title": "Link expired", "text": "This short link has expired."}, status=410)
    URL.objects.filter(pk=u.pk).update(clicks=F("clicks") + 1)
    return redirect(u.long_url)


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        return redirect("dashboard")
    return render(request, "register.html", {"form": form})
