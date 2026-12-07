import logging
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from accounts.demo import DEMO_EMAIL_DOMAIN, is_demo_email

from .models import EventRegistration

logger = logging.getLogger(__name__)


def format_event_start(event):
    return event.starts_at.strftime("%Y-%m-%d %H:%M UTC")


@shared_task(
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def send_registration_confirmation(registration_id):
    registration = (
        EventRegistration.objects.select_related("event", "user").filter(pk=registration_id).first()
    )
    if registration is None or is_demo_email(registration.user.email):
        logger.info("confirmation skipped", extra={"registration_id": registration_id})
        return False
    event = registration.event
    send_mail(
        subject=f"You are registered: {event.title}",
        message=(
            f"Hi,\n\nyour registration for {event.title} on "
            f"{format_event_start(event)} is confirmed.\n\nSee you there!"
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[registration.user.email],
    )
    logger.info("confirmation sent", extra={"registration_id": registration_id})
    return True


@shared_task
def dispatch_event_reminders():
    now = timezone.now()
    due = (
        EventRegistration.objects.filter(
            reminder_sent_at__isnull=True,
            event__is_active=True,
            event__starts_at__gt=now,
            event__starts_at__lte=now + timedelta(hours=settings.REMINDER_WINDOW_HOURS),
        )
        .exclude(user__email__endswith=f"@{DEMO_EMAIL_DOMAIN}")
        .values_list("pk", flat=True)
    )
    count = 0
    for registration_id in due:
        send_event_reminder.delay(registration_id)
        count += 1
    logger.info("reminders dispatched", extra={"count": count})
    return count


@shared_task(
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def send_event_reminder(registration_id):
    claimed = EventRegistration.objects.filter(
        pk=registration_id, reminder_sent_at__isnull=True
    ).update(reminder_sent_at=timezone.now())
    if not claimed:
        return False
    registration = EventRegistration.objects.select_related("event", "user").get(pk=registration_id)
    event = registration.event
    try:
        send_mail(
            subject=f"Reminder: {event.title} starts soon",
            message=(
                f"Hi,\n\n{event.title} starts on {format_event_start(event)}.\n\n"
                "Looking forward to seeing you!"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[registration.user.email],
        )
    except Exception:
        EventRegistration.objects.filter(pk=registration_id).update(reminder_sent_at=None)
        raise
    logger.info("reminder sent", extra={"registration_id": registration_id})
    return True
