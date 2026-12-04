"""
Management command to reconcile stuck payments.
Usage: python manage.py reconcile_stuck_payments
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from bookings.models import Payment
from bookings.reconciliation_services import reconcile_payment, PaymentReconciliationAttempt


class Command(BaseCommand):
    help = 'Reconcile payments stuck in CREATING or PENDING status'

    def add_arguments(self, parser):
        parser.add_argument(
            '--age-minutes',
            type=int,
            default=5,
            help='Only reconcile payments older than this many minutes (default: 5)',
        )
        parser.add_argument(
            '--payment-id',
            type=int,
            help='Reconcile a specific payment ID',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without making changes',
        )

    def handle(self, *args, **options):
        age_minutes = options['age_minutes']
        payment_id = options.get('payment_id')
        dry_run = options['dry_run']
        
        if dry_run:
            self.stdout.write(self.style.WARNING('DRY RUN MODE - No changes will be made\n'))
        
        # Find stuck payments
        threshold = timezone.now() - timedelta(minutes=age_minutes)
        
        if payment_id:
            payments = Payment.objects.filter(id=payment_id)
        else:
            payments = Payment.objects.filter(
                status__in=[Payment.Status.CREATING, Payment.Status.PENDING],
                created_at__lt=threshold,
            ).select_related('booking')
        
        if not payments.exists():
            self.stdout.write(self.style.SUCCESS('✓ No stuck payments found.'))
            return
        
        self.stdout.write(f'\nFound {payments.count()} stuck payment(s):\n')
        
        for payment in payments:
            self.stdout.write(f'Payment ID: {payment.id}')
            self.stdout.write(f'  Status: {payment.status}')
            self.stdout.write(f'  Booking ID: {payment.booking_id}')
            self.stdout.write(f'  Amount: ₹{payment.amount}')
            self.stdout.write(f'  Created: {payment.created_at}')
            self.stdout.write(f'  Provider Order ID: {payment.provider_order_id or "Not created"}')
            
            if not dry_run:
                try:
                    result = reconcile_payment(
                        payment_id=payment.id,
                        source=PaymentReconciliationAttempt.Source.STAFF,
                        initiated_by=None,
                    )
                    self.stdout.write(self.style.SUCCESS(f'  → Reconciled: {result["outcome"]}'))
                except Exception as e:
                    self.stdout.write(self.style.ERROR(f'  → Error: {str(e)}'))
            
            self.stdout.write('')
        
        if dry_run:
            self.stdout.write(self.style.WARNING('\nDry run complete. Run without --dry-run to apply changes.'))
        else:
            self.stdout.write(self.style.SUCCESS(f'\n✓ Reconciliation complete.'))
