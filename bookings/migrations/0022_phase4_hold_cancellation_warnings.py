# Generated for Phase 4.1 & 4.2: Hold Cancellation & Expiry Warnings

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('bookings', '0021_phase3_session_booking_items'),
    ]

    operations = [
        # Phase 4.1: Add cancellation support to SessionHold
        migrations.AddField(
            model_name='sessionhold',
            name='cancelled_at',
            field=models.DateTimeField(
                null=True,
                blank=True,
                help_text='Timestamp when hold was cancelled by user',
            ),
        ),
        migrations.AddField(
            model_name='sessionhold',
            name='cancellation_reason',
            field=models.TextField(
                null=True,
                blank=True,
                help_text='Reason for cancellation (if provided by user)',
            ),
        ),
        
        # Phase 4.2: Add expiry warning email tracking
        migrations.AddField(
            model_name='sessionhold',
            name='warning_email_sent',
            field=models.BooleanField(
                default=False,
                help_text='Whether 1-minute expiry warning email has been sent',
            ),
        ),
        migrations.AddField(
            model_name='sessionhold',
            name='warning_sent_at',
            field=models.DateTimeField(
                null=True,
                blank=True,
                help_text='Timestamp when warning email was sent',
            ),
        ),
        
        # Index for warning email queries (Phase 4.2)
        migrations.AddIndex(
            model_name='sessionhold',
            index=models.Index(
                fields=['expires_at', 'warning_email_sent', 'status'],
                name='sessionhold_warning_query_idx',
            ),
        ),
    ]
