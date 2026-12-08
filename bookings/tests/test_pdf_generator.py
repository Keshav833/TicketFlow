"""
Tests for PDF ticket generation using unittest.

This module tests the ProfessionalTicketPDFGenerator to ensure:
1. PDFs are generated successfully with all required fields
2. PDF content is properly embedded (text, QR code, images)
3. PDF file sizes are within expected bounds
4. All ticket information is correctly rendered
"""

from datetime import timedelta
from io import BytesIO
from unittest import TestCase

from django.contrib.auth import get_user_model
from django.test import TestCase as DjangoTestCase
from django.utils import timezone
from pypdf import PdfReader

from bookings.models import Booking, BookingItem, Payment, Ticket
from bookings.pdf_generator import ProfessionalTicketPDFGenerator
from bookings.ticket_services import generate_ticket_qr
from events.models import Event, EventSeat, Seat, TicketTier, Venue

User = get_user_model()


class PDFGeneratorTestCase(DjangoTestCase):
    """Base test case with shared setup for PDF generator tests."""

    def setUp(self):
        """Set up test data."""
        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="testpass123",
            first_name="Test",
            last_name="User",
        )

        self.venue = Venue.objects.create(
            name="Grand Theater",
            address="123 Main St",
            city="New York",
        )

        now = timezone.now()
        self.event = Event.objects.create(
            name="Concert 2025",
            venue=self.venue,
            starts_at=now + timedelta(days=5),
            ends_at=now + timedelta(days=5, hours=3),
        )

        self.tier = TicketTier.objects.create(
            event=self.event,
            name="Premium",
            price="150.00",
        )

        self.seat = Seat.objects.create(
            venue=self.venue,
            row="A",
            number=15,
        )

        self.event_seat = EventSeat.objects.create(
            event=self.event,
            seat=self.seat,
            ticket_tier=self.tier,
        )

        self.booking = Booking.objects.create(
            user=self.user,
            status=Booking.Status.CONFIRMED,
            total_amount="150.00",
        )

        self.booking_item = BookingItem.objects.create(
            booking=self.booking,
            event_seat=self.event_seat,
            price="150.00",
        )

        self.payment = Payment.objects.create(
            booking=self.booking,
            status=Payment.Status.SUCCEEDED,
            amount="150.00",
            idempotency_key="unique-key-123",
        )

        self.ticket = Ticket.objects.create(
            booking_item=self.booking_item,
            ticket_number="TKT-001-2025",
        )

        # Generate QR code for the ticket
        generate_ticket_qr(self.ticket)


class TestPDFGeneration(PDFGeneratorTestCase):
    """Tests for PDF ticket generation."""

    def test_generates_valid_pdf(self):
        """
        Test that ProfessionalTicketPDFGenerator creates a valid PDF.
        
        Verifies:
        - PDF bytes are returned
        - PDF can be parsed by pypdf
        - PDF size is under 500 KB
        """
        generator = ProfessionalTicketPDFGenerator(self.ticket)
        pdf_bytes = generator.generate()

        # Check PDF is bytes and valid format
        self.assertIsInstance(pdf_bytes, bytes)
        self.assertTrue(pdf_bytes.startswith(b"%PDF"), "Should be valid PDF format")

        # Verify PDF is parseable
        reader = PdfReader(BytesIO(pdf_bytes))
        self.assertGreater(len(reader.pages), 0, "PDF should have at least one page")

        # Verify PDF stays within the maximum download-size target.
        pdf_size_kb = len(pdf_bytes) / 1024
        self.assertLess(
            pdf_size_kb,
            500,
            f"PDF should be under 500KB. Actual size: {pdf_size_kb:.2f} KB",
        )

    def test_pdf_contains_ticket_information(self):
        """
        Test that ticket information is embedded in PDF text.
        
        Verifies:
        - Ticket number in PDF
        - Event name in PDF
        - Venue name in PDF
        """
        generator = ProfessionalTicketPDFGenerator(self.ticket)
        pdf_bytes = generator.generate()

        # Extract actual text from the PDF.
        reader = PdfReader(BytesIO(pdf_bytes))
        pdf_text = "\n".join(
            page.extract_text() or "" for page in reader.pages
        )

        self.assertIn(self.ticket.ticket_number, pdf_text)
        self.assertIn(self.event.name, pdf_text)
        self.assertIn(self.venue.name, pdf_text)

    def test_includes_qr_code_when_available(self):
        """Verify that the generated PDF contains an embedded QR image."""
        self.assertTrue(
            self.ticket.qr_code,
            "Test setup error: ticket should have a QR code",
        )

        generator = ProfessionalTicketPDFGenerator(self.ticket)
        pdf_bytes = generator.generate()

        self.assertIsNotNone(pdf_bytes)
        self.assertGreater(len(pdf_bytes), 0)
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))

        reader = PdfReader(BytesIO(pdf_bytes))

        # Collect images embedded in all PDF pages.
        embedded_images = [
            image
            for page in reader.pages
            for image in page.images
        ]

        self.assertGreater(
            len(embedded_images),
            0,
            "PDF should contain an embedded QR code image",
        )

        # QR codes should have square image dimensions.
        square_images = [
            image.image.size
            for image in embedded_images
            if image.image.width == image.image.height
        ]

        self.assertGreater(
            len(square_images),
            0,
            "PDF should contain at least one square image (QR code)",
        )

    def test_pdf_size_under_500kb(self):
        """
        Test that PDF file size is under 500 KB.
        
        Verifies reasonable file size for download and storage.
        """
        generator = ProfessionalTicketPDFGenerator(self.ticket)
        pdf_bytes = generator.generate()

        pdf_size_kb = len(pdf_bytes) / 1024

        self.assertLess(
            pdf_size_kb,
            500,
            f"PDF size should be under 500KB. Actual size: {pdf_size_kb:.2f} KB",
        )
