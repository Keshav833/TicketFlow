from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("events", "0007_event_status"),
    ]

    operations = [
        migrations.AlterField(
            model_name="scanlog",
            name="event",
            field=models.ForeignKey(
                blank=True,
                help_text="Event where the scan occurred, when known",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="scan_logs",
                to="events.event",
            ),
        ),
    ]
