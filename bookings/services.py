from datetime import timedelta
from decimal import Decimal
import logging

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from events.cache import invalidate_seat_availability
from events.models import EventSeat
from .cancellation_policy import (
    calculate_refund_amount,
    validate_cancellation_eligibility,
)
from .models import (
    Booking,
    BookingCancellation,
    BookingItem,
    ConfirmedSeat,
    Hold,
    OutboxEvent,
    Payment,
    SessionHold,
    SessionSeat,
    Ticket,
)


logger = logging.getLogger("ticketflow")


def transition_booking(*, booking, new_status):
    """
    Validate and apply an allowed booking status transition.
    """
    allowed_transitions = {
        Booking.Status.HELD: {
            Booking.Status.PAYMENT_PENDING,
            Booking.Status.EXPIRED,
            Booking.Status.CANCELLED,
        },
        Booking.Status.PAYMENT_PENDING: {
            Booking.Status.CONFIRMED,
            Booking.Status.EXPIRED,
            Booking.Status.CANCELLED,
        },
        Booking.Status.CONFIRMED: {
            Booking.Status.REFUND_PENDING,
        },
        Booking.Status.REFUND_PENDING: {Booking.Status.REFUNDED},
        Booking.Status.EXPIRED: set(),
        Booking.Status.CANCELLED: set(),
        Booking.Status.REFUNDED: set(),
        
    }

    allowed = allowed_transitions.get(booking.status, set())

    if new_status not in allowed:
        raise ValidationError(
             f"Invalid booking transition: {booking.status} -> {new_status}"
        )

    old_status = booking.status
    booking.status = new_status
    booking.save(update_fields=["status", "updated_at"])
    transaction.on_commit(
        lambda: logger.info(
            "Booking status changed: booking_id=%s from=%s to=%s",
            booking.id,
            old_status,
            new_status,
        )
    )

    return booking


@transaction.atomic
def cancel_booking(
    *,
    user,
    booking_id: int,
    reason: str = "",
    initiator_type: str = BookingCancellation.Initiator.CUSTOMER,
):
    """Cancel an unpaid booking or queue a refund for an eligible paid one.

    Ensures atomic locking, policy validation, idempotency, ticket invalidation,
    inventory releasing, and auditable cancellation tracking.
    """
    booking = (
        Booking.objects.select_for_update()
        .filter(id=booking_id)
        .first()
    )
    if booking is None:
        raise ValidationError("Booking not found.")

    # Validate eligibility and ownership
    validate_cancellation_eligibility(booking=booking, user=user)

    # Idempotent return for repeated cancellations
    if booking.status in {
        Booking.Status.CANCELLED,
        Booking.Status.REFUND_PENDING,
        Booking.Status.REFUNDED,
    }:
        return booking

    # Handle unpaid booking cancellation (HELD or PAYMENT_PENDING)
    if booking.status in {Booking.Status.HELD, Booking.Status.PAYMENT_PENDING}:
        active_holds = list(booking.holds.filter(status=Hold.Status.ACTIVE))
        booking.holds.filter(status=Hold.Status.ACTIVE).update(
            status=Hold.Status.CANCELLED
        )
        transition_booking(booking=booking, new_status=Booking.Status.CANCELLED)

        # Audit record
        BookingCancellation.objects.get_or_create(
            booking=booking,
            defaults={
                "initiator_type": initiator_type,
                "user": user,
                "reason": reason,
                "refund_eligible": False,
                "refund_amount": Decimal("0.00"),
            },
        )

        # Invalidate cache for affected events
        event_ids = {hold.event_seat.event_id for hold in active_holds}
        for event_id in event_ids:
            transaction.on_commit(lambda eid=event_id: invalidate_seat_availability(eid))

        return booking

    # Confirmed booking cancellation
    payment = (
        Payment.objects.select_for_update()
        .filter(booking=booking, status=Payment.Status.SUCCEEDED)
        .first()
    )
    if payment is None:
        raise ValidationError("No successful payment is available for refund.")

    refund_amount = calculate_refund_amount(booking)

    # Invalidate tickets immediately so QR codes cannot be checked in
    Ticket.objects.filter(
        booking_item__booking=booking,
        status=Ticket.Status.ISSUED,
    ).update(status=Ticket.Status.CANCELLED)

    # Release confirmed seat allocations
    ConfirmedSeat.objects.filter(booking_item__booking=booking).delete()

    # Invalidate seat availability cache for affected events
    event_ids = set(
        BookingItem.objects.filter(booking=booking)
        .values_list("event_seat__event_id", flat=True)
    )
    for event_id in event_ids:
        transaction.on_commit(lambda eid=event_id: invalidate_seat_availability(eid))

    # Transition booking and payment status
    transition_booking(booking=booking, new_status=Booking.Status.REFUND_PENDING)
    payment.status = Payment.Status.REFUND_PENDING
    payment.save(update_fields=["status", "updated_at"])

    # Create audit record
    BookingCancellation.objects.get_or_create(
        booking=booking,
        defaults={
            "initiator_type": initiator_type,
            "user": user,
            "reason": reason,
            "refund_eligible": True,
            "refund_amount": refund_amount,
        },
    )

    from bookings.outbox import create_booking_refund_outbox
    from bookings.refund_services import create_cancellation_refund

    refund = create_cancellation_refund(payment=payment, amount=refund_amount)
    create_booking_refund_outbox(payment, refund=refund)
    return booking


def reserve_confirmed_seats(*, booking):
    """Atomically allocate every seat in a pending booking.

    ``ConfirmedSeat.event_seat`` is one-to-one, so PostgreSQL is the final
    authority that an event seat has only one confirmed booking item.
    """
    if booking.status != Booking.Status.PAYMENT_PENDING:
        raise ValidationError("Booking is not awaiting payment.")

    items = list(
        BookingItem.objects.filter(booking=booking)
        .select_related("event_seat")
        .order_by("event_seat_id")
    )
    if items:
        seat_ids = [item.event_seat_id for item in items]
        locked_seats = list(
            EventSeat.objects.select_for_update()
            .filter(id__in=seat_ids)
            .order_by("id")
        )
        if len(locked_seats) != len(seat_ids):
            raise ValidationError("One or more booking seats no longer exist.")

        items_by_seat = {item.event_seat_id: item for item in items}
        for seat in locked_seats:
            item = items_by_seat[seat.id]
            allocation, created = ConfirmedSeat.objects.get_or_create(
                event_seat=seat,
                defaults={"booking_item": item},
            )
            if not created and allocation.booking_item_id != item.id:
                raise ValidationError(
                    "One or more seats have already been confirmed."
                )
        return

    # Session-based booking confirmation
    from bookings.models import SessionBookingItem, SessionHold, SessionSeat

    session_holds = list(
        SessionHold.objects.select_for_update()
        .filter(booking=booking, status=SessionHold.Status.ACTIVE)
        .select_related("session_seat", "session_seat__tier")
        .order_by("session_seat_id")
    )
    if not session_holds:
        raise ValidationError("Booking has no seats to confirm.")

    now = timezone.now()
    if any(sh.expires_at <= now for sh in session_holds):
        raise ValidationError("Booking hold expired. Please create a new booking.")

    ss_ids = [sh.session_seat_id for sh in session_holds]
    locked_ss = list(
        SessionSeat.objects.select_for_update()
        .filter(id__in=ss_ids)
        .select_related("tier")
        .order_by("id")
    )
    if len(locked_ss) != len(ss_ids):
        raise ValidationError("One or more booking seats no longer exist.")

    for ss in locked_ss:
        if ss.status == SessionSeat.Status.SOLD:
            raise ValidationError("One or more seats have already been confirmed.")
        ss.status = SessionSeat.Status.SOLD
        ss.save(update_fields=["status"])
        price = ss.price if ss.price is not None else ss.tier.price
        SessionBookingItem.objects.get_or_create(
            booking=booking,
            session_seat=ss,
            defaults={
                "quantity": 1,
                "price": price,
                "price_snapshot": price,
            },
        )

    SessionHold.objects.filter(id__in=[sh.id for sh in session_holds]).update(
        status=SessionHold.Status.CONVERTED
    )

@transaction.atomic
def create_seat_hold(*, user, event_id, event_seat_ids):
    now = timezone.now()

    # Lock seats in a consistent order to reduce deadlocks.
    seats = list(
        EventSeat.objects
        .select_for_update()
        .filter(
            event_id=event_id,
            id__in=event_seat_ids,
        )
        .select_related("ticket_tier")
        .order_by("id")
    )

    if len(seats) != len(event_seat_ids):
        raise ValidationError(
            "One or more seats are invalid for this event."
        )

    seat_ids = [seat.id for seat in seats]

    # Mark old holds as expired before checking availability. Their bookings
    # must become terminal too: otherwise a late payment could confirm an
    # expired booking after this transaction lets another customer hold the
    # same seat.
    expired_holds = list(
        Hold.objects.select_for_update()
        .filter(
            event_seat_id__in=seat_ids,
            status=Hold.Status.ACTIVE,
            expires_at__lte=now,
        )
        .order_by("id")
    )
    expired_hold_ids = [hold.id for hold in expired_holds]
    expired_booking_ids = {hold.booking_id for hold in expired_holds}

    if expired_hold_ids:
        Hold.objects.filter(id__in=expired_hold_ids).update(
            status=Hold.Status.EXPIRED
        )

    expired_bookings = (
        Booking.objects.select_for_update()
        .filter(
            id__in=expired_booking_ids,
            status__in=[
                Booking.Status.HELD,
                Booking.Status.PAYMENT_PENDING,
            ],
        )
        .order_by("id")
    )
    for expired_booking in expired_bookings:
        transition_booking(
            booking=expired_booking,
            new_status=Booking.Status.EXPIRED,
        )

    # Reject seats that are still held.
    active_holds = Hold.objects.filter(
        event_seat_id__in=seat_ids,
        status=Hold.Status.ACTIVE,
        expires_at__gt=now,
    ).exists()

    if active_holds:
        raise ValidationError(
            "One or more seats are currently held."
        )

    # Reject seats already sold through a confirmed booking.
    sold_seats = BookingItem.objects.filter(
        event_seat_id__in=seat_ids,
        booking__status=Booking.Status.CONFIRMED,
    ).exists()

    if sold_seats:
        raise ValidationError(
            "One or more seats have already been booked."
        )

    total = sum(
        (seat.ticket_tier.price for seat in seats),
        Decimal("0.00"),
    )

    booking = Booking.objects.create(
        user=user,
        status=Booking.Status.HELD,
        total_amount=total,
    )

    BookingItem.objects.bulk_create([
        BookingItem(
            booking=booking,
            event_seat=seat,
            price=seat.ticket_tier.price,
        )
        for seat in seats
    ])

    expires_at = now + timedelta(minutes=10)

    Hold.objects.bulk_create([
        Hold(
            event_seat=seat,
            user=user,
            booking=booking,
            status=Hold.Status.ACTIVE,
            expires_at=expires_at,
        )
        for seat in seats
    ])

    invalidate_seat_availability(event_id)
    transaction.on_commit(
        lambda: logger.info(
            "Seat hold created: booking_id=%s event_id=%s seat_count=%s",
            booking.id,
            event_id,
            len(seats),
        )
    )
    return booking



@transaction.atomic
def expire_stale_holds():
    """Expire overdue holds and their still-held bookings."""
    now = timezone.now()

    expired_holds = list(
        Hold.objects
        .select_for_update()
        .filter(
            status=Hold.Status.ACTIVE,
            expires_at__lte=now,
        )
        .order_by("id")
    )

    if not expired_holds:
        return 0

    hold_ids = [hold.id for hold in expired_holds]
    event_ids = {hold.event_seat.event_id for hold in expired_holds}
    booking_ids = {
        hold.booking_id for hold in expired_holds
    }

    Hold.objects.filter(
        id__in=hold_ids,
        status=Hold.Status.ACTIVE,
    ).update(status=Hold.Status.EXPIRED)

    bookings = (
        Booking.objects
        .select_for_update()
        .filter(
            id__in=booking_ids,
            status__in=[
                Booking.Status.HELD,
                Booking.Status.PAYMENT_PENDING,
            ],
        )
        .order_by("id")
    )

    for booking in bookings:
        transition_booking(
            booking=booking,
            new_status=Booking.Status.EXPIRED,
        )

    for event_id in event_ids:
        invalidate_seat_availability(event_id)

    transaction.on_commit(
        lambda: logger.info(
            "Expired stale holds: count=%s event_count=%s",
            len(hold_ids),
            len(event_ids),
        )
    )
    return len(hold_ids)


def start_booking_payment(*, user, booking_id):
    error_message = None
    booking = None

    with transaction.atomic():
        booking = (
            Booking.objects
            .select_for_update()
            .filter(id=booking_id, user=user)
            .first()
        )

        if booking is None:
            error_message = "Booking not found."

        elif booking.status != Booking.Status.HELD:
            error_message = "This booking cannot enter payment."

        else:
            now = timezone.now()

            session_holds = list(
                SessionHold.objects
                .select_for_update()
                .filter(booking=booking)
                .order_by("id")
            )

            if session_holds:
                all_active = all(
                    sh.status == SessionHold.Status.ACTIVE and sh.expires_at > now
                    for sh in session_holds
                )
                if not all_active:
                    expired_sh_ids = [
                        sh.id for sh in session_holds
                        if sh.status == SessionHold.Status.ACTIVE and sh.expires_at <= now
                    ]
                    if expired_sh_ids:
                        SessionHold.objects.filter(id__in=expired_sh_ids).update(
                            status=SessionHold.Status.EXPIRED
                        )
                        SessionSeat.objects.filter(
                            id__in=[sh.session_seat_id for sh in session_holds if sh.id in expired_sh_ids],
                            status=SessionSeat.Status.HELD,
                        ).update(status=SessionSeat.Status.AVAILABLE)

                    transition_booking(
                        booking=booking,
                        new_status=Booking.Status.EXPIRED,
                    )
                    error_message = (
                        "Booking hold expired. Please create a new booking."
                    )
                else:
                    transition_booking(
                        booking=booking,
                        new_status=Booking.Status.PAYMENT_PENDING,
                    )
            else:
                holds = list(
                    Hold.objects
                    .select_for_update()
                    .filter(booking=booking)
                    .order_by("id")
                )

                booking_seat_ids = set(
                    booking.items.values_list(
                        "event_seat_id",
                        flat=True,
                    )
                )

                valid_seat_ids = {
                    hold.event_seat_id
                    for hold in holds
                    if (
                        hold.status == Hold.Status.ACTIVE
                        and hold.expires_at > now
                    )
                }

                if (
                    not booking_seat_ids
                    or valid_seat_ids != booking_seat_ids
                ):
                    Hold.objects.filter(
                        booking=booking,
                        status=Hold.Status.ACTIVE,
                        expires_at__lte=now,
                    ).update(status=Hold.Status.EXPIRED)
                    for event_id in booking.items.values_list(
                        "event_seat__event_id",
                        flat=True,
                    ).distinct():
                        invalidate_seat_availability(event_id)

                    transition_booking(
                        booking=booking,
                        new_status=Booking.Status.EXPIRED,
                    )

                    error_message = (
                        "Booking hold expired. Please create a new booking."
                    )

                else:
                    transition_booking(
                        booking=booking,
                        new_status=Booking.Status.PAYMENT_PENDING,
                    )

    # The transaction has committed before raising the error.
    if error_message:
        raise ValidationError(error_message)

    return booking



from django.db import transaction


@transaction.atomic
def create_session_seat_hold(*, user, session_id, session_seat_ids):
    """
    Create a 10-minute hold on session seats for a specific event session.
    
    This is the Phase 2.2 session-specific variant of create_seat_hold().
    It creates holds on SessionSeat inventory instead of EventSeat inventory.
    
    Args:
        user: User making the booking (request.user)
        session_id: EventSession ID
        session_seat_ids: List of SessionSeat IDs to hold
    
    Returns:
        Booking object with status=HELD and session_holds relation populated
    
    Raises:
        ValidationError: If seats invalid, unavailable, or expired holds conflict
    
    Transaction Guarantees:
        - Row-level locks on SessionSeats (SELECT FOR UPDATE)
        - Atomic: all-or-nothing (all seats held or none)
        - Prevents race conditions: deadlock-resistant ordering
    """
    from bookings.models import SessionHold, SessionSeat, Booking, BookingItem
    from decimal import Decimal
    from datetime import timedelta
    from django.utils import timezone
    from django.db import transaction
    from django.core.exceptions import ValidationError
    
    now = timezone.now()
    
    # Lock session seats in consistent order to prevent deadlocks
    session_seats = list(
        SessionSeat.objects
        .select_for_update()
        .filter(
            session_id=session_id,
            id__in=session_seat_ids,
        )
        .select_related('tier')
        .order_by('id')
    )
    
    # Validate all requested seats exist
    if len(session_seats) != len(session_seat_ids):
        raise ValidationError(
            'One or more seats are invalid for this session.'
        )
    
    seat_ids = [seat.id for seat in session_seats]
    
    # Mark expired holds as expired; expire their bookings
    expired_holds = list(
        SessionHold.objects
        .select_for_update()
        .filter(
            session_seat_id__in=seat_ids,
            status=SessionHold.Status.ACTIVE,
            expires_at__lte=now,
        )
        .order_by('id')
    )
    
    expired_hold_ids = [hold.id for hold in expired_holds]
    expired_booking_ids = {hold.booking_id for hold in expired_holds}
    
    if expired_hold_ids:
        SessionHold.objects.filter(id__in=expired_hold_ids).update(
            status=SessionHold.Status.EXPIRED
        )
    
    # Expire the bookings that had expired holds
    expired_bookings = (
        Booking.objects
        .select_for_update()
        .filter(
            id__in=expired_booking_ids,
            status__in=[
                Booking.Status.HELD,
                Booking.Status.PAYMENT_PENDING,
            ],
        )
        .order_by('id')
    )
    for expired_booking in expired_bookings:
        transition_booking(
            booking=expired_booking,
            new_status=Booking.Status.EXPIRED,
        )
    
    # Reject seats that are currently held (active, non-expired holds)
    active_holds = SessionHold.objects.filter(
        session_seat_id__in=seat_ids,
        status=SessionHold.Status.ACTIVE,
        expires_at__gt=now,
    ).exists()
    
    if active_holds:
        raise ValidationError(
            'One or more seats are currently held.'
        )
    
    # Reject seats that are already sold
    # (SessionSeat status = SOLD indicates confirmed booking)
    sold_seats = SessionSeat.objects.filter(
        id__in=seat_ids,
        status=SessionSeat.Status.SOLD,
    ).exists()
    
    if sold_seats:
        raise ValidationError(
            'One or more seats have already been booked.'
        )
    
    # Calculate total price from session seats (or use tier price if not set)
    total = Decimal('0.00')
    for seat in session_seats:
        if seat.price is not None:
            total += seat.price
        else:
            total += seat.tier.price
    
    # Create booking with status HELD
    booking = Booking.objects.create(
        user=user,
        status=Booking.Status.HELD,
        total_amount=total,
    )
    
    # Create session booking items (not yet confirmed)
    # Note: This may require SessionBookingItem model in Phase 2.3
    # For now, we update SessionSeat status and create holds
    
    # Update all session seats status to HELD
    SessionSeat.objects.filter(id__in=seat_ids).update(
        status=SessionSeat.Status.HELD
    )
    
    # Create 10-minute holds for all seats
    expires_at = now + timedelta(minutes=10)
    
    SessionHold.objects.bulk_create([
        SessionHold(
            session_seat=seat,
            booking=booking,
            user=user,
            status=SessionHold.Status.ACTIVE,
            expires_at=expires_at,
        )
        for seat in session_seats
    ])
    
    # Log the hold creation
    transaction.on_commit(
        lambda: logger.info(
            'Session seat hold created: booking_id=%s session_id=%s seat_count=%s',
            booking.id,
            session_id,
            len(session_seats),
        )
    )
    
    return booking


@transaction.atomic
def expire_session_holds():
    """
    Phase 3: Expire overdue 10-minute SessionHolds and release seats.
    
    Finds all ACTIVE SessionHolds where expires_at <= now, then:
    1. Marks hold as EXPIRED
    2. Releases SessionSeat back to AVAILABLE
    3. Marks associated booking as EXPIRED (if still HELD)
    4. Creates OutboxEvent for hold expiry email notification
    5. Logs and returns count of expired holds
    
    Returns:
        Number of session holds expired
    """
    from bookings.outbox import SESSION_HOLD_EXPIRY_EVENT
    
    now = timezone.now()
    
    # Find all ACTIVE SessionHolds that have expired (with lock)
    expired_holds = list(
        SessionHold.objects
        .select_for_update()
        .filter(
            status=SessionHold.Status.ACTIVE,
            expires_at__lte=now,
        )
        .select_related('session_seat', 'booking')
        .order_by('id')
    )
    
    if not expired_holds:
        return 0
    
    # Collect IDs for bulk operations
    hold_ids = [hold.id for hold in expired_holds]
    session_seat_ids = set(hold.session_seat_id for hold in expired_holds)
    booking_ids = set(hold.booking_id for hold in expired_holds)
    
    # Mark all expired holds as EXPIRED
    SessionHold.objects.filter(
        id__in=hold_ids,
        status=SessionHold.Status.ACTIVE,
    ).update(status=SessionHold.Status.EXPIRED)
    
    # Release all session seats back to AVAILABLE
    SessionSeat.objects.filter(
        id__in=session_seat_ids,
        status=SessionSeat.Status.HELD,
    ).update(status=SessionSeat.Status.AVAILABLE)
    
    # Mark associated bookings as EXPIRED (if still HELD)
    held_bookings = (
        Booking.objects
        .select_for_update()
        .filter(
            id__in=booking_ids,
            status=Booking.Status.HELD,
        )
        .order_by('id')
    )
    
    expired_booking_ids = []
    for booking in held_bookings:
        transition_booking(
            booking=booking,
            new_status=Booking.Status.EXPIRED,
        )
        expired_booking_ids.append(booking.id)
    
    # Create OutboxEvent for each expired hold (Phase 3)
    # This triggers the hold expiry email task via the outbox pattern
    outbox_events = []
    for hold_id in hold_ids:
        key = f"session_hold_expiry:{hold_id}"
        try:
            OutboxEvent.objects.get_or_create(
                idempotency_key=key,
                defaults={
                    'event_type': SESSION_HOLD_EXPIRY_EVENT,
                    'aggregate_id': hold_id,
                    'status': OutboxEvent.Status.PENDING,
                    'payload': {'session_hold_id': hold_id},
                    'available_at': now,
                },
            )
        except Exception as e:
            logger.warning("Failed to create outbox event for hold %s: %s", hold_id, e)
    
    transaction.on_commit(
        lambda: logger.info(
            'Expired session holds: count=%s seats_released=%s bookings_expired=%s',
            len(hold_ids),
            len(session_seat_ids),
            len(expired_booking_ids),
        )
    )
    
    return len(hold_ids)



@transaction.atomic
def cancel_session_hold(*, hold_id, user, reason=None):
    """
    Phase 4.1: Cancel a SessionHold (release seat to AVAILABLE).
    
    When a customer cancels their hold, the seat is immediately released
    for other customers to book, and the booking is marked CANCELLED.
    
    Args:
        hold_id: ID of hold to cancel
        user: User cancelling (must be owner or staff)
        reason: Cancellation reason (optional)
    
    Returns:
        Updated SessionHold with status=CANCELLED, cancelled_at=now
    
    Raises:
        SessionHold.DoesNotExist: Hold not found
        PermissionDenied: User not hold owner and not staff
        ValidationError: Hold already expired/converted/cancelled
    """
    from django.contrib.auth.models import Permission
    
    now = timezone.now()
    
    with transaction.atomic():
        # Get hold with lock
        hold = (
            SessionHold.objects
            .select_for_update()
            .select_related('session_seat', 'booking')
            .get(id=hold_id)
        )
        
        # Check authorization: owner or staff
        is_owner = hold.user_id == user.id
        is_staff = user.is_staff
        
        if not (is_owner or is_staff):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('You are not authorized to cancel this hold.')
        
        # Verify hold is ACTIVE
        if hold.status != SessionHold.Status.ACTIVE:
            raise ValidationError(
                f'Cannot cancel hold with status={hold.status}. '
                f'Only ACTIVE holds can be cancelled.'
            )
        
        # Update hold
        hold.status = SessionHold.Status.CANCELLED
        hold.cancelled_at = now
        if reason:
            hold.cancellation_reason = reason
        hold.save(update_fields=['status', 'cancelled_at', 'cancellation_reason', 'updated_at'])
        
        # Release seat back to AVAILABLE
        session_seat = hold.session_seat
        if session_seat.status == SessionSeat.Status.HELD:
            session_seat.status = SessionSeat.Status.AVAILABLE
            session_seat.save(update_fields=['status', 'updated_at'])
        
        # Cancel booking if all its holds are cancelled
        booking = hold.booking
        active_holds = booking.session_holds.filter(
            status=SessionHold.Status.ACTIVE
        ).count()
        
        if active_holds == 0:
            # All holds cancelled → cancel booking
            if booking.status == Booking.Status.HELD:
                transition_booking(
                    booking=booking,
                    new_status=Booking.Status.CANCELLED,
                )
        
        # Create OutboxEvent for cancellation email
        from bookings.outbox import SESSION_HOLD_CANCELLATION_EVENT
        
        key = f"session_hold_cancellation:{hold.id}"
        try:
            OutboxEvent.objects.get_or_create(
                idempotency_key=key,
                defaults={
                    'event_type': SESSION_HOLD_CANCELLATION_EVENT,
                    'aggregate_id': hold.id,
                    'status': OutboxEvent.Status.PENDING,
                    'payload': {
                        'session_hold_id': hold.id,
                        'booking_id': booking.id,
                        'reason': reason or 'User cancelled hold',
                    },
                    'available_at': now,
                },
            )
        except Exception as e:
            logger.warning("Failed to create outbox event for hold cancellation %s: %s", hold.id, e)
        
        transaction.on_commit(
            lambda: logger.info(
                'Session hold cancelled: hold_id=%s booking_id=%s reason=%s',
                hold.id,
                booking.id,
                reason or 'Not specified',
            )
        )
    
    return hold



@transaction.atomic
def send_hold_expiry_warnings():
    """
    Phase 4.2: Send warning emails for holds about to expire.
    
    Finds all ACTIVE SessionHolds expiring in 1-2 minutes that haven't
    had warning emails sent yet, sends them, and marks warning_email_sent=True.
    
    This runs every 30 seconds (Celery beat task) to catch holds at t=9m
    (1 minute before the 10-minute expiry).
    
    Returns:
        Number of warning emails sent
    """
    from bookings.email_services import send_hold_expiry_warning_email
    
    now = timezone.now()
    warning_start = now + timedelta(seconds=60)   # At least 1 min until expiry
    warning_end = now + timedelta(seconds=120)    # At most 2 min until expiry
    
    # Find holds that need warning emails
    # Only ACTIVE holds
    # expires_at between now+60s and now+120s (1-2 min window)
    # warning_email_sent = False (first time only)
    holds_needing_warning = list(
        SessionHold.objects
        .select_for_update()
        .filter(
            status=SessionHold.Status.ACTIVE,
            expires_at__gte=warning_start,
            expires_at__lt=warning_end,
            warning_email_sent=False,
        )
        .select_related('user', 'session_seat__session__event', 'session_seat__seat')
        .order_by('expires_at')
    )
    
    if not holds_needing_warning:
        return 0
    
    # Send warning email for each hold
    count = 0
    for hold in holds_needing_warning:
        try:
            # Send email
            send_hold_expiry_warning_email(hold.id)
            
            # Mark as warning sent
            hold.warning_email_sent = True
            hold.warning_sent_at = now
            hold.save(update_fields=['warning_email_sent', 'warning_sent_at', 'updated_at'])
            
            count += 1
        except Exception as e:
            logger.warning(
                "Failed to send expiry warning for hold %s: %s",
                hold.id,
                e
            )
    
    if count > 0:
        transaction.on_commit(
            lambda: logger.info(
                'Sent %d hold expiry warning emails',
                count,
            )
        )
    
    return count
