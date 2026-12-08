from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.test import TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from bookings.models import SessionSeat
from events.models import Event, EventSession, Organizer, Seat, TicketTier, Venue, VenueSpace

User = get_user_model()


class OrganizerEventCreationTests(APITestCase):
    def setUp(self):
        self.organizer_user = User.objects.create_user(
            username="org_user",
            email="org@example.com",
            password="password123",
            role=User.Role.ORGANIZER,
        )
        self.organizer = Organizer.objects.create(
            user=self.organizer_user,
            organization_name="Test Org",
            verified=True,
        )
        self.customer_user = User.objects.create_user(
            username="cust_user",
            email="cust@example.com",
            password="password123",
            role=User.Role.CUSTOMER,
        )

        self.venue = Venue.objects.create(
            name="Main Arena",
            address="123 Main St",
            city="Mumbai",
        )
        self.space = VenueSpace.objects.create(
            venue=self.venue,
            name="Hall A",
            capacity=100,
            is_active=True,
        )
        self.other_venue = Venue.objects.create(
            name="Other Arena",
            address="456 Side St",
            city="Delhi",
        )
        self.other_space = VenueSpace.objects.create(
            venue=self.other_venue,
            name="Hall B",
            capacity=50,
            is_active=True,
        )
        self.empty_space = VenueSpace.objects.create(
            venue=self.venue,
            name="Empty Hall",
            capacity=50,
            is_active=True,
        )

        self.seats = [
            Seat.objects.create(venue=self.venue, space=self.space, row="A", number=i)
            for i in range(1, 5)
        ]
        self.other_seat = Seat.objects.create(
            venue=self.other_venue, space=self.other_space, row="B", number=1
        )

        self.create_url = reverse("organizer-event-create")
        self.now = timezone.now()

    def _valid_payload(self):
        return {
            "name": "Tech Conf",
            "description": "Annual conference",
            "venue_id": self.venue.id,
            "starts_at": (self.now + timedelta(days=5)).isoformat(),
            "ends_at": (self.now + timedelta(days=5, hours=8)).isoformat(),
            "sessions": [
                {
                    "space_id": self.space.id,
                    "starts_at": (self.now + timedelta(days=5, hours=1)).isoformat(),
                    "ends_at": (self.now + timedelta(days=5, hours=4)).isoformat(),
                    "seating_mode": "reserved",
                    "ticket_tiers": [
                        {
                            "name": "VIP",
                            "price": "1500.00",
                            "seat_ids": [self.seats[0].id, self.seats[1].id],
                        },
                        {
                            "name": "Regular",
                            "price": "500.00",
                            "seat_ids": [self.seats[2].id, self.seats[3].id],
                        },
                    ],
                }
            ],
        }

    def test_organizer_can_create_event_with_reserved_session_and_inventory(self):
        self.client.force_authenticate(user=self.organizer_user)
        response = self.client.post(self.create_url, self._valid_payload(), format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)

        event = Event.objects.get(name="Tech Conf")
        self.assertEqual(event.organizer, self.organizer)
        self.assertEqual(event.sessions.count(), 1)

        session = event.sessions.first()
        self.assertEqual(session.space, self.space)
        self.assertEqual(session.seating_mode, EventSession.SeatingMode.RESERVED)

        tiers = {t.name: t for t in event.ticket_tiers.all()}
        self.assertEqual(set(tiers.keys()), {"VIP", "Regular"})
        self.assertEqual(tiers["VIP"].price, Decimal("1500.00"))
        self.assertEqual(tiers["Regular"].price, Decimal("500.00"))

        session_seats = SessionSeat.objects.filter(session=session)
        self.assertEqual(session_seats.count(), 4)
        for ss in session_seats:
            self.assertEqual(ss.seat.space, self.space)
            self.assertEqual(ss.status, SessionSeat.Status.AVAILABLE)
            self.assertEqual(ss.price, ss.tier.price)

    def test_unauthorized_user_cannot_create_event(self):
        self.client.force_authenticate(user=self.customer_user)
        response = self.client.post(self.create_url, self._valid_payload(), format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Event.objects.count(), 0)

    def test_invalid_venue_space_rejected(self):
        self.client.force_authenticate(user=self.organizer_user)
        payload = self._valid_payload()
        payload["sessions"][0]["space_id"] = self.other_space.id
        response = self.client.post(self.create_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Event.objects.count(), 0)

    def test_invalid_seat_id_rejected(self):
        self.client.force_authenticate(user=self.organizer_user)
        payload = self._valid_payload()
        payload["sessions"][0]["ticket_tiers"][0]["seat_ids"] = [self.other_seat.id]
        response = self.client.post(self.create_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Event.objects.count(), 0)

    def test_duplicate_seat_assignment_across_tiers_rejected(self):
        self.client.force_authenticate(user=self.organizer_user)
        payload = self._valid_payload()
        payload["sessions"][0]["ticket_tiers"][1]["seat_ids"].append(self.seats[0].id)
        response = self.client.post(self.create_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Event.objects.count(), 0)

    def test_reserved_session_with_zero_seats_rejected(self):
        self.client.force_authenticate(user=self.organizer_user)
        payload = self._valid_payload()
        payload["sessions"][0]["ticket_tiers"][0]["seat_ids"] = []
        response = self.client.post(self.create_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Event.objects.count(), 0)

    def test_space_without_physical_seats_rejected(self):
        self.client.force_authenticate(user=self.organizer_user)
        payload = self._valid_payload()
        payload["sessions"][0]["space_id"] = self.empty_space.id
        response = self.client.post(self.create_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Event.objects.count(), 0)

    def test_negative_ticket_price_rejected(self):
        self.client.force_authenticate(user=self.organizer_user)
        payload = self._valid_payload()
        payload["sessions"][0]["ticket_tiers"][0]["price"] = "-10.00"
        response = self.client.post(self.create_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Event.objects.count(), 0)

    def test_overlapping_sessions_rejected(self):
        self.client.force_authenticate(user=self.organizer_user)
        payload = self._valid_payload()
        # Add an overlapping session in the same space
        payload["sessions"].append({
            "space_id": self.space.id,
            "starts_at": (self.now + timedelta(days=5, hours=2)).isoformat(),
            "ends_at": (self.now + timedelta(days=5, hours=5)).isoformat(),
            "seating_mode": "reserved",
            "ticket_tiers": [
                {
                    "name": "Standard",
                    "price": "300.00",
                    "seat_ids": [self.seats[0].id],
                }
            ],
        })
        response = self.client.post(self.create_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Event.objects.count(), 0)
        self.assertEqual(EventSession.objects.count(), 0)
        self.assertEqual(TicketTier.objects.count(), 0)
        self.assertEqual(SessionSeat.objects.count(), 0)

    def test_existing_event_update_still_works(self):
        self.client.force_authenticate(user=self.organizer_user)
        create_resp = self.client.post(self.create_url, self._valid_payload(), format="json")
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        event_id = create_resp.data["id"]

        update_url = reverse("organizer-event-update", kwargs={"event_id": event_id})
        update_resp = self.client.patch(
            update_url,
            {"name": "Tech Conf Updated"},
            format="json",
        )
        self.assertEqual(update_resp.status_code, status.HTTP_200_OK, update_resp.data)
        self.assertEqual(Event.objects.get(id=event_id).name, "Tech Conf Updated")

    def test_public_event_list_returns_organizer_name(self):
        self.client.force_authenticate(user=self.organizer_user)
        create_resp = self.client.post(self.create_url, self._valid_payload(), format="json")
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        Event.objects.filter(id=create_resp.data["id"]).update(status=Event.Status.PUBLISHED)

        self.client.force_authenticate(user=None)
        list_resp = self.client.get(reverse("event-list"))
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        results = list_resp.data.get("results", list_resp.data)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["organizer_name"], "Test Org")

    def test_organizer_venue_ownership_and_seat_generation(self):
        other_org_user = User.objects.create_user(
            username="other_org",
            email="other_org@example.com",
            password="password123",
            role=User.Role.ORGANIZER,
        )
        Organizer.objects.create(
            user=other_org_user,
            organization_name="Other Org",
            verified=True,
        )

        # Organizer A creates a venue
        self.client.force_authenticate(user=self.organizer_user)
        create_venue_resp = self.client.post(
            reverse("organizer-venue-create"),
            {"name": "Org A Hall", "address": "100 A St", "city": "Pune"},
            format="json",
        )
        self.assertEqual(create_venue_resp.status_code, status.HTTP_201_CREATED)
        venue_id = create_venue_resp.data["id"]
        self.assertEqual(Venue.objects.get(id=venue_id).organizer, self.organizer)

        # Organizer A adds a space and generates seats
        space_resp = self.client.post(
            reverse("organizer-venue-space-create", kwargs={"venue_id": venue_id}),
            {"name": "Room 1", "capacity": 20, "is_active": True},
            format="json",
        )
        self.assertEqual(space_resp.status_code, status.HTTP_201_CREATED)
        space_id = space_resp.data["id"]

        gen_resp = self.client.post(
            reverse(
                "organizer-space-generate-seats",
                kwargs={"venue_id": venue_id, "space_id": space_id},
            ),
            {"rows": 2, "seats_per_row": 5, "start_row": "A", "start_number": 1},
            format="json",
        )
        self.assertEqual(gen_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(gen_resp.data["created_count"], 10)

        # Organizer B cannot list, update, add space, or generate seats on Organizer A's venue
        self.client.force_authenticate(user=other_org_user)
        list_resp = self.client.get(reverse("organizer-venue-create"))
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        listed_ids = [v["id"] for v in list_resp.data.get("results", list_resp.data)]
        self.assertNotIn(venue_id, listed_ids)

        patch_resp = self.client.patch(
            reverse("organizer-venue-update", kwargs={"venue_id": venue_id}),
            {"name": "Hacked"},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_403_FORBIDDEN)

        space_hack_resp = self.client.post(
            reverse("organizer-venue-space-create", kwargs={"venue_id": venue_id}),
            {"name": "Hack Room", "capacity": 10},
            format="json",
        )
        self.assertEqual(space_hack_resp.status_code, status.HTTP_403_FORBIDDEN)

        gen_hack_resp = self.client.post(
            reverse(
                "organizer-space-generate-seats",
                kwargs={"venue_id": venue_id, "space_id": space_id},
            ),
            {"rows": 1, "seats_per_row": 2},
            format="json",
        )
        self.assertEqual(gen_hack_resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_venue_space_seats_endpoint_returns_all_seats_unpaginated(self):
        large_space = VenueSpace.objects.create(
            venue=self.venue,
            name="Grand Hall",
            capacity=150,
            is_active=True,
        )
        seats_to_create = [
            Seat(venue=self.venue, space=large_space, row=chr(ord("C") + r), number=n)
            for r in range(12)
            for n in range(1, 11)
        ]
        Seat.objects.bulk_create(seats_to_create)

        url = reverse("venue-seats", kwargs={"pk": self.venue.id})
        resp = self.client.get(url, {"space": large_space.id})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIsInstance(resp.data, list)
        self.assertEqual(len(resp.data), 120)

    def test_venue_seat_categories_persist_and_reuse_across_events(self):
        self.client.force_authenticate(user=self.organizer_user)
        venue_resp = self.client.post(
            reverse("organizer-venue-create"),
            {"name": "Category Hall", "address": "1 Main", "city": "Mumbai"},
            format="json",
        )
        self.assertEqual(venue_resp.status_code, status.HTTP_201_CREATED)
        venue_id = venue_resp.data["id"]

        space_resp = self.client.post(
            reverse("organizer-venue-space-create", kwargs={"venue_id": venue_id}),
            {"name": "Main", "capacity": 20, "is_active": True},
            format="json",
        )
        self.assertEqual(space_resp.status_code, status.HTTP_201_CREATED)
        space_id = space_resp.data["id"]

        self.client.post(
            reverse("organizer-space-generate-seats", kwargs={"venue_id": venue_id, "space_id": space_id}),
            {"rows": 2, "seats_per_row": 5, "start_row": "A", "start_number": 1},
            format="json",
        )

        row_a_ids = list(Seat.objects.filter(space_id=space_id, row="A").values_list("id", flat=True))
        cat_resp = self.client.patch(
            reverse("organizer-space-assign-seat-category", kwargs={"venue_id": venue_id, "space_id": space_id}),
            {"seat_ids": row_a_ids, "category": "VIP"},
            format="json",
        )
        self.assertEqual(cat_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(cat_resp.data["updated_count"], 5)

        seats_resp = self.client.get(reverse("venue-seats", kwargs={"pk": venue_id}), {"space": space_id})
        self.assertEqual(seats_resp.status_code, status.HTTP_200_OK)
        cats = {s["row"]: s["category"] for s in seats_resp.data}
        self.assertEqual(cats["A"], "VIP")
        self.assertEqual(cats["B"], "Standard")

    def test_generate_seats_category_defaults_and_preserves_existing(self):
        self.venue.organizer = self.organizer
        self.venue.save(update_fields=["organizer"])
        self.client.force_authenticate(user=self.organizer_user)
        gen_url = reverse(
            "organizer-space-generate-seats",
            kwargs={"venue_id": self.venue.id, "space_id": self.space.id},
        )
        # Generate with null category -> defaults to Standard
        resp1 = self.client.post(
            gen_url,
            {"rows": 1, "seats_per_row": 3, "start_row": "C", "start_number": 1, "category": None},
            format="json",
        )
        self.assertEqual(resp1.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp1.data["created_count"], 3)
        self.assertTrue(
            all(s.category == "Standard" for s in Seat.objects.filter(space=self.space, row="C"))
        )

        # Generate with explicit VIP category
        resp2 = self.client.post(
            gen_url,
            {"rows": 1, "seats_per_row": 2, "start_row": "D", "start_number": 1, "category": "VIP"},
            format="json",
        )
        self.assertEqual(resp2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp2.data["created_count"], 2)
        self.assertTrue(
            all(s.category == "VIP" for s in Seat.objects.filter(space=self.space, row="D"))
        )

    def test_venue_space_availability_endpoint(self):
        self.client.force_authenticate(user=self.organizer_user)
        second_space = VenueSpace.objects.create(
            venue=self.venue, name="Hall B", capacity=50, is_active=True
        )
        t1_start = self.now + timedelta(days=10, hours=10)
        t1_end = self.now + timedelta(days=10, hours=12)

        ev = Event.objects.create(
            name="Existing Event",
            venue=self.venue,
            organizer=self.organizer,
            starts_at=t1_start,
            ends_at=t1_end,
            status=Event.Status.PUBLISHED,
        )
        sess = EventSession.objects.create(
            event=ev, space=self.space, starts_at=t1_start, ends_at=t1_end
        )

        avail_url = reverse("organizer-venue-space-availability")
        # Overlapping interval: self.space unavailable, second_space available
        resp = self.client.get(
            avail_url,
            {
                "venue_id": self.venue.id,
                "starts_at": (t1_start + timedelta(minutes=30)).isoformat(),
                "ends_at": (t1_end + timedelta(minutes=30)).isoformat(),
            },
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        by_id = {item["id"]: item for item in resp.data}
        self.assertFalse(by_id[self.space.id]["is_available"])
        self.assertEqual(by_id[self.space.id]["conflicts"][0]["event_name"], "Existing Event")
        self.assertTrue(by_id[second_space.id]["is_available"])

        # Non-overlapping interval on same day: self.space available
        resp_later = self.client.get(
            avail_url,
            {
                "venue_id": self.venue.id,
                "starts_at": t1_end.isoformat(),
                "ends_at": (t1_end + timedelta(hours=2)).isoformat(),
            },
        )
        self.assertEqual(resp_later.status_code, status.HTTP_200_OK)
        by_id_later = {item["id"]: item for item in resp_later.data}
        self.assertTrue(by_id_later[self.space.id]["is_available"])

        # Cancelled session does not block availability
        sess.status = EventSession.Status.CANCELLED
        sess.save(update_fields=["status"])
        resp_cancelled = self.client.get(
            avail_url,
            {
                "venue_id": self.venue.id,
                "starts_at": t1_start.isoformat(),
                "ends_at": t1_end.isoformat(),
            },
        )
        by_id_cancelled = {item["id"]: item for item in resp_cancelled.data}
        self.assertTrue(by_id_cancelled[self.space.id]["is_available"])

    def test_customer_event_seats_endpoint_returns_session_seats(self):
        self.client.force_authenticate(user=self.organizer_user)
        payload = self._valid_payload()
        payload["status"] = "published"
        create_resp = self.client.post(self.create_url, payload, format="json")
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        event_id = create_resp.data["id"]

        self.client.force_authenticate(user=None)
        seats_resp = self.client.get(reverse("event-seats", kwargs={"event_id": event_id}))
        self.assertEqual(seats_resp.status_code, status.HTTP_200_OK)
        results = seats_resp.data.get("results", seats_resp.data)
        self.assertEqual(len(results), 4)
        self.assertEqual(results[0]["seat_row"], "A")
        self.assertEqual(results[0]["seat_number"], 1)
        self.assertEqual(results[0]["availability_status"], "available")


class SessionSeatHoldTransactionTests(TransactionTestCase):
    def test_create_session_seat_hold_works_in_autocommit_mode(self):
        from bookings.models import Booking, SessionSeat
        from bookings.services import create_session_seat_hold

        org_user = User.objects.create_user(
            username="tx_org", email="tx_org@example.com", password="pw", role=User.Role.ORGANIZER
        )
        org = Organizer.objects.create(user=org_user, organization_name="TX Org", verified=True)
        cust = User.objects.create_user(
            username="tx_cust", email="tx_cust@example.com", password="pw", role=User.Role.CUSTOMER
        )
        venue = Venue.objects.create(name="TX Venue", address="1 St", city="Mumbai", organizer=org)
        space = VenueSpace.objects.create(venue=venue, name="TX Hall", capacity=10, is_active=True)
        seat = Seat.objects.create(venue=venue, space=space, row="A", number=1, category="VIP")

        now = timezone.now()
        event = Event.objects.create(
            name="TX Event",
            venue=venue,
            organizer=org,
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=2),
            status=Event.Status.PUBLISHED,
        )
        session = EventSession.objects.create(
            event=event,
            space=space,
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=2),
        )
        tier = TicketTier.objects.create(event=event, name="VIP", price=Decimal("1000.00"))
        ss = SessionSeat.objects.create(
            session=session, seat=seat, tier=tier, status=SessionSeat.Status.AVAILABLE, price=Decimal("1000.00")
        )

        # Valid hold succeeds outside TestCase's automatic transaction
        booking = create_session_seat_hold(user=cust, session_id=session.id, session_seat_ids=[ss.id])
        self.assertEqual(booking.status, Booking.Status.HELD)
        ss.refresh_from_db()
        self.assertEqual(ss.status, SessionSeat.Status.HELD)

        # Already-held seat is rejected without creating a partial booking
        with self.assertRaises(DjangoValidationError):
            create_session_seat_hold(user=cust, session_id=session.id, session_seat_ids=[ss.id])
        self.assertEqual(Booking.objects.count(), 1)

        # Transitioning to PAYMENT_PENDING while SessionHold is active succeeds
        from bookings.services import start_booking_payment, reserve_confirmed_seats
        updated_booking = start_booking_payment(booking_id=booking.id, user=cust)
        self.assertEqual(updated_booking.status, Booking.Status.PAYMENT_PENDING)

        # Confirming seats creates SessionBookingItem, marks SessionSeat SOLD, and SessionHold CONVERTED
        from django.db import transaction
        from bookings.models import SessionBookingItem, SessionHold
        with transaction.atomic():
            reserve_confirmed_seats(booking=updated_booking)
        ss.refresh_from_db()
        self.assertEqual(ss.status, SessionSeat.Status.SOLD)
        self.assertEqual(SessionBookingItem.objects.filter(booking=updated_booking, session_seat=ss).count(), 1)
        self.assertEqual(SessionHold.objects.get(booking=updated_booking, session_seat=ss).status, SessionHold.Status.CONVERTED)

    def test_verify_razorpay_payment_session_booking_end_to_end(self):
        from unittest.mock import MagicMock, patch
        from bookings.models import Booking, Payment, SessionBookingItem, SessionHold, SessionSeat
        from bookings.payment_services import verify_razorpay_payment
        from bookings.services import create_session_seat_hold, start_booking_payment
        from rest_framework.exceptions import ValidationError as DRFValidationError

        org_user = User.objects.create_user(
            username="pay_org", email="pay_org@example.com", password="pw", role=User.Role.ORGANIZER
        )
        org = Organizer.objects.create(user=org_user, organization_name="Pay Org", verified=True)
        cust = User.objects.create_user(
            username="pay_cust", email="pay_cust@example.com", password="pw", role=User.Role.CUSTOMER
        )
        venue = Venue.objects.create(name="Pay Venue", address="1 St", city="Mumbai", organizer=org)
        space = VenueSpace.objects.create(venue=venue, name="Pay Hall", capacity=10, is_active=True)
        seat = Seat.objects.create(venue=venue, space=space, row="A", number=1, category="VIP")

        now = timezone.now()
        event = Event.objects.create(
            name="Pay Event",
            venue=venue,
            organizer=org,
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=2),
            status=Event.Status.PUBLISHED,
        )
        session = EventSession.objects.create(
            event=event,
            space=space,
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=2),
        )
        tier = TicketTier.objects.create(event=event, name="VIP", price=Decimal("500.00"))
        ss = SessionSeat.objects.create(
            session=session, seat=seat, tier=tier, status=SessionSeat.Status.AVAILABLE, price=Decimal("500.00")
        )

        booking = create_session_seat_hold(user=cust, session_id=session.id, session_seat_ids=[ss.id])
        booking = start_booking_payment(booking_id=booking.id, user=cust)
        Payment.objects.create(
            booking=booking,
            provider="razorpay",
            provider_order_id="order_test_123",
            amount=Decimal("500.00"),
        )

        # 1. Invalid signature must not confirm booking or mark seat SOLD
        mock_client = MagicMock()
        mock_client.utility.verify_payment_signature.side_effect = Exception("Invalid signature")
        with patch("bookings.payment_services.get_razorpay_client", return_value=mock_client):
            with self.assertRaises(DRFValidationError):
                verify_razorpay_payment(
                    user=cust,
                    booking_id=booking.id,
                    razorpay_order_id="order_test_123",
                    razorpay_payment_id="pay_bad",
                    razorpay_signature="bad_sig",
                )
        booking.refresh_from_db()
        ss.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.PAYMENT_PENDING)
        self.assertEqual(ss.status, SessionSeat.Status.HELD)

        # 2. Valid signature + captured payment confirms booking via real reserve_confirmed_seats()
        mock_client.utility.verify_payment_signature.side_effect = None
        mock_client.payment.fetch.return_value = {
            "id": "pay_ok_123",
            "order_id": "order_test_123",
            "status": "captured",
            "amount": 50000,
            "currency": "INR",
        }
        with patch("bookings.payment_services.get_razorpay_client", return_value=mock_client):
            confirmed = verify_razorpay_payment(
                user=cust,
                booking_id=booking.id,
                razorpay_order_id="order_test_123",
                razorpay_payment_id="pay_ok_123",
                razorpay_signature="valid_sig",
            )
            # 3. Retrying verification is idempotent and does not duplicate items
            verify_razorpay_payment(
                user=cust,
                booking_id=booking.id,
                razorpay_order_id="order_test_123",
                razorpay_payment_id="pay_ok_123",
                razorpay_signature="valid_sig",
            )

        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CONFIRMED)
        ss.refresh_from_db()
        self.assertEqual(ss.status, SessionSeat.Status.SOLD)
        self.assertEqual(SessionHold.objects.get(booking=booking, session_seat=ss).status, SessionHold.Status.CONVERTED)
        self.assertEqual(SessionBookingItem.objects.filter(booking=booking, session_seat=ss).count(), 1)

        # 4. Ticket generation was automatically triggered on commit by verify_razorpay_payment()
        from bookings.models import Ticket
        self.assertEqual(Ticket.objects.filter(session_booking_item__booking=booking).count(), 1)
        ticket = Ticket.objects.get(session_booking_item__booking=booking)
        self.assertTrue(bool(ticket.qr_code))
        self.assertIsNotNone(ticket.verification_token)

        # Repeated generation does not duplicate or overwrite existing categories
        resp3 = self.client.post(
            gen_url,
            {"rows": 1, "seats_per_row": 2, "start_row": "D", "start_number": 1, "category": "Regular"},
            format="json",
        )
        self.assertEqual(resp3.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp3.data["created_count"], 0)
        self.assertTrue(
            all(s.category == "VIP" for s in Seat.objects.filter(space=self.space, row="D"))
        )

    def test_venue_space_availability_endpoint(self):
        self.client.force_authenticate(user=self.organizer_user)
        second_space = VenueSpace.objects.create(
            venue=self.venue, name="Hall B", capacity=50, is_active=True
        )
        t1_start = self.now + timedelta(days=10, hours=10)
        t1_end = self.now + timedelta(days=10, hours=12)

        ev = Event.objects.create(
            name="Existing Event",
            venue=self.venue,
            organizer=self.organizer,
            starts_at=t1_start,
            ends_at=t1_end,
            status=Event.Status.PUBLISHED,
        )
        sess = EventSession.objects.create(
            event=ev, space=self.space, starts_at=t1_start, ends_at=t1_end
        )

        avail_url = reverse("organizer-venue-space-availability")
        # Overlapping interval: self.space unavailable, second_space available
        resp = self.client.get(
            avail_url,
            {
                "venue_id": self.venue.id,
                "starts_at": (t1_start + timedelta(minutes=30)).isoformat(),
                "ends_at": (t1_end + timedelta(minutes=30)).isoformat(),
            },
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        by_id = {item["id"]: item for item in resp.data}
        self.assertFalse(by_id[self.space.id]["is_available"])
        self.assertEqual(by_id[self.space.id]["conflicts"][0]["event_name"], "Existing Event")
        self.assertTrue(by_id[second_space.id]["is_available"])

        # Non-overlapping interval on same day: self.space available
        resp_later = self.client.get(
            avail_url,
            {
                "venue_id": self.venue.id,
                "starts_at": t1_end.isoformat(),
                "ends_at": (t1_end + timedelta(hours=2)).isoformat(),
            },
        )
        self.assertEqual(resp_later.status_code, status.HTTP_200_OK)
        by_id_later = {item["id"]: item for item in resp_later.data}
        self.assertTrue(by_id_later[self.space.id]["is_available"])

        # Cancelled session does not block availability
        sess.status = EventSession.Status.CANCELLED
        sess.save(update_fields=["status"])
        resp_cancelled = self.client.get(
            avail_url,
            {
                "venue_id": self.venue.id,
                "starts_at": t1_start.isoformat(),
                "ends_at": t1_end.isoformat(),
            },
        )
        by_id_cancelled = {item["id"]: item for item in resp_cancelled.data}
        self.assertTrue(by_id_cancelled[self.space.id]["is_available"])

    def test_customer_event_seats_endpoint_returns_session_seats(self):
        self.client.force_authenticate(user=self.organizer_user)
        payload = self._valid_payload()
        payload["status"] = "published"
        create_resp = self.client.post(self.create_url, payload, format="json")
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        event_id = create_resp.data["id"]

        self.client.force_authenticate(user=None)
        seats_resp = self.client.get(reverse("event-seats", kwargs={"event_id": event_id}))
        self.assertEqual(seats_resp.status_code, status.HTTP_200_OK)
        results = seats_resp.data.get("results", seats_resp.data)
        self.assertEqual(len(results), 4)
        self.assertEqual(results[0]["seat_row"], "A")
        self.assertEqual(results[0]["seat_number"], 1)
        self.assertEqual(results[0]["availability_status"], "available")


class SessionSeatHoldTransactionTests(TransactionTestCase):
    def test_create_session_seat_hold_works_in_autocommit_mode(self):
        from bookings.models import Booking, SessionSeat
        from bookings.services import create_session_seat_hold

        org_user = User.objects.create_user(
            username="tx_org", email="tx_org@example.com", password="pw", role=User.Role.ORGANIZER
        )
        org = Organizer.objects.create(user=org_user, organization_name="TX Org", verified=True)
        cust = User.objects.create_user(
            username="tx_cust", email="tx_cust@example.com", password="pw", role=User.Role.CUSTOMER
        )
        venue = Venue.objects.create(name="TX Venue", address="1 St", city="Mumbai", organizer=org)
        space = VenueSpace.objects.create(venue=venue, name="TX Hall", capacity=10, is_active=True)
        seat = Seat.objects.create(venue=venue, space=space, row="A", number=1, category="VIP")

        now = timezone.now()
        event = Event.objects.create(
            name="TX Event",
            venue=venue,
            organizer=org,
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=2),
            status=Event.Status.PUBLISHED,
        )
        session = EventSession.objects.create(
            event=event,
            space=space,
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=2),
        )
        tier = TicketTier.objects.create(event=event, name="VIP", price=Decimal("1000.00"))
        ss = SessionSeat.objects.create(
            session=session, seat=seat, tier=tier, status=SessionSeat.Status.AVAILABLE, price=Decimal("1000.00")
        )

        # Valid hold succeeds outside TestCase's automatic transaction
        booking = create_session_seat_hold(user=cust, session_id=session.id, session_seat_ids=[ss.id])
        self.assertEqual(booking.status, Booking.Status.HELD)
        ss.refresh_from_db()
        self.assertEqual(ss.status, SessionSeat.Status.HELD)

        # Already-held seat is rejected without creating a partial booking
        with self.assertRaises(DjangoValidationError):
            create_session_seat_hold(user=cust, session_id=session.id, session_seat_ids=[ss.id])
        self.assertEqual(Booking.objects.count(), 1)

        # Transitioning to PAYMENT_PENDING while SessionHold is active succeeds
        from bookings.services import start_booking_payment, reserve_confirmed_seats
        updated_booking = start_booking_payment(booking_id=booking.id, user=cust)
        self.assertEqual(updated_booking.status, Booking.Status.PAYMENT_PENDING)

        # Confirming seats creates SessionBookingItem, marks SessionSeat SOLD, and SessionHold CONVERTED
        from django.db import transaction
        from bookings.models import SessionBookingItem, SessionHold
        with transaction.atomic():
            reserve_confirmed_seats(booking=updated_booking)
        ss.refresh_from_db()
        self.assertEqual(ss.status, SessionSeat.Status.SOLD)
        self.assertEqual(SessionBookingItem.objects.filter(booking=updated_booking, session_seat=ss).count(), 1)
        self.assertEqual(SessionHold.objects.get(booking=updated_booking, session_seat=ss).status, SessionHold.Status.CONVERTED)

    def test_verify_razorpay_payment_session_booking_end_to_end(self):
        from unittest.mock import MagicMock, patch
        from bookings.models import Booking, Payment, SessionBookingItem, SessionHold, SessionSeat
        from bookings.payment_services import verify_razorpay_payment
        from bookings.services import create_session_seat_hold, start_booking_payment
        from rest_framework.exceptions import ValidationError as DRFValidationError

        org_user = User.objects.create_user(
            username="pay_org", email="pay_org@example.com", password="pw", role=User.Role.ORGANIZER
        )
        org = Organizer.objects.create(user=org_user, organization_name="Pay Org", verified=True)
        cust = User.objects.create_user(
            username="pay_cust", email="pay_cust@example.com", password="pw", role=User.Role.CUSTOMER
        )
        venue = Venue.objects.create(name="Pay Venue", address="1 St", city="Mumbai", organizer=org)
        space = VenueSpace.objects.create(venue=venue, name="Pay Hall", capacity=10, is_active=True)
        seat = Seat.objects.create(venue=venue, space=space, row="A", number=1, category="VIP")

        now = timezone.now()
        event = Event.objects.create(
            name="Pay Event",
            venue=venue,
            organizer=org,
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=2),
            status=Event.Status.PUBLISHED,
        )
        session = EventSession.objects.create(
            event=event,
            space=space,
            starts_at=now + timedelta(days=1),
            ends_at=now + timedelta(days=1, hours=2),
        )
        tier = TicketTier.objects.create(event=event, name="VIP", price=Decimal("500.00"))
        ss = SessionSeat.objects.create(
            session=session, seat=seat, tier=tier, status=SessionSeat.Status.AVAILABLE, price=Decimal("500.00")
        )

        booking = create_session_seat_hold(user=cust, session_id=session.id, session_seat_ids=[ss.id])
        booking = start_booking_payment(booking_id=booking.id, user=cust)
        Payment.objects.create(
            booking=booking,
            provider="razorpay",
            provider_order_id="order_test_123",
            amount=Decimal("500.00"),
        )

        # 1. Invalid signature must not confirm booking or mark seat SOLD
        mock_client = MagicMock()
        mock_client.utility.verify_payment_signature.side_effect = Exception("Invalid signature")
        with patch("bookings.payment_services.get_razorpay_client", return_value=mock_client):
            with self.assertRaises(DRFValidationError):
                verify_razorpay_payment(
                    user=cust,
                    booking_id=booking.id,
                    razorpay_order_id="order_test_123",
                    razorpay_payment_id="pay_bad",
                    razorpay_signature="bad_sig",
                )
        booking.refresh_from_db()
        ss.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.PAYMENT_PENDING)
        self.assertEqual(ss.status, SessionSeat.Status.HELD)

        # 2. Valid signature + captured payment confirms booking via real reserve_confirmed_seats()
        mock_client.utility.verify_payment_signature.side_effect = None
        mock_client.payment.fetch.return_value = {
            "id": "pay_ok_123",
            "order_id": "order_test_123",
            "status": "captured",
            "amount": 50000,
            "currency": "INR",
        }
        with patch("bookings.payment_services.get_razorpay_client", return_value=mock_client):
            confirmed = verify_razorpay_payment(
                user=cust,
                booking_id=booking.id,
                razorpay_order_id="order_test_123",
                razorpay_payment_id="pay_ok_123",
                razorpay_signature="valid_sig",
            )
            # 3. Retrying verification is idempotent and does not duplicate items
            verify_razorpay_payment(
                user=cust,
                booking_id=booking.id,
                razorpay_order_id="order_test_123",
                razorpay_payment_id="pay_ok_123",
                razorpay_signature="valid_sig",
            )

        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CONFIRMED)
        ss.refresh_from_db()
        self.assertEqual(ss.status, SessionSeat.Status.SOLD)
        self.assertEqual(SessionHold.objects.get(booking=booking, session_seat=ss).status, SessionHold.Status.CONVERTED)
        self.assertEqual(SessionBookingItem.objects.filter(booking=booking, session_seat=ss).count(), 1)

        # 4. Ticket generation was automatically triggered on commit by verify_razorpay_payment()
        from bookings.models import Ticket
        self.assertEqual(Ticket.objects.filter(session_booking_item__booking=booking).count(), 1)
        ticket = Ticket.objects.get(session_booking_item__booking=booking)
        self.assertTrue(bool(ticket.qr_code))
        self.assertIsNotNone(ticket.verification_token)
