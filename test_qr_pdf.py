"""
Test script to check QR and PDF generation functionality.
Run with: python manage.py shell < test_qr_pdf.py
"""

from bookings.models import Ticket, Booking, Payment
from bookings.ticket_services import generate_ticket_qr, build_ticket_download
import sys

print("=" * 60)
print("QR AND PDF GENERATION TEST")
print("=" * 60)
print()

# 1. Check ticket QR status
print("1. CHECKING TICKET QR STATUS...")
print("-" * 60)
try:
    total = Ticket.objects.count()
    has_qr = Ticket.objects.exclude(qr_code='').exclude(qr_code__isnull=True).count()
    missing_qr = total - has_qr
    
    print(f"Total tickets: {total}")
    print(f"? Has QR code: {has_qr}")
    print(f"? Missing QR code: {missing_qr}")
    print()
    
    # Show first 5 tickets
    print("Sample tickets:")
    for ticket in Ticket.objects.select_related('booking_item__booking').all()[:5]:
        qr_status = "? Has QR" if ticket.qr_code else "? No QR"
        booking_status = ticket.booking_item.booking.status
        print(f"  {ticket.ticket_number}: {qr_status} (Booking: {booking_status})")
except Exception as e:
    print(f"? Error checking tickets: {e}")

print()

# 2. Test QR generation
print("2. TESTING QR GENERATION...")
print("-" * 60)
try:
    # Find a ticket without QR or use first ticket
    ticket = Ticket.objects.filter(qr_code='').first()
    if not ticket:
        ticket = Ticket.objects.first()
    
    if ticket:
        print(f"Testing with ticket: {ticket.ticket_number}")
        
        if not ticket.qr_code:
            print("Generating QR code...")
            generate_ticket_qr(ticket)
            ticket.refresh_from_db()
            
            if ticket.qr_code:
                print(f"? QR generation SUCCESS!")
                print(f"   QR code path: {ticket.qr_code}")
            else:
                print(f"? QR generation FAILED - no QR code saved")
        else:
            print(f"? QR already exists: {ticket.qr_code}")
    else:
        print("??  No tickets found in database")
except Exception as e:
    print(f"? QR generation FAILED: {e}")
    import traceback
    traceback.print_exc()

print()

# 3. Test PDF generation
print("3. TESTING PDF GENERATION...")
print("-" * 60)
try:
    # Find an issued ticket
    ticket = Ticket.objects.filter(
        status='issued',
        booking_item__booking__status='confirmed'
    ).first()
    
    if not ticket:
        # Try any ticket
        ticket = Ticket.objects.first()
    
    if ticket:
        print(f"Testing with ticket: {ticket.ticket_number}")
        print(f"Ticket status: {ticket.status}")
        print(f"Has QR: {'Yes' if ticket.qr_code else 'No'}")
        
        try:
            pdf_bytes, filename = build_ticket_download(ticket)
            
            print(f"? PDF generation SUCCESS!")
            print(f"   Filename: {filename}")
            print(f"   Size: {len(pdf_bytes):,} bytes")
            print(f"   Valid PDF header: {pdf_bytes.startswith(b'%PDF')}")
            
            # Check if it''s the simple or professional PDF
            if b'TicketFlow Ticket' in pdf_bytes[:1000]:
                print(f"   PDF Type: ??  Simple text-based PDF (needs enhancement)")
            else:
                print(f"   PDF Type: ? Enhanced PDF")
                
        except Exception as pdf_error:
            print(f"? PDF generation FAILED: {pdf_error}")
            import traceback
            traceback.print_exc()
    else:
        print("??  No suitable tickets found for PDF test")
except Exception as e:
    print(f"? Error testing PDF: {e}")
    import traceback
    traceback.print_exc()

print()
print("=" * 60)
print("TEST COMPLETE")
print("=" * 60)
print()

# 4. Summary
print("SUMMARY:")
print("-" * 60)
try:
    total = Ticket.objects.count()
    has_qr = Ticket.objects.exclude(qr_code='').count()
    confirmed = Ticket.objects.filter(status='issued').count()
    
    print(f"• Total tickets in database: {total}")
    print(f"• Tickets with QR codes: {has_qr}")
    print(f"• Issued tickets: {confirmed}")
    
    if total > 0:
        qr_percentage = (has_qr / total) * 100
        print(f"• QR coverage: {qr_percentage:.1f}%")
        
        if qr_percentage < 100:
            print(f"??  {total - has_qr} ticket(s) need QR code generation")
        else:
            print(f"? All tickets have QR codes!")
    else:
        print("??  No tickets in database - create a booking to test")
except:
    pass

print()
