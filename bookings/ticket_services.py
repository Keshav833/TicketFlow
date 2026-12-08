import logging

logger = logging.getLogger(__name__)
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
import qrcode
from io import BytesIO
from django.core.files import File
from django.utils import timezone
from rest_framework.exceptions import (
    APIException,
    NotFound,
    PermissionDenied,
    ValidationError as DRFValidationError,
)
from bookings.models import (
    Booking,
    BookingItem,
    Payment,
    Ticket,
)
from events.models import ScanLog


def get_client_ip(request):
    """
    Extract client IP from request, accounting for proxies.
    """
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


class TicketCheckInConflict(APIException):
    status_code = 409
    default_detail = "Ticket cannot be checked in."
    default_code = "ticket_check_in_conflict"


class _UnexpectedCheckInError(Exception):
    pass


@transaction.atomic
def generate_tickets(booking_id):
    booking = Booking.objects.select_for_update().get(
        id=booking_id
    )

    if booking.status != Booking.Status.CONFIRMED:
        raise ValueError("Booking is not confirmed.")

    payment_succeeded = Payment.objects.filter(
        booking=booking,
        status=Payment.Status.SUCCEEDED,
    ).exists()

    if not payment_succeeded:
        raise ValueError("Booking payment has not succeeded.")

    tickets = []

    from bookings.models import SessionBookingItem

    booking_items = BookingItem.objects.filter(
        booking=booking
    )

    for item in booking_items:
        ticket, created = Ticket.objects.get_or_create(
            booking_item=item,
            defaults={
                "ticket_number": f"TKT-{item.id}-{booking.id}",
            },
        )

        # Generate QR only when it doesn't already exist.
        if not ticket.qr_code:
            generate_ticket_qr(ticket)

        tickets.append(ticket)

    session_items = SessionBookingItem.objects.filter(
        booking=booking
    )

    for s_item in session_items:
        ticket, created = Ticket.objects.get_or_create(
            session_booking_item=s_item,
            defaults={
                "ticket_number": f"TKT-S{s_item.id}-{booking.id}",
            },
        )

        # Generate QR only when it doesn't already exist.
        if not ticket.qr_code:
            generate_ticket_qr(ticket)

        tickets.append(ticket)

    return tickets


def _qr_file_exists(ticket):
    stored = ticket.qr_code
    if not stored or not stored.name:
        return False
    try:
        return stored.storage.exists(stored.name)
    except Exception:
        return False


def generate_ticket_qr(ticket):
    """Create the stored QR PNG from the existing verification token.

    Does not mint a new ticket or verification token. If the ImageField
    points at a missing file, the image is rewritten from the same token.
    """
    if _qr_file_exists(ticket):
        return ticket

    if ticket.qr_code:
        ticket.qr_code.delete(save=False)

    qr_data = str(ticket.verification_token)

    qr = qrcode.make(qr_data)

    buffer = BytesIO()
    qr.save(buffer, format="PNG")
    buffer.seek(0)

    filename = f"{ticket.ticket_number}.png"

    ticket.qr_code.save(
        filename,
        File(buffer),
        save=True,
    )

    buffer.close()

    return ticket


def _record_scan_log(ticket, event, staff_user, result, metadata=None, duplicate_of=None, request=None):
    """
    Helper to record a scan attempt to ScanLog.

    Args:
        ticket: Ticket object (can be None if invalid token)
        event: Event object
        staff_user: User performing the scan
        result: ScanLog.Result choice
        metadata: Additional context
        duplicate_of: Reference to first scan if duplicate
        request: HTTP request (for IP extraction)
    """
    ip_address = None
    if request:
        ip_address = get_client_ip(request)

    ScanLog.objects.create(
        ticket=ticket,
        event=event,
        staff_user=staff_user,
        result=result,
        duplicate_of=duplicate_of,
        metadata=metadata or {},
        ip_address=ip_address,
    )


def check_in_ticket(verification_token, staff_user=None, request=None):
    failure = None
    try:
        with transaction.atomic():
            try:
                return _check_in_ticket(
                    verification_token=verification_token,
                    staff_user=staff_user,
                    request=request,
                )
            except (
                TicketCheckInConflict,
                NotFound,
                PermissionDenied,
                DRFValidationError,
            ) as exc:
                failure = exc
    except _UnexpectedCheckInError as exc:
        raise TicketCheckInConflict(f"Check-in failed: {exc}") from exc

    if failure is not None:
        raise failure


def _check_in_ticket(verification_token, staff_user=None, request=None):
    """
    Check in a ticket and mark it as used.
    
    Phase 3: Hardened check-in with:
    - Support for both UUID (legacy) and signed tokens
    - Atomic duplicate detection (SELECT FOR UPDATE)
    - ScanLog audit trail for every attempt
    - Comprehensive validation order
    
    Args:
        verification_token: UUID or signed token of the ticket
        staff_user: User performing the check-in
        request: HTTP request object for extracting IP
    
    Returns:
        dict: Check-in result with ticket and event details
    
    Raises:
        TicketCheckInConflict: If ticket cannot be checked in
        NotFound: If ticket not found
        PermissionDenied: If user not assigned to event
    """
    from core.models import AuditLog
    from events.models import EventStaff
    from bookings.ticket_token_service import TicketTokenService, TokenSigningError
    
    ticket = None
    event = None
    metadata = {}

    try:
        # Phase 3: Handle both UUID and signed tokens
        if TicketTokenService.is_signed_token(verification_token):
            # Verify signed token and extract claims
            try:
                claims = TicketTokenService.verify_and_extract(verification_token)
                ticket_id = claims.get('tid')
                event_id = claims.get('eid')
                metadata['token_type'] = 'signed'
            except TokenSigningError as e:
                metadata['error'] = str(e)
                metadata['token_type'] = 'signed'
                # Try to find event from request or default
                event = None
                _record_scan_log(
                    ticket=None,
                    event=event,
                    staff_user=staff_user,
                    result=ScanLog.Result.INVALID,
                    metadata=metadata,
                    request=request
                )
                raise NotFound(f"Invalid token: {str(e)}")

            # Fetch ticket with lock (atomic duplicate detection)
            try:
                ticket = (
                    Ticket.objects
                    .select_for_update(of=("self",))
                    .select_related(
                        "booking_item__booking",
                        "booking_item__event_seat__event",
                        "booking_item__event_seat__seat",
                    )
                    .get(id=ticket_id)
                )
            except Ticket.DoesNotExist:
                metadata['ticket_id_from_token'] = ticket_id
                _record_scan_log(
                    ticket=None,
                    event=None,
                    staff_user=staff_user,
                    result=ScanLog.Result.INVALID,
                    metadata=metadata,
                    request=request
                )
                raise NotFound("Ticket not found.")

        else:
            # UUID token (legacy, Phase 1 backward compat)
            metadata['token_type'] = 'uuid'
            try:
                ticket = (
                    Ticket.objects
                    .select_for_update(of=("self",))
                    .select_related(
                        "booking_item__booking",
                        "booking_item__event_seat__event",
                        "booking_item__event_seat__seat",
                    )
                    .get(verification_token=verification_token)
                )
            except DjangoValidationError as exc:
                metadata['error'] = str(exc)
                _record_scan_log(
                    ticket=None,
                    event=None,
                    staff_user=staff_user,
                    result=ScanLog.Result.INVALID,
                    metadata=metadata,
                    request=request,
                )
                raise DRFValidationError(
                    {"verification_token": "Invalid ticket token."}
                )
            except Ticket.DoesNotExist:
                logger.warning("Check-in attempted with an unknown ticket token")
                _record_scan_log(
                    ticket=None,
                    event=None,
                    staff_user=staff_user,
                    result=ScanLog.Result.INVALID,
                    metadata=metadata,
                    request=request
                )
                raise NotFound("Ticket not found.")

        booking = ticket.booking_item.booking
        event = ticket.booking_item.event_seat.event

        # Permission check: staff must be assigned to this event (unless admin)
        if staff_user and staff_user.role == 'staff':
            is_assigned = EventStaff.objects.filter(
                event=event,
                user=staff_user,
                status=EventStaff.Status.ACTIVE
            ).exists()
            if not is_assigned:
                logger.warning(
                    "Check-in rejected: staff user %s not assigned to event %s",
                    staff_user.username,
                    event.id,
                )
                metadata['error'] = 'Staff not assigned to event'
                _record_scan_log(
                    ticket=ticket,
                    event=event,
                    staff_user=staff_user,
                    result=ScanLog.Result.NOT_ASSIGNED,
                    metadata=metadata,
                    request=request
                )
                raise PermissionDenied("You are not assigned to this event.")

        # Validation order (atomic, within transaction):
        # 1. Check ticket status (duplicate detection)
        if ticket.status == Ticket.Status.USED:
            logger.warning(
                "Duplicate check-in attempt for ticket %s",
                ticket.ticket_number,
            )
            
            metadata['first_used_at'] = ticket.used_at.isoformat() if ticket.used_at else None
            
            # Find the first scan attempt for linking
            first_scan = ScanLog.objects.filter(
                ticket=ticket,
                result=ScanLog.Result.VALID
            ).order_by('scanned_at').first()
            
            _record_scan_log(
                ticket=ticket,
                event=event,
                staff_user=staff_user,
                result=ScanLog.Result.DUPLICATE,
                metadata=metadata,
                duplicate_of=first_scan,
                request=request
            )
            
            raise TicketCheckInConflict("Ticket has already been used.")

        if ticket.status == Ticket.Status.CANCELLED:
            logger.warning(
                "Check-in rejected: ticket %s is cancelled",
                ticket.ticket_number,
            )
            metadata['error'] = 'Ticket cancelled'
            _record_scan_log(
                ticket=ticket,
                event=event,
                staff_user=staff_user,
                result=ScanLog.Result.CANCELLED,
                metadata=metadata,
                request=request
            )
            raise TicketCheckInConflict("Ticket has been cancelled.")

        # 2. Verify booking status
        if booking.status != Booking.Status.CONFIRMED:
            logger.warning(
                "Check-in rejected: booking %s is not confirmed",
                booking.id,
            )
            metadata['booking_status'] = booking.status
            _record_scan_log(
                ticket=ticket,
                event=event,
                staff_user=staff_user,
                result=ScanLog.Result.WRONG_EVENT,
                metadata=metadata,
                request=request
            )
            raise TicketCheckInConflict("Booking is not confirmed.")

        # 3. Verify payment status
        payment_succeeded = Payment.objects.filter(
            booking=booking,
            status=Payment.Status.SUCCEEDED,
        ).exists()

        if not payment_succeeded:
            logger.warning(
                "Check-in rejected: payment not completed for booking %s",
                booking.id,
            )
            metadata['error'] = 'Payment not completed'
            _record_scan_log(
                ticket=ticket,
                event=event,
                staff_user=staff_user,
                result=ScanLog.Result.WRONG_EVENT,
                metadata=metadata,
                request=request
            )
            raise TicketCheckInConflict("Payment has not been completed.")

        # Mark ticket as used (within transaction for atomicity)
        ticket.status = Ticket.Status.USED
        ticket.used_at = timezone.now()

        ticket.save(
            update_fields=[
                "status",
                "used_at",
            ]
        )

        event_seat = ticket.booking_item.event_seat

        logger.info(
            "Ticket %s checked in successfully for booking %s",
            ticket.ticket_number,
            booking.id,
        )
        
        # Log successful check-in
        metadata['seat'] = str(event_seat.seat)
        metadata['customer'] = booking.user.username
        
        _record_scan_log(
            ticket=ticket,
            event=event,
            staff_user=staff_user,
            result=ScanLog.Result.VALID,
            metadata=metadata,
            request=request
        )
        
        # Also log to AuditLog for backward compatibility
        if staff_user:
            ip_address = None
            if request:
                ip_address = get_client_ip(request)
            AuditLog.log_action(
                action=AuditLog.Action.TICKET_CHECK_IN,
                actor=staff_user,
                target_type='ticket',
                target_id=ticket.id,
                metadata={
                    'ticket_number': ticket.ticket_number,
                    'event_name': event.name,
                    'seat': str(event_seat.seat),
                    'customer': booking.user.username,
                },
                ip_address=ip_address,
            )

        return {
            "detail": "Ticket verified successfully.",
            "ticket_number": ticket.ticket_number,
            "status": ticket.status,
            "event": event_seat.event.name,
            "seat": str(event_seat.seat),
            "used_at": ticket.used_at,
        }

    except (
        TicketCheckInConflict,
        NotFound,
        PermissionDenied,
        DRFValidationError,
    ):
        raise
    except Exception as e:
        logger.error(f"Unexpected error during check-in: {str(e)}")
        if ticket and event:
            metadata['unexpected_error'] = str(e)
            _record_scan_log(
                ticket=ticket,
                event=event,
                staff_user=staff_user,
                result=ScanLog.Result.INVALID,
                metadata=metadata,
                request=request
            )
        raise _UnexpectedCheckInError(str(e)) from e


class TicketFileUnavailable(APIException):
    status_code = 404
    default_detail = "Ticket file is not available."
    default_code = "ticket_file_unavailable"


class TicketFileNotEligible(APIException):
    status_code = 409
    default_detail = "This ticket cannot be downloaded."
    default_code = "ticket_file_not_eligible"


# Customers may keep a copy of issued and already-used tickets.
# Cancelled tickets stay visible for history, but their files are not usable.
CUSTOMER_FILE_STATUSES = {
    Ticket.Status.ISSUED,
    Ticket.Status.USED,
}
QR_STORAGE_PREFIX = "tickets/qr_codes/"

TICKET_SELECT_RELATED = (
    "booking_item__booking",
    "booking_item__event_seat__event__venue",
    "booking_item__event_seat__seat",
    "booking_item__event_seat__ticket_tier",
    "session_booking_item__booking",
    "session_booking_item__session_seat__session__event__venue",
    "session_booking_item__session_seat__seat",
    "session_booking_item__session_seat__tier",
)


def ticket_display_context(ticket):
    """Event/booking fields for either legacy or session-based tickets."""
    if ticket.booking_item_id:
        item = ticket.booking_item
        event_seat = item.event_seat
        event = event_seat.event
        seat = event_seat.seat
        venue = event.venue
        return {
            "booking_id": item.booking_id,
            "booking_status": item.booking.status,
            "price": item.price,
            "event_id": event.id,
            "event_name": event.name,
            "event_starts_at": event.starts_at,
            "event_ends_at": event.ends_at,
            "venue_name": venue.name,
            "venue_city": venue.city,
            "seat_row": seat.row,
            "seat_number": seat.number,
            "tier_name": event_seat.ticket_tier.name,
        }

    if ticket.session_booking_item_id:
        item = ticket.session_booking_item
        session_seat = item.session_seat
        event = session_seat.session.event
        seat = session_seat.seat
        venue = event.venue
        price = item.price
        return {
            "booking_id": item.booking_id,
            "booking_status": item.booking.status,
            "price": price,
            "event_id": event.id,
            "event_name": event.name,
            "event_starts_at": event.starts_at,
            "event_ends_at": event.ends_at,
            "venue_name": venue.name,
            "venue_city": venue.city,
            "seat_row": seat.row,
            "seat_number": seat.number,
            "tier_name": session_seat.tier.name,
        }

    return None


def customer_visible_tickets(user):
    """Tickets the authenticated customer is allowed to see.

    A ticket is visible only when the booking is confirmed and has a
    succeeded payment. Held, pending, expired, cancelled, refunded, and
    failed-payment bookings stay hidden. Individual cancelled tickets on a
    still-confirmed booking remain visible so a partial cancellation can be
    shown without offering a usable file.
    """
    if not getattr(user, "is_authenticated", False):
        return Ticket.objects.none()

    succeeded_payment = Payment.objects.filter(
        Q(booking_id=OuterRef("booking_item__booking_id"))
        | Q(booking_id=OuterRef("session_booking_item__booking_id")),
        status=Payment.Status.SUCCEEDED,
    )
    return (
        Ticket.objects.filter(
            Q(
                booking_item__booking__user=user,
                booking_item__booking__status=Booking.Status.CONFIRMED,
            )
            | Q(
                session_booking_item__booking__user=user,
                session_booking_item__booking__status=Booking.Status.CONFIRMED,
            )
        )
        .filter(Exists(succeeded_payment))
        .select_related(*TICKET_SELECT_RELATED)
        .order_by("-issued_at", "-id")
    )


def tickets_for_file_access(user):
    """Tickets whose QR/PDF files the user may retrieve.

    Owners see their confirmed paid tickets. Admins may retrieve any
    ticket file. Assigned gate staff may retrieve files for tickets on
    events they are actively assigned to. Other customers still get 404.
    """
    if not getattr(user, "is_authenticated", False):
        return Ticket.objects.none()

    from django.contrib.auth import get_user_model
    from django.utils import timezone as dj_timezone

    User = get_user_model()
    role = getattr(user, "role", None)
    if role == User.Role.ADMIN:
        return Ticket.objects.select_related(*TICKET_SELECT_RELATED)

    owner_qs = customer_visible_tickets(user)
    if role != User.Role.STAFF:
        return owner_qs

    from events.models import EventStaff

    assigned_event_ids = EventStaff.objects.filter(
        user=user,
        status=EventStaff.Status.ACTIVE,
    ).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=dj_timezone.now())
    ).values("event_id")

    staff_qs = Ticket.objects.filter(
        Q(booking_item__event_seat__event_id__in=assigned_event_ids)
        | Q(
            session_booking_item__session_seat__session__event_id__in=assigned_event_ids
        )
    )

    return Ticket.objects.filter(
        Q(pk__in=owner_qs.values("pk")) | Q(pk__in=staff_qs.values("pk"))
    ).select_related(*TICKET_SELECT_RELATED)


def ensure_customer_file_access(ticket):
    if ticket.status not in CUSTOMER_FILE_STATUSES:
        raise TicketFileNotEligible(
            "This ticket is not eligible for QR retrieval or download."
        )


def stored_qr_name_is_safe(name):
    if not name or not isinstance(name, str):
        return False
    normalized = name.replace("\\", "/").lstrip("/")
    parts = [part for part in normalized.split("/") if part not in ("", ".")]
    if any(part == ".." for part in parts):
        return False
    safe_name = "/".join(parts)
    return safe_name.startswith(QR_STORAGE_PREFIX) and safe_name != QR_STORAGE_PREFIX


def open_stored_qr(ticket, *, restore_missing=False):
    """Open the QR file already stored for this ticket.

    When restore_missing is True and the stored file is gone (or was never
    written), rebuild the PNG from the existing verification token. This
    does not create a new ticket or a new token.
    """
    ensure_customer_file_access(ticket)
    stored = ticket.qr_code
    if stored and stored.name and not stored_qr_name_is_safe(stored.name):
        raise TicketFileUnavailable("QR image is not available.")

    if restore_missing and not _qr_file_exists(ticket):
        generate_ticket_qr(ticket)
        stored = ticket.qr_code

    if not stored or not stored_qr_name_is_safe(stored.name):
        raise TicketFileUnavailable("QR image is not available.")

    storage = stored.storage
    if not storage.exists(stored.name):
        raise TicketFileUnavailable("QR image is not available.")

    return storage.open(stored.name, "rb")


def read_stored_qr(ticket):
    image = open_stored_qr(ticket, restore_missing=True)
    try:
        return image.read()
    finally:
        image.close()


def ticket_download_filename(ticket_number):
    safe = "".join(
        character if character.isalnum() or character in "-_" else "-"
        for character in str(ticket_number)
    ).strip("-")
    return f"{safe or 'ticket'}.pdf"


def build_ticket_download(ticket):
    """Build a downloadable ticket document from stored ticket data.
    
    Attempts to generate a professional PDF using ProfessionalTicketPDFGenerator.
    Falls back to a simple PDF if the professional generator fails (e.g., missing QR code).
    
    Args:
        ticket: Ticket model instance
        
    Returns:
        tuple: (pdf_bytes, filename) where pdf_bytes is the PDF content as bytes
               and filename is a safe filename for download
    """
    ensure_customer_file_access(ticket)
    
    # Try to use professional PDF generator first
    try:
        from bookings.pdf_generator import ProfessionalTicketPDFGenerator
        
        generator = ProfessionalTicketPDFGenerator(ticket)
        pdf_bytes = generator.generate()
        return pdf_bytes, ticket_download_filename(ticket.ticket_number)
    except Exception as e:
        # Log the error and fall back to simple PDF
        logger.warning(
            f"Professional PDF generation failed for ticket {ticket.ticket_number}: {str(e)}. "
            f"Falling back to simple PDF.",
            exc_info=True
        )
        
        # Fall back to simple PDF with basic ticket information
        event_seat = ticket.booking_item.event_seat
        event = event_seat.event
        seat = event_seat.seat
        booking = ticket.booking_item.booking
        lines = [
            "TicketFlow Ticket",
            f"Ticket: {ticket.ticket_number}",
            f"Status: {ticket.get_status_display()}",
            f"Booking: {booking.id}",
            f"Event: {event.name}",
            f"Starts: {event.starts_at.isoformat()}",
            f"Ends: {event.ends_at.isoformat()}",
            f"Venue: {event.venue.name}, {event.venue.city}",
            f"Seat: {seat.row}{seat.number}",
            f"Tier: {event_seat.ticket_tier.name}",
            f"Price: {ticket.booking_item.price}",
        ]
        return _simple_pdf(lines), ticket_download_filename(ticket.ticket_number)


def _pdf_escape(value):
    text = str(value).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return text.encode("latin-1", "replace").decode("latin-1")


def _simple_pdf(lines):
    commands = ["BT", "/F1 12 Tf", "50 760 Td"]
    for index, line in enumerate(lines):
        if index:
            commands.append("0 -18 Td")
        commands.append(f"({_pdf_escape(line)}) Tj")
    commands.append("ET")
    stream = "\n".join(commands).encode("latin-1")

    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Count 1 /Kids [3 0 R] >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        ),
        (
            b"4 0 obj << /Length "
            + str(len(stream)).encode("ascii")
            + b" >> stream\n"
            + stream
            + b"\nendstream endobj\n"
        ),
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref_at = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        (
            f"trailer << /Size {len(offsets)} /Root 1 0 R >>\n"
            f"startxref\n{xref_at}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(pdf)
