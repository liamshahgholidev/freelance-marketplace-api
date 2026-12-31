from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q


class CustomUser(AbstractUser):
    USER_TYPE_CHOICES = (
        ("client", "Client"),
        ("freelancer", "Freelancer"),
    )
    user_type = models.CharField(max_length=20, choices=USER_TYPE_CHOICES)
    REQUIRED_FIELDS = ["email", "user_type"]


class Project(models.Model):
    title = models.CharField(max_length=255)
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    client = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="projects")


class Proposal(models.Model):
    STATUS_CHOICES = (
        ("pending", "Pending"),
        ("accepted", "Accepted"),
        ("rejected", "Rejected"),
    )
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="proposals")
    freelancer = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name="proposals")
    message = models.TextField()
    proposed_price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["project", "freelancer"], name="unique_proposal_per_freelancer"),
            models.UniqueConstraint(fields=["project"], condition=Q(status="accepted"), name="one_accepted_proposal_per_project"),
            models.CheckConstraint(condition=Q(proposed_price__gt=0), name="proposal_price_positive"),
        ]
