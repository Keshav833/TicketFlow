from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from events.cache import invalidate_event_listings, invalidate_seat_availability
from events.models import Event, EventSeat, Organizer, Seat, TicketTier, Venue


EVENT_COUNT = 200
VENUE_COUNT = 4
SEATS_PER_VENUE = 1_000
ROWS_PER_VENUE = 25
SEATS_PER_ROW = SEATS_PER_VENUE // ROWS_PER_VENUE


class Command(BaseCommand):
    help = "Create repeatable benchmark data for public event and seat APIs."

    @transaction.atomic
    def handle(self, *args, **options):
        user_model = get_user_model()
        organizer_user, user_created = user_model.objects.get_or_create(
            username="phase0_benchmark_organizer",
            defaults={
                "email": "benchmark-organizer@example.invalid",
                "role": user_model.Role.ORGANIZER,
                "is_active": False,
            },
        )
        if user_created:
            organizer_user.set_unusable_password()
            organizer_user.save(update_fields=["password"])

        organizer, _ = Organizer.objects.get_or_create(
            user=organizer_user,
            defaults={
                "organization_name": "TicketFlow Benchmark Events",
                "bio": "Seed organizer for local performance testing.",
            },
        )

        venues = []
        for venue_number in range(1, VENUE_COUNT + 1):
            venue, _ = Venue.objects.get_or_create(
                name=f"Phase 0 Benchmark Venue {venue_number:02d}",
                defaults={
                    "address": f"{venue_number} Benchmark Avenue",
                    "city": "Benchmark City",
                },
            )
            venues.append(venue)

        Seat.objects.bulk_create(
            [
                Seat(
                    venue=venue,
                    row=f"R{row_number:02d}",
                    number=seat_number,
                )
                for venue in venues
                for row_number in range(1, ROWS_PER_VENUE + 1)
                for seat_number in range(1, SEATS_PER_ROW + 1)
            ],
            ignore_conflicts=True,
            batch_size=2_000,
        )
        seats_by_venue = {
            venue.id: list(
                Seat.objects.filter(venue=venue)
                .only("id", "venue_id")
                .order_by("row", "number")
            )
            for venue in venues
        }

        now = timezone.localtime()
        event_names = [
            f"Phase 0 Benchmark Event {event_number:03d}"
            for event_number in range(1, EVENT_COUNT + 1)
        ]
        existing_event_names = set(
            Event.objects.filter(name__in=event_names).values_list(
                "name",
                flat=True,
            )
        )
        scheduled_events = []
        for event_number in range(1, EVENT_COUNT + 1):
            event_name = event_names[event_number - 1]
            if event_name in existing_event_names:
                continue

            venue = venues[(event_number - 1) % VENUE_COUNT]
            event_date = now.date() + timedelta(days=1 + (event_number - 1) // 4)
            starts_at = timezone.make_aware(
                datetime.combine(event_date, time(hour=18 + (event_number - 1) % 4))
            )
            scheduled_events.append(
                Event(
                    name=event_name,
                    status=Event.Status.PUBLISHED,
                    organizer=organizer,
                    venue=venue,
                    description=(
                        f"Seeded public event {event_number:03d} for benchmark testing."
                    ),
                    starts_at=starts_at,
                    ends_at=starts_at + timedelta(hours=3),
                )
            )

        Event.objects.bulk_create(
            scheduled_events,
            ignore_conflicts=True,
            batch_size=500,
        )
        events = list(
            Event.objects.filter(
                name__in=event_names,
            )
            .select_related("venue")
            .order_by("name")
        )

        existing_tier_event_ids = set(
            TicketTier.objects.filter(
                event_id__in=[event.id for event in events],
                name="General Admission",
            ).values_list("event_id", flat=True)
        )
        TicketTier.objects.bulk_create(
            [
                TicketTier(
                    event=event,
                    name="General Admission",
                    price=Decimal(35 + (index % 5) * 10),
                )
                for index, event in enumerate(events)
                if event.id not in existing_tier_event_ids
            ],
            batch_size=500,
        )
        tiers_by_event = {
            tier.event_id: tier
            for tier in TicketTier.objects.filter(
                event_id__in=[event.id for event in events],
                name="General Admission",
            )
        }

        EventSeat.objects.bulk_create(
            [
                EventSeat(
                    event=event,
                    seat=seat,
                    ticket_tier=tiers_by_event[event.id],
                )
                for event in events
                for seat in seats_by_venue[event.venue_id]
            ],
            ignore_conflicts=True,
            batch_size=2_000,
        )

        invalidate_event_listings()
        for event in events:
            invalidate_seat_availability(event.id)

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(events)} benchmark events, {len(venues)} venues, "
                f"{sum(len(seats) for seats in seats_by_venue.values())} seats, "
                f"and {EventSeat.objects.filter(event__in=events).count()} event-seat "
                "inventory rows. Each event is a scheduled showing; the EventSession "
                "model is not part of this phase."
            )
        )
