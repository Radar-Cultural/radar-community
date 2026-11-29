import uuid

from django.conf import settings
from django.db import models


class NotificationSettings(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    enabled = models.BooleanField(default=False)
    language = models.CharField(max_length=2, default='es')
    default_minutes = models.PositiveIntegerField(default=60)

    def __str__(self):
        return str(self.pk)


class Bookmark(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    event = models.ForeignKey('events.Event', on_delete=models.CASCADE)
    reminder_minutes = models.PositiveIntegerField(null=True, blank=True)
    checked_at = models.DateTimeField(default='2000-01-01T00:00:00Z')
    observed_start = models.DateTimeField()
    observed_status = models.CharField(max_length=32)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'event'], name='one_user_bookmark')]

    def __str__(self):
        return str(self.pk)


class PushSubscription(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    endpoint_hash = models.CharField(max_length=64, unique=True)
    endpoint = models.URLField(max_length=2048)
    keys = models.JSONField()
    consented_at = models.DateTimeField()
    privacy_version = models.CharField(max_length=32, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return str(self.pk)


class Notification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    event = models.ForeignKey('events.Event', null=True, on_delete=models.CASCADE)
    fingerprint = models.CharField(max_length=64)
    kind = models.CharField(max_length=16)
    event_start = models.DateTimeField(null=True)
    event_status = models.CharField(max_length=32, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'fingerprint'], name='one_notification_revision'
            )
        ]

    def __str__(self):
        return str(self.pk)


class PushDelivery(models.Model):
    notification = models.ForeignKey(Notification, on_delete=models.CASCADE)
    subscription = models.ForeignKey(PushSubscription, on_delete=models.CASCADE)
    attempts = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField()
    delivered_at = models.DateTimeField(null=True)
    failed = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['notification', 'subscription'], name='one_device_delivery'
            )
        ]
        indexes = [models.Index(fields=['failed', 'next_attempt_at'])]

    def __str__(self):
        return str(self.pk)
