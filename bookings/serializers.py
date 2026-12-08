from rest_framework import serializers

from .models import (
    Booking,
    BookingCancellation,
    BookingItem,
    PaymentReconciliationAttempt,
    Refund,
    Ticket,
)

from events.models import EventSeat

from typing import Optional

# Converts each purchased seat into readable JSON
class BookingItemSerializer(serializers.ModelSerializer):
    event_id = serializers.IntegerField(
        source="event_seat.event_id",
        read_only=True,
    )
    seat_row = serializers.CharField(
        source="event_seat.seat.row",
        read_only=True,
    )
    seat_number = serializers.IntegerField(
        source="event_seat.seat.number",
        read_only=True,
    )
    event_name = serializers.CharField(
        source="event_seat.event.name",
        read_only=True,
    )

    class Meta:
        model = BookingItem
        fields = [
            "id",
            "event_seat",
            "event_id",
            "event_name",
            "seat_row",
            "seat_number",
            "price",
        ]

class BookingCancellationSerializer(serializers.ModelSerializer):
    class Meta:
        model = BookingCancellation
        fields = [
            "initiator_type",
            "reason",
            "refund_eligible",
            "refund_amount",
            "created_at",
        ]
        read_only_fields = fields


class CancelBookingRequestSerializer(serializers.Serializer):
    reason = serializers.CharField(
        max_length=500,
        required=False,
        allow_blank=True,
        default="",
    )


class RefundSerializer(serializers.ModelSerializer):
    class Meta:
        model = Refund
        fields = [
            "id",
            "amount",
            "currency",
            "status",
            "provider_status",
            "requested_at",
            "submitted_at",
            "processed_at",
            "failed_at",
        ]
        read_only_fields = fields


class PaymentReconciliationAttemptSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentReconciliationAttempt
        fields = ["id", "payment", "source", "outcome", "detail", "created_at"]
        read_only_fields = fields


# Returns booking details with nested items
class BookingSerializer(serializers.ModelSerializer):
    items = serializers.SerializerMethodField()
    hold_expires_at = serializers.SerializerMethodField()
    cancellation = BookingCancellationSerializer(read_only=True)
    refunds = RefundSerializer(many=True, read_only=True)
    booking_id = serializers.IntegerField(source="id", read_only=True)

    def get_items(self, booking):
        legacy_items = list(booking.items.all())
        if legacy_items:
            return BookingItemSerializer(legacy_items, many=True).data

        session_items = list(
            booking.session_items.select_related(
                "session_seat__session__event",
                "session_seat__seat",
                "session_seat__tier",
            ).all()
        )
        if session_items:
            return [
                {
                    "id": si.id,
                    "event_seat": si.session_seat_id,
                    "event_id": si.session_seat.session.event_id,
                    "event_name": si.session_seat.session.event.name,
                    "seat_row": si.session_seat.seat.row,
                    "seat_number": si.session_seat.seat.number,
                    "price": str(si.price_snapshot if si.price_snapshot is not None else si.price),
                }
                for si in session_items
            ]

        active_holds = list(
            booking.session_holds.filter(status="active").select_related(
                "session_seat__session__event",
                "session_seat__seat",
                "session_seat__tier",
            )
        )
        return [
            {
                "id": sh.id,
                "event_seat": sh.session_seat_id,
                "event_id": sh.session_seat.session.event_id,
                "event_name": sh.session_seat.session.event.name,
                "seat_row": sh.session_seat.seat.row,
                "seat_number": sh.session_seat.seat.number,
                "price": str(
                    sh.session_seat.price
                    if sh.session_seat.price is not None
                    else sh.session_seat.tier.price
                ),
            }
            for sh in active_holds
        ]

    def get_hold_expires_at(self, booking) -> Optional[str]:
        prefetched_holds = getattr(
            booking,
            "_prefetched_objects_cache",
            {},
        ).get("holds")
        holds = (
            prefetched_holds
            if prefetched_holds is not None
            else booking.holds.all()
        )
        expirations = [
            hold.expires_at
            for hold in holds
            if hold.status == "active"
        ]
        for sh in booking.session_holds.all():
            if sh.status == "active":
                expirations.append(sh.expires_at)
        return min(expirations).isoformat() if expirations else None

    class Meta:
        model = Booking
        fields = [
            "id",
            "booking_id",
            "status",
            "total_amount",
            "created_at",
            "updated_at",
            "items",
            # "session_items",
            "hold_expires_at",
            "cancellation",
            "refunds",
        ]
        read_only_fields = fields

from rest_framework import serializers

from events.models import EventSeat


class CreateHoldSerializer(serializers.Serializer):
    event_id = serializers.IntegerField(min_value=1)

    event_seat_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        min_length=1,
        max_length=10,
    )

    def validate_event_seat_ids(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError(
                "Duplicate seat IDs are not allowed."
            )

        return value

    def validate(self, attrs):
        event_id = attrs["event_id"]
        seat_ids = attrs["event_seat_ids"]

        seats = EventSeat.objects.filter(
            event_id=event_id,
            id__in=seat_ids,
        )

        if seats.count() != len(seat_ids):
            raise serializers.ValidationError({
                "event_seat_ids": (
                    "One or more seats do not belong to this event."
                )
            })

        return attrs



class TicketCheckInSerializer(serializers.Serializer):
    verification_token = serializers.UUIDField()


class CustomerTicketSerializer(serializers.ModelSerializer):
    booking_id = serializers.IntegerField(
        source="booking_item.booking_id",
        read_only=True,
    )
    booking_status = serializers.CharField(
        source="booking_item.booking.status",
        read_only=True,
    )
    price = serializers.DecimalField(
        source="booking_item.price",
        max_digits=10,
        decimal_places=2,
        read_only=True,
    )
    event_id = serializers.IntegerField(
        source="booking_item.event_seat.event_id",
        read_only=True,
    )
    event_name = serializers.CharField(
        source="booking_item.event_seat.event.name",
        read_only=True,
    )
    event_starts_at = serializers.DateTimeField(
        source="booking_item.event_seat.event.starts_at",
        read_only=True,
    )
    event_ends_at = serializers.DateTimeField(
        source="booking_item.event_seat.event.ends_at",
        read_only=True,
    )
    venue_name = serializers.CharField(
        source="booking_item.event_seat.event.venue.name",
        read_only=True,
    )
    venue_city = serializers.CharField(
        source="booking_item.event_seat.event.venue.city",
        read_only=True,
    )
    seat_row = serializers.CharField(
        source="booking_item.event_seat.seat.row",
        read_only=True,
    )
    seat_number = serializers.IntegerField(
        source="booking_item.event_seat.seat.number",
        read_only=True,
    )
    tier_name = serializers.CharField(
        source="booking_item.event_seat.ticket_tier.name",
        read_only=True,
    )
    qr_available = serializers.SerializerMethodField()
    qr_code_url = serializers.SerializerMethodField()
    qr_code_available = serializers.SerializerMethodField()

    class Meta:
        model = Ticket
        fields = [
            "id",
            "ticket_number",
            "status",
            "issued_at",
            "used_at",
            "booking_id",
            "booking_status",
            "price",
            "event_id",
            "event_name",
            "event_starts_at",
            "event_ends_at",
            "venue_name",
            "venue_city",
            "seat_row",
            "seat_number",
            "tier_name",
            "qr_available",
            "qr_code_url",
            "qr_code_available",
        ]
        read_only_fields = fields

    def get_qr_available(self, ticket) -> bool:
        return bool(ticket.qr_code)

    def get_qr_code_url(self, ticket):
        """Return absolute URL to QR code endpoint."""
        if not ticket.qr_code:
            return None
        request = self.context.get('request')
        if request:
            from django.urls import reverse
            return request.build_absolute_uri(
                reverse('customer-ticket-qr', kwargs={'pk': ticket.pk})
            )
        return None

    def get_qr_code_available(self, ticket) -> bool:
        """Check if QR code is available for this ticket."""
        return bool(ticket.qr_code)

    def to_representation(self, ticket):
        data = super().to_representation(ticket)
        if data.get("booking_id") is not None:
            return data
        from bookings.ticket_services import ticket_display_context

        context = ticket_display_context(ticket)
        if not context:
            return data

        data["booking_id"] = context["booking_id"]
        data["booking_status"] = context["booking_status"]
        price_field = serializers.DecimalField(max_digits=10, decimal_places=2)
        data["price"] = price_field.to_representation(context["price"])
        data["event_id"] = context["event_id"]
        data["event_name"] = context["event_name"]
        dt_field = serializers.DateTimeField()
        data["event_starts_at"] = dt_field.to_representation(context["event_starts_at"])
        data["event_ends_at"] = dt_field.to_representation(context["event_ends_at"])
        data["venue_name"] = context["venue_name"]
        data["venue_city"] = context["venue_city"]
        data["seat_row"] = context["seat_row"]
        data["seat_number"] = context["seat_number"]
        data["tier_name"] = context["tier_name"]
        return data



class CreatePaymentOrderRequestSerializer(serializers.Serializer):
    booking_id = serializers.IntegerField(min_value=1)


class CreatePaymentOrderResponseSerializer(serializers.Serializer):
    booking_id = serializers.IntegerField()
    payment_id = serializers.IntegerField()
    razorpay_order_id = serializers.CharField()
    razorpay_key_id = serializers.CharField()
    amount = serializers.IntegerField(
        help_text="Payment amount in paise."
    )
    currency = serializers.CharField()


class VerifyPaymentRequestSerializer(serializers.Serializer):
    booking_id = serializers.IntegerField(min_value=1)
    razorpay_order_id = serializers.CharField(max_length=100, trim_whitespace=True)
    razorpay_payment_id = serializers.CharField(max_length=255, trim_whitespace=True)
    razorpay_signature = serializers.CharField(
        max_length=128,
        min_length=64,
        trim_whitespace=True,
        write_only=True,
    )


class VerifyPaymentResponseSerializer(serializers.Serializer):
    detail = serializers.CharField()
    booking_id = serializers.IntegerField()
    payment_id = serializers.IntegerField()
    payment_status = serializers.CharField()
    booking_status = serializers.CharField()


class RazorpayWebhookResponseSerializer(serializers.Serializer):
    detail = serializers.CharField()
    event = serializers.CharField(required=False)



class SessionHoldSerializer(serializers.ModelSerializer):
    """Serializer for reading SessionHold details"""
    
    session_seat_id = serializers.IntegerField(source='session_seat.id', read_only=True)
    session_id = serializers.IntegerField(source='session_seat.session_id', read_only=True)
    seat_row = serializers.CharField(source='session_seat.seat.row', read_only=True)
    seat_number = serializers.IntegerField(source='session_seat.seat.number', read_only=True)
    
    class Meta:
        model = Booking.session_holds.field.model  # SessionHold
        fields = [
            'id',
            'session_seat_id',
            'session_id',
            'seat_row',
            'seat_number',
            'status',
            'expires_at',
            'created_at',
        ]
        read_only_fields = fields


class CreateSessionHoldSerializer(serializers.Serializer):
    """Serializer for creating session-based holds"""
    
    session_id = serializers.IntegerField(
        min_value=1,
        help_text='EventSession ID',
    )
    
    session_seat_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        min_length=1,
        max_length=10,
        help_text='List of SessionSeat IDs to hold (max 10)',
    )
    
    def validate_session_seat_ids(self, value):
        """Reject duplicate seat IDs"""
        if len(value) != len(set(value)):
            raise serializers.ValidationError(
                'Duplicate seat IDs are not allowed.'
            )
        return value



class SessionBookingItemSerializer(serializers.ModelSerializer):
    """Serializer for reading confirmed session booking items"""
    
    session_id = serializers.IntegerField(source='session_seat.session_id', read_only=True)
    seat_row = serializers.CharField(source='session_seat.seat.row', read_only=True)
    seat_number = serializers.IntegerField(source='session_seat.seat.number', read_only=True)
    tier_name = serializers.CharField(source='session_seat.tier.name', read_only=True)
    
    class Meta:
        model = Booking.session_items.field.model  # SessionBookingItem
        fields = [
            'id',
            'session_id',
            'seat_row',
            'seat_number',
            'tier_name',
            'price',
            'created_at',
        ]
        read_only_fields = fields



class CancelSessionHoldSerializer(serializers.Serializer):
    """
    Phase 4.1: Serializer for cancelling a session hold.
    """
    reason = serializers.CharField(
        max_length=500,
        required=False,
        allow_blank=True,
        help_text="Optional reason for cancellation",
    )

