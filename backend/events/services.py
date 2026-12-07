from .models import Event

CAPACITY_BELOW_REGISTRATIONS = "Capacity cannot be less than the number of registrations."


def lock_event(event_id):
    return Event.objects.select_for_update().get(pk=event_id)


def remaining_seats(event, total_seats):
    return total_seats - event.registrations.count()
