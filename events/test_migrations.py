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
