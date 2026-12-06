
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('bookings', '0003_registration_unique_constraint_and_user_index'),
    ]

    operations = [
        migrations.AddField(
            model_name='eventregistration',
            name='reminder_sent_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
