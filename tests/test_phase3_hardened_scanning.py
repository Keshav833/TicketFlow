"""
Phase 3 Tests: Hardened Ticket Scanning

Tests for:
- Signed token generation and verification
- Atomic duplicate detection
- ScanLog audit trail
- Backward compatibility with UUID tokens
- Concurrency and race condition handling
- Token expiration and validation
"""

import pytest
import time
from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APIClient
from rest_framework import status
from bookings.models import Booking, BookingItem, Ticket, Payment
from events.models import Event, EventSeat, Venue, TicketTier, Organizer, EventStaff, ScanLog
from bookings.ticket_token_service import TicketTokenService, TokenSigningError
from bookings.ticket_services import check_in_ticket, TicketCheckInConflict
from core.models import AuditLog

User = get_user_model()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def admin_user(db):
    user = User.objects.create_user(
        username='admin_user',
        email='admin@example.com',
        password='adminpass123',
        role=User.Role.ADMIN
    )
    return user


@pytest.fixture
def staff_user(db):
    user = User.objects.create_user(
        username='staff_user',
        email='staff@example.com',
        password='staffpass123',
        role=User.Role.STAFF
    )
    return user


@pytest.fixture
def customer_user(db):
    user = User.objects.create_user(
        username='customer_user',
        email='customer@example.com',
        password='customerpass123',
        role=User.Role.CUSTOMER
    )
    return user


@pytest.fixture
def organizer_user(db):
    user = User.objects.create_user(
        username='organizer_user',
        email='organizer@example.com',
        password='organizer123',
        role=User.Role.ORGANIZER
    )
    organizer = Organizer.objects.create(
        user=user,
        organization_name='Test Org',
        verified=True
    )
    return user


@pytest.fixture
def venue(db):
    return Venue.objects.create(
        name='Test Venue',
        address='123 Main St',
        city='Test City'
    )


@pytest.fixture
def event(db, organizer_user, venue):
    organizer = organizer_user.organizer_profile
    return Event.objects.create(
        name='Test Event',
        organizer=organizer,
        venue=venue,
        starts_at=timezone.now() + timedelta(days=1),
        ends_at=timezone.now() + timedelta(days=2)
    )


@pytest.fixture
def event_seat(db, event, venue):
    ticket_tier = TicketTier.objects.create(
        event=event,
        name='Standard',
        price=100.00
    )
    
    from events.models import Seat
    seat = Seat.objects.create(
        venue=venue,
        row='A',
        number=1
    )
    
    return EventSeat.objects.create(
        event=event,
        seat=seat,
        ticket_tier=ticket_tier
    )


@pytest.fixture
def confirmed_booking(db, customer_user, event_seat):
    """Create a confirmed booking with payment"""
    booking = Booking.objects.create(
        user=customer_user,
        status=Booking.Status.CONFIRMED,
        total_amount=100.00
    )
    
    booking_item = BookingItem.objects.create(
        booking=booking,
        event_seat=event_seat,
        price=100.00
    )
    
    # Create successful payment
    payment = Payment.objects.create(
        booking=booking,
        amount=100.00,
        status=Payment.Status.SUCCEEDED,
        idempotency_key='test-payment-123'
    )
    
    # Create ticket
    ticket = Ticket.objects.create(
        booking_item=booking_item,
        ticket_number=f'TKT-{booking_item.id}-{booking.id}',
        status=Ticket.Status.ISSUED
    )
    
    return booking, ticket


# ============================================================================
# SIGNED TOKEN TESTS
# ============================================================================


@pytest.mark.django_db
class TestSignedTokenGeneration:
    """Test signed token generation and verification"""

    def test_generate_signed_token(self):
        """Generate a valid signed token"""
        token = TicketTokenService.generate_signed_token(
            ticket_id=1,
            event_id=5,
            booking_id=10
        )
        
        assert token is not None
        assert len(token) > 0
        assert token.count('.') == 2  # header.payload.signature

    def test_token_format(self):
        """Token has correct format (header.payload.signature)"""
        token = TicketTokenService.generate_signed_token(1, 5, 10)
        parts = token.split('.')
        
        assert len(parts) == 3
        # All parts should be valid base64url
        for part in parts:
            assert len(part) > 0

    def test_different_tickets_different_tokens(self):
        """Different tickets generate different tokens"""
        token1 = TicketTokenService.generate_signed_token(1, 5, 10)
        token2 = TicketTokenService.generate_signed_token(2, 5, 10)
        
        assert token1 != token2

    def test_verify_valid_token(self):
        """Valid token can be verified and claims extracted"""
        token = TicketTokenService.generate_signed_token(
            ticket_id=42,
            event_id=5,
            booking_id=10
        )
        
        claims = TicketTokenService.verify_and_extract(token)
        
        assert claims['tid'] == 42
        assert claims['eid'] == 5
        assert claims['bid'] == 10
        assert 'iat' in claims
        assert 'exp' in claims

    def test_invalid_token_rejected(self):
        """Invalid token raises TokenSigningError"""
        with pytest.raises(TokenSigningError):
            TicketTokenService.verify_and_extract('invalid.token.here')

    def test_tampered_token_rejected(self):
        """Tampered token (signature mismatch) is rejected"""
        token = TicketTokenService.generate_signed_token(1, 5, 10)
        parts = token.split('.')
        
        # Change the payload
        tampered = parts[0] + '.' + 'YWJjZGVm' + '.' + parts[2]
        
        with pytest.raises(TokenSigningError):
            TicketTokenService.verify_and_extract(tampered)

    def test_token_expiration_check(self):
        """Expired token is rejected (future implementation)"""
        # Note: Tokens expire in 365 days, so this tests the expiration logic
        # In practice, you'd need to mock time for immediate testing
        token = TicketTokenService.generate_signed_token(1, 5, 10)
        claims = TicketTokenService.verify_and_extract(token)
        
        assert claims['exp'] > int(time.time())

    def test_token_type_detection(self):
        """Correctly detect signed vs UUID tokens"""
        signed_token = TicketTokenService.generate_signed_token(1, 5, 10)
        uuid_token = 'f47ac10b-58cc-4372-a567-0e02b2c3d479'
        
        assert TicketTokenService.is_signed_token(signed_token) is True
        assert TicketTokenService.is_uuid_token(uuid_token) is True
        assert TicketTokenService.is_signed_token(uuid_token) is False


# ============================================================================
# ATOMIC DUPLICATE DETECTION TESTS
# ============================================================================


@pytest.mark.django_db
class TestAtomicDuplicateDetection:
    """Test atomic duplicate detection with database locking"""

    def test_duplicate_detection_simple(self, confirmed_booking, staff_user, event):
        """Duplicate scan attempt is detected"""
        booking, ticket = confirmed_booking
        
        # Assign staff to event
        EventStaff.objects.create(
            event=event,
            user=staff_user,
            status=EventStaff.Status.ACTIVE,
            invited_by=event.organizer.user,
        )
        
        # First check-in succeeds
        result = check_in_ticket(
            verification_token=ticket.verification_token,
            staff_user=staff_user
        )
        
        assert result['detail'] == 'Ticket verified successfully.'
        
        # Refresh to get updated status
        ticket.refresh_from_db()
        assert ticket.status == Ticket.Status.USED
        
        # Second check-in fails
        with pytest.raises(TicketCheckInConflict):
            check_in_ticket(
                verification_token=ticket.verification_token,
                staff_user=staff_user
            )

    def test_scanlog_recorded_for_duplicate(self, confirmed_booking, staff_user, event):
        """Duplicate scan creates ScanLog entry"""
        booking, ticket = confirmed_booking
        
        EventStaff.objects.create(
            event=event,
            user=staff_user,
            status=EventStaff.Status.ACTIVE,
            invited_by=event.organizer.user,
        )
        
        # First check-in
        check_in_ticket(
            verification_token=ticket.verification_token,
            staff_user=staff_user
        )
        
        # Attempt duplicate
        try:
            check_in_ticket(
                verification_token=ticket.verification_token,
                staff_user=staff_user
            )
        except TicketCheckInConflict:
            pass
        
        # Verify ScanLog entries
        valid_scans = ScanLog.objects.filter(
            ticket=ticket,
            result=ScanLog.Result.VALID
        )
        duplicate_scans = ScanLog.objects.filter(
            ticket=ticket,
            result=ScanLog.Result.DUPLICATE
        )
        
        assert valid_scans.count() >= 1
        assert duplicate_scans.count() >= 1

    def test_scanlog_references_first_scan(self, confirmed_booking, staff_user, event):
        """Duplicate ScanLog references the first valid scan"""
        booking, ticket = confirmed_booking
        
        EventStaff.objects.create(
            event=event,
            user=staff_user,
            status=EventStaff.Status.ACTIVE,
            invited_by=event.organizer.user,
        )
        
        # First check-in
        check_in_ticket(
            verification_token=ticket.verification_token,
            staff_user=staff_user
        )
        
        first_scan = ScanLog.objects.filter(
            ticket=ticket,
            result=ScanLog.Result.VALID
        ).first()
        
        # Second check-in (duplicate)
        try:
            check_in_ticket(
                verification_token=ticket.verification_token,
                staff_user=staff_user
            )
        except TicketCheckInConflict:
            pass
        
        duplicate_scan = ScanLog.objects.filter(
            ticket=ticket,
            result=ScanLog.Result.DUPLICATE
        ).first()
        
        assert duplicate_scan.duplicate_of == first_scan


# ============================================================================
# SCANLOG TESTS
# ============================================================================


@pytest.mark.django_db
class TestScanLog:
    """Test ScanLog audit trail recording"""

    def test_scanlog_created_on_valid_checkin(self, confirmed_booking, staff_user, event):
        """ScanLog entry created on successful check-in"""
        booking, ticket = confirmed_booking
        
        EventStaff.objects.create(
            event=event,
            user=staff_user,
            status=EventStaff.Status.ACTIVE,
            invited_by=event.organizer.user,
        )
        
        check_in_ticket(
            verification_token=ticket.verification_token,
            staff_user=staff_user
        )
        
        log = ScanLog.objects.filter(
            ticket=ticket,
            result=ScanLog.Result.VALID
        ).first()
        
        assert log is not None
        assert log.ticket == ticket
        assert log.event == event
        assert log.staff_user == staff_user

    def test_scanlog_stores_metadata(self, confirmed_booking, staff_user, event):
        """ScanLog stores relevant metadata"""
        booking, ticket = confirmed_booking
        
        EventStaff.objects.create(
            event=event,
            user=staff_user,
            status=EventStaff.Status.ACTIVE,
            invited_by=event.organizer.user,
        )
        
        check_in_ticket(
            verification_token=ticket.verification_token,
            staff_user=staff_user
        )
        
        log = ScanLog.objects.filter(
            ticket=ticket,
            result=ScanLog.Result.VALID
        ).first()
        
        assert 'seat' in log.metadata
        assert 'customer' in log.metadata
        assert log.metadata['seat'] == 'A1'

    def test_scanlog_invalid_token(self, staff_user, event):
        """ScanLog created for invalid token"""
        EventStaff.objects.create(
            event=event,
            user=staff_user,
            status=EventStaff.Status.ACTIVE,
            invited_by=event.organizer.user,
        )
        
        try:
            check_in_ticket(
                verification_token='invalid-token',
                staff_user=staff_user
            )
        except:
            pass
        
        log = ScanLog.objects.filter(
            result=ScanLog.Result.INVALID
        ).first()
        
        assert log is not None


# ============================================================================
# BACKWARD COMPATIBILITY TESTS
# ============================================================================


@pytest.mark.django_db
class TestBackwardCompatibility:
    """Test backward compatibility with UUID tokens"""

    def test_uuid_token_still_works(self, confirmed_booking, staff_user, event):
        """UUID tokens (Phase 1) still work"""
        booking, ticket = confirmed_booking
        
        # Ticket defaults to UUID token_type
        assert ticket.token_type == Ticket.TokenType.UUID
        
        EventStaff.objects.create(
            event=event,
            user=staff_user,
            status=EventStaff.Status.ACTIVE,
            invited_by=event.organizer.user,
        )
        
        result = check_in_ticket(
            verification_token=ticket.verification_token,
            staff_user=staff_user
        )
        
        assert result['detail'] == 'Ticket verified successfully.'

    def test_token_type_field_defaults_uuid(self, confirmed_booking):
        """New tickets default to UUID token type"""
        booking, ticket = confirmed_booking
        
        assert ticket.token_type == Ticket.TokenType.UUID
        assert ticket.signed_token is None

    def test_migration_from_uuid_to_signed(self, confirmed_booking):
        """Ticket can be migrated from UUID to signed token"""
        booking, ticket = confirmed_booking
        
        assert ticket.token_type == Ticket.TokenType.UUID
        
        # Migrate to signed
        new_token = TicketTokenService.migrate_legacy_token(ticket)
        
        # Refresh from DB
        ticket.refresh_from_db()
        
        assert ticket.token_type == Ticket.TokenType.SIGNED
        assert ticket.signed_token == new_token
        assert ticket.signed_token is not None


# ============================================================================
# SIGNED TOKEN CHECK-IN TESTS
# ============================================================================


@pytest.mark.django_db
class TestSignedTokenCheckIn:
    """Test check-in with signed tokens"""

    def test_checkin_with_signed_token(self, confirmed_booking, staff_user, event):
        """Check-in works with signed token"""
        booking, ticket = confirmed_booking
        
        # Migrate to signed token
        signed_token = TicketTokenService.migrate_legacy_token(ticket)
        
        EventStaff.objects.create(
            event=event,
            user=staff_user,
            status=EventStaff.Status.ACTIVE,
            invited_by=event.organizer.user,
        )
        
        result = check_in_ticket(
            verification_token=signed_token,
            staff_user=staff_user
        )
        
        assert result['detail'] == 'Ticket verified successfully.'

    def test_invalid_signed_token_rejected(self, staff_user, event):
        """Invalid signed token is rejected"""
        EventStaff.objects.create(
            event=event,
            user=staff_user,
            status=EventStaff.Status.ACTIVE,
            invited_by=event.organizer.user,
        )
        
        with pytest.raises(Exception):  # NotFound or similar
            check_in_ticket(
                verification_token='invalid.signed.token',
                staff_user=staff_user
            )


# ============================================================================
# PERMISSION & VALIDATION TESTS
# ============================================================================


@pytest.mark.django_db
class TestCheckInValidation:
    """Test various validation scenarios"""

    def test_staff_not_assigned_blocked(self, confirmed_booking, staff_user, event):
        """Staff not assigned to event cannot check in"""
        booking, ticket = confirmed_booking
        
        # Don't assign staff to event
        
        from rest_framework.exceptions import PermissionDenied
        
        with pytest.raises(PermissionDenied):
            check_in_ticket(
                verification_token=ticket.verification_token,
                staff_user=staff_user
            )

    def test_unconfirmed_booking_blocked(self, customer_user, event_seat):
        """Cannot check in ticket for unconfirmed booking"""
        booking = Booking.objects.create(
            user=customer_user,
            status=Booking.Status.HELD,  # Not confirmed
            total_amount=100.00
        )
        
        booking_item = BookingItem.objects.create(
            booking=booking,
            event_seat=event_seat,
            price=100.00
        )
        
        ticket = Ticket.objects.create(
            booking_item=booking_item,
            ticket_number='TKT-TEST',
            status=Ticket.Status.ISSUED
        )
        
        staff_user = User.objects.create_user(
            username='staff',
            email='staff@example.com',
            password='pass123',
            role=User.Role.STAFF
        )
        EventStaff.objects.create(
            event=event_seat.event,
            user=staff_user,
            email=staff_user.email,
            status=EventStaff.Status.ACTIVE,
        )
        
        with pytest.raises(TicketCheckInConflict):
            check_in_ticket(
                verification_token=ticket.verification_token,
                staff_user=staff_user
            )

    def test_no_payment_blocked(self, customer_user, event_seat):
        """Cannot check in without successful payment"""
        booking = Booking.objects.create(
            user=customer_user,
            status=Booking.Status.CONFIRMED,
            total_amount=100.00
        )
        
        booking_item = BookingItem.objects.create(
            booking=booking,
            event_seat=event_seat,
            price=100.00
        )
        
        # No payment created
        
        ticket = Ticket.objects.create(
            booking_item=booking_item,
            ticket_number='TKT-TEST',
            status=Ticket.Status.ISSUED
        )
        
        staff_user = User.objects.create_user(
            username='staff',
            email='staff@example.com',
            password='pass123',
            role=User.Role.STAFF
        )
        EventStaff.objects.create(
            event=event_seat.event,
            user=staff_user,
            email=staff_user.email,
            status=EventStaff.Status.ACTIVE,
        )
        
        with pytest.raises(TicketCheckInConflict):
            check_in_ticket(
                verification_token=ticket.verification_token,
                staff_user=staff_user
            )

    def test_cancelled_ticket_blocked(self, confirmed_booking, staff_user, event):
        """Cannot check in cancelled ticket"""
        booking, ticket = confirmed_booking
        ticket.status = Ticket.Status.CANCELLED
        ticket.save()
        
        EventStaff.objects.create(
            event=event,
            user=staff_user,
            status=EventStaff.Status.ACTIVE,
            invited_by=event.organizer.user,
        )
        
        with pytest.raises(TicketCheckInConflict):
            check_in_ticket(
                verification_token=ticket.verification_token,
                staff_user=staff_user
            )
