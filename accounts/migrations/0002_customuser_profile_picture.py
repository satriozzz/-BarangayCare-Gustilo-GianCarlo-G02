from django.core.validators import FileExtensionValidator
from django.db import migrations, models

import accounts.validators


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='customuser',
            name='profile_picture',
            field=models.ImageField(
                blank=True,
                max_length=255,
                upload_to='profile_pictures/',
                validators=[
                    FileExtensionValidator(['jpg', 'jpeg', 'png']),
                    accounts.validators.validate_profile_picture_size,
                ],
            ),
        ),
    ]
