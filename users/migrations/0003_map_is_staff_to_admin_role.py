# Data migration: map existing is_staff users to ADMIN role

from django.db import migrations


def map_is_staff_to_admin(apps, schema_editor):
    """
    Map existing Django is_staff/is_superuser flags to new role field.
    - Superusers → ADMIN
    - Staff users → ADMIN (preserves access)
    - Everyone else → CUSTOMER (default)
    """
    User = apps.get_model('users', 'User')
    
    # Superusers first
    User.objects.filter(is_superuser=True).update(role='admin')
    
    # Then staff (non-superuser staff also get admin to preserve access during transition)
    User.objects.filter(is_staff=True, is_superuser=False).update(role='admin')
    
    # Everyone else stays CUSTOMER (which is the default)


def reverse_role_mapping(apps, schema_editor):
    """Reverse: set all ADMIN role users back to is_staff"""
    User = apps.get_model('users', 'User')
    
    admin_users = User.objects.filter(role='admin')
    for user in admin_users:
        if user.is_superuser:
            continue  # Leave superusers alone
        user.is_staff = True
        user.save(update_fields=['is_staff'])


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0002_user_role'),
    ]

    operations = [
        migrations.RunPython(map_is_staff_to_admin, reverse_role_mapping),
    ]
