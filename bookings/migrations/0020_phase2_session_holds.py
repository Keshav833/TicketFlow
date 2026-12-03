# Generated for Phase 2.2: Session-Based Hold Creation

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('bookings', '0019_phase2_session_seat_model'),
    ]

    operations = [
        # Create SessionHold model - temporary reservation of a session seat
        migrations.CreateModel(
            name='SessionHold',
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
                    'status',
                    models.CharField(
                        choices=[
                            ('active', 'Active'),
                            ('expired', 'Expired'),
                            ('converted', 'Converted'),
                            ('cancelled', 'Cancelled'),
                        ],
                        db_index=True,
                        default='active',
                        help_text='Hold status (ACTIVE means seat is reserved)',
                        max_length=20,
                    ),
                ),
                (
                    'expires_at',
                    models.DateTimeField(
                        help_text='Timestamp when hold expires; if not converted by then, seat is released',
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
                        help_text='The booking containing this hold',
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name='session_holds',
                        to='bookings.booking',
                    ),
                ),
                (
                    'session_seat',
                    models.ForeignKey(
                        help_text='The session seat being held',
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name='holds',
                        to='bookings.sessionseat',
                    ),
                ),
                (
                    'user',
                    models.ForeignKey(
                        help_text='The user who holds this seat',
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name='session_holds',
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                'verbose_name': 'Session Hold',
                'verbose_name_plural': 'Session Holds',
                'db_table': 'bookings_sessionhold',
                'ordering': ['-created_at'],
            },
        ),
        
        # Unique constraint: only one active hold per session seat
        migrations.AddConstraint(
            model_name='sessionhold',
            constraint=models.UniqueConstraint(
                condition=models.Q(('status', 'active')),
                fields=['session_seat'],
                name='unique_active_hold_per_session_seat',
                violation_error_message='Seat already held in this session',
            ),
        ),
        
        # Indexes for query performance
        migrations.AddIndex(
            model_name='sessionhold',
            index=models.Index(
                fields=['session_seat', 'status'],
                name='sessionhold_seat_status_idx',
            ),
        ),
        migrations.AddIndex(
            model_name='sessionhold',
            index=models.Index(
                fields=['expires_at', 'status'],
                name='sessionhold_expires_status_idx',
            ),
        ),
        migrations.AddIndex(
            model_name='sessionhold',
            index=models.Index(
                fields=['booking', 'status'],
                name='sessionhold_booking_status_idx',
            ),
        ),
        migrations.AddIndex(
            model_name='sessionhold',
            index=models.Index(
                fields=['user', 'status'],
                name='sessionhold_user_status_idx',
            ),
        ),
    ]
