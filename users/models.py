from django.db import models
from django.contrib.auth.models import AbstractUser

class User(AbstractUser):
    """Extended user model with role-based access control"""
    
    class Role(models.TextChoices):
        ADMIN = 'admin', 'Administrator'
        ORGANIZER = 'organizer', 'Event Organizer'
        STAFF = 'staff', 'Gate/Entry Staff'
        CUSTOMER = 'customer', 'Customer'
    
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CUSTOMER,
        help_text='Primary role for permission checks'
    )
    
    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"
