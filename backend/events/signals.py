from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from . import cache as events_cache
from .models import Category, Event


@receiver([post_save, post_delete], sender=Event)
@receiver([post_save, post_delete], sender=Category)
def invalidate_event_list_cache(sender, **kwargs):
    events_cache.bump_version()
    transaction.on_commit(events_cache.bump_version)
