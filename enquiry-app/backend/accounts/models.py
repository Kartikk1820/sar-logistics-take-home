from django.conf import settings
from django.db import models


class Profile(models.Model):
    """What the enquiry tracker needs to know about a signed-in person."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    branch = models.CharField(max_length=40, blank=True)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.branch or 'no branch'})"
