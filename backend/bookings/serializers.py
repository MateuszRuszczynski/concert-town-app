from rest_framework import serializers

from events.models import Event
from events.serializers import EventDetailSerializer

from . import services
from .models import EventRegistration


class RegisteredEventSerializer(EventDetailSerializer):
    pass


class EventRegistrationSerializer(serializers.ModelSerializer):
    event_id = serializers.PrimaryKeyRelatedField(
        queryset=Event.objects.all(),
        source="event",
        write_only=True,
    )
    event = RegisteredEventSerializer(read_only=True)
    user = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = EventRegistration
        fields = ["id", "event", "event_id", "user", "registered_at"]
        read_only_fields = ["id", "event", "user", "registered_at"]

    def get_user(self, obj):
        return {
            "id": obj.user.id,
            "email": obj.user.email,
            "first_name": obj.user.first_name,
            "last_name": obj.user.last_name,
        }

    def validate(self, attrs):
        services.validate_event_availability(attrs["event"], self.context["request"].user)
        return attrs

    def create(self, validated_data):
        return services.register_user(validated_data["event"].id, self.context["request"].user)
