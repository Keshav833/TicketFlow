"""
PDF generator for professional ticket documents.

This module provides the ProfessionalTicketPDFGenerator class which generates
PDF tickets using ReportLab, including QR codes and event details.
"""

from io import BytesIO
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, Paragraph, Spacer, Image, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from datetime import datetime


class ProfessionalTicketPDFGenerator:
    """
    Generates a professional PDF ticket for a booking.
    
    The PDF includes:
    - TicketFlow branding header with event date/time
    - QR code alongside event details
    - Ticket information (seat, booking, customer details)
    - Support contact footer
    """
    
    # Constants
    PAGE_SIZE = letter
    MARGIN = 0.75 * inch
    QR_SIZE = 2 * inch
    
    def __init__(self, ticket):
        """
        Initialize the PDF generator with a ticket.
        
        Args:
            ticket: Ticket model instance
            
        Extracts related objects:
            - booking_item: BookingItem related to the ticket
            - booking: Booking related to the booking_item
            - event: Event related to the event_seat
            - venue: Venue related to the event
            - seat: Seat related to the event_seat
            - tier: TicketTier related to the event_seat
        """
        self.ticket = ticket
        self.booking_item = ticket.booking_item
        self.booking = self.booking_item.booking
        self.event_seat = self.booking_item.event_seat
        self.event = self.event_seat.event
        self.venue = self.event.venue
        self.seat = self.event_seat.seat
        self.tier = self.event_seat.ticket_tier
    
    def generate(self) -> bytes:
        """
        Generate the PDF ticket as bytes.
        
        Returns:
            bytes: PDF file content
            
        Raises:
            ValueError: If QR code is missing from the ticket
        """
        buffer = BytesIO()
        
        # Create document with custom margins
        doc = SimpleDocTemplate(
            buffer,
            pagesize=self.PAGE_SIZE,
            rightMargin=self.MARGIN,
            leftMargin=self.MARGIN,
            topMargin=self.MARGIN,
            bottomMargin=self.MARGIN,
        )
        
        # Build PDF elements
        elements = []
        
        # Add header
        elements.extend(self._build_header())
        elements.append(Spacer(1, 0.3 * inch))
        
        # Add QR code and event section
        elements.extend(self._build_qr_and_event_section())
        elements.append(Spacer(1, 0.3 * inch))
        
        # Add ticket details
        elements.extend(self._build_ticket_details())
        elements.append(Spacer(1, 0.3 * inch))
        
        # Add footer
        elements.extend(self._build_footer())
        
        # Build PDF
        doc.build(elements)
        
        # Get bytes and return
        buffer.seek(0)
        pdf_bytes = buffer.getvalue()
        buffer.close()
        
        return pdf_bytes
    
    def _build_header(self):
        """
        Build header section with branding and event date/time.
        
        Returns:
            list: List of Platypus elements for header
        """
        styles = getSampleStyleSheet()
        elements = []
        
        # Title
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#1a1a1a'),
            spaceAfter=6,
            alignment=1,  # center
        )
        elements.append(Paragraph("TicketFlow", title_style))
        
        # Event name and date
        event_name_style = ParagraphStyle(
            'EventName',
            parent=styles['Normal'],
            fontSize=14,
            textColor=colors.HexColor('#333333'),
            spaceAfter=4,
            alignment=1,  # center
        )
        elements.append(Paragraph(self.event.name, event_name_style))
        
        # Date and time
        date_time_str = self.event.starts_at.strftime("%B %d, %Y at %I:%M %p")
        date_style = ParagraphStyle(
            'DateTime',
            parent=styles['Normal'],
            fontSize=10,
            textColor=colors.HexColor('#666666'),
            alignment=1,  # center
        )
        elements.append(Paragraph(date_time_str, date_style))
        
        return elements
    
    def _build_qr_and_event_section(self):
        """
        Build section with QR code and event details side-by-side.
        
        Returns:
            list: List of Platypus elements for QR and event section
        """
        styles = getSampleStyleSheet()
        elements = []
        
        # Check if QR code exists
        if not self.ticket.qr_code:
            raise ValueError("Ticket QR code is not available. Generate QR code before creating PDF.")
        
        # Get QR code image - works with both file system and cloud storage
        qr_buffer = BytesIO()
        self.ticket.qr_code.open('rb')
        qr_buffer.write(self.ticket.qr_code.read()) # Read all bytes from file
        qr_buffer.seek(0)
        self.ticket.qr_code.close()
        
        qr_image = Image(qr_buffer, width=self.QR_SIZE, height=self.QR_SIZE)
        
        # Event details text
        event_details = [
            f"<b>Event:</b> {self.event.name}",
            f"<b>Venue:</b> {self.venue.name}",
            f"<b>Date:</b> {self.event.starts_at.strftime('%B %d, %Y')}",
            f"<b>Time:</b> {self.event.starts_at.strftime('%I:%M %p')}",
            f"<b>Ticket Number:</b> {self.ticket.ticket_number}",
        ]
        
        event_detail_style = ParagraphStyle(
            'EventDetail',
            parent=styles['Normal'],
            fontSize=11,
            leading=16,
            textColor=colors.HexColor('#333333'),
        )
        
        event_details_html = f"""
            <b>Event:</b> {self.event.name}<br/>
            <b>Venue:</b> {self.venue.name}<br/>
            <b>Date:</b> {self.event.starts_at.strftime('%B %d, %Y')}<br/>
            <b>Time:</b> {self.event.starts_at.strftime('%I:%M %p')}<br/>
            <b>Ticket Number:</b> {self.ticket.ticket_number}
            """

        event_details_para = Paragraph(event_details_html, event_detail_style)


        # Create table with QR code and event details
        table = Table(
           [[qr_image, event_details_para]],
            colWidths=[self.QR_SIZE + 0.2 * inch, 3.5 * inch],
        )
        table.setStyle([
            ('VALIGN', (0, 0), (1, 0), 'TOP'),
            ('LEFTPADDING', (0, 0), (0, 0), 0),
            ('RIGHTPADDING', (0, 0), (0, 0), 0.2 * inch),
        ])
        
        elements.append(table)
        return elements
    
    def _build_ticket_details(self):
        """
        Build ticket details section with seat, booking, and customer info.
        
        Returns:
            list: List of Platypus elements for ticket details
        """
        styles = getSampleStyleSheet()
        elements = []
        
        # Title
        title_style = ParagraphStyle(
            'SectionTitle',
            parent=styles['Heading2'],
            fontSize=12,
            textColor=colors.HexColor('#1a1a1a'),
            spaceAfter=10,
        )
        elements.append(Paragraph("Ticket Details", title_style))
        
        # Details table
        detail_data = [
            ["Field", "Value"],
            ["Seat", f"{self.seat.row}{self.seat.number}"],
            ["Ticket Tier", self.tier.name],
            ["Price", f"${self.booking_item.price}"],
            ["Customer", self.booking.user.get_full_name() or self.booking.user.username],
            ["Email", self.booking.user.email],
            ["Status", self.ticket.get_status_display()],
        ]
        
        detail_table = Table(detail_data, colWidths=[2 * inch, 4 * inch])
        detail_table.setStyle([
            ('BACKGROUND', (0, 0), (1, 0), colors.HexColor('#f0f0f0')),
            ('TEXTCOLOR', (0, 0), (1, 0), colors.HexColor('#1a1a1a')),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#cccccc')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#fafafa')]),
        ])
        
        elements.append(detail_table)
        return elements
    
    def _build_footer(self):
        """
        Build footer section with support contact information.
        
        Returns:
            list: List of Platypus elements for footer
        """
        styles = getSampleStyleSheet()
        elements = []
        
        # Divider line (using a small table)
        line_table = Table([['']],)
        line_table.setStyle([
            ('LINEBELOW', (0, 0), (0, 0), 1, colors.HexColor('#cccccc')),
        ])
        elements.append(line_table)
        elements.append(Spacer(1, 0.2 * inch))
        
        # Support text
        footer_style = ParagraphStyle(
            'Footer',
            parent=styles['Normal'],
            fontSize=9,
            textColor=colors.HexColor('#666666'),
            alignment=1,  # center
        )
        
        support_text = "Need help? Contact support@ticketflow.com or visit www.ticketflow.com"
        elements.append(Paragraph(support_text, footer_style))
        
        elements.append(Spacer(1, 0.1 * inch))
        
        # Additional info
        info_style = ParagraphStyle(
            'FooterInfo',
            parent=styles['Normal'],
            fontSize=8,
            textColor=colors.HexColor('#999999'),
            alignment=1,  # center
        )
        info_text = "This ticket is non-transferable. Present this ticket at the event entrance."
        elements.append(Paragraph(info_text, info_style))
        
        return elements
