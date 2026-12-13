import uuid

from django.db import models


class UUIDModel(models.Model):
    """UUIDv4 primary key for every business entity."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class BaseModel(UUIDModel, TimeStampedModel):
    class Meta:
        abstract = True
        ordering = ["-created_at"]


class DocumentSequence(models.Model):
    """Row-locked counter behind human-facing document numbers.

    Used for ``CONS-2026-000123`` booking numbers and payment numbers so the
    series is sequential and unique without racing on ``COUNT(*)``.
    """

    key = models.CharField(max_length=40, unique=True)
    last_value = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.key}:{self.last_value}"
