"""
Tests for Event Buyer & Attendee Management System

Tests cover:
- Multiple bookings by one buyer
- One buyer purchasing multiple tickets
- Different attendees under one buyer
- Legacy and session-based bookings
- Payment and refund statuses
- Ticket check-in status
- Organizer data isolation
- Pagination, filtering and CSV export
- Revenue and buyer-count accuracy
"""

from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from rest_framework import status

from events.models import Event, Organizer, Venue, VenueSpace, Seat, EventSeat, TicketTier, EventSession
from bookings.models import (
    Booking, BookingItem, Payment, Ticket, Refund,
    SessionSeat, SessionBookingItem, SessionHold
)

User = get_user_model()


class EventBuyerAttendeeTestCase(TestCase):
    """Base test case with common setup"""

    def setUp(self):
        # Create users
        self.organizer_user = User.objects.create_user(
            username='organizer',
            email='organizer@test.com',
            first_name='John',
            last_name='Organizer',
            role='organizer'
        )
        self.organizer = Organizer.objects.create(
            user=self.organizer_user,
            organization_name='Test Org'
        )

        self.buyer1 = User.objects.create_user(
            username='buyer1',
            email='buyer1@test.com',
            first_name='Alice',
            last_name='Smith',
            role='customer'
        )

        self.buyer2 = User.objects.create_user(
            username='buyer2',
            email='buyer2@test.com',
            first_name='Bob',
            last_name='Jones',
            role='customer'
        )

        self.admin_user = User.objects.create_user(
            username='admin',
            email='admin@test.com',
            role='admin'
        )

        # Create venue and space
        self.venue = Venue.objects.create(
            organizer=self.organizer,
            name='Test Venue',
            address='123 Test St',
            city='Test City'
        )
        self.space = VenueSpace.objects.create(
            venue=self.venue,
            name='Main Hall',
            capacity=100
        )

        # Create seats
        self.seat1 = Seat.objects.create(
            venue=self.venue,
            space=self.space,
            row='A',
            number=1,
            category='Standard'
        )
        self.seat2 = Seat.objects.create(
            venue=self.venue,
            space=self.space,
            row='A',
            number=2,
            category='Standard'
        )
        self.seat3 = Seat.objects.create(
            venue=self.venue,
            space=self.space,
            row='B',
            number=1,
            category='VIP'
        )

        # Create event and session
        self.event = Event.objects.create(
            name='Test Event',
            organizer=self.organizer,
            venue=self.venue,
            starts_at=timezone.now() + timezone.timedelta(days=7),
            ends_at=timezone.now() + timezone.timedelta(days=7, hours=3),
            status=Event.Status.PUBLISHED
        )

        self.session = EventSession.objects.create(
            event=self.event,
            space=self.space,
            starts_at=timezone.now() + timezone.timedelta(days=7),
            ends_at=timezone.now() + timezone.timedelta(days=7, hours=3),
            status=EventSession.Status.ON_SALE
        )

        # Create ticket tier
        self.tier = TicketTier.objects.create(
            event=self.event,
            name='Standard',
            price=Decimal('100.00')
        )

        # Create event seats for legacy bookings
        self.event_seat1 = EventSeat.objects.create(
            event=self.event,
            seat=self.seat1,
            ticket_tier=self.tier
        )
        self.event_seat2 = EventSeat.objects.create(
            event=self.event,
            seat=self.seat2,
            ticket_tier=self.tier
        )

        # Create session seats for session-based bookings
        from events.models import CategoryAllocation
        self.category = CategoryAllocation.objects.create(
            event_session=self.session,
            name='Standard',
            price=Decimal('100.00'),
            tracked_total=50
        )
        self.session_seat1 = SessionSeat.objects.create(
            session=self.session,
            seat=self.seat3,
            tier=self.tier,
            status=SessionSeat.Status.AVAILABLE,
            price=Decimal('100.00')
        )


class EventDashboardStatsTest(EventBuyerAttendeeTestCase, APITestCase):
    """Test event dashboard statistics"""

    def test_dashboard_stats_empty_event(self):
        """Test dashboard stats for event with no bookings"""
        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{self.event.id}/dashboard/stats/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['total_bookings'], 0)
        self.assertEqual(data['unique_buyers'], 0)
        self.assertEqual(data['tickets_sold'], 0)
        self.assertEqual(data['successful_revenue'], '0.00')

    def test_dashboard_stats_with_legacy_booking(self):
        """Test dashboard stats with legacy booking"""
        # Create legacy booking
        booking = Booking.objects.create(
            user=self.buyer1,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('200.00')
        )
        BookingItem.objects.create(
            booking=booking,
            event_seat=self.event_seat1,
            price=Decimal('100.00')
        )
        BookingItem.objects.create(
            booking=booking,
            event_seat=self.event_seat2,
            price=Decimal('100.00')
        )
        Payment.objects.create(
            booking=booking,
            provider='razorpay',
            provider_payment_id='pay_test123',
            idempotency_key='test123',
            status=Payment.Status.SUCCEEDED,
            amount=Decimal('200.00')
        )
        Ticket.objects.create(
            booking_item=BookingItem.objects.first(),
            ticket_number='TICKET001',
            status=Ticket.Status.ISSUED
        )

        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{self.event.id}/dashboard/stats/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['total_bookings'], 1)
        self.assertEqual(data['unique_buyers'], 1)
        self.assertEqual(data['tickets_sold'], 2)
        self.assertEqual(data['successful_revenue'], '200.00')

    def test_dashboard_stats_with_session_booking(self):
        """Test dashboard stats with session-based booking"""
        # Create session-based booking
        booking = Booking.objects.create(
            user=self.buyer1,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('100.00')
        )
        SessionBookingItem.objects.create(
            session_seat=self.session_seat1,
            booking=booking,
            quantity=1,
            price=Decimal('100.00'),
            price_snapshot=Decimal('100.00')
        )
        Payment.objects.create(
            booking=booking,
            provider='razorpay',
            provider_payment_id='pay_test456',
            idempotency_key='test456',
            status=Payment.Status.SUCCEEDED,
            amount=Decimal('100.00')
        )
        Ticket.objects.create(
            session_booking_item=SessionBookingItem.objects.first(),
            ticket_number='TICKET002',
            status=Ticket.Status.ISSUED
        )

        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{self.event.id}/dashboard/stats/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['total_bookings'], 1)
        self.assertEqual(data['unique_buyers'], 1)
        self.assertEqual(data['tickets_sold'], 1)
        self.assertEqual(data['successful_revenue'], '100.00')

    def test_dashboard_stats_unique_buyers(self):
        """Test that multiple bookings by same buyer count as one unique buyer"""
        # Create two bookings by same buyer
        booking1 = Booking.objects.create(
            user=self.buyer1,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('100.00')
        )
        BookingItem.objects.create(
            booking=booking1,
            event_seat=self.event_seat1,
            price=Decimal('100.00')
        )
        Payment.objects.create(
            booking=booking1,
            provider='razorpay',
            provider_payment_id='pay_test789',
            idempotency_key='test789',
            status=Payment.Status.SUCCEEDED,
            amount=Decimal('100.00')
        )

        booking2 = Booking.objects.create(
            user=self.buyer1,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('100.00')
        )
        BookingItem.objects.create(
            booking=booking2,
            event_seat=self.event_seat2,
            price=Decimal('100.00')
        )
        Payment.objects.create(
            booking=booking2,
            provider='razorpay',
            provider_payment_id='pay_test790',
            idempotency_key='test790',
            status=Payment.Status.SUCCEEDED,
            amount=Decimal('100.00')
        )

        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{self.event.id}/dashboard/stats/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['total_bookings'], 2)
        self.assertEqual(data['unique_buyers'], 1)  # Same buyer
        self.assertEqual(data['tickets_sold'], 2)

    def test_dashboard_stats_with_refund(self):
        """Test that refunds are subtracted from revenue"""
        booking = Booking.objects.create(
            user=self.buyer1,
            status=Booking.Status.REFUNDED,
            total_amount=Decimal('200.00')
        )
        BookingItem.objects.create(
            booking=booking,
            event_seat=self.event_seat1,
            price=Decimal('100.00')
        )
        BookingItem.objects.create(
            booking=booking,
            event_seat=self.event_seat2,
            price=Decimal('100.00')
        )
        payment = Payment.objects.create(
            booking=booking,
            provider='razorpay',
            provider_payment_id='pay_test_refund',
            idempotency_key='test_refund',
            status=Payment.Status.SUCCEEDED,
            amount=Decimal('200.00')
        )
        Refund.objects.create(
            booking=booking,
            payment=payment,
            amount=Decimal('200.00'),
            status=Refund.Status.PROCESSED,
            idempotency_key='refund_test'
        )

        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{self.event.id}/dashboard/stats/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['successful_revenue'], '0.00')  # Refunded
        self.assertEqual(data['refunded_bookings'], 1)

    def test_dashboard_organizer_isolation(self):
        """Test that organizers can only see their own event stats"""
        # Create another organizer and event
        other_organizer_user = User.objects.create_user(
            username='other_organizer',
            email='other@test.com',
            role='organizer'
        )
        other_organizer = Organizer.objects.create(
            user=other_organizer_user,
            organization_name='Other Org'
        )
        other_event = Event.objects.create(
            name='Other Event',
            organizer=other_organizer,
            venue=self.venue,
            starts_at=timezone.now() + timezone.timedelta(days=7),
            ends_at=timezone.now() + timezone.timedelta(days=7, hours=3),
            status=Event.Status.PUBLISHED
        )

        # Try to access other organizer's event
        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{other_event.id}/dashboard/stats/')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class EventBuyersListTest(EventBuyerAttendeeTestCase, APITestCase):
    """Test event buyers list"""

    def test_buyers_list_empty(self):
        """Test buyers list for event with no bookings"""
        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{self.event.id}/buyers/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['count'], 0)

    def test_buyers_list_with_bookings(self):
        """Test buyers list with bookings"""
        booking = Booking.objects.create(
            user=self.buyer1,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('100.00')
        )
        BookingItem.objects.create(
            booking=booking,
            event_seat=self.event_seat1,
            price=Decimal('100.00')
        )
        Payment.objects.create(
            booking=booking,
            provider='razorpay',
            provider_payment_id='pay_test',
            idempotency_key='test',
            status=Payment.Status.SUCCEEDED,
            amount=Decimal('100.00')
        )

        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{self.event.id}/buyers/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['count'], 1)
        self.assertEqual(data['results'][0]['buyer_name'], 'Alice Smith')
        self.assertEqual(data['results'][0]['email'], 'buyer1@test.com')
        self.assertEqual(data['results'][0]['tickets_purchased'], 1)

    def test_buyers_search_by_name(self):
        """Test searching buyers by name"""
        booking = Booking.objects.create(
            user=self.buyer1,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('100.00')
        )
        BookingItem.objects.create(
            booking=booking,
            event_seat=self.event_seat1,
            price=Decimal('100.00')
        )

        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{self.event.id}/buyers/?search=Alice')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['count'], 1)

        response = self.client.get(f'/api/organizer/events/{self.event.id}/buyers/?search=Bob')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['count'], 0)

    def test_buyers_search_by_email(self):
        """Test searching buyers by email"""
        booking = Booking.objects.create(
            user=self.buyer1,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('100.00')
        )
        BookingItem.objects.create(
            booking=booking,
            event_seat=self.event_seat1,
            price=Decimal('100.00')
        )

        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{self.event.id}/buyers/?search=buyer1@test.com')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['count'], 1)

    def test_buyers_csv_export(self):
        """Test CSV export of buyers"""
        booking = Booking.objects.create(
            user=self.buyer1,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('100.00')
        )
        BookingItem.objects.create(
            booking=booking,
            event_seat=self.event_seat1,
            price=Decimal('100.00')
        )

        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{self.event.id}/buyers/?export=csv')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'text/csv')
        self.assertIn('buyers_', response['Content-Disposition'])


class EventBuyerDetailTest(EventBuyerAttendeeTestCase, APITestCase):
    """Test individual buyer record"""

    def test_buyer_detail(self):
        """Test retrieving buyer details"""
        booking = Booking.objects.create(
            user=self.buyer1,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('100.00')
        )
        BookingItem.objects.create(
            booking=booking,
            event_seat=self.event_seat1,
            price=Decimal('100.00')
        )
        Payment.objects.create(
            booking=booking,
            provider='razorpay',
            provider_payment_id='pay_test',
            idempotency_key='test',
            status=Payment.Status.SUCCEEDED,
            amount=Decimal('100.00')
        )
        Ticket.objects.create(
            booking_item=BookingItem.objects.first(),
            ticket_number='TICKET001',
            status=Ticket.Status.ISSUED
        )

        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{self.event.id}/buyers/{self.buyer1.id}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['buyer_details']['buyer_name'], 'Alice Smith')
        self.assertEqual(data['buyer_details']['email'], 'buyer1@test.com')
        self.assertEqual(len(data['bookings']), 1)
        self.assertEqual(data['bookings'][0]['booking_id'], booking.id)

    def test_buyer_detail_multiple_bookings(self):
        """Test buyer with multiple bookings for same event"""
        booking1 = Booking.objects.create(
            user=self.buyer1,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('100.00')
        )
        BookingItem.objects.create(
            booking=booking1,
            event_seat=self.event_seat1,
            price=Decimal('100.00')
        )

        booking2 = Booking.objects.create(
            user=self.buyer1,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('100.00')
        )
        BookingItem.objects.create(
            booking=booking2,
            event_seat=self.event_seat2,
            price=Decimal('100.00')
        )

        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{self.event.id}/buyers/{self.buyer1.id}/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(len(data['bookings']), 2)

    def test_buyer_detail_no_bookings_for_event(self):
        """Test buyer with no bookings for this event"""
        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{self.event.id}/buyers/{self.buyer2.id}/')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class EventAttendeesListTest(EventBuyerAttendeeTestCase, APITestCase):
    """Test event attendees list"""

    def test_attendees_list_empty(self):
        """Test attendees list for event with no tickets"""
        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{self.event.id}/attendees/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['count'], 0)

    def test_attendees_list_with_tickets(self):
        """Test attendees list with tickets"""
        booking = Booking.objects.create(
            user=self.buyer1,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('100.00')
        )
        BookingItem.objects.create(
            booking=booking,
            event_seat=self.event_seat1,
            price=Decimal('100.00')
        )
        Payment.objects.create(
            booking=booking,
            provider='razorpay',
            provider_payment_id='pay_test',
            idempotency_key='test',
            status=Payment.Status.SUCCEEDED,
            amount=Decimal('100.00')
        )
        Ticket.objects.create(
            booking_item=BookingItem.objects.first(),
            ticket_number='TICKET001',
            status=Ticket.Status.ISSUED
        )

        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{self.event.id}/attendees/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['count'], 1)
        self.assertEqual(data['results'][0]['ticket_number'], 'TICKET001')
        self.assertEqual(data['results'][0]['attendee_name'], 'Alice Smith')

    def test_attendees_search_by_ticket_number(self):
        """Test searching attendees by ticket number"""
        booking = Booking.objects.create(
            user=self.buyer1,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('100.00')
        )
        BookingItem.objects.create(
            booking=booking,
            event_seat=self.event_seat1,
            price=Decimal('100.00')
        )
        Ticket.objects.create(
            booking_item=BookingItem.objects.first(),
            ticket_number='TICKET123',
            status=Ticket.Status.ISSUED
        )

        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{self.event.id}/attendees/?search=TICKET123')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['count'], 1)

    def test_attendees_filter_by_check_in_status(self):
        """Test filtering attendees by check-in status"""
        booking = Booking.objects.create(
            user=self.buyer1,
            status=Booking.Status.CONFIRMED,
            total_amount=Decimal('100.00')
        )
        BookingItem.objects.create(
            booking=booking,
            event_seat=self.event_seat1,
            price=Decimal('100.00')
        )
        Ticket.objects.create(
            booking_item=BookingItem.objects.first(),
            ticket_number='TICKET001',
            status=Ticket.Status.ISSUED
        )

        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.get(f'/api/organizer/events/{self.event.id}/attendees/?check_in_status=not_checked_in')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['count'], 1)

        response = self.client.get(f'/api/organizer/events/{self.event.id}/attendees/?check_in_status=checked_in')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['count'], 0)
