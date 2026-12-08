import tempfile
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase, RequestFactory, override_settings
from django.urls import reverse
from django.utils import timezone

from bookings.models import Booking, BookingItem, Payment, Ticket
from bookings.serializers import CustomerTicketSerializer
from bookings.ticket_services import generate_ticket_qr
from events.models import Event, EventSeat, Seat, TicketTier, Venue


User = get_user_model()


class CustomerTicketSerializerTests(TestCase):
    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        self.media_override = override_settings(MEDIA_ROOT=self.media.name)
        self.media_override.enable()
        self.addCleanup(self.media_override.disable)

        self.factory = RequestFactory()

        self.user = User.objects.create_user(
            username="test_user",
            password="test-password-123",
        )

        self.venue = Venue.objects.create(
            name="Test Venue",
            address="1 Test Street",
            city="TestCity",
        )

        start = timezone.now() + timedelta(days=3)
        self.event = Event.objects.create(
            name="Test Event",
            venue=self.venue,
            description="Test event for serializer",
            starts_at=start,
            ends_at=start + timedelta(hours=2),
        )

        self.tier = TicketTier.objects.create(
            event=self.event,
            name="Standard",
            price=Decimal("750.00"),
        )

        self.seat = Seat.objects.create(
            venue=self.venue,
            row="A",
            number=1,
        )

        self.event_seat = EventSeat.objects.create(
            event=self.event,
            seat=self.seat,
            ticket_tier=self.tier,
        )

        self.booking = Booking.objects.create(
            user=self.user,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal("750.00"),
        )

        self.booking_item = BookingItem.objects.create(
            booking=self.booking,
            event_seat=self.event_seat,
            price=Decimal("750.00"),
        )

        Payment.objects.create(
            booking=self.booking,
            provider="razorpay",
            provider_order_id=f"order_{self.booking.id}",
            provider_payment_id=f"pay_{self.booking.id}",
            idempotency_key=f"booking_{self.booking.id}_razorpay",
            status=Payment.Status.SUCCEEDED,
            amount=Decimal("750.00"),
        )

    def test_serializer_includes_qr_url_field(self):
        """Test that CustomerTicketSerializer includes QR URL and availability fields."""
        # Create a ticket with a QR code
        ticket = Ticket.objects.create(
            booking_item=self.booking_item,
            ticket_number=f"TKT-{self.booking_item.id}-{self.booking.id}",
            status=Ticket.Status.ISSUED,
        )
        generate_ticket_qr(ticket)
        ticket.refresh_from_db()

        # Create a mock request with absolute URL support
        request = self.factory.get('/')
        request.META['HTTP_HOST'] = 'testserver'

        # Serialize the ticket using CustomerTicketSerializer with request context
        serializer = CustomerTicketSerializer(
            ticket,
            context={'request': request}
        )

        data = serializer.data

        # Verify that qr_code_url field is present in serialized data
        self.assertIn('qr_code_url', data)
        # Verify that the URL is not None when QR code exists
        self.assertIsNotNone(data['qr_code_url'])
        # Verify that qr_code_available field is present and equals True
        self.assertIn('qr_code_available', data)
        self.assertTrue(data['qr_code_available'])
        # Verify that qr_available field is present and equals True
        self.assertIn('qr_available', data)
        self.assertTrue(data['qr_available'])

    def test_serializer_qr_url_without_request_context(self):
        """Test that qr_code_url returns None when request is not in context."""
        # Create a ticket with a QR code
        ticket = Ticket.objects.create(
            booking_item=self.booking_item,
            ticket_number=f"TKT-{self.booking_item.id}-{self.booking.id}",
            status=Ticket.Status.ISSUED,
        )
        generate_ticket_qr(ticket)
        ticket.refresh_from_db()

        # Serialize without request context
        serializer = CustomerTicketSerializer(ticket)
        data = serializer.data

        # Verify that qr_code_url is None without request context
        self.assertIsNone(data['qr_code_url'])
        # But qr_code_available should still be True
        self.assertTrue(data['qr_code_available'])

    def test_serializer_qr_fields_without_qr_code(self):
        """Test that QR fields are False/None when ticket has no QR code."""
        # Create a ticket without a QR code
        ticket = Ticket.objects.create(
            booking_item=self.booking_item,
            ticket_number=f"TKT-{self.booking_item.id}-{self.booking.id}",
            status=Ticket.Status.ISSUED,
        )

        # Create a mock request
        request = self.factory.get('/')
        request.META['HTTP_HOST'] = 'testserver'

        # Serialize the ticket
        serializer = CustomerTicketSerializer(
            ticket,
            context={'request': request}
        )

        data = serializer.data

        # Verify all QR fields are False/None
        self.assertFalse(data['qr_available'])
        self.assertFalse(data['qr_code_available'])
        self.assertIsNone(data['qr_code_url'])

    def test_qr_url_is_absolute_when_request_in_context(self):
        """Test that qr_code_url is absolute and contains correct domain and ticket pk."""
        # Create a ticket with a QR code
        ticket = Ticket.objects.create(
            booking_item=self.booking_item,
            ticket_number=f"TKT-{self.booking_item.id}-{self.booking.id}",
            status=Ticket.Status.ISSUED,
        )
        generate_ticket_qr(ticket)
        ticket.refresh_from_db()

        # Create a mock request with a specific host/domain
        request = self.factory.get('/')
        request.META['HTTP_HOST'] = 'example.com'

        # Serialize the ticket with request in context
        serializer = CustomerTicketSerializer(
            ticket,
            context={'request': request}
        )

        data = serializer.data
        qr_url = data['qr_code_url']

        # Verify that the URL is absolute (starts with http)
        self.assertTrue(
            qr_url.startswith('http'),
            f"Expected absolute URL, got: {qr_url}"
        )

        # Verify that the URL contains the expected domain/host
        self.assertIn(
            'example.com',
            qr_url,
            f"Expected URL to contain domain 'example.com', got: {qr_url}"
        )

        # Verify that the URL contains the ticket's pk
        self.assertIn(
            str(ticket.pk),
            qr_url,
            f"Expected URL to contain ticket pk '{ticket.pk}', got: {qr_url}"
        )

        # Verify that the URL path is correctly built using reverse()
        expected_path = reverse('customer-ticket-qr', kwargs={'pk': ticket.pk})
        self.assertIn(
            expected_path,
            qr_url,
            f"Expected URL to contain path '{expected_path}', got: {qr_url}"
        )

    def test_qr_url_is_none_when_no_qr_code(self):
        """Test that serializer gracefully handles tickets without QR codes."""
        # Create a ticket WITHOUT a QR code
        ticket = Ticket.objects.create(
            booking_item=self.booking_item,
            ticket_number=f"TKT-{self.booking_item.id}-{self.booking.id}",
            status=Ticket.Status.ISSUED,
        )

        # Create a mock request with RequestFactory
        request = self.factory.get('/')
        request.META['HTTP_HOST'] = 'testserver'

        # Serialize the ticket with the request in context
        serializer = CustomerTicketSerializer(
            ticket,
            context={'request': request}
        )

        # Verify no errors are raised during serialization
        data = serializer.data

        # Verify that:
        # - The qr_code_url is None (not an empty string or error)
        self.assertIsNone(data['qr_code_url'])
        # - The qr_code_available is False
        self.assertFalse(data['qr_code_available'])
        # - The qr_available is False
        self.assertFalse(data['qr_available'])

    def test_qr_code_available_returns_boolean(self):
        """Test that QR availability fields return proper boolean values."""
        # Create a mock request with RequestFactory
        request = self.factory.get('/')
        request.META['HTTP_HOST'] = 'testserver'

        # Create a ticket WITH QR code
        ticket_with_qr = Ticket.objects.create(
            booking_item=self.booking_item,
            ticket_number=f"TKT-{self.booking_item.id}-{self.booking.id}-with-qr",
            status=Ticket.Status.ISSUED,
        )
        generate_ticket_qr(ticket_with_qr)
        ticket_with_qr.refresh_from_db()

        # Create a ticket WITHOUT QR code
        ticket_without_qr = Ticket.objects.create(
            booking_item=self.booking_item,
            ticket_number=f"TKT-{self.booking_item.id}-{self.booking.id}-no-qr",
            status=Ticket.Status.ISSUED,
        )

        # Serialize both tickets with request context
        serializer_with_qr = CustomerTicketSerializer(
            ticket_with_qr,
            context={'request': request}
        )
        data_with_qr = serializer_with_qr.data

        serializer_without_qr = CustomerTicketSerializer(
            ticket_without_qr,
            context={'request': request}
        )
        data_without_qr = serializer_without_qr.data

        # For the ticket WITH QR code, verify the fields are actual booleans
        self.assertIsInstance(data_with_qr['qr_code_available'], bool)
        self.assertTrue(data_with_qr['qr_code_available'])
        self.assertIsInstance(data_with_qr['qr_available'], bool)
        self.assertTrue(data_with_qr['qr_available'])

        # For the ticket WITHOUT QR code, verify the fields are actual booleans
        self.assertIsInstance(data_without_qr['qr_code_available'], bool)
        self.assertFalse(data_without_qr['qr_code_available'])
        self.assertIsInstance(data_without_qr['qr_available'], bool)
        self.assertFalse(data_without_qr['qr_available'])
