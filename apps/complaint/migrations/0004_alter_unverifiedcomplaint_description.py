# Generated manually for public complaint simplification

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('complaint', '0003_unverifiedcomplaint'),
    ]

    operations = [
        migrations.AlterField(
            model_name='unverifiedcomplaint',
            name='description',
            field=models.TextField(blank=True),
        ),
    ]
