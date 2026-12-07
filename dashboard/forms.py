from django import forms

from .models import HealthCenterSettings


class HealthCenterSettingsForm(forms.ModelForm):
    class Meta:
        model = HealthCenterSettings
        fields = ['name', 'barangay', 'municipality', 'province', 'logo']
        labels = {
            'name': 'Health Center Name',
            'barangay': 'Barangay',
            'municipality': 'Municipality/City',
            'province': 'Province',
            'logo': 'Health Center Logo',
        }
        widgets = {
            'logo': forms.ClearableFileInput(attrs={
                'accept': '.jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp',
            }),
        }
        help_texts = {
            'logo': 'Optional. Upload a JPG, JPEG, PNG, or WebP health center logo.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        logo = self.instance.logo if self.instance.pk else None
        self._original_logo = (logo.storage, logo.name) if logo else None

    def save(self, commit=True):
        old_logo = self._original_logo
        settings = super().save(commit=False)
        if commit:
            settings.save()
            self.save_m2m()
            if old_logo and old_logo[1] != settings.logo.name:
                old_logo[0].delete(old_logo[1])
        return settings
