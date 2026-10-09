from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("Students", "0005_assessment_published"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="is_archived",
            field=models.BooleanField(db_index=True, default=False),
        ),
        migrations.AddField(
            model_name="user",
            name="archived_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="course",
            name="is_archived",
            field=models.BooleanField(db_index=True, default=False),
        ),
        migrations.AddField(
            model_name="course",
            name="archived_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddIndex(
            model_name="user",
            index=models.Index(fields=["is_archived", "role"], name="students_user_arch_role_idx"),
        ),
        migrations.AddIndex(
            model_name="course",
            index=models.Index(fields=["is_archived", "course_code"], name="students_course_arch_idx"),
        ),
    ]
