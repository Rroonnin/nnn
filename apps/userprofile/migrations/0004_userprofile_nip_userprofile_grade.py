from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('userprofile', '0003_userprofile_title'),
    ]

    operations = [
        migrations.AddField(
            model_name='userprofile',
            name='nip',
            field=models.CharField(blank=True, max_length=50, null=True),
        ),
        migrations.AddField(
            model_name='userprofile',
            name='grade',
            field=models.CharField(blank=True, max_length=100, null=True),
        ),
    ]
