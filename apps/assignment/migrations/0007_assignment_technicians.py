from django.conf import settings
from django.db import migrations, models


def copy_primary_technician_to_team(apps, schema_editor):
    Assignment = apps.get_model('assignment', 'Assignment')
    for assignment in Assignment.objects.exclude(technician__isnull=True):
        assignment.technicians.add(assignment.technician_id)


def reverse_copy_primary_technician_to_team(apps, schema_editor):
    Assignment = apps.get_model('assignment', 'Assignment')
    for assignment in Assignment.objects.all():
        first_technician = assignment.technicians.first()
        assignment.technician_id = first_technician.id if first_technician else None
        assignment.save(update_fields=['technician'])


class Migration(migrations.Migration):

    dependencies = [
        ('assignment', '0006_alter_assignmentprogress_options'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='assignment',
            name='technicians',
            field=models.ManyToManyField(
                blank=True,
                related_name='assignment_teams',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.RunPython(
            copy_primary_technician_to_team,
            reverse_copy_primary_technician_to_team,
        ),
    ]
