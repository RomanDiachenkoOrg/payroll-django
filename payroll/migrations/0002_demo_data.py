from django.db import migrations


def load(apps, schema_editor):
    from payroll.seed import load_demo_data

    load_demo_data(apps)


class Migration(migrations.Migration):
    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("accounts", "0001_initial"),
        ("audit", "0001_initial"),
        ("hr", "0001_initial"),
        ("timesheets", "0001_initial"),
        ("payroll", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(load, migrations.RunPython.noop),
    ]
