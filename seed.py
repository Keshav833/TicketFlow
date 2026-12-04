from decimal import Decimal
from django.db import transaction
from events.models import Event, Seat, TicketTier, EventSeat, VenueSpace

EVENT_ID = None  # set a number to target one event; None = the newest event

event = Event.objects.get(pk=EVENT_ID) if EVENT_ID else Event.objects.order_by("-id").first()
venue = event.venue
space = VenueSpace.objects.filter(venue=venue).first()  # may be None; that's fine

ROWS = "ABCDEFGHIJ"   # 10 rows x 10 seats = 100 seats
SEATS_PER_ROW = 10
TIERS = [
    ("VIP",      Decimal("5000.00"), "AB"),     # rows A-B
    ("Standard", Decimal("2500.00"), "CDEFG"),  # rows C-G
    ("Economy",  Decimal("1000.00"), "HIJ"),    # rows H-J
]

with transaction.atomic():
    for tier_name, price, rows in TIERS:
        tier, _ = TicketTier.objects.get_or_create(
            event=event, name=tier_name, defaults={"price": price}
        )
        for row in rows:
            for number in range(1, SEATS_PER_ROW + 1):
                seat, _ = Seat.objects.get_or_create(
                    venue=venue, row=row, number=number,
                    defaults={"space": space},
                )
                EventSeat.objects.get_or_create(
                    event=event, seat=seat, defaults={"ticket_tier": tier}
                )

print("Event:", event.id, event.name, "| status:", event.status)
for t in event.ticket_tiers.all():
    print(t.name, t.price, "->", EventSeat.objects.filter(event=event, ticket_tier=t).count(), "seats")