"""
Management command to automatically clean up payments stuck in CREATING status.
This should be run periodically (e.g., every 5 minutes via cron/celery).

Usage: 
  python manage.py cleanup_stuck_payments
  python manage.py cleanup_stuck_payments --age-minutes 10 --dry-run
"""

from django.core.management.base import BaseCommand
from django.utils import timezone
from django.db import transaction
from datetime import timedelta
from bookings.models import Payment
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Clean up payments stuck in CREATING status by marking them as FAILED'

    def add_arguments(self, parser):
        parser.add_argument(
            '--age-minutes',
            type=int,
            default=5,
            help='Mark payments as FAILED if stuck in CREATING for this many minutes (default: 5)',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without making changes',
        )

    def handle(self, *args, **options):
        age_minutes = options['age_minutes']
        dry_run = options['dry_run']
        
        if dry_run:
            self.stdout.write(self.style.WARNING('🔍 DRY RUN MODE - No changes will be made\n'))
        
        threshold = timezone.now() - timedelta(minutes=age_minutes)
        
        # Find stuck payments
        stuck_payments = Payment.objects.filter(
            status=Payment.Status.CREATING,
            created_at__lt=threshold,
        ).select_related('booking')
        
        count = stuck_payments.count()
        
        if count == 0:
            self.stdout.write(self.style.SUCCESS('✅ No stuck payments found.'))
            return
        
        self.stdout.write(f'\n📋 Found {count} payment(s) stuck in CREATING status for >{age_minutes} minutes:\n')
        
        for payment in stuck_payments:
            self.stdout.write(f'  Payment ID: {payment.id}')
            self.stdout.write(f'    Booking ID: {payment.booking_id}')
            self.stdout.write(f'    Amount: ₹{payment.amount}')
            self.stdout.write(f'    Created: {payment.created_at}')
            self.stdout.write(f'    Age: {(timezone.now() - payment.created_at).seconds // 60} minutes')
            self.stdout.write(f'    Provider Order ID: {payment.provider_order_id or "(empty - never reached Razorpay)"}')
            self.stdout.write('')
        
        if not dry_run:
            # Mark all as FAILED
            with transaction.atomic():
                updated = stuck_payments.update(
                    status=Payment.Status.FAILED,
                    updated_at=timezone.now(),
                )
            
            logger.warning(
                'Auto-cleaned %d stuck payment(s) in CREATING status older than %d minutes',
                updated,
                age_minutes
            )
            
            self.stdout.write(self.style.SUCCESS(f'\n✅ Marked {updated} payment(s) as FAILED.'))
            self.stdout.write(self.style.SUCCESS('Users can now retry their payment orders.'))
        else:
            self.stdout.write(self.style.WARNING(f'\n💡 Would mark {count} payment(s) as FAILED in production.'))
            self.stdout.write(self.style.WARNING('Run without --dry-run to apply changes.'))
