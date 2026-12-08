@echo off
REM Manual API Test Setup Script for Windows
REM This script helps set up test data for QR code API testing

setlocal enabledelayedexpansion

echo ==================================
echo QR Code API Test Setup
echo ==================================

REM Check if Docker containers are running
echo.
echo Checking Docker containers...

docker-compose ps | findstr /R "web.*Up" >nul
if errorlevel 1 (
    echo ERROR: Docker web container is not running
    echo Please run: docker-compose up -d
    exit /b 1
)

docker-compose ps | findstr /R "db.*Up" >nul
if errorlevel 1 (
    echo ERROR: Database container is not running
    echo Please run: docker-compose up -d
    exit /b 1
)

echo OK: Docker containers are running

REM Step 1: Create test user
echo.
echo Step 1: Creating test user...
docker-compose exec -T web python manage.py shell ^
    < (echo from django.contrib.auth import get_user_model ^
        & echo User = get_user_model(^) ^
        & echo if User.objects.filter(username='testuser'^).exists(^): ^
        & echo     print('OK: Test user already exists: testuser'^) ^
        & echo else: ^
        & echo     user = User.objects.create_user(username='testuser', password='testpass123'^) ^
        & echo     print('OK: Test user created: ' ^+ user.username^) ^
        )

REM Step 2: Create test booking
echo.
echo Step 2: Creating test booking with ticket...
docker-compose exec -T web python manage.py shell ^
    < (echo from decimal import Decimal ^
        & echo from datetime import timedelta ^
        & echo from django.utils import timezone ^
        & echo from django.contrib.auth import get_user_model ^
        & echo from bookings.models import Booking, BookingItem, Payment, Ticket ^
        & echo from events.models import Event, EventSeat, Seat, TicketTier, Venue ^
        & echo. ^
        & echo User = get_user_model(^) ^
        & echo user = User.objects.get(username='testuser'^) ^
        & echo. ^
        & echo if Ticket.objects.filter(booking_item__booking__user=user^).exists(^): ^
        & echo     ticket = Ticket.objects.filter(booking_item__booking__user=user^).first(^) ^
        & echo     print(f'OK: Test ticket already exists: ID={ticket.id}'^) ^
        & echo else: ^
        & echo     venue, _ = Venue.objects.get_or_create( ^
        & echo         name='Test Venue', ^
        & echo         defaults={'address': '123 Test Street', 'city': 'Mumbai'} ^
        & echo     ^) ^
        & echo     start = timezone.now(^) + timedelta(days=5^) ^
        & echo     event, _ = Event.objects.get_or_create( ^
        & echo         name='Test Event', ^
        & echo         venue=venue, ^
        & echo         defaults={'starts_at': start, 'ends_at': start + timedelta(hours=2^)} ^
        & echo     ^) ^
        & echo     tier, _ = TicketTier.objects.get_or_create( ^
        & echo         event=event, ^
        & echo         name='Standard', ^
        & echo         defaults={'price': Decimal('750.00'^)} ^
        & echo     ^) ^
        & echo     seat, _ = Seat.objects.get_or_create(venue=venue, row='A', number=1^) ^
        & echo     event_seat, _ = EventSeat.objects.get_or_create(event=event, seat=seat, ticket_tier=tier^) ^
        & echo     booking = Booking.objects.create(user=user, status=Booking.Status.CONFIRMED, total_amount=Decimal('750.00'^)^) ^
        & echo     booking_item = BookingItem.objects.create(booking=booking, event_seat=event_seat, price=Decimal('750.00'^)^) ^
        & echo     Payment.objects.create(booking=booking, provider='razorpay', provider_order_id=f'order_{booking.id}', provider_payment_id=f'pay_{booking.id}', idempotency_key=f'booking_{booking.id}_razorpay', status=Payment.Status.SUCCEEDED, amount=Decimal('750.00'^)^) ^
        & echo     ticket = Ticket.objects.create(booking_item=booking_item, ticket_number=f'TKT-{booking_item.id}-{booking.id}', status=Ticket.Status.ISSUED^) ^
        & echo     print(f'OK: Test ticket created: ID={ticket.id}'^) ^
        )

REM Step 3: Get API token
echo.
echo Step 3: Getting API token...
for /f "delims=" %%i in ('docker-compose exec -T web python manage.py shell ^
    ^< ^(echo from rest_framework.authtoken.models import Token ^
        ^& echo from django.contrib.auth import get_user_model ^
        ^& echo User = get_user_model^(^) ^
        ^& echo user = User.objects.get^(username='testuser'^) ^
        ^& echo token, created = Token.objects.get_or_create^(user=user^) ^
        ^& echo print^(token.key^) ^
        ^)') do set API_TOKEN=%%i

if "!API_TOKEN!"=="" (
    echo ERROR: Could not get API token
    exit /b 1
)

echo OK: API Token: !API_TOKEN!

REM Step 4: Get ticket ID
echo.
echo Step 4: Getting test ticket ID...
for /f "delims=" %%i in ('docker-compose exec -T web python manage.py shell ^
    ^< ^(echo from django.contrib.auth import get_user_model ^
        ^& echo from bookings.models import Ticket ^
        ^& echo User = get_user_model^(^) ^
        ^& echo user = User.objects.get^(username='testuser'^) ^
        ^& echo ticket = Ticket.objects.filter^(booking_item__booking__user=user^).first^(^) ^
        ^& echo print^(ticket.id if ticket else 0^) ^
        ^)') do set TICKET_ID=%%i

if "!TICKET_ID!"=="" set TICKET_ID=0

if "!TICKET_ID!"=="0" (
    echo ERROR: Could not find test ticket
    exit /b 1
)

echo OK: Test Ticket ID: !TICKET_ID!

REM Display instructions
echo.
echo ==================================
echo Setup Complete!
echo ==================================
echo.
echo To run the API test, use:
echo.
echo   set API_TOKEN=!API_TOKEN!
echo   set API_BASE_URL=http://localhost:8000/api
echo   python test_qr_api.py !TICKET_ID!
echo.
echo Or test with cURL:
echo.
echo   curl -H "Authorization: Token !API_TOKEN!" ^
echo        http://localhost:8000/api/customer/tickets/!TICKET_ID!/
echo.
echo Or open in browser (after login):
echo   http://localhost:8000/api/customer/tickets/!TICKET_ID!/
echo.
echo To generate QR code for ticket, run:
echo.
echo   docker-compose exec web python manage.py shell
echo   ^>^>^> from bookings.models import Ticket
echo   ^>^>^> from bookings.ticket_services import generate_ticket_qr
echo   ^>^>^> ticket = Ticket.objects.get(id=!TICKET_ID!)
echo   ^>^>^> generate_ticket_qr(ticket)
echo   ^>^>^> exit()
echo.

endlocal
