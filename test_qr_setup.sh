#!/bin/bash

# Manual API Test Setup Script
# This script helps set up test data for QR code API testing

set -e

echo "=================================="
echo "QR Code API Test Setup"
echo "=================================="

# Check if Docker containers are running
echo ""
echo "Checking Docker containers..."
if ! docker-compose ps | grep -q "web.*Up"; then
    echo "❌ Docker web container is not running"
    echo "Please run: docker-compose up -d"
    exit 1
fi

if ! docker-compose ps | grep -q "db.*Up"; then
    echo "❌ Database container is not running"
    echo "Please run: docker-compose up -d"
    exit 1
fi

echo "✓ Docker containers are running"

# Step 1: Create test user
echo ""
echo "Step 1: Creating test user..."
docker-compose exec -T web python manage.py shell << EOF
from django.contrib.auth import get_user_model

User = get_user_model()

# Check if user already exists
if User.objects.filter(username='testuser').exists():
    print("✓ Test user already exists: testuser")
else:
    user = User.objects.create_user(username='testuser', password='testpass123')
    print(f"✓ Test user created: {user.username}")

EOF

# Step 2: Create test booking with ticket
echo ""
echo "Step 2: Creating test booking with ticket..."
docker-compose exec -T web python manage.py shell << EOF
from decimal import Decimal
from datetime import timedelta
from django.utils import timezone
from django.contrib.auth import get_user_model
from bookings.models import Booking, BookingItem, Payment, Ticket
from events.models import Event, EventSeat, Seat, TicketTier, Venue

User = get_user_model()
user = User.objects.get(username='testuser')

# Check if test data already exists
if Ticket.objects.filter(booking_item__booking__user=user).exists():
    ticket = Ticket.objects.filter(booking_item__booking__user=user).first()
    print(f"✓ Test ticket already exists: ID={ticket.id}, Number={ticket.ticket_number}")
else:
    # Create venue
    venue, _ = Venue.objects.get_or_create(
        name="Test Venue",
        defaults={
            'address': '123 Test Street',
            'city': 'Mumbai'
        }
    )
    
    # Create event
    start = timezone.now() + timedelta(days=5)
    event, _ = Event.objects.get_or_create(
        name="Test Event",
        venue=venue,
        defaults={
            'description': 'Test event for API testing',
            'starts_at': start,
            'ends_at': start + timedelta(hours=2)
        }
    )
    
    # Create ticket tier
    tier, _ = TicketTier.objects.get_or_create(
        event=event,
        name="Standard",
        defaults={'price': Decimal("750.00")}
    )
    
    # Create seat
    import random
    seat_num = random.randint(1, 100)
    seat, _ = Seat.objects.get_or_create(
        venue=venue,
        row="A",
        number=seat_num,
    )
    
    # Create event seat
    event_seat, _ = EventSeat.objects.get_or_create(
        event=event,
        seat=seat,
        ticket_tier=tier,
    )
    
    # Create booking
    booking = Booking.objects.create(
        user=user,
        status=Booking.Status.CONFIRMED,
        total_amount=Decimal("750.00")
    )
    
    # Create booking item
    booking_item = BookingItem.objects.create(
        booking=booking,
        event_seat=event_seat,
        price=Decimal("750.00")
    )
    
    # Create payment (required for ticket to be visible)
    Payment.objects.create(
        booking=booking,
        provider="razorpay",
        provider_order_id=f"order_{booking.id}",
        provider_payment_id=f"pay_{booking.id}",
        idempotency_key=f"booking_{booking.id}_razorpay",
        status=Payment.Status.SUCCEEDED,
        amount=Decimal("750.00")
    )
    
    # Create ticket
    ticket = Ticket.objects.create(
        booking_item=booking_item,
        ticket_number=f"TKT-{booking_item.id}-{booking.id}",
        status=Ticket.Status.ISSUED
    )
    
    print(f"✓ Test booking created: ID={booking.id}")
    print(f"✓ Test ticket created: ID={ticket.id}, Number={ticket.ticket_number}")

EOF

# Step 3: Get or create API token
echo ""
echo "Step 3: Getting API token..."
API_TOKEN=$(docker-compose exec -T web python manage.py shell << EOF
from rest_framework.authtoken.models import Token
from django.contrib.auth import get_user_model

User = get_user_model()
user = User.objects.get(username='testuser')
token, created = Token.objects.get_or_create(user=user)
print(token.key)
EOF
)

echo "✓ API Token: $API_TOKEN"

# Step 4: Get ticket ID
echo ""
echo "Step 4: Getting test ticket ID..."
TICKET_ID=$(docker-compose exec -T web python manage.py shell << EOF
from django.contrib.auth import get_user_model
from bookings.models import Ticket

User = get_user_model()
user = User.objects.get(username='testuser')
ticket = Ticket.objects.filter(booking_item__booking__user=user).first()
if ticket:
    print(ticket.id)
else:
    print("0")
EOF
)

if [ "$TICKET_ID" = "0" ]; then
    echo "❌ Could not find test ticket"
    exit 1
fi

echo "✓ Test Ticket ID: $TICKET_ID"

# Step 5: Display instructions
echo ""
echo "=================================="
echo "Setup Complete!"
echo "=================================="
echo ""
echo "To run the API test, use:"
echo ""
echo "  export API_TOKEN='$API_TOKEN'"
echo "  export API_BASE_URL='http://localhost:8000/api'"
echo "  python test_qr_api.py $TICKET_ID"
echo ""
echo "Or test with cURL:"
echo ""
echo "  curl -H 'Authorization: Token $API_TOKEN' \\"
echo "       http://localhost:8000/api/customer/tickets/$TICKET_ID/"
echo ""
echo "Or open in browser (after login):"
echo "  http://localhost:8000/api/customer/tickets/$TICKET_ID/"
echo ""
echo "To generate QR code for ticket, run:"
echo ""
echo "  docker-compose exec web python manage.py shell"
echo "  >>> from bookings.models import Ticket"
echo "  >>> from bookings.ticket_services import generate_ticket_qr"
echo "  >>> ticket = Ticket.objects.get(id=$TICKET_ID)"
echo "  >>> generate_ticket_qr(ticket)"
echo "  >>> exit()"
echo ""

