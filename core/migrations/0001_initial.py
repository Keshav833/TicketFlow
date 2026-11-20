# Generated migration for AuditLog

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='AuditLog',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('action', models.CharField(
                    choices=[
                        ('ticket_check_in', 'Ticket Check-In'),
                        ('ticket_duplicate_check_in', 'Duplicate Check-In'),
                        ('booking_cancelled_customer', 'Booking Cancelled (Customer)'),
                        ('booking_cancelled_staff', 'Booking Cancelled (Staff)'),
                        ('booking_cancelled_system', 'Booking Cancelled (System)'),
                        ('refund_requested', 'Refund Requested'),
                        ('refund_approved', 'Refund Approved'),
                        ('refund_processed', 'Refund Processed'),
                        ('refund_failed', 'Refund Failed'),
                        ('role_promoted_admin', 'User Promoted to Admin'),
                        ('role_promoted_organizer', 'User Promoted to Organizer'),
                        ('role_promoted_staff', 'User Promoted to Staff'),
                        ('role_demoted_customer', 'User Demoted to Customer'),
                        ('staff_assigned_event', 'Staff Assigned to Event'),
                        ('staff_removed_event', 'Staff Removed from Event'),
                    ],
                    db_index=True,
                    help_text='Type of action performed',
                    max_length=50,
                )),
                ('target_type', models.CharField(
                    choices=[
                        ('ticket', 'Ticket'),
                        ('booking', 'Booking'),
                        ('refund', 'Refund'),
                        ('user', 'User'),
                        ('event', 'Event'),
                        ('event_staff', 'Event Staff'),
                    ],
                    help_text='Type of object being acted upon',
                    max_length=50,
                )),
                ('target_id', models.IntegerField(help_text='ID of the target object')),
                ('metadata', models.JSONField(blank=True, default=dict, help_text='Additional context')),
                ('ip_address', models.GenericIPAddressField(blank=True, help_text='Client IP address', null=True)),
                ('timestamp', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('actor', models.ForeignKey(blank=True, help_text='User who performed the action', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='audit_logs', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name_plural': 'Audit logs',
                'ordering': ['-timestamp'],
            },
        ),
        migrations.AddIndex(
            model_name='auditlog',
            index=models.Index(fields=['action', 'timestamp'], name='core_auditlog_action_time_idx'),
        ),
        migrations.AddIndex(
            model_name='auditlog',
            index=models.Index(fields=['actor', 'timestamp'], name='core_auditlog_actor_time_idx'),
        ),
        migrations.AddIndex(
            model_name='auditlog',
            index=models.Index(fields=['target_type', 'target_id'], name='core_auditlog_target_idx'),
        ),
    ]
