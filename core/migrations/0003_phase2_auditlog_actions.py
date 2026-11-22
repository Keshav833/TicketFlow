# Generated migration for Phase 2 audit log actions

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0002_auditlog'),
    ]

    operations = [
        migrations.AlterField(
            model_name='auditlog',
            name='action',
            field=models.CharField(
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
                    ('staff_invited', 'Staff Invited to Event'),
                    ('staff_accepted', 'Staff Accepted Invite'),
                    ('staff_revoked', 'Staff Access Revoked'),
                    ('application_submitted', 'Organizer Application Submitted'),
                    ('application_approved', 'Organizer Application Approved'),
                    ('application_rejected', 'Organizer Application Rejected'),
                    ('event_created', 'Event Created'),
                    ('event_updated', 'Event Updated'),
                    ('event_cancelled', 'Event Cancelled'),
                    ('event_published', 'Event Published'),
                ],
                db_index=True,
                help_text='Type of action performed',
                max_length=50,
            ),
        ),
        migrations.AlterField(
            model_name='auditlog',
            name='target_type',
            field=models.CharField(
                choices=[
                    ('ticket', 'Ticket'),
                    ('booking', 'Booking'),
                    ('refund', 'Refund'),
                    ('user', 'User'),
                    ('event', 'Event'),
                    ('event_staff', 'Event Staff'),
                    ('organizer_application', 'Organizer Application'),
                ],
                help_text='Type of object being acted upon',
                max_length=50,
            ),
        ),
    ]
