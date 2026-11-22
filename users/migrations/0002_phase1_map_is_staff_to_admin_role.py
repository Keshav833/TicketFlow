# Data migration: Map existing is_staff/is_superuser users to ADMIN role

from django.db import migrations
from django.contrib.auth import get_user_model

def map_is_staff_to_admin(apps, schema_editor):
    """
    Map existing is_staff or is_superuser users to ADMIN role.
    Preserves all Django admin access.
    """
    User = apps.get_model('users', 'User')
    
    # Update users who are staff or superuser
    admin_users = User.objects.filter(is_staff=True) | User.objects.filter(is_superuser=True)
    admin_users.update(role='admin')
    
    count = admin_users.count()
    print(f"\n✓ Mapped {count} existing is_staff/is_superuser users to ADMIN role\n")


def reverse_migration(apps, schema_editor):
    """
    Reverse: cannot safely undo this mapping as it would lose admin designations.
    """
    pass  # Do nothing on reverse


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(map_is_staff_to_admin, reverse_migration),
    ]
