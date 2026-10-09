from django.db import migrations, models


VALID_OFFICES = {
    "Faculty Admin",
    "Registry",
    "Examinations",
    "Student Affairs",
    "IT Services",
    "Finance",
    "Library",
    "HOD Office",
    "Admissions",
    "Academic Support",
    "Residences",
    "Campus Control",
}


def map_unknown_offices(apps, schema_editor):
    Admin = apps.get_model("Students", "Admin")
    for row in Admin.objects.exclude(office_number=""):
        if row.office_number not in VALID_OFFICES:
            row.office_number = ""
            row.save(update_fields=["office_number"])


class Migration(migrations.Migration):

    dependencies = [
        ("Students", "0007_auditlog_assessment_delete"),
    ]

    operations = [
        migrations.AlterField(
            model_name="admin",
            name="office_number",
            field=models.CharField(
                blank=True,
                choices=[
                    ("Faculty Admin", "Faculty Admin"),
                    ("Registry", "Registry"),
                    ("Examinations", "Examinations"),
                    ("Student Affairs", "Student Affairs"),
                    ("IT Services", "IT Services"),
                    ("Finance", "Finance"),
                    ("Library", "Library"),
                    ("HOD Office", "HOD Office"),
                    ("Admissions", "Admissions"),
                    ("Academic Support", "Academic Support"),
                    ("Residences", "Residences"),
                    ("Campus Control", "Campus Control"),
                ],
                max_length=40,
            ),
        ),
        migrations.RunPython(map_unknown_offices, migrations.RunPython.noop),
    ]
