# Generated for Phase 2.3: Session Booking Items (Confirmed Seats)

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('bookings', '0020_phase2_session_holds'),
    ]

    operations = [
        # Create SessionBookingItem model - confirmed seat in a booking
        migrations.CreateModel(
            name='SessionBookingItem',
            fields=[
                (
                    'id',
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name='ID',
                    ),
                ),
                (
                    'price',
                    models.DecimalField(
                        decimal_places=2,
                        help_text='Price paid for this seat (snapshot from SessionSeat.price or tier.price)',
                        max_digits=10,
                    ),
                ),
                (
                    'created_at',
                    models.DateTimeField(
                        auto_now_add=True,
                    ),
                ),
                (
                    'updated_at',
                    models.DateTimeField(
                        auto_now=True,
                    ),
                ),
                (
                    'booking',
                    models.ForeignKey(
                        help_text='The booking containing this confirmed seat',
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name='session_items',
                        to='bookings.booking',
                    ),
                ),
                (
                    'session_seat',
                    models.ForeignKey(
                        help_text='The confirmed session seat',
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name='booking_items',
                        to='bookings.sessionseat',
                    ),
                ),
            ],
            options={
                'verbose_name': 'Session Booking Item',
                'verbose_name_plural': 'Session Booking Items',
                'db_table': 'bookings_sessionbookingitem',
                'ordering': ['created_at'],
            },
        ),
        
        # Unique constraint: one seat per booking per session
        migrations.AddConstraint(
            model_name='sessionbookingitem',
            constraint=models.UniqueConstraint(
                fields=['session_seat', 'booking'],
                name='unique_session_seat_per_booking',
                violation_error_message='Seat already confirmed in this booking',
            ),
        ),
        
        # Indexes for query performance
        migrations.AddIndex(
            model_name='sessionbookingitem',
            index=models.Index(
                fields=['booking', 'created_at'],
                name='sessionbookingitem_booking_created_idx',
            ),
        ),
        migrations.AddIndex(
            model_name='sessionbookingitem',
            index=models.Index(
                fields=['session_seat', 'booking'],
                name='sessionbookingitem_seat_booking_idx',
            ),
        ),
    ]
