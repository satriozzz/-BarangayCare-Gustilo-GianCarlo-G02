from pathlib import Path

from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.core.validators import FileExtensionValidator
from django.db.models import Q

from .models import CustomUser
from .validators import validate_profile_picture_size


class ProfilePictureFormField(forms.ImageField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault('validators', [
            FileExtensionValidator(['jpg', 'jpeg', 'png']),
            validate_profile_picture_size,
        ])
        kwargs.setdefault(
            'widget',
            forms.ClearableFileInput(attrs={
                'accept': '.jpg,.jpeg,.png,image/jpeg,image/png',
                'data-profile-picture-input': 'true',
            })
        )
        super().__init__(*args, **kwargs)

    def to_python(self, data):
        image = super().to_python(data)
        if image is None:
            return None

        image_format = getattr(getattr(image, 'image', None), 'format', None)
        extension = Path(image.name).suffix.lower()
        allowed_extensions = {
            'JPEG': {'.jpg', '.jpeg'},
            'PNG': {'.png'},
        }

        if extension not in allowed_extensions.get(image_format, set()):
            raise forms.ValidationError(
                'Choose a valid JPG, JPEG, or PNG image.'
            )

        return image


class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(required=True, label='Email address')
    profile_picture = ProfilePictureFormField(required=False)

    role = forms.ChoiceField(
        choices=[('HEALTH_WORKER', 'Health Worker')],
        initial='HEALTH_WORKER',
        widget=forms.Select()
    )

    class Meta:
        model = CustomUser
        fields = [
            'email',
            'first_name',
            'last_name',
            'contact_number',
            'profile_picture',
            'role'
        ]

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if CustomUser.objects.filter(Q(email__iexact=email) | Q(username__iexact=email)).exists():
            raise forms.ValidationError('This email address is already registered.')
        return email

    def clean(self):
        cleaned_data = super().clean()
        if cleaned_data.get('email'):
            self.instance.username = cleaned_data['email']
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.username = user.email
        if commit:
            user.save()
            self.save_m2m()
        return user


class ProfileUpdateForm(forms.ModelForm):
    email = forms.EmailField(required=True, label='Email address')
    profile_picture = ProfilePictureFormField(required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # ModelForm validation updates the instance before save() is called,
        # so remember the stored file before the submitted value replaces it.
        picture = self.instance.profile_picture if self.instance.pk else None
        if picture:
            self._original_profile_picture = (picture.storage, picture.name)
        else:
            self._original_profile_picture = None

    class Meta:
        model = CustomUser
        fields = [
            'first_name',
            'last_name',
            'email',
            'contact_number',
            'profile_picture',
        ]

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if CustomUser.objects.filter(
            Q(email__iexact=email) | Q(username__iexact=email)
        ).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('This email is already being used.')
        return email

    def save(self, commit=True):
        old_picture = self._original_profile_picture
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.username = user.email
        if commit:
            user.save()
            self.save_m2m()

            if old_picture and old_picture[1] != user.profile_picture.name:
                old_picture[0].delete(old_picture[1])

        return user


class CustomAuthenticationForm(AuthenticationForm):
    username = forms.EmailField(
        label='Username',
        widget=forms.EmailInput(attrs={'placeholder': 'Enter your email'})
    )
