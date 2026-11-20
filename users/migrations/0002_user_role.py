# Generated migration for adding role field

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='role',
            field=models.CharField(
                choices=[
                    ('admin', 'Administrator'),
                    ('organizer', 'Event Organizer'),
                    ('staff', 'Gate/Entry Staff'),
                    ('customer', 'Customer'),
                ],
                default='customer',
                help_text='Primary role for permission checks',
                max_length=20,
            ),
        ),
    ]
