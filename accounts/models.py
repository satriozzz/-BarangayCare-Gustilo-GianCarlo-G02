from django.contrib.auth.models import AbstractUser
from django.core.validators import FileExtensionValidator
from django.db import models

from .validators import validate_profile_picture_size


class CustomUser(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = 'ADMIN', 'Admin'
        HEALTH_WORKER = 'HEALTH_WORKER', 'Health Worker'

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.HEALTH_WORKER
    )

    contact_number = models.CharField(max_length=15, blank=True, null=True)
    profile_picture = models.ImageField(
        upload_to='profile_pictures/',
        blank=True,
        max_length=255,
        validators=[
            FileExtensionValidator(['jpg', 'jpeg', 'png']),
            validate_profile_picture_size,
        ],
    )

    def __str__(self):
        return self.username
