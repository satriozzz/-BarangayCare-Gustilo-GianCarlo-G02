from django.core.validators import FileExtensionValidator
from django.db import models


class HealthCenterSettings(models.Model):
    """The single set of branding and location details for this installation."""

    name = models.CharField(max_length=150, default='Barangay Health Center')
    barangay = models.CharField(max_length=100, default='Your Barangay')
    municipality = models.CharField(max_length=100, default='Your Municipality/City')
    province = models.CharField(max_length=100, default='Your Province')
    logo = models.ImageField(
        upload_to='health_center/',
        blank=True,
        validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp'])],
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'health center settings'
        verbose_name_plural = 'health center settings'

    def save(self, *args, **kwargs):
        # A fixed primary key keeps this as system-wide settings, not a tenant list.
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def get_solo(cls):
        settings = cls.objects.filter(pk=1).first()
        return settings or cls(pk=1)

    @property
    def full_location(self):
        return ', '.join((self.barangay, self.municipality, self.province))

    def __str__(self):
        return self.name
