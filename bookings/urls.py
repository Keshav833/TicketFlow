from django.urls import path

from .views import (
    BookingDetailView,
    CancelBookingView,
    BookingListView,
    CreateHoldView,
    CreateSessionHoldView,
    CancelSessionHoldView,
    CreatePaymentOrderView,
    VerifyPaymentView,
    StaffPaymentReconcileView,
    RazorpayWebhookView,
    TicketCheckInView,
)

urlpatterns = [
    path("", BookingListView.as_view(), name="booking-list"),
    path(
        "holds/",
        CreateHoldView.as_view(),
        name="create-hold",
    ),
    path(
        "session-holds/",
        CreateSessionHoldView.as_view(),
        name="create-session-hold",
    ),
    path(
        "session-holds/<int:hold_id>/cancel/",
        CancelSessionHoldView.as_view(),
        name="cancel-session-hold",
    ),
    path(
        "<int:pk>/",
        BookingDetailView.as_view(),
        name="booking-detail",
    ),
    path("<int:pk>/cancel/", CancelBookingView.as_view(), name="booking-cancel"),
    path(
    "payments/create-order/",
    CreatePaymentOrderView.as_view(),
    name="create-payment-order",
    ),
    path(
    "payments/webhook/",
    RazorpayWebhookView.as_view(),
    name="razorpay-webhook",
    ),
    path(
    "payments/verify/",
    VerifyPaymentView.as_view(),
    name="verify-payment",
    ),
    path(
    "payments/<int:pk>/reconcile/",
    StaffPaymentReconcileView.as_view(),
    name="payment-reconcile",
    ),
    path(
    "tickets/check-in/",
    TicketCheckInView.as_view(),
    name="ticket-check-in",
    ),
]
