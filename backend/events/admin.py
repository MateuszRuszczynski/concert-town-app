from django import forms
from django.contrib import admin

from events.models import Category, Event
from events.services import CAPACITY_BELOW_REGISTRATIONS, lock_event, remaining_seats


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug")
    prepopulated_fields = {"slug": ("name",)}


class EventAdminForm(forms.ModelForm):
    def clean_total_seats(self):
        total_seats = self.cleaned_data["total_seats"]
        if self.instance.pk and remaining_seats(lock_event(self.instance.pk), total_seats) < 0:
            raise forms.ValidationError(CAPACITY_BELOW_REGISTRATIONS)
        return total_seats


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    form = EventAdminForm
    list_display = ("id", "title", "category", "starts_at", "price", "is_active")
    list_filter = ("category", "is_active", "starts_at")
    search_fields = ("title", "description")
    readonly_fields = ("available_seats",)

    def save_model(self, request, obj, form, change):
        obj.available_seats = remaining_seats(obj, obj.total_seats) if change else obj.total_seats
        super().save_model(request, obj, form, change)
