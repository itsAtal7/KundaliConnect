'''Sequential, human-facing document numbers (booking, payment, order).'''
from django.db import transaction
from django.utils import timezone

from .models import DocumentSequence


def next_number(key: str, prefix: str) -> str:
    '''Return PREFIX-YYYY-NNNNNN and advance the counter atomically.'''
    with transaction.atomic():
        sequence, _ = DocumentSequence.objects.select_for_update().get_or_create(
            key=key
        )
        sequence.last_value += 1
        sequence.save(update_fields=['last_value'])
        value = sequence.last_value
    return f'{prefix}-{timezone.now().year}-{value:06d}'
