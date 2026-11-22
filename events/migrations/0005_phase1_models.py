# Generated migration for Phase 1: OrganizerApplication, EventStaff upgrade, ScanLog

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):

    dependencies = [
        ('events', '0004_remove_eventstaff_unique_event_staff_and_more'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('bookings', '0016_payment_reconciliation'),  # Ensure bookings migrations run first
    ]

    operations = [
        # Add OrganizerApplication model
        migrations.CreateModel(
            name='OrganizerApplication',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('organization_name', models.CharField(help_text='Name of the organization', max_length=255)),
                ('phone', models.CharField(blank=True, help_text='Contact phone number', max_length=20)),
                ('description', models.TextField(blank=True, help_text='Description of the organization and event types')),
                ('status', models.CharField(
                    choices=[('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected')],
                    db_index=True,
                    default='pending',
                    help_text='Application status',
                    max_length=20
                )),
                ('review_note', models.TextField(blank=True, help_text='Admin notes on approval or rejection reason')),
                ('reviewed_at', models.DateTimeField(blank=True, help_text='When the application was reviewed', null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True, help_text='When the application was submitted')),
                ('reviewed_by', models.ForeignKey(blank=True, help_text='Admin who reviewed this application', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='reviewed_applications', to=settings.AUTH_USER_MODEL)),
                ('user', models.OneToOneField(help_text='Customer applying to become an organizer', on_delete=django.db.models.deletion.CASCADE, related_name='organizer_application', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['-created_at'],
                'indexes': [
                    models.Index(fields=['status', 'created_at'], name='events_orga_status_70a8c0_idx'),
                    models.Index(fields=['user', 'status'], name='events_orga_user_id_f8e1b2_idx'),
                ],
            },
        ),
        # Update EventStaff model with new fields and status
        migrations.AddField(
            model_name='eventstaff',
            name='email',
            field=models.EmailField(default='', help_text='Email of the invited staff member', max_length=254),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='eventstaff',
            name='status',
            field=models.CharField(
                choices=[('invited', 'Invited'), ('active', 'Active'), ('revoked', 'Revoked')],
                db_index=True,
                default='active',
                help_text='Status of the invitation/assignment',
                max_length=20
            ),
        ),
        migrations.AddField(
            model_name='eventstaff',
            name='invite_token_hash',
            field=models.CharField(blank=True, help_text='SHA-256 hash of the invite token (never store raw token)', max_length=64, null=True, unique=True),
        ),
        migrations.AddField(
            model_name='eventstaff',
            name='expires_at',
            field=models.DateTimeField(blank=True, help_text='When the invite expires (48h after creation)', null=True),
        ),
        migrations.AddField(
            model_name='eventstaff',
            name='accepted_at',
            field=models.DateTimeField(blank=True, help_text='When the invite was accepted', null=True),
        ),
        migrations.AddField(
            model_name='eventstaff',
            name='revoked_at',
            field=models.DateTimeField(blank=True, help_text='When the assignment was revoked', null=True),
        ),
        migrations.AlterField(
            model_name='eventstaff',
            name='user',
            field=models.ForeignKey(blank=True, help_text='Staff member assigned to this event (null until accepted)', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='event_staff_assignments', to=settings.AUTH_USER_MODEL),
        ),
        migrations.AlterField(
            model_name='eventstaff',
            name='assigned_by',
            field=models.ForeignKey(blank=True, help_text='Organizer or admin who sent the invite', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='staff_invites_sent', to=settings.AUTH_USER_MODEL),
        ),
        migrations.RenameField(
            model_name='eventstaff',
            old_name='assigned_by',
            new_name='invited_by',
        ),
        # Remove old unique constraint and add new one
        migrations.AlterUniqueTogether(
            name='eventstaff',
            unique_together=set(),
        ),
        migrations.AddConstraint(
            model_name='eventstaff',
            constraint=models.UniqueConstraint(
                condition=models.Q(('status__in', ['invited', 'active'])),
                fields=['event', 'email'],
                name='unique_non_revoked_invite_per_event'
            ),
        ),
        # Add indexes
        migrations.AddIndex(
            model_name='eventstaff',
            index=models.Index(fields=['event', 'user', 'status'], name='events_even_event_u_a1b2c3_idx'),
        ),
        migrations.AddIndex(
            model_name='eventstaff',
            index=models.Index(fields=['email', 'status'], name='events_even_email_s_d4e5f6_idx'),
        ),
        migrations.AddIndex(
            model_name='eventstaff',
            index=models.Index(fields=['invite_token_hash'], name='events_even_invite__g7h8i9_idx'),
        ),
        migrations.AddIndex(
            model_name='eventstaff',
            index=models.Index(fields=['user', 'status'], name='events_even_user_st_j0k1l2_idx'),
        ),
        # Add ScanLog model
        migrations.CreateModel(
            name='ScanLog',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('result', models.CharField(
                    choices=[
                        ('valid', 'Valid Check-In'),
                        ('duplicate', 'Duplicate Scan'),
                        ('invalid', 'Invalid Token'),
                        ('cancelled', 'Cancelled Booking'),
                        ('refunded', 'Refunded Booking'),
                        ('wrong_event', 'Wrong Event'),
                        ('outside_window', 'Outside Entry Window'),
                        ('not_assigned', 'Staff Not Assigned'),
                    ],
                    db_index=True,
                    help_text='Result of the scan attempt',
                    max_length=20
                )),
                ('gate', models.CharField(blank=True, help_text='Gate or entrance identifier (optional)', max_length=100)),
                ('scanned_at', models.DateTimeField(auto_now_add=True, db_index=True, help_text='When the ticket was scanned')),
                ('device_info', models.CharField(blank=True, help_text='Device or app identifier', max_length=255)),
                ('ip_address', models.GenericIPAddressField(blank=True, help_text='Client IP address', null=True)),
                ('metadata', models.JSONField(blank=True, default=dict, help_text='Additional context (e.g., error details)')),
                ('duplicate_of', models.ForeignKey(blank=True, help_text='If DUPLICATE, reference to the first scan', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='duplicate_scans', to='events.scanlog')),
                ('event', models.ForeignKey(help_text='Event where the scan occurred', on_delete=django.db.models.deletion.CASCADE, related_name='scan_logs', to='events.event')),
                ('staff_user', models.ForeignKey(blank=True, help_text='Staff member who performed the scan', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='scan_logs', to=settings.AUTH_USER_MODEL)),
                ('ticket', models.ForeignKey(blank=True, help_text='Ticket scanned (null if token was invalid)', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='scan_logs', to='bookings.ticket')),
            ],
            options={
                'verbose_name_plural': 'Scan logs',
                'ordering': ['-scanned_at'],
                'indexes': [
                    models.Index(fields=['event', 'scanned_at'], name='events_scan_event_s_m3n4o5_idx'),
                    models.Index(fields=['staff_user', 'scanned_at'], name='events_scan_staff_u_p6q7r8_idx'),
                    models.Index(fields=['ticket', 'result'], name='events_scan_ticket_r_s9t0u1_idx'),
                    models.Index(fields=['result', 'scanned_at'], name='events_scan_result__v2w3x4_idx'),
                ],
            },
        ),
    ]
