# Generated migration for adding Organizer and EventStaff models

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('events', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='Organizer',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('organization_name', models.CharField(help_text='Name of the organization', max_length=255)),
                ('bio', models.TextField(blank=True, help_text='Short biography or description')),
                ('verified', models.BooleanField(default=False, help_text='Whether this organizer has been verified by admin')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('user', models.OneToOneField(help_text='User who is the organizer', on_delete=django.db.models.deletion.CASCADE, related_name='organizer_profile', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['organization_name'],
            },
        ),
        migrations.AddField(
            model_name='event',
            name='organizer',
            field=models.ForeignKey(blank=True, help_text='Organizer who created this event', null=True, on_delete=django.db.models.deletion.PROTECT, related_name='events', to='events.organizer'),
        ),
        migrations.CreateModel(
            name='EventStaff',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('role', models.CharField(choices=[('gate_staff', 'Gate/Entry Staff'), ('event_organizer', 'Event Organizer')], default='gate_staff', help_text='Role of this staff member at the event', max_length=20)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('assigned_by', models.ForeignKey(blank=True, help_text='Admin who made this assignment', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='staff_assignments_created', to=settings.AUTH_USER_MODEL)),
                ('event', models.ForeignKey(help_text='Event this staff is assigned to', on_delete=django.db.models.deletion.CASCADE, related_name='staff_assignments', to='events.event')),
                ('user', models.ForeignKey(help_text='Staff member assigned to this event', on_delete=django.db.models.deletion.CASCADE, related_name='event_staff_assignments', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['event', 'user'],
            },
        ),
        migrations.AddConstraint(
            model_name='eventstaff',
            constraint=models.UniqueConstraint(fields=['event', 'user'], name='unique_event_staff'),
        ),
        migrations.AddIndex(
            model_name='eventstaff',
            index=models.Index(fields=['event', 'user'], name='events_eventstaff_event_user_idx'),
        ),
        migrations.AddIndex(
            model_name='eventstaff',
            index=models.Index(fields=['user', 'role'], name='events_eventstaff_user_role_idx'),
        ),
    ]
