from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0001_initial"),
    ]
    operations = [
        migrations.AddConstraint(
            model_name="proposal",
            constraint=models.UniqueConstraint(fields=("project", "freelancer"), name="unique_proposal_per_freelancer"),
        ),
        migrations.AddConstraint(
            model_name="proposal",
            constraint=models.UniqueConstraint(condition=Q(status="accepted"), fields=("project",), name="one_accepted_proposal_per_project"),
        ),
        migrations.AddConstraint(
            model_name="proposal",
            constraint=models.CheckConstraint(condition=Q(proposed_price__gt=0), name="proposal_price_positive"),
        ),
    ]
