import logging

from django.db import transaction
from django.http import Http404
from django.utils import timezone

from events.models import Event

from .exceptions import BookingConflict, BookingNotAllowed
from .models import EventRegistration
from .tasks import send_registration_confirmation

logger = logging.getLogger(__name__)


def validate_event_availability(event, user):
    if not event.is_active:
        raise BookingNotAllowed("Event is not active.")

    if event.starts_at <= timezone.now():
        raise BookingNotAllowed("Event registration is closed.")

    if event.organizer_id == user.id:
        raise BookingNotAllowed("You cannot register for an event you organize.")

    if EventRegistration.objects.filter(event=event, user=user).exists():
        raise BookingConflict("You are already registered for this event.")

    if event.available_seats <= 0:
        raise BookingConflict("Event is fully booked.")


def register_user(event_id, user):
    with transaction.atomic():
        event = Event.objects.select_for_update().get(pk=event_id)
        validate_event_availability(event, user)
        registration = EventRegistration.objects.create(event=event, user=user)
        event.available_seats -= 1
        event.save(update_fields=["available_seats"])
        transaction.on_commit(lambda: send_registration_confirmation.delay(registration.pk))
    logger.info(
        "registration created",
        extra={"event_id": event.pk, "user_id": user.pk, "available_seats": event.available_seats},
    )
    return registration


def cancel_registration(registration_id, event_id):
    with transaction.atomic():
        event = Event.objects.select_for_update().get(pk=event_id)
        registration = (
            EventRegistration.objects.select_for_update().filter(pk=registration_id).first()
        )
        if registration is None:
            raise Http404
        if event.starts_at <= timezone.now():
            raise BookingNotAllowed("Registration cannot be canceled after the event has started.")
        registration.delete()
    logger.info(
        "registration canceled", extra={"event_id": event_id, "registration_id": registration_id}
    )
