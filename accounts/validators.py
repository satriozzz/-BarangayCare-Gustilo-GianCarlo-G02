from django.core.exceptions import ValidationError


MAX_PROFILE_PICTURE_SIZE = 2 * 1024 * 1024


def validate_profile_picture_size(image):
    if image.size > MAX_PROFILE_PICTURE_SIZE:
        raise ValidationError('Profile pictures must be 2 MB or smaller.')
