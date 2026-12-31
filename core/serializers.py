from decimal import Decimal

from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import CustomUser, Project, Proposal


class SignupSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    email = serializers.EmailField(required=True)

    class Meta:
        model = CustomUser
        fields = ["username", "email", "password", "user_type"]

    def validate(self, attrs):
        candidate = CustomUser(
            username=attrs["username"],
            email=attrs["email"],
            user_type=attrs["user_type"],
        )
        try:
            password_validation.validate_password(attrs["password"], candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs

    def create(self, validated_data):
        return CustomUser.objects.create_user(**validated_data)


class ProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = ["id", "title", "description", "created_at"]
        read_only_fields = ["id", "created_at"]


class ProposalSerializer(serializers.ModelSerializer):
    proposed_price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))

    class Meta:
        model = Proposal
        fields = ["id", "project", "message", "proposed_price", "status", "created_at"]
        read_only_fields = ["id", "status", "created_at"]


class ProposalDecisionSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["accepted", "rejected"])
