from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.demo import DEMO_CUSTOMER_EMAIL, DEMO_ORGANIZER_EMAIL
from bookings.models import EventRegistration
from events.models import Category, Event
from events.services import remaining_seats

User = get_user_model()

DEMO_CUSTOMER_EVENTS = {"Kyiv Rock Festival", "Design Systems Workshop"}


class Command(BaseCommand):
    help = "Creates or refreshes the demo accounts, categories and events."

    def demo_account(self, email, role, last_name):
        user, _ = User.objects.update_or_create(
            email=email,
            defaults={
                "first_name": "Demo",
                "last_name": last_name,
                "role": role,
                "is_active": True,
                "is_staff": False,
                "is_superuser": False,
            },
        )
        if settings.DEMO_PASSWORD:
            user.set_password(settings.DEMO_PASSWORD)
        else:
            user.set_unusable_password()
        user.save(update_fields=["password"])
        return user

    def register_demo_customer(self, event, customer):
        _, created = EventRegistration.objects.get_or_create(event=event, user=customer)
        if created:
            event.available_seats -= 1
            event.save(update_fields=["available_seats"])

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write("Seeding data...")

        organizer = self.demo_account(DEMO_ORGANIZER_EMAIL, User.Role.ORGANIZER, "Organizer")
        customer = self.demo_account(DEMO_CUSTOMER_EMAIL, User.Role.CUSTOMER, "Customer")

        categories_data = [
            {"name": "Conference", "slug": "conference"},
            {"name": "Workshop", "slug": "workshop"},
            {"name": "Music", "slug": "music"},
            {"name": "Networking", "slug": "networking"},
            {"name": "Webinar", "slug": "webinar"},
            {"name": "Social", "slug": "social"},
        ]

        categories = {}
        for category_data in categories_data:
            category, _ = Category.objects.update_or_create(
                slug=category_data["slug"],
                defaults={"name": category_data["name"]},
            )
            categories[category_data["slug"]] = category

        now = timezone.now()
        events_data = [
            {
                "title": "Kyiv Rock Festival",
                "description": (
                    "A large open-air rock festival featuring Ukrainian and international bands."
                ),
                "starts_at": now + timedelta(days=10, hours=2),
                "ends_at": now + timedelta(days=10, hours=10),
                "host": "Concert Town Live",
                "location": {"city": "Kyiv", "venue": "VDNG"},
                "category": categories["music"],
                "price": Decimal("1200.00"),
                "total_seats": 5000,
                "is_active": True,
            },
            {
                "title": "Odesa Jazz Night",
                "description": (
                    "An evening of contemporary jazz near the Black Sea with international artists."
                ),
                "starts_at": now + timedelta(days=12, hours=1),
                "ends_at": now + timedelta(days=12, hours=5),
                "host": "Black Sea Jazz Club",
                "location": {"city": "Odesa", "venue": "Philharmonic Hall"},
                "category": categories["music"],
                "price": Decimal("600.00"),
                "total_seats": 300,
                "is_active": True,
            },
            {
                "title": "Electronic Open Air Party",
                "description": ("An all-night electronic music event with local and European DJs."),
                "starts_at": now + timedelta(days=30, hours=3),
                "ends_at": now + timedelta(days=30, hours=12),
                "host": "Lviv Night Collective",
                "location": {"city": "Lviv", "venue": "Arena Lviv"},
                "category": categories["music"],
                "price": Decimal("850.00"),
                "total_seats": 2000,
                "is_active": True,
            },
            {
                "title": "Classical Symphony Orchestra",
                "description": (
                    "A programme of Beethoven and Mozart performed by the national orchestra."
                ),
                "starts_at": now + timedelta(days=18, hours=2),
                "ends_at": now + timedelta(days=18, hours=5),
                "host": "National Philharmonic of Ukraine",
                "location": {"city": "Kyiv", "venue": "National Opera House"},
                "category": categories["music"],
                "price": Decimal("450.00"),
                "total_seats": 800,
                "is_active": True,
            },
            {
                "title": "Stand-up Comedy Show",
                "description": (
                    "A relaxed evening featuring established comedians and new local talent."
                ),
                "starts_at": now + timedelta(days=15, hours=1),
                "ends_at": now + timedelta(days=15, hours=4),
                "host": "Dnipro Comedy Club",
                "location": {"city": "Dnipro", "venue": "Most City Hall"},
                "category": categories["social"],
                "price": Decimal("350.00"),
                "total_seats": 400,
                "is_active": True,
            },
            {
                "title": "Frontend Summit",
                "description": (
                    "A conference about modern frontend architecture, accessibility "
                    "and performance."
                ),
                "starts_at": now + timedelta(days=21, hours=2),
                "ends_at": now + timedelta(days=21, hours=11),
                "host": "Convene Studio",
                "location": {"city": "Kyiv", "venue": "Parkovy Convention Center"},
                "category": categories["conference"],
                "price": Decimal("999.00"),
                "total_seats": 800,
                "is_active": True,
            },
            {
                "title": "Design Systems Workshop",
                "description": (
                    "A practical workshop on design tokens, reusable components and team workflows."
                ),
                "starts_at": now + timedelta(days=25, hours=4),
                "ends_at": now + timedelta(days=25, hours=8),
                "host": "Convene Studio",
                "location": {"city": "Lviv", "venue": "Tech Hub"},
                "category": categories["workshop"],
                "price": Decimal("499.00"),
                "total_seats": 40,
                "is_active": True,
            },
            {
                "title": "Founders and Funders Mixer",
                "description": (
                    "A networking evening for startup founders, investors and product leaders."
                ),
                "starts_at": now + timedelta(days=35, hours=1),
                "ends_at": now + timedelta(days=35, hours=4),
                "host": "Startup Ukraine",
                "location": {"city": "Kyiv", "venue": "Unit City"},
                "category": categories["networking"],
                "price": Decimal("0.00"),
                "total_seats": 120,
                "is_active": True,
            },
            {
                "title": "Building Accessible React Applications",
                "description": (
                    "A live webinar about accessible components, keyboard navigation and testing."
                ),
                "starts_at": now + timedelta(days=8, hours=2),
                "ends_at": now + timedelta(days=8, hours=4),
                "host": "Convene Studio",
                "location": "online",
                "category": categories["webinar"],
                "price": Decimal("0.00"),
                "total_seats": 1000,
                "is_active": True,
            },
            {
                "title": "Scaling Django in Production",
                "description": (
                    "An online session about caching, background jobs, observability "
                    "and deployment."
                ),
                "starts_at": now - timedelta(days=30, hours=2),
                "ends_at": now - timedelta(days=30),
                "host": "Convene Studio",
                "location": "online",
                "category": categories["webinar"],
                "price": Decimal("0.00"),
                "total_seats": 1000,
                "is_active": False,
            },
            {
                "title": "Community Rooftop Social",
                "description": (
                    "An informal community meetup for people working in technology and design."
                ),
                "starts_at": now - timedelta(days=14, hours=4),
                "ends_at": now - timedelta(days=14, hours=1),
                "host": "Concert Town Community",
                "location": {"city": "Kyiv", "venue": "Kooperativ Rooftop"},
                "category": categories["social"],
                "price": Decimal("0.00"),
                "total_seats": 90,
                "is_active": False,
            },
        ]

        created_count = 0
        updated_count = 0
        for event_data in events_data:
            event = (
                Event.objects.select_for_update()
                .filter(title=event_data["title"], organizer=organizer)
                .first()
            )
            if event is None:
                event = Event(
                    organizer=organizer,
                    available_seats=event_data["total_seats"],
                    **event_data,
                )
                created_count += 1
            else:
                keep_schedule = event.starts_at > now
                for field, value in event_data.items():
                    if not (keep_schedule and field in ("starts_at", "ends_at")):
                        setattr(event, field, value)
                event.total_seats = max(event.total_seats, event.registrations.count())
                event.available_seats = remaining_seats(event, event.total_seats)
                updated_count += 1
            event.save()
            if event.title in DEMO_CUSTOMER_EVENTS and event.available_seats > 0:
                self.register_demo_customer(event, customer)

        seeded_titles = [event_data["title"] for event_data in events_data]
        for event in Event.objects.filter(organizer=organizer, is_active=True).exclude(
            title__in=seeded_titles
        ):
            event.is_active = False
            event.save(update_fields=["is_active", "updated_at"])

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(categories)} categories and {len(events_data)} events "
                f"({created_count} created, {updated_count} updated)."
            )
        )
