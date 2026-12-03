from datetime import timedelta

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.utils import timezone


class EventStatusMigrationTests(TransactionTestCase):
    migrate_from = [('events', '0006_alter_eventstaff_options_and_more')]
    migrate_to = [('events', '0007_event_status')]

    def setUp(self):
        super().setUp()

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old_apps = executor.loader.project_state(self.migrate_from).apps
        Venue = old_apps.get_model('events', 'Venue')
        Event = old_apps.get_model('events', 'Event')

        venue = Venue.objects.create(
            name='Migration Venue',
            address='Migration Address',
            city='Migration City',
        )
        starts_at = timezone.now()
        event = Event.objects.create(
            name='Existing Event',
            venue=venue,
            starts_at=starts_at,
            ends_at=starts_at + timedelta(hours=2),
        )
        self.event_id = event.pk
        self.event_name = event.name

        MigrationExecutor(connection).migrate(self.migrate_to)

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def test_existing_events_backfill_and_migration_is_reversible(self):
        executor = MigrationExecutor(connection)
        current_apps = executor.loader.project_state(self.migrate_to).apps
        Event = current_apps.get_model('events', 'Event')

        event = Event.objects.get(pk=self.event_id)
        self.assertEqual(event.status, 'published')
        self.assertEqual(event.name, self.event_name)

        executor.migrate(self.migrate_from)
        old_apps = MigrationExecutor(connection).loader.project_state(
            self.migrate_from
        ).apps
        OldEvent = old_apps.get_model('events', 'Event')
        self.assertEqual(
            OldEvent.objects.get(pk=self.event_id).name,
            self.event_name,
        )

        MigrationExecutor(connection).migrate(self.migrate_to)
        remigrated_apps = MigrationExecutor(connection).loader.project_state(
            self.migrate_to
        ).apps
        RemigratedEvent = remigrated_apps.get_model('events', 'Event')
        self.assertEqual(
            RemigratedEvent.objects.get(pk=self.event_id).status,
            'published',
        )


class EventSessionsMigrationTests(TransactionTestCase):
    migrate_from = [('events', '0008_scanlog_event_optional')]
    migrate_to = [('events', '0009_venue_spaces_and_sessions')]

    def setUp(self):
        super().setUp()

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old_apps = executor.loader.project_state(self.migrate_from).apps
        Venue = old_apps.get_model('events', 'Venue')
        Seat = old_apps.get_model('events', 'Seat')
        Event = old_apps.get_model('events', 'Event')

        venue = Venue.objects.create(
            name='Session Migration Venue',
            address='Migration Address',
            city='Migration City',
        )
        seats = [
            Seat.objects.create(venue=venue, row='A', number=number)
            for number in range(1, 4)
        ]
        starts_at = timezone.now() + timedelta(days=1)
        first_event = Event.objects.create(
            name='Existing Session Event One',
            venue=venue,
            status='published',
            starts_at=starts_at,
            ends_at=starts_at + timedelta(hours=2),
        )
        second_event = Event.objects.create(
            name='Existing Session Event Two',
            venue=venue,
            status='published',
            starts_at=starts_at + timedelta(days=1),
            ends_at=starts_at + timedelta(days=1, hours=2),
        )
        self.venue_id = venue.pk
        self.event_ids = [first_event.pk, second_event.pk]
        self.event_times = {
            first_event.pk: (first_event.starts_at, first_event.ends_at),
            second_event.pk: (second_event.starts_at, second_event.ends_at),
        }
        self.seat_ids = [seat.pk for seat in seats]

        MigrationExecutor(connection).migrate(self.migrate_to)

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def test_backfill_reverse_and_forward_preserve_legacy_records(self):
        executor = MigrationExecutor(connection)
        current_apps = executor.loader.project_state(self.migrate_to).apps
        VenueSpace = current_apps.get_model('events', 'VenueSpace')
        Seat = current_apps.get_model('events', 'Seat')
        Event = current_apps.get_model('events', 'Event')
        EventSession = current_apps.get_model('events', 'EventSession')

        spaces = VenueSpace.objects.filter(venue_id=self.venue_id)
        self.assertEqual(spaces.count(), 1)
        space = spaces.get()
        self.assertEqual(space.name, 'Default Space')
        self.assertEqual(space.capacity, len(self.seat_ids))
        self.assertEqual(
            set(
                Seat.objects.filter(pk__in=self.seat_ids).values_list(
                    'space_id',
                    flat=True,
                )
            ),
            {space.pk},
        )
        self.assertEqual(
            EventSession.objects.filter(event_id__in=self.event_ids).count(),
            len(self.event_ids),
        )
        for event_id in self.event_ids:
            event = Event.objects.get(pk=event_id)
            session = EventSession.objects.get(event_id=event_id)
            self.assertEqual((event.starts_at, event.ends_at), self.event_times[event_id])
            self.assertEqual((session.starts_at, session.ends_at), self.event_times[event_id])
            self.assertEqual(session.space_id, space.pk)
            self.assertEqual(session.status, 'scheduled')
            self.assertEqual(session.seating_mode, 'reserved')

        executor.migrate(self.migrate_from)
        reversed_apps = MigrationExecutor(connection).loader.project_state(
            self.migrate_from
        ).apps
        ReversedEvent = reversed_apps.get_model('events', 'Event')
        ReversedSeat = reversed_apps.get_model('events', 'Seat')
        self.assertEqual(
            ReversedEvent.objects.filter(pk__in=self.event_ids).count(),
            len(self.event_ids),
        )
        self.assertEqual(
            ReversedSeat.objects.filter(pk__in=self.seat_ids).count(),
            len(self.seat_ids),
        )
        self.assertEqual(
            ReversedEvent.objects.get(pk=self.event_ids[0]).name,
            'Existing Session Event One',
        )

        MigrationExecutor(connection).migrate(self.migrate_to)
        remigrated_apps = MigrationExecutor(connection).loader.project_state(
            self.migrate_to
        ).apps
        RemigratedSession = remigrated_apps.get_model('events', 'EventSession')
        self.assertEqual(
            RemigratedSession.objects.filter(event_id__in=self.event_ids).count(),
            len(self.event_ids),
        )
