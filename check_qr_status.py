#!/usr/bin/env python
import os
import sys
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from bookings.models import Ticket

print("Checking ticket QR status...")
total = Ticket.objects.count()
has_qr = Ticket.objects.exclude(qr_code='').count()
missing = total - has_qr

print(f"Total: {total}, Has QR: {has_qr}, Missing: {missing}")

for ticket in Ticket.objects.all()[:5]:
    qr = "YES" if ticket.qr_code else "NO"
    print(f"{ticket.ticket_number}: QR={qr}")
