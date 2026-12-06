from django.db.models import F
from django.db.models.signals import post_delete
from django.dispatch import receiver

from events.models import Event

from .models import EventRegistration


@receiver(post_delete, sender=EventRegistration)
def release_seat(sender, instance, **kwargs):
    Event.objects.filter(pk=instance.event_id).update(available_seats=F("available_seats") + 1)
