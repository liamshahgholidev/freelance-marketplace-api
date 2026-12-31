from decimal import Decimal

from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from .models import CustomUser, Project, Proposal


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class MarketplaceAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = CustomUser.objects.create_user(
            username="owner", email="owner@example.invalid", password="Sample-pass-42!", user_type="client"
        )
        cls.other_client = CustomUser.objects.create_user(
            username="client2", password="Sample-pass-42!", user_type="client"
        )
        cls.worker = CustomUser.objects.create_user(
            username="worker", password="Sample-pass-42!", user_type="freelancer"
        )
        cls.worker2 = CustomUser.objects.create_user(
            username="worker2", password="Sample-pass-42!", user_type="freelancer"
        )
        cls.project = Project.objects.create(title="Example API", description="Synthetic description", client=cls.owner)

    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def create_proposal(self, worker=None, **kwargs):
        return Proposal.objects.create(
            project=self.project, freelancer=worker or self.worker,
            message="Synthetic proposal", proposed_price=Decimal("50.00"), **kwargs,
        )

    def decision(self, proposal, state):
        return self.client.post(
            reverse("update_proposal_status", args=[proposal.pk]), {"status": state}, format="json"
        )

    def submit(self, price="10.00", **extra):
        return self.client.post(
            reverse("create_proposal"),
            {"project": self.project.pk, "message": "Example", "proposed_price": price, **extra},
            format="json",
        )

    def test_signup_hashes_password_and_never_returns_it(self):
        response = self.client.post(reverse("signup"), {
            "username": "new_user", "email": "user@example.invalid",
            "password": "Sample-pass-42!", "user_type": "client",
            "is_staff": True, "is_superuser": True,
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("password", response.json())
        user = CustomUser.objects.get(username="new_user")
        self.assertTrue(user.check_password("Sample-pass-42!"))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_invalid_signup_role_and_weak_password_rejected(self):
        response = self.client.post(reverse("signup"), {
            "username": "unprivileged", "email": "u@example.invalid",
            "password": "Sample-pass-42!", "user_type": "admin",
        }, format="json")
        self.assertEqual(response.status_code, 400)
        response = self.client.post(reverse("signup"), {
            "username": "unprivileged", "email": "u@example.invalid",
            "password": "123", "user_type": "client",
        }, format="json")
        self.assertEqual(response.status_code, 400)

    def test_jwt_authentication_and_refresh(self):
        r = self.client.post(reverse("token_obtain_pair"), {
            "username": "owner", "password": "Sample-pass-42!"
        }, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.json())
        self.assertIn("refresh", r.json())
        refresh = self.client.post(reverse("token_refresh"), {"refresh": r.json()["refresh"]}, format="json")
        self.assertEqual(refresh.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer " + refresh.json()["access"])
        self.assertEqual(self.client.post(reverse("create_project"), {
            "title": "JWT example", "description": "Example"
        }, format="json").status_code, 201)

    def test_public_project_list(self):
        r = self.client.get(reverse("project_list"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["count"], 1)

    def test_anonymous_write_denied(self):
        self.assertEqual(self.client.post(reverse("create_project"), {}, format="json").status_code, 401)
        self.assertEqual(self.submit().status_code, 401)

    def test_freelancer_cannot_create_project(self):
        self.auth(self.worker)
        self.assertEqual(self.client.post(reverse("create_project"), {
            "title": "Disallowed", "description": "Example"
        }, format="json").status_code, 403)

    def test_project_client_cannot_be_spoofed(self):
        self.auth(self.owner)
        r = self.client.post(reverse("create_project"), {
            "title": "Allowed", "description": "Example", "client": self.other_client.pk
        }, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Project.objects.get(pk=r.json()["id"]).client_id, self.owner.pk)

    def test_client_cannot_submit_proposal(self):
        self.auth(self.owner)
        self.assertEqual(self.submit().status_code, 403)

    def test_proposal_price_validation_and_ownership(self):
        self.auth(self.worker)
        self.assertEqual(self.submit(price="0.00").status_code, 400)
        self.assertEqual(self.submit(price="-1.00").status_code, 400)
        r = self.submit(status="accepted", freelancer=self.worker2.pk)
        self.assertEqual(r.status_code, 201)
        saved = Proposal.objects.get(pk=r.json()["id"])
        self.assertEqual(saved.freelancer_id, self.worker.pk)
        self.assertEqual(saved.status, "pending")

    def test_duplicate_proposal_conflict(self):
        self.auth(self.worker)
        self.assertEqual(self.submit().status_code, 201)
        self.assertEqual(self.submit().status_code, 409)

    def test_nonowner_cannot_read_or_decide_proposals(self):
        p = self.create_proposal()
        url = reverse("project_proposals", args=[self.project.pk])
        self.auth(self.other_client)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.decision(p, "accepted").status_code, 403)
        self.auth(self.worker)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.decision(p, "accepted").status_code, 403)

    def test_owner_list_and_missing_project(self):
        self.create_proposal()
        self.auth(self.owner)
        r = self.client.get(reverse("project_proposals", args=[self.project.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["count"], 1)
        self.assertEqual(self.client.get(reverse("project_proposals", args=[99999])).status_code, 404)

    def test_acceptance_closes_project_and_rejects_other_pending_proposals(self):
        first = self.create_proposal()
        second = self.create_proposal(self.worker2)
        self.auth(self.owner)
        self.assertEqual(self.decision(first, "accepted").status_code, 200)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(first.status, "accepted")
        self.assertEqual(second.status, "rejected")
        self.assertEqual(self.decision(second, "accepted").status_code, 409)
        self.assertEqual(self.decision(first, "rejected").status_code, 409)
        self.auth(self.worker2)
        self.assertEqual(self.submit().status_code, 409)

    def test_invalid_decision_and_missing_proposal(self):
        p = self.create_proposal()
        self.auth(self.owner)
        self.assertEqual(self.decision(p, "pending").status_code, 400)
        self.assertEqual(self.client.post(reverse("update_proposal_status", args=[99999]),
                                          {"status": "accepted"}, format="json").status_code, 404)

    def test_database_constraints_enforce_positive_price_and_uniqueness(self):
        first = self.create_proposal(status="accepted")
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_proposal()
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_proposal(self.worker2, status="accepted")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Proposal.objects.create(project=self.project, freelancer=self.worker2,
                                    message="Invalid", proposed_price=Decimal("0.00"))
        self.assertEqual(Proposal.objects.get(pk=first.pk).status, "accepted")

    def test_swagger_documentation(self):
        self.assertEqual(self.client.get(reverse("schema-swagger-ui")).status_code, 200)
        self.assertEqual(self.client.get(reverse("schema-redoc")).status_code, 200)

    def test_rejecting_proposal_does_not_close_project(self):
        proposal = self.create_proposal()
        self.auth(self.owner)
        self.assertEqual(self.decision(proposal, "rejected").status_code, 200)
        self.assertEqual(self.decision(proposal, "accepted").status_code, 409)
        self.auth(self.worker2)
        self.assertEqual(self.submit().status_code, 201)

    def test_signup_throttle(self):
        for attempt in range(10):
            response = self.client.post(reverse("signup"), {}, format="json")
            self.assertEqual(response.status_code, 400, attempt)
        self.assertEqual(self.client.post(reverse("signup"), {}, format="json").status_code, 429)
