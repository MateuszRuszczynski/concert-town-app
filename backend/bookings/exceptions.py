from rest_framework import status
from rest_framework.exceptions import APIException


class BookingNotAllowed(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "This booking is not allowed."
    default_code = "booking_not_allowed"


class BookingConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "The booking conflicts with the current state of the event."
    default_code = "booking_conflict"
