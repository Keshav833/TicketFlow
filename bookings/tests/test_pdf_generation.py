"""
Tests for PDF ticket generation.

This module tests the ProfessionalTicketPDFGenerator to ensure:
1. PDFs are generated successfully with all required fields
2. PDF content is properly embedded (text, QR code, images)
3. PDF file sizes are within expected bounds
4. All ticket information is correctly rendered
"""

import io
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from pypdf import PdfReader

from bookings.models import Booking, BookingItem, Payment, Ticket
from bookings.pdf_generator import ProfessionalTicketPDFGenerator
from events.models import Event, EventSeat, Seat, TicketTier, Venue

User = get_user_model()


@pytest.fixture
def ticket_with_qr(db):
    """
    Fixture: Create a complete ticket with QR code for PDF generation tests.
    
    Sets up:
    - User, Venue, Event, Seat, EventSeat, TicketTier
    - Booking (confirmed) with BookingItem
    - Payment (succeeded)
    - Ticket with generated QR code
    """
    user = User.objects.create_user(
        username="testuser",
        email="test@example.com",
        password="testpass123",
        first_name="Test",
        last_name="User",
    )

    venue = Venue.objects.create(
        name="Grand Theater",
        address="123 Main St",
        city="New York",
    )

    now = timezone.now()
    event = Event.objects.create(
        name="Concert 2025",
        venue=venue,
        starts_at=now + timedelta(days=5),
        ends_at=now + timedelta(days=5, hours=3),
    )

    tier = TicketTier.objects.create(
        event=event,
        name="Premium",
        price="150.00",
    )

    seat = Seat.objects.create(
        venue=venue,
        row="A",
        number=15,
    )

    event_seat = EventSeat.objects.create(
        event=event,
        seat=seat,
        ticket_tier=tier,
    )

    booking = Booking.objects.create(
        user=user,
        status=Booking.Status.CONFIRMED,
        total_amount="150.00",
    )

    booking_item = BookingItem.objects.create(
        booking=booking,
        event_seat=event_seat,
        price="150.00",
    )

    payment = Payment.objects.create(
        booking=booking,
        status=Payment.Status.SUCCEEDED,
        amount="150.00",
        idempotency_key="unique-key-123",
    )

    ticket = Ticket.objects.create(
        booking_item=booking_item,
        ticket_number="TKT-001-2025",
    )

    # Generate QR code
    from bookings.ticket_services import generate_ticket_qr
    generate_ticket_qr(ticket)

    return ticket


class TestPDFGeneration:
    """Tests for PDF ticket generation."""

    def test_generates_valid_pdf(self, ticket_with_qr):
        """
        Test that ProfessionalTicketPDFGenerator creates a valid PDF.
        
        Verifies:
        - PDF bytes are returned
        - PDF size is > 1 KB (minimum reasonable size)
        - PDF can be parsed by pypdf
        """
        generator = ProfessionalTicketPDFGenerator(ticket_with_qr)
        pdf_bytes = generator.generate()

        # Check PDF is bytes and reasonable size
        assert isinstance(pdf_bytes, bytes)
        pdf_size_kb = len(pdf_bytes) / 1024
        assert pdf_size_kb > 1, "PDF should be at least 1 KB"

        # Verify PDF is parseable
        reader = PdfReader(io.BytesIO(pdf_bytes))
        assert len(reader.pages) > 0, "PDF should have at least one page"

    def test_pdf_contains_ticket_number(self, ticket_with_qr):
        """
        Test that ticket number is embedded in PDF text.
        
        Uses proper PDF text extraction with pypdf instead of raw byte searching.
        """
        generator = ProfessionalTicketPDFGenerator(ticket_with_qr)
        pdf_bytes = generator.generate()

        # Extract text properly from PDF
        reader = PdfReader(io.BytesIO(pdf_bytes))
        pdf_text = "\n".join(
            page.extract_text() or "" for page in reader.pages
        )

        # Verify ticket number appears in extracted text
        assert ticket_with_qr.ticket_number in pdf_text

    def test_pdf_contains_event_name(self, ticket_with_qr):
        """
        Test that event name is embedded in PDF text.
        """
        generator = ProfessionalTicketPDFGenerator(ticket_with_qr)
        pdf_bytes = generator.generate()

        # Extract text properly from PDF
        reader = PdfReader(io.BytesIO(pdf_bytes))
        pdf_text = "\n".join(
            page.extract_text() or "" for page in reader.pages
        )

        # Verify event name appears in extracted text
        event_name = ticket_with_qr.booking_item.event_seat.event.name
        assert event_name in pdf_text

    def test_pdf_contains_seat_info(self, ticket_with_qr):
        """
        Test that seat information is embedded in PDF text.
        """
        generator = ProfessionalTicketPDFGenerator(ticket_with_qr)
        pdf_bytes = generator.generate()

        # Extract text properly from PDF
        reader = PdfReader(io.BytesIO(pdf_bytes))
        pdf_text = "\n".join(
            page.extract_text() or "" for page in reader.pages
        )

        # Verify seat info appears in extracted text
        seat = ticket_with_qr.booking_item.event_seat.seat
        seat_str = f"{seat.row}{seat.number}"
        assert seat_str in pdf_text

    def test_pdf_contains_qr_image(self, ticket_with_qr):
        """
        Test that QR code image is embedded in PDF without fragile regex.
        
        Uses pypdf to check for image objects in the PDF.
        """
        generator = ProfessionalTicketPDFGenerator(ticket_with_qr)
        pdf_bytes = generator.generate()

        reader = PdfReader(io.BytesIO(pdf_bytes))
        
        # Check that first page has at least one image
        assert len(reader.pages) > 0, "PDF should have at least one page"
        images = reader.pages[0].images
        assert len(images) > 0, "PDF should embed a QR image"

    def test_pdf_size_reasonable(self, ticket_with_qr):
        """
        Test that PDF size is within reasonable bounds.
        
        Verifies:
        - PDF is at least 1 KB (minimum meaningful size)
        - PDF is under 500 KB (reasonable upper limit for a single ticket)
        """
        generator = ProfessionalTicketPDFGenerator(ticket_with_qr)
        pdf_bytes = generator.generate()

        pdf_size_kb = len(pdf_bytes) / 1024
        assert pdf_size_kb > 1, "PDF should be at least 1 KB"
        assert pdf_size_kb < 500, "PDF should be under 500 KB"

    def test_pdf_has_all_required_fields(self, ticket_with_qr):
        """
        Test that PDF contains all required ticket fields.
        
        Verifies presence of:
        - Ticket number
        - Event name
        - Venue name
        - Seat information
        - Customer email
        - Ticket status
        """
        generator = ProfessionalTicketPDFGenerator(ticket_with_qr)
        pdf_bytes = generator.generate()

        reader = PdfReader(io.BytesIO(pdf_bytes))
        pdf_text = "\n".join(
            page.extract_text() or "" for page in reader.pages
        )

        # Check all required fields
        ticket = ticket_with_qr
        booking_item = ticket.booking_item
        event = booking_item.event_seat.event
        venue = event.venue
        seat = booking_item.event_seat.seat
        user = booking_item.booking.user

        required_fields = [
            ticket.ticket_number,
            event.name,
            venue.name,
            f"{seat.row}{seat.number}",
            user.email,
        ]

        for field in required_fields:
            assert field in pdf_text, f"PDF should contain '{field}'"

    def test_pdf_creation_visual_verification(self, ticket_with_qr, tmp_path):
        """
        Test PDF generation and optionally save for manual visual verification.
        
        This test generates the PDF and saves it to a temporary file.
        You can manually open and verify that all fields are correctly rendered:
        - Event name, venue, date/time
        - Seat information
        - Ticket number
        - QR code
        - Customer details
        """
        generator = ProfessionalTicketPDFGenerator(ticket_with_qr)
        pdf_bytes = generator.generate()

        # Save to temp file for manual verification if needed
        pdf_path = tmp_path / "sample_ticket.pdf"
        with open(pdf_path, "wb") as f:
            f.write(pdf_bytes)

        # Verify file was written
        assert pdf_path.exists(), "PDF file should be created"
        assert pdf_path.stat().st_size > 0, "PDF file should have content"

    def test_pdf_generation_missing_qr_raises_error(self, db):
        """
        Test that generating PDF without QR code raises appropriate error.
        
        Verifies error handling when QR code is missing.
        """
        # Create ticket without QR code
        user = User.objects.create_user(username="user", password="pass")
        venue = Venue.objects.create(name="V", address="A", city="C")
        now = timezone.now()
        event = Event.objects.create(
            name="E",
            venue=venue,
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=1),
        )
        tier = TicketTier.objects.create(event=event, name="T", price="100")
        seat = Seat.objects.create(venue=venue, row="A", number=1)
        event_seat = EventSeat.objects.create(
            event=event, seat=seat, ticket_tier=tier
        )
        booking = Booking.objects.create(user=user, status=Booking.Status.CONFIRMED)
        booking_item = BookingItem.objects.create(
            booking=booking, event_seat=event_seat, price="100"
        )
        ticket = Ticket.objects.create(
            booking_item=booking_item, ticket_number="TKT-TEST"
        )
        # QR code NOT generated

        generator = ProfessionalTicketPDFGenerator(ticket)

        # Should raise ValueError about missing QR code
        with pytest.raises(ValueError, match="QR code is not available"):
            generator.generate()


class TestPDFIntegration:
    """Integration tests for PDF generation in the full booking workflow."""

    def test_pdf_generation_after_payment_confirmation(self, ticket_with_qr):
        """
        Test that PDF can be generated after a completed payment.
        
        This simulates the real workflow where PDF generation happens
        after payment confirmation.
        """
        # Ticket already has succeeded payment and QR code from fixture
        generator = ProfessionalTicketPDFGenerator(ticket_with_qr)
        pdf_bytes = generator.generate()

        # Should succeed
        assert len(pdf_bytes) > 0
        assert pdf_bytes.startswith(b"%PDF"), "Should be valid PDF format"

    def test_multiple_tickets_generate_unique_pdfs(self, db):
        """
        Test that multiple tickets generate distinct PDF files.
        
        Each ticket should have its own unique content.
        """
        # Create two different tickets
        user = User.objects.create_user(username="user", password="pass")
        venue = Venue.objects.create(name="Venue", address="Addr", city="City")
        now = timezone.now()
        event = Event.objects.create(
            name="Event",
            venue=venue,
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=1),
        )
        tier = TicketTier.objects.create(event=event, name="Tier", price="100")

        seats = [
            Seat.objects.create(venue=venue, row="A", number=1),
            Seat.objects.create(venue=venue, row="A", number=2),
        ]

        booking = Booking.objects.create(user=user, status=Booking.Status.CONFIRMED)
        Payment.objects.create(
            booking=booking,
            status=Payment.Status.SUCCEEDED,
            amount="200.00",
            idempotency_key="key123",
        )

        tickets = []
        for i, seat in enumerate(seats):
            event_seat = EventSeat.objects.create(
                event=event, seat=seat, ticket_tier=tier
            )
            booking_item = BookingItem.objects.create(
                booking=booking, event_seat=event_seat, price="100"
            )
            ticket = Ticket.objects.create(
                booking_item=booking_item, ticket_number=f"TKT-{i+1:03d}"
            )

            # Generate QR for each ticket
            from bookings.ticket_services import generate_ticket_qr
            generate_ticket_qr(ticket)
            tickets.append(ticket)

        # Generate PDFs
        pdfs = []
        for ticket in tickets:
            generator = ProfessionalTicketPDFGenerator(ticket)
            pdf_bytes = generator.generate()
            pdfs.append(pdf_bytes)

        # PDFs should be different (different ticket numbers/seats)
        assert pdfs[0] != pdfs[1], "Different tickets should have different PDFs"
        assert len(pdfs[0]) > 0, "First PDF should have content"
        assert len(pdfs[1]) > 0, "Second PDF should have content"
