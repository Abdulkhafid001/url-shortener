from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


def default_expiry(days=14):
    return timezone.now() + timedelta(days)


class URL(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                              on_delete=models.CASCADE, related_name="urls")
    long_url = models.TextField(unique=True)
    short_code = models.CharField(max_length=10, unique=True)
    expiry = models.DateTimeField(default=default_expiry)
    custom_alias = models.CharField(max_length=30, unique=True, null=True, blank=True)
    clicks = models.PositiveIntegerField(default=0)

    def __str__(self):
        return self.short_code
