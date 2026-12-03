import django.db.models.deletion
from django.db import migrations, models
from django.db.models import Q


DEFAULT_SPACE_NAME = "Default Space"


def backfill_spaces_and_sessions(apps, schema_editor):
    database = schema_editor.connection.alias
    Venue = apps.get_model("events", "Venue")
    VenueSpace = apps.get_model("events", "VenueSpace")
    Seat = apps.get_model("events", "Seat")
    Event = apps.get_model("events", "Event")
    EventSession = apps.get_model("events", "EventSession")

    for venue in Venue.objects.using(database).order_by("pk").iterator():
        capacity = Seat.objects.using(database).filter(
            venue_id=venue.pk,
        ).count()
        space = VenueSpace.objects.using(database).create(
            venue_id=venue.pk,
            name=DEFAULT_SPACE_NAME,
            capacity=capacity,
            is_active=True,
        )
        Seat.objects.using(database).filter(
            venue_id=venue.pk,
        ).update(space_id=space.pk)

        events = Event.objects.using(database).filter(
            venue_id=venue.pk,
        ).order_by("starts_at", "pk")
        latest_end = None
        for event in events.iterator():
            if latest_end is not None and event.starts_at < latest_end:
                raise RuntimeError(
                    "Cannot backfill overlapping legacy events into one venue "
                    f"space (venue_id={venue.pk}, event_id={event.pk})."
                )
            latest_end = max(latest_end, event.ends_at) if latest_end else event.ends_at

            EventSession.objects.using(database).create(
                event_id=event.pk,
                space_id=space.pk,
                starts_at=event.starts_at,
                ends_at=event.ends_at,
                status="scheduled",
                seating_mode="reserved",
            )


class Migration(migrations.Migration):

    dependencies = [
        ("events", "0008_scanlog_event_optional"),
    ]

    operations = [
        migrations.CreateModel(
            name="VenueSpace",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("name", models.CharField(max_length=200)),
                ("capacity", models.PositiveIntegerField()),
                ("is_active", models.BooleanField(default=True)),
                (
                    "venue",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="spaces",
                        to="events.venue",
                    ),
                ),
            ],
            options={
                "ordering": ["venue_id", "name"],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("venue", "name"),
                        name="unique_venue_space_name",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="EventSession",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "starts_at",
                    models.DateTimeField(
                        help_text="Timezone-aware session start; stored in UTC.",
                    ),
                ),
                (
                    "ends_at",
                    models.DateTimeField(
                        help_text="Timezone-aware session end; stored in UTC.",
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("scheduled", "Scheduled"),
                            ("on_sale", "On Sale"),
                            ("sold_out", "Sold Out"),
                            ("cancelled", "Cancelled"),
                            ("completed", "Completed"),
                        ],
                        db_index=True,
                        default="scheduled",
                        max_length=20,
                    ),
                ),
                (
                    "seating_mode",
                    models.CharField(
                        choices=[
                            ("reserved", "Reserved Seating"),
                            ("general_admission", "General Admission"),
                        ],
                        default="reserved",
                        max_length=20,
                    ),
                ),
                (
                    "event",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="sessions",
                        to="events.event",
                    ),
                ),
                (
                    "space",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="sessions",
                        to="events.venuespace",
                    ),
                ),
            ],
            options={
                "ordering": ["starts_at", "id"],
                "indexes": [
                    models.Index(
                        fields=["event", "starts_at"],
                        name="event_session_event_start_idx",
                    ),
                    models.Index(
                        fields=["space", "starts_at"],
                        name="event_session_space_start_idx",
                    ),
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=Q(ends_at__gt=models.F("starts_at")),
                        name="event_session_end_after_start",
                    ),
                ],
            },
        ),
        migrations.AddField(
            model_name="seat",
            name="space",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="seats",
                to="events.venuespace",
            ),
        ),
        migrations.AlterField(
            model_name="event",
            name="venue",
            field=models.ForeignKey(
                help_text=(
                    "Deprecated; use EventSession.space for scheduled showings."
                ),
                on_delete=django.db.models.deletion.PROTECT,
                related_name="events",
                to="events.venue",
            ),
        ),
        migrations.AlterField(
            model_name="event",
            name="starts_at",
            field=models.DateTimeField(
                help_text="Deprecated; use EventSession.starts_at for scheduled showings.",
            ),
        ),
        migrations.AlterField(
            model_name="event",
            name="ends_at",
            field=models.DateTimeField(
                help_text="Deprecated; use EventSession.ends_at for scheduled showings.",
            ),
        ),
        migrations.RunPython(
            backfill_spaces_and_sessions,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
