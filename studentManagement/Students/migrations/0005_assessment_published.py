from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("Students", "0004_student_profile_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="assessment",
            name="published",
            field=models.BooleanField(db_index=True, default=True),
        ),
        migrations.AddField(
            model_name="assessment",
            name="published_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
