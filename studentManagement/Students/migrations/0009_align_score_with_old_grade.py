from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("Students", "0008_admin_office_choices"),
    ]

    operations = [
        migrations.RenameField(
            model_name="assessmentmark",
            old_name="percentage",
            new_name="score",
        ),
        migrations.RemoveIndex(
            model_name="assessmentmark",
            name="students_mark_percentage_idx",
        ),
        migrations.AddIndex(
            model_name="assessmentmark",
            index=models.Index(fields=["score"], name="students_mark_score_idx"),
        ),
    ]
