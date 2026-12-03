
from django.core.mail import EmailMultiAlternatives
from django.conf import settings
from django.core.files.base import ContentFile


# Understand what this service does
# 1. Fetches the booking and related information.
# 2. Checks that the booking is confirmed.
# 3. Checks that the user has an email address.
# 4. Collects all tickets belonging to the booking.
# 5. Builds the confirmation message.
# 6. Attaches each ticket's QR image.
# 7. Sends one email to the booking owner.

def send_booking_confirmation_email(booking_id):
    from bookings.models import Booking

    booking = (
        Booking.objects
        .select_related("user")
        .prefetch_related(
            "items__event_seat__event__venue",
            "items__event_seat__seat",
            "items__ticket",
        )
        .get(id=booking_id)
    )

    if booking.status != Booking.Status.CONFIRMED:
        return False

    if not booking.user.email:
        return False

    tickets = []

    for item in booking.items.all():
        ticket = getattr(item, "ticket", None)

        if ticket is None:
            continue

        event_seat = item.event_seat
        event = event_seat.event
        seat = event_seat.seat

        tickets.append({
            "ticket_number": ticket.ticket_number,
            "event_name": event.name,
            "event_date": event.starts_at,
            "venue": event.venue.name,
            "seat": f"{seat.row}{seat.number}",
            "qr_code": ticket.qr_code,
        })

    if not tickets:
        return False

    subject = "Your TicketFlow booking is confirmed!"

    message = [
        f"Hello {booking.user.first_name or booking.user.username},",
        "",
        "Your booking has been confirmed.",
        f"Booking ID: {booking.id}",
        "",
        "Your tickets:",
        "",
    ]

    for ticket in tickets:
        message.extend([
            f"Ticket: {ticket['ticket_number']}",
            f"Event: {ticket['event_name']}",
            f"Date: {ticket['event_date']}",
            f"Venue: {ticket['venue']}",
            f"Seat: {ticket['seat']}",
            "",
        ])

    message.extend([
        "Please find your ticket QR codes attached.",
        "",
        "Thank you for booking with TicketFlow!",
    ])

    email = EmailMultiAlternatives(
        subject=subject,
        body="\n".join(message),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[booking.user.email],
    )

    for ticket in tickets:
        qr_file = ticket["qr_code"]

        if not qr_file:
            continue

        qr_file.open("rb")
        try:
            email.attach(
                f"{ticket['ticket_number']}.png",
                qr_file.read(),
                "image/png",
            )
        finally:
            qr_file.close()

    return email.send()


def send_confirmation_safely(booking_id):
    try:
        send_booking_confirmation_email(booking_id)
    except Exception:
        import logging

        logger = logging.getLogger(__name__)
        logger.exception(
            "Failed to send confirmation email for booking %s",
            booking_id,
        )



def send_hold_expiry_email(session_hold_id):
    """
    Phase 3: Send hold expiry notification email to customer.
    
    When a 10-minute SessionHold expires, notify the customer that:
    1. Their hold has expired
    2. The seats have been released for other customers
    3. They can try booking again
    
    Args:
        session_hold_id: ID of the SessionHold that expired
    
    Returns:
        Number of emails sent (0 or 1)
    """
    from bookings.models import SessionHold
    
    try:
        hold = (
            SessionHold.objects
            .select_related('user', 'session_seat__session__event', 'booking')
            .get(id=session_hold_id)
        )
    except SessionHold.DoesNotExist:
        return False
    
    # Only send if hold is EXPIRED and user has email
    if hold.status != SessionHold.Status.EXPIRED:
        return False
    
    if not hold.user.email:
        return False
    
    # Build message
    event = hold.session_seat.session.event
    seat = hold.session_seat.seat
    
    subject = "Your TicketFlow hold has expired"
    
    message = [
        f"Hello {hold.user.first_name or hold.user.username},",
        "",
        f"Your 10-minute hold on {event.name} has expired.",
        f"Date: {event.starts_at}",
        f"Venue: {event.venue.name}",
        f"Seat: {seat.row}{seat.number}",
        "",
        "The seat has been released and is now available for other customers.",
        "",
        "You can create a new booking at any time:",
        "Visit TicketFlow to browse available events and book tickets.",
        "",
        "Thank you for your interest in TicketFlow!",
    ]
    
    email = EmailMultiAlternatives(
        subject=subject,
        body="\n".join(message),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[hold.user.email],
    )
    
    return email.send()


def send_hold_expiry_safely(session_hold_id):
    """
    Phase 3: Send hold expiry email with error handling.
    
    Wrapper around send_hold_expiry_email() that catches exceptions
    and logs them instead of raising.
    
    Args:
        session_hold_id: ID of the SessionHold that expired
    """
    try:
        send_hold_expiry_email(session_hold_id)
    except Exception:
        import logging
        logger = logging.getLogger(__name__)
        logger.exception(
            "Failed to send hold expiry email for session hold %s",
            session_hold_id,
        )


def send_hold_confirmation_email(booking_id):
    """
    Phase 3: Send hold confirmation email to customer.
    
    When a SessionHold is created, notify the customer that:
    1. Their hold is confirmed
    2. They have 10 minutes to complete payment
    3. The seats will be released if payment is not completed
    
    Args:
        booking_id: ID of the Booking with holds
    
    Returns:
        Number of emails sent (0 or 1)
    """
    from bookings.models import Booking, SessionHold
    
    try:
        booking = (
            Booking.objects
            .select_related('user')
            .prefetch_related('session_holds__session_seat__session__event', 
                            'session_holds__session_seat__seat')
            .get(id=booking_id)
        )
    except Booking.DoesNotExist:
        return False
    
    # Only send if booking is HELD and has session holds
    if booking.status != Booking.Status.HELD:
        return False
    
    if not booking.user.email:
        return False
    
    holds = list(booking.session_holds.filter(status=SessionHold.Status.ACTIVE))
    
    if not holds:
        return False
    
    # Build message with seat details
    subject = "Your TicketFlow hold is confirmed - 10 minutes to pay"
    
    message = [
        f"Hello {booking.user.first_name or booking.user.username},",
        "",
        "Your 10-minute hold is confirmed!",
        "",
        "Held seats:",
        "",
    ]
    
    for hold in holds:
        event = hold.session_seat.session.event
        seat = hold.session_seat.seat
        message.append(
            f"  • {event.name} - {seat.row}{seat.number} "
            f"({event.starts_at.strftime('%Y-%m-%d')})"
        )
    
    message.extend([
        "",
        "⏱️  You have 10 minutes to complete your payment.",
        "",
        "Complete payment here: [Payment Link]",
        "",
        "If payment is not completed within 10 minutes, your hold will expire",
        "and the seats will be released for other customers.",
        "",
        "Thank you for booking with TicketFlow!",
    ])
    
    email = EmailMultiAlternatives(
        subject=subject,
        body="\n".join(message),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[booking.user.email],
    )
    
    return email.send()


def send_hold_confirmation_safely(booking_id):
    """
    Phase 3: Send hold confirmation email with error handling.
    
    Wrapper around send_hold_confirmation_email() that catches exceptions
    and logs them instead of raising.
    
    Args:
        booking_id: ID of the Booking with holds
    """
    try:
        send_hold_confirmation_email(booking_id)
    except Exception:
        import logging
        logger = logging.getLogger(__name__)
        logger.exception(
            "Failed to send hold confirmation email for booking %s",
            booking_id,
        )
