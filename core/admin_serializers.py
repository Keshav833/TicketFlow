"""
Serializers for admin dashboard views.
"""

from rest_framework import serializers
from django.contrib.auth import get_user_model
from events.models import EventStaff, Organizer
from bookings.models import Payment, Refund

User = get_user_model()


class AdminUserSerializer(serializers.ModelSerializer):
    """Serialize user data for admin dashboards"""
    role_display = serializers.CharField(source='get_role_display', read_only=True)
    total_bookings = serializers.SerializerMethodField()
    total_events_organized = serializers.SerializerMethodField()
    total_staff_assignments = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'username', 'email', 'role', 'role_display',
            'first_name', 'last_name', 'is_active', 'date_joined',
            'last_login', 'total_bookings', 'total_events_organized',
            'total_staff_assignments'
        ]
        read_only_fields = fields

    def get_total_bookings(self, obj):
        return obj.bookings.count()

    def get_total_events_organized(self, obj):
        if hasattr(obj, 'organizer_profile'):
            return obj.organizer_profile.events.count()
        return 0

    def get_total_staff_assignments(self, obj):
        return obj.event_staff_assignments.count()


class AdminRoleAssignmentSerializer(serializers.Serializer):
    """Handle role assignment requests"""
    role = serializers.ChoiceField(choices=User.Role.choices)
    reason = serializers.CharField(required=False, allow_blank=True)


class AdminStaffAssignmentSerializer(serializers.ModelSerializer):
    """Serialize staff event assignments"""
    user_name = serializers.CharField(source='user.username', read_only=True)
    event_name = serializers.CharField(source='event.name', read_only=True)
    assigned_by_name = serializers.CharField(source='assigned_by.username', read_only=True)

    class Meta:
        model = EventStaff
        fields = [
            'id', 'user', 'user_name', 'event', 'event_name',
            'role', 'assigned_by', 'assigned_by_name', 'created_at'
        ]


class AdminPaymentAnalyticsSerializer(serializers.ModelSerializer):
    """Serialize payment data for analytics"""
    booking_id = serializers.IntegerField(source='booking.id', read_only=True)
    customer_name = serializers.CharField(source='booking.user.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Payment
        fields = [
            'id', 'booking_id', 'customer_name', 'amount', 'status',
            'status_display', 'provider', 'created_at', 'updated_at'
        ]


class AdminRefundSerializer(serializers.ModelSerializer):
    """Serialize refund data for tracking"""
    payment_id = serializers.IntegerField(source='payment.id', read_only=True)
    booking_id = serializers.IntegerField(source='payment.booking.id', read_only=True)
    customer_name = serializers.CharField(source='payment.booking.user.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    initiated_by_name = serializers.CharField(source='initiated_by.username', read_only=True, allow_null=True)

    class Meta:
        model = Refund
        fields = [
            'id', 'payment_id', 'booking_id', 'customer_name', 'amount',
            'status', 'status_display', 'reason', 'initiated_by', 'initiated_by_name',
            'created_at', 'processed_at', 'failed_reason'
        ]
