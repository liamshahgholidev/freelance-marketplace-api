from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from drf_yasg.utils import swagger_auto_schema
from rest_framework import exceptions, generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import CustomUser, Project, Proposal
from .serializers import SignupSerializer, ProjectSerializer, ProposalSerializer, ProposalDecisionSerializer


@method_decorator(name="post", decorator=swagger_auto_schema(security=[]))
class SignupView(generics.CreateAPIView):
    queryset = CustomUser.objects.all()
    serializer_class = SignupSerializer
    permission_classes = [permissions.AllowAny]
    throttle_scope = "signup"


@method_decorator(name="post", decorator=swagger_auto_schema(security=[]))
class LoginView(TokenObtainPairView):
    throttle_scope = "token"


@method_decorator(name="post", decorator=swagger_auto_schema(security=[]))
class RefreshView(TokenRefreshView):
    throttle_scope = "token"


class IsClientUser(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.user_type == "client")


class IsFreelancerUser(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.user_type == "freelancer")


class CreateProjectView(generics.CreateAPIView):
    queryset = Project.objects.all()
    serializer_class = ProjectSerializer
    permission_classes = [permissions.IsAuthenticated, IsClientUser]

    def perform_create(self, serializer):
        serializer.save(client=self.request.user)


@method_decorator(name="get", decorator=swagger_auto_schema(security=[]))
class ProjectListView(generics.ListAPIView):
    queryset = Project.objects.all().order_by("-created_at", "-id")
    serializer_class = ProjectSerializer
    permission_classes = [permissions.AllowAny]


class Conflict(exceptions.APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "The requested operation conflicts with the current project state."


class CreateProposalView(generics.CreateAPIView):
    queryset = Proposal.objects.all()
    serializer_class = ProposalSerializer
    permission_classes = [permissions.IsAuthenticated, IsFreelancerUser]

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                project = get_object_or_404(Project.objects.select_for_update(), pk=serializer.validated_data["project"].pk)
                if project.proposals.filter(status="accepted").exists():
                    raise Conflict("This project has already accepted a proposal.")
                if project.proposals.filter(freelancer=self.request.user).exists():
                    raise Conflict("You have already submitted a proposal for this project.")
                serializer.save(project=project, freelancer=self.request.user)
        except IntegrityError as exc:
            raise Conflict("A conflicting proposal already exists.") from exc


class ProjectProposalsView(generics.ListAPIView):
    serializer_class = ProposalSerializer
    permission_classes = [permissions.IsAuthenticated, IsClientUser]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Proposal.objects.none()
        project = get_object_or_404(Project, pk=self.kwargs["project_id"])
        if project.client_id != self.request.user.id:
            raise exceptions.PermissionDenied("Only the project owner may view proposals.")
        return project.proposals.order_by("-created_at", "-id")


class UpdateProposalStatusView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsClientUser]

    @swagger_auto_schema(request_body=ProposalDecisionSerializer, responses={200: ProposalSerializer})
    def post(self, request, proposal_id):
        decision = ProposalDecisionSerializer(data=request.data)
        decision.is_valid(raise_exception=True)
        new_status = decision.validated_data["status"]
        try:
            with transaction.atomic():
                target = get_object_or_404(Proposal, pk=proposal_id)
                project = get_object_or_404(Project.objects.select_for_update(), pk=target.project_id)
                if project.client_id != request.user.id:
                    raise exceptions.PermissionDenied("Only the project owner may change proposal status.")
                proposal = get_object_or_404(Proposal.objects.select_for_update(), pk=proposal_id, project=project)
                if proposal.status != "pending":
                    raise Conflict("Only pending proposals can be decided.")
                if project.proposals.filter(status="accepted").exists():
                    raise Conflict("The project already has an accepted proposal.")
                proposal.status = new_status
                proposal.save(update_fields=["status"])
                if new_status == "accepted":
                    project.proposals.filter(status="pending").exclude(pk=proposal.pk).update(status="rejected")
        except IntegrityError as exc:
            raise Conflict("The project already has an accepted proposal.") from exc
        return Response(ProposalSerializer(proposal).data, status=status.HTTP_200_OK)
