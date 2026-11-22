# Generated migration for Phase 3: Hardened Ticket Scanning

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('bookings', '0003_processing'),  # Adjust to actual previous migration
    ]

    operations = [
        # Add new fields to Ticket for signed token support
        migrations.AddField(
            model_name='ticket',
            name='token_type',
            field=models.CharField(
                choices=[('uuid', 'UUID (Legacy)'), ('signed', 'Signed JWT/HMAC')],
                default='uuid',
                help_text='Type of token: UUID (legacy) or Signed JWT/HMAC',
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name='ticket',
            name='signed_token',
            field=models.CharField(
                blank=True,
                help_text='JWT or HMAC-signed token (Phase 3+)',
                max_length=500,
                null=True,
                unique=True,
            ),
        ),
        # Add indexes for better query performance
        migrations.AddIndex(
            model_name='ticket',
            index=models.Index(fields=['status', 'issued_at'], name='bookings_ticket_status_issued_idx'),
        ),
        migrations.AddIndex(
            model_name='ticket',
            index=models.Index(fields=['booking_item', 'status'], name='bookings_ticket_booking_status_idx'),
        ),
        # Add status index for faster lookups
        migrations.AlterField(
            model_name='ticket',
            name='status',
            field=models.CharField(
                choices=[('issued', 'Issued'), ('used', 'Used'), ('cancelled', 'Cancelled')],
                db_index=True,
                default='issued',
                max_length=20,
            ),
        ),
    ]
