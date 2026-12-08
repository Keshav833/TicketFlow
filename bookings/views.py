from django.http import HttpResponse
from rest_framework import generics,status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from drf_spectacular.utils import extend_schema
from config.throttling import SafeScopedRateThrottle
from core.permissions import IsStaffRole, IsAssignedGateStaff
from core.permissions import IsAdminRole

from .serializers import (
    BookingSerializer,
    CancelBookingRequestSerializer,
    CreateHoldSerializer,
    CustomerTicketSerializer,
    TicketCheckInSerializer,
    CreatePaymentOrderRequestSerializer,
    CreatePaymentOrderResponseSerializer,
    VerifyPaymentRequestSerializer,
    VerifyPaymentResponseSerializer,
    RazorpayWebhookResponseSerializer,
    PaymentReconciliationAttemptSerializer,
)
from .ticket_services import (
    build_ticket_download,
    check_in_ticket,
    customer_visible_tickets,
    read_stored_qr,
    tickets_for_file_access,
)
from .models import Booking, Payment, Ticket

from .webhook_services import process_razorpay_webhook

from .payment_services import (
      create_razorpay_order ,
      verify_razorpay_payment,

      )
from .services import cancel_booking, create_seat_hold
from .reconciliation_services import reconcile_payment


class BookingListView(generics.ListAPIView):
    serializer_class = BookingSerializer
    permission_classes = [IsAuthenticated]
    throttle_scope = "booking_read"

    def get_queryset(self):
        # Prevent schema generation from querying with AnonymousUser.
        if getattr(self, "swagger_fake_view", False):
            return Booking.objects.none()

        return (
            Booking.objects
            .filter(user=self.request.user)
            .prefetch_related(
                "items__event_seat__seat",
                "items__event_seat__event",
                "session_items__session_seat__session__event",
                "session_items__session_seat__seat",
                "session_holds__session_seat__session__event",
                "session_holds__session_seat__seat",
                "holds",
                "refunds",
            )
            .order_by("-created_at")
        )


class BookingDetailView(generics.RetrieveAPIView):
    serializer_class = BookingSerializer
    permission_classes = [IsAuthenticated]
    throttle_scope = "booking_read"

    def get_queryset(self):
        return (
            Booking.objects
            .filter(user=self.request.user)
            .prefetch_related(
                "items__event_seat__seat",
                "items__event_seat__event",
                "session_items__session_seat__session__event",
                "session_items__session_seat__seat",
                "session_holds__session_seat__session__event",
                "session_holds__session_seat__seat",
                "holds",
                "refunds",
            )
        )

@extend_schema(
    request=CreateHoldSerializer,
    responses={
        201: BookingSerializer,
    },
    description="Create a temporary seat hold for an event.",
    tags=["Bookings"],
)
class CreateHoldView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "hold_create"

    def post(self, request):
        request_serializer = CreateHoldSerializer(
            data=request.data
        )
        request_serializer.is_valid(raise_exception=True)

        booking = create_seat_hold(
            user=request.user,
            **request_serializer.validated_data,
        )

        response_serializer = BookingSerializer(booking)

        return Response(
            response_serializer.data,
            status=status.HTTP_201_CREATED,
        )


@extend_schema(
    request=CancelBookingRequestSerializer,
    responses={
        200: BookingSerializer,
    },
    description="Cancel an eligible held, pending, or confirmed booking according to the cancellation policy.",
    tags=["Bookings"],
)
class CancelBookingView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [SafeScopedRateThrottle]
    throttle_scope = "booking_cancel"

    def post(self, request, pk):
        serializer = CancelBookingRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reason = serializer.validated_data.get("reason", "")
        booking = cancel_booking(user=request.user, booking_id=pk, reason=reason)
        return Response(BookingSerializer(booking).data)


@extend_schema(
    request=CreatePaymentOrderRequestSerializer,
    responses={
        201: CreatePaymentOrderResponseSerializer,
    },
    description="Create or retrieve an existing pending Razorpay payment order.",
    tags=["Payments"],
)
class CreatePaymentOrderView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "payment_order"

    def post(self, request):
        request_serializer = CreatePaymentOrderRequestSerializer(
            data=request.data
        )
        request_serializer.is_valid(raise_exception=True)

        result = create_razorpay_order(
            user=request.user,
            **request_serializer.validated_data,
        )

        return Response(result, status=status.HTTP_201_CREATED)


@extend_schema(
    request=VerifyPaymentRequestSerializer,
    responses={
        200: VerifyPaymentResponseSerializer,
    },
    description="Verify Razorpay payment and confirm the booking.",
    tags=["Payments"],
)
class VerifyPaymentView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "payment_verify"

    def post(self, request):
        request_serializer = VerifyPaymentRequestSerializer(
            data=request.data
        )
        request_serializer.is_valid(raise_exception=True)

        result = verify_razorpay_payment(
            user=request.user,
            **request_serializer.validated_data,
        )

        return Response(result, status=status.HTTP_200_OK)


@extend_schema(
    responses={200: PaymentReconciliationAttemptSerializer},
    description="Staff-only authoritative Razorpay reconciliation; it cannot force-confirm a booking.",
    tags=["Payments"],
)
class StaffPaymentReconcileView(APIView):
    permission_classes = [IsAdminRole]
    throttle_classes = [SafeScopedRateThrottle]
    throttle_scope = "payment_reconcile"

    def post(self, request, pk):
        payment = Payment.objects.filter(pk=pk).first()
        if payment is None:
            return Response({"detail": "Payment not found."}, status=status.HTTP_404_NOT_FOUND)
        reconcile_payment(
            payment_id=payment.id,
            source="staff",
            initiated_by=request.user,
        )
        attempt = payment.reconciliation_attempts.order_by("-id").first()
        return Response(PaymentReconciliationAttemptSerializer(attempt).data)

@extend_schema(
    request={
        "application/json": {
            "type": "object",
            "description": "Raw Razorpay webhook event payload.",
        }
    },
    responses={
        200: RazorpayWebhookResponseSerializer,
    },
    description=(
        "Receive and verify Razorpay webhook events. "
        "Requires X-Razorpay-Signature and X-Razorpay-Event-Id headers."
    ),
    tags=["Payments"],
)
class RazorpayWebhookView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def post(self, request):
        signature = request.headers.get("X-Razorpay-Signature")
        event_id = request.headers.get("X-Razorpay-Event-Id")

        result = process_razorpay_webhook(
            payload=request.body,
            signature=signature,
            event_id=event_id,
        )

        return Response(result, status=status.HTTP_200_OK)


@extend_schema(
    request=TicketCheckInSerializer,
    responses={
        200: {
            "type": "object",
            "properties": {
                "detail": {"type": "string"},
            },
        },
    },
    description="Verify a ticket and mark it as used. Must be a staff member assigned to the event.",
    tags=["Tickets"],
)
class TicketCheckInView(APIView):
    permission_classes = [IsAuthenticated, IsStaffRole]
    throttle_classes = [SafeScopedRateThrottle]
    throttle_scope = "ticket_checkin"

    def post(self, request):
        serializer = TicketCheckInSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        result = check_in_ticket(
            verification_token=serializer.validated_data[
                "verification_token"
            ],
            staff_user=request.user,
            request=request,
        )

        return Response(
            result,
            status=status.HTTP_200_OK,
        )


class CustomerTicketAccessMixin:
    permission_classes = [IsAuthenticated]
    throttle_scope = "ticket_read"
    serializer_class = CustomerTicketSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Ticket.objects.none()
        return customer_visible_tickets(self.request.user)


@extend_schema(
    responses={200: CustomerTicketSerializer(many=True)},
    description=(
        "List tickets belonging to the authenticated customer. "
        "Only tickets for confirmed, paid bookings are returned."
    ),
    tags=["Tickets"],
)
class CustomerTicketListView(CustomerTicketAccessMixin, generics.ListAPIView):
    pass


@extend_schema(
    responses={200: CustomerTicketSerializer},
    description="Retrieve one ticket owned by the authenticated customer.",
    tags=["Tickets"],
)
class CustomerTicketDetailView(CustomerTicketAccessMixin, generics.RetrieveAPIView):
    pass


class CustomerTicketFileView(CustomerTicketAccessMixin, generics.GenericAPIView):
    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Ticket.objects.none()
        return tickets_for_file_access(self.request.user)

    def get_ticket(self):
        return self.get_object()


@extend_schema(
    responses={200: {"type": "string", "format": "binary"}},
    description="Return the stored QR image for a ticket owned by the customer.",
    tags=["Tickets"],
)
class CustomerTicketQRView(CustomerTicketFileView):
    def get(self, request, pk):
        ticket = self.get_ticket()
        image = read_stored_qr(ticket)
        response = HttpResponse(image, content_type="image/png")
        response["Content-Disposition"] = 'inline; filename="qr.png"'
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


@extend_schema(
    responses={200: {"type": "string", "format": "binary"}},
    description="Download a ticket document built from the stored ticket record.",
    tags=["Tickets"],
)
class CustomerTicketDownloadView(CustomerTicketFileView):
    def get(self, request, pk):
        ticket = self.get_ticket()
        document, filename = build_ticket_download(ticket)
        response = HttpResponse(document, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response



@extend_schema(
    request='CreateSessionHoldSerializer',
    responses={
        201: BookingSerializer,
    },
    description="Create a temporary hold on session-specific seats for 10 minutes.",
    tags=["Bookings - Session-Based"],
)
class CreateSessionHoldView(APIView):
    """Create a 10-minute hold on SessionSeat inventory for a specific event session."""
    
    permission_classes = [IsAuthenticated]
    throttle_scope = "hold_create"
    
    def post(self, request):
        from .serializers import CreateSessionHoldSerializer
        from .services import create_session_seat_hold
        
        request_serializer = CreateSessionHoldSerializer(
            data=request.data
        )
        request_serializer.is_valid(raise_exception=True)
        
        booking = create_session_seat_hold(
            user=request.user,
            **request_serializer.validated_data,
        )
        
        response_serializer = BookingSerializer(booking)
        
        return Response(
            response_serializer.data,
            status=status.HTTP_201_CREATED,
        )



@extend_schema(
    tags=["Bookings - Session-Based"],
)
class CancelSessionHoldView(APIView):
    """
    Phase 4.1: Cancel a 10-minute hold and release the session seat.
    
    When a customer cancels their hold, the seat is immediately released
    for other customers to book, and the booking is marked CANCELLED.
    """
    
    permission_classes = [IsAuthenticated]
    throttle_scope = "hold_cancel"
    
    def put(self, request, hold_id):
        """
        Cancel a SessionHold.
        
        Args:
            hold_id: ID of the hold to cancel
        
        Request Body:
            {
                "reason": "Changed my mind"  # Optional
            }
        
        Returns:
            {
                "id": 1001,
                "status": "cancelled",
                "session_seat_id": 1,
                "booking_id": 123,
                "cancelled_at": "2026-11-20T12:12:00Z"
            }
        
        Errors:
            - 404: Hold not found
            - 403: Not authorized (not hold owner or staff)
            - 400: Hold already expired/converted/cancelled
        """
        from .serializers import CancelSessionHoldSerializer
        from .services import cancel_session_hold
        
        # Parse request body
        request_serializer = CancelSessionHoldSerializer(data=request.data)
        request_serializer.is_valid(raise_exception=True)
        
        try:
            hold = cancel_session_hold(
                hold_id=hold_id,
                user=request.user,
                reason=request_serializer.validated_data.get('reason'),
            )
        except SessionHold.DoesNotExist:
            return Response(
                {"error": "Hold not found"},
                status=status.HTTP_404_NOT_FOUND,
            )
        except PermissionDenied as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_403_FORBIDDEN,
            )
        except ValidationError as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        # Return updated hold
        response_serializer = SessionHoldSerializer(hold)
        return Response(
            response_serializer.data,
            status=status.HTTP_200_OK,
        )



@extend_schema(
    tags=["Analytics"],
)
class HoldAnalyticsView(APIView):
    """
    Phase 4.3: Session hold analytics dashboard.
    
    Provides conversion rates, revenue tracking, and trend analysis
    for session holds and bookings.
    """
    
    permission_classes = [IsAuthenticated, IsStaffRole]
    throttle_classes = [SafeScopedRateThrottle]
    
    def get(self, request):
        """
        Get aggregated metrics for session holds.
        
        Query Parameters:
            - session_id: Filter to specific session (optional)
            - event_id: Filter to specific event (optional)
            - time_range: '24h'|'7d'|'30d'|'all' (default: 24h)
        
        Returns:
            {
                "total_holds": 150,
                "converted_holds": 125,
                "expired_holds": 20,
                "cancelled_holds": 5,
                "conversion_rate": 0.833,
                "expiry_rate": 0.133,
                "cancellation_rate": 0.033,
                "average_hold_duration_seconds": 480,
                "revenue": "62500.00",
                "holds_by_hour": [...]
            }
        """
        from .analytics_services import HoldAnalytics
        
        session_id = request.query_params.get('session_id')
        event_id = request.query_params.get('event_id')
        time_range = request.query_params.get('time_range', '24h')
        
        # Validate time_range
        if time_range not in ['24h', '7d', '30d', 'all']:
            return Response(
                {"error": "Invalid time_range. Must be one of: 24h, 7d, 30d, all"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        # Convert to int if provided
        if session_id:
            try:
                session_id = int(session_id)
            except ValueError:
                return Response(
                    {"error": "session_id must be an integer"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        
        if event_id:
            try:
                event_id = int(event_id)
            except ValueError:
                return Response(
                    {"error": "event_id must be an integer"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        
        # Get metrics
        metrics = HoldAnalytics.get_metrics(
            session_id=session_id,
            event_id=event_id,
            time_range=time_range
        )
        
        return Response(metrics, status=status.HTTP_200_OK)


@extend_schema(
    tags=["Analytics"],
)
class HoldTrendsView(APIView):
    """
    Phase 4.3: Session hold trends over time.
    
    Provides daily trends for conversion rate, hold volume, and revenue.
    """
    
    permission_classes = [IsAuthenticated, IsStaffRole]
    throttle_classes = [SafeScopedRateThrottle]
    
    def get(self, request):
        """
        Get daily trends for the past N days.
        
        Query Parameters:
            - session_id: Filter to specific session (optional)
            - event_id: Filter to specific event (optional)
            - days: Number of days to trend (default: 30)
        
        Returns:
            {
                "daily_hold_counts": [
                    {
                        "date": "2026-11-20",
                        "holds": 150,
                        "conversions": 125,
                        "conversion_rate": 0.833
                    }
                ],
                "daily_revenue": [
                    {
                        "date": "2026-11-20",
                        "revenue": "62500.00"
                    }
                ]
            }
        """
        from .analytics_services import HoldAnalytics
        
        session_id = request.query_params.get('session_id')
        event_id = request.query_params.get('event_id')
        days = request.query_params.get('days', '30')
        
        # Validate days
        try:
            days = int(days)
            if days < 1 or days > 365:
                raise ValueError
        except ValueError:
            return Response(
                {"error": "days must be an integer between 1 and 365"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        # Convert to int if provided
        if session_id:
            try:
                session_id = int(session_id)
            except ValueError:
                return Response(
                    {"error": "session_id must be an integer"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        
        if event_id:
            try:
                event_id = int(event_id)
            except ValueError:
                return Response(
                    {"error": "event_id must be an integer"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        
        # Get trends
        trends = HoldAnalytics.get_trends(
            session_id=session_id,
            event_id=event_id,
            days=days
        )
        
        return Response(trends, status=status.HTTP_200_OK)


@extend_schema(
    tags=["Analytics"],
)
class SessionComparisonView(APIView):
    """
    Phase 4.3: Compare metrics across sessions in an event.
    
    Useful for identifying which sessions are performing best.
    """
    
    permission_classes = [IsAuthenticated, IsStaffRole]
    throttle_classes = [SafeScopedRateThrottle]
    
    def get(self, request, event_id):
        """
        Get comparison metrics for all sessions in an event.
        
        Args:
            event_id: ID of the event
        
        Query Parameters:
            - days: Number of days to include (default: 30)
        
        Returns:
            {
                "sessions": [
                    {
                        "session_id": 1,
                        "session_name": "Main Hall - 7:00 PM",
                        "total_holds": 150,
                        "converted_holds": 125,
                        "conversion_rate": 0.833,
                        "revenue": "62500.00"
                    }
                ]
            }
        """
        from .analytics_services import HoldAnalytics
        
        days = request.query_params.get('days', '30')
        
        # Validate days
        try:
            days = int(days)
            if days < 1 or days > 365:
                raise ValueError
        except ValueError:
            return Response(
                {"error": "days must be an integer between 1 and 365"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        # Validate event_id
        try:
            event_id = int(event_id)
        except ValueError:
            return Response(
                {"error": "event_id must be an integer"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        # Get comparison
        comparison = HoldAnalytics.get_session_comparison(
            event_id=event_id,
            days=days
        )
        
        return Response(comparison, status=status.HTTP_200_OK)
