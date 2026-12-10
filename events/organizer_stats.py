"""Organizer dashboard aggregates for legacy and session bookings.

A booking belongs to an organizer when it has either:

- Booking → BookingItem → EventSeat → Event
- Booking → SessionBookingItem → SessionSeat → EventSession → Event

Counts are distinct by booking id so a multi-seat booking is one booking.
Revenue uses confirmed line prices for bookings with a succeeded payment,
then subtracts processed refunds.
"""

from decimal import Decimal

from django.db.models import Count, DecimalField, ExpressionWrapper, F, Q, Sum, Case, When
from django.utils import timezone

from bookings.models import (
    Booking,
    BookingItem,
    Payment,
    Refund,
    SessionBookingItem,
    SessionSeat,
    Ticket,
)
from events.models import Event


ZERO = Decimal("0.00")
MONEY = DecimalField(max_digits=12, decimal_places=2)


def bookings_for_events(events):
    event_ids = events.values("id")
    return Booking.objects.filter(
        Q(items__event_seat__event_id__in=event_ids)
        | Q(session_items__session_seat__session__event_id__in=event_ids)
    ).distinct()


def session_line_total():
    return Case(
        When(price_snapshot__gt=0, then=F("price_snapshot")),
        default=ExpressionWrapper(F("price") * F("quantity"), output_field=MONEY),
        output_field=MONEY,
    )


def money(value):
    amount = value if isinstance(value, Decimal) else Decimal(value or 0)
    if amount < ZERO:
        amount = ZERO
    return str(amount.quantize(Decimal("0.01")))


def build_organizer_dashboard_stats(events, *, page=1, page_size=10):
    now = timezone.now()
    event_ids = events.values("id")
    scoped_bookings = bookings_for_events(events)
    paid_confirmed = scoped_bookings.filter(
        status=Booking.Status.CONFIRMED,
        payments__status=Payment.Status.SUCCEEDED,
    ).distinct()
    paid_ids = paid_confirmed.values("id")

    event_counts = events.aggregate(
        total=Count("id"),
        upcoming=Count(
            "id",
            filter=Q(starts_at__gt=now) & ~Q(status=Event.Status.CANCELLED),
        ),
        past=Count(
            "id",
            filter=Q(ends_at__lt=now) & ~Q(status=Event.Status.CANCELLED),
        ),
        cancelled=Count("id", filter=Q(status=Event.Status.CANCELLED)),
    )

    booking_rows = (
        scoped_bookings.order_by()
        .values("status")
        .annotate(count=Count("id", distinct=True))
    )
    bookings_by_status = {row["status"]: row["count"] for row in booking_rows}

    ticket_rows = (
        Ticket.objects.filter(
            Q(booking_item__event_seat__event_id__in=event_ids)
            | Q(session_booking_item__session_seat__session__event_id__in=event_ids)
        )
        .order_by()
        .values("status")
        .annotate(count=Count("id", distinct=True))
    )
    tickets_by_status = {row["status"]: row["count"] for row in ticket_rows}

    legacy_items = BookingItem.objects.filter(
        booking_id__in=paid_ids,
        event_seat__event_id__in=event_ids,
    )
    session_items = SessionBookingItem.objects.filter(
        booking_id__in=paid_ids,
        session_seat__session__event_id__in=event_ids,
    )
    legacy_gross = legacy_items.aggregate(total=Sum("price"))["total"] or ZERO
    session_gross = session_items.aggregate(total=Sum(session_line_total()))["total"] or ZERO
    refunded = Refund.objects.filter(
        booking_id__in=paid_ids,
        status=Refund.Status.PROCESSED,
    ).aggregate(total=Sum("amount"))["total"] or ZERO
    revenue = legacy_gross + session_gross - refunded

    pending_amount = Payment.objects.filter(
        booking_id__in=scoped_bookings.values("id"),
        status=Payment.Status.PENDING,
    ).aggregate(total=Sum("amount"))["total"] or ZERO

    seat_counts = SessionSeat.objects.filter(session__event_id__in=event_ids).aggregate(
        available=Count("id", filter=Q(status=SessionSeat.Status.AVAILABLE)),
        held=Count("id", filter=Q(status=SessionSeat.Status.HELD)),
        sold=Count("id", filter=Q(status=SessionSeat.Status.SOLD)),
    )
    legacy_seats = legacy_items.aggregate(seats=Count("id"))["seats"] or 0
    session_seats = session_items.aggregate(seats=Sum("quantity"))["seats"] or 0
    seats_sold = legacy_seats + session_seats

    return {
        "total_events": event_counts["total"] or 0,
        "upcoming_events": event_counts["upcoming"] or 0,
        "past_events": event_counts["past"] or 0,
        "cancelled_events": event_counts["cancelled"] or 0,
        "total_bookings": paid_confirmed.count(),
        "total_revenue": money(revenue),
        "pending_amount": money(pending_amount),
        "total_tickets_sold": seats_sold,
        "total_seats_available": seat_counts["available"] or 0,
        "total_seats_held": seat_counts["held"] or 0,
        "total_seats_sold": seats_sold,
        "total_seats_cancelled": tickets_by_status.get(Ticket.Status.CANCELLED, 0),
        "bookings_by_status": bookings_by_status,
        "tickets_by_status": tickets_by_status,
        "event_sales": _event_sales(events, legacy_items, session_items),
        "recent_bookings": _recent_bookings(
            scoped_bookings,
            set(events.values_list("id", flat=True)),
            page=page,
            page_size=page_size,
        ),
    }


def _event_sales(events, legacy_items, session_items):
    sales = {}
    for row in legacy_items.values("event_seat__event_id").annotate(
        seats=Count("id"),
        revenue=Sum("price"),
    ):
        event_id = row["event_seat__event_id"]
        sales[event_id] = {
            "seats": row["seats"] or 0,
            "revenue": row["revenue"] or ZERO,
            "sessions": 0,
        }

    for row in session_items.values("session_seat__session__event_id").annotate(
        seats=Sum("quantity"),
        revenue=Sum(session_line_total()),
        sessions=Count("session_seat__session_id", distinct=True),
    ):
        event_id = row["session_seat__session__event_id"]
        current = sales.setdefault(
            event_id,
            {"seats": 0, "revenue": ZERO, "sessions": 0},
        )
        current["seats"] += row["seats"] or 0
        current["revenue"] += row["revenue"] or ZERO
        current["sessions"] += row["sessions"] or 0

    results = []
    for event_id, name in events.order_by("name", "id").values_list("id", "name"):
        current = sales.get(event_id, {"seats": 0, "revenue": ZERO, "sessions": 0})
        results.append({
            "event_id": event_id,
            "event_name": name,
            "seats_sold": current["seats"],
            "revenue": money(current["revenue"]),
            "session_count": current["sessions"],
        })
    return results


def _recent_bookings(scoped_bookings, allowed_events, *, page, page_size):
    count = scoped_bookings.count()
    start = (page - 1) * page_size
    page_ids = list(
        scoped_bookings.order_by("-created_at", "-id")
        .values_list("id", flat=True)[start:start + page_size]
    )
    bookings = (
        Booking.objects.filter(id__in=page_ids)
        .select_related("user")
        .prefetch_related(
            "payments",
            "items__event_seat__event",
            "session_items__session_seat__session__event",
        )
        .order_by("-created_at", "-id")
    )
    return {
        "count": count,
        "page": page,
        "page_size": page_size,
        "results": [
            _recent_booking_payload(booking, allowed_events)
            for booking in bookings
        ],
    }


def _recent_booking_payload(booking, allowed_events):
    event_names = []
    session_labels = []
    seat_quantity = 0
    amount = ZERO

    for item in booking.items.all():
        event = item.event_seat.event
        if event.id not in allowed_events:
            continue
        _append_unique(event_names, event.name)
        seat_quantity += 1
        amount += item.price

    for item in booking.session_items.all():
        session = item.session_seat.session
        event = session.event
        if event.id not in allowed_events:
            continue
        _append_unique(event_names, event.name)
        _append_unique(session_labels, _session_label(session))
        quantity = item.quantity or 0
        seat_quantity += quantity
        if item.price_snapshot and item.price_snapshot > 0:
            amount += item.price_snapshot
        else:
            amount += (item.price or ZERO) * quantity

    if amount == ZERO and not booking.items.all() and not booking.session_items.all():
        amount = booking.total_amount

    user = booking.user
    customer_name = f"{user.first_name} {user.last_name}".strip() or user.username
    return {
        "id": booking.id,
        "booking_reference": f"TF-{booking.id}",
        "customer_name": customer_name,
        "event_name": ", ".join(event_names),
        "session_label": ", ".join(session_labels) or None,
        "seat_quantity": seat_quantity,
        "amount": money(amount),
        "payment_status": _payment_status(booking),
        "booking_status": booking.status,
        "created_at": booking.created_at.isoformat(),
    }


def _payment_status(booking):
    payments = list(booking.payments.all())
    if any(payment.status == Payment.Status.SUCCEEDED for payment in payments):
        return Payment.Status.SUCCEEDED
    if not payments:
        return None
    latest = max(payments, key=lambda payment: (payment.created_at, payment.id))
    return latest.status


def _session_label(session):
    start = timezone.localtime(session.starts_at).strftime("%Y-%m-%d %H:%M")
    return f"Session {session.id} · {start}"


def _append_unique(values, value):
    if value not in values:
        values.append(value)
