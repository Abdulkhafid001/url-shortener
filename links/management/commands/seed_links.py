from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from links.models import URL


class Command(BaseCommand):
    help = "Create the 'loadtest' user and N links with predictable codes (t00001, t00002, ...)."

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=1000)

    def handle(self, *args, **opts):
        user, _ = get_user_model().objects.get_or_create(username="loadtest")
        user.set_password("loadtest-pass-123")  # use during local testing only
        user.save()
        URL.objects.filter(owner=user).delete()
        URL.objects.bulk_create([
            URL(owner=user, long_url=f"https://example.com/page/{i}", short_code=f"t{i:05d}")
            for i in range(1, opts["count"] + 1)
        ])
        self.stdout.write(self.style.SUCCESS(f"Seeded {opts['count']} links for user 'loadtest'"))
