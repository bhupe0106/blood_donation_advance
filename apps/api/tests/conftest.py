"""Shared fixtures for the LifeLink AI API test suite."""
from __future__ import annotations

import uuid
from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from common.signals import ROLES
from modules.accounts.models import Role, UserRole
from modules.donors.models import DonorConsent, DonorProfile
from modules.facilities.models import Facility, FacilityStaff

User = get_user_model()

TEST_PASSWORD = "Str0ng-Test-Pass!2026"


@pytest.fixture(autouse=True)
def seeded_roles(db):
    for slug, name, description, privileged in ROLES:
        Role.objects.update_or_create(
            slug=slug, defaults={"name": name, "description": description, "is_privileged": privileged}
        )
    return Role


@pytest.fixture
def user_factory(db):
    counter = {"n": 0}

    def make(role: str = "donor", *, email: str | None = None, verified: bool = True, phone: str | None = None, **extra):
        counter["n"] += 1
        email = email or f"{role}{counter['n']}@example.test"
        user = User.objects.create_user(
            email=email,
            password=TEST_PASSWORD,
            full_name=extra.pop("full_name", f"Test {role.replace('_', ' ').title()}"),
            phone=phone if phone is not None else f"+9198{counter['n']:08d}",
            is_email_verified=verified,
            is_phone_verified=verified,
            **extra,
        )
        UserRole.objects.get_or_create(user=user, role=Role.objects.get(slug=role))
        return user

    return make


@pytest.fixture
def facility_factory(db):
    admin = None

    def make(
        *,
        facility_type: str = "hospital",
        verified: bool = True,
        city: str = "Chennai",
        latitude: str = "13.0604",
        longitude: str = "80.2496",
        **extra,
    ):
        nonlocal admin
        if admin is None:
            admin, _ = User.objects.get_or_create(
                email="facility-admin@example.test",
                defaults={
                    "full_name": "Facility Admin",
                    "is_email_verified": True,
                    "is_phone_verified": True,
                },
            )
            admin.set_unusable_password()
            admin.save()
        suffix = uuid.uuid4().hex[:8]
        defaults = {
            "name": extra.pop("name", f"Test Facility {suffix}"),
            "facility_type": facility_type,
            "address_line": "1 Test Road",
            "city": city,
            "state": "Tamil Nadu",
            "pincode": "600001",
            "latitude": latitude,
            "longitude": longitude,
            "phone": "+914400000000",
            "email": f"facility-{suffix}@example.test",
            "verification_status": Facility.VerificationStatus.VERIFIED if verified else Facility.VerificationStatus.PENDING,
            "verified_at": timezone.now() if verified else None,
            "verified_by": admin if verified else None,
            "created_by": admin,
            "operating_hours": "09:00-17:00",
        }
        defaults.update(extra)
        return Facility.objects.create(registration_number=f"REG-{suffix}", **defaults)

    return make


@pytest.fixture
def staff(user_factory):
    def make(facility, role: str = "hospital_staff", *, staff_role: str = "manager", user=None):
        user = user or user_factory(role)
        FacilityStaff.objects.create(facility=facility, user=user, staff_role=staff_role)
        return user

    return make


@pytest.fixture
def donor_factory(user_factory):
    def make(
        *,
        blood_group: str = "O+",
        city: str = "Chennai",
        latitude: str = "13.0500",
        longitude: str = "80.2400",
        available: bool = True,
        consent: bool = True,
        last_donation_date: date | None = None,
        user=None,
        **extra,
    ):
        user = user or user_factory("donor")
        profile = DonorProfile.objects.create(
            user=user,
            display_name=user.full_name.split()[0],
            date_of_birth=date(1995, 1, 1),
            blood_group=blood_group,
            city=city,
            state="Tamil Nadu",
            pincode="600004",
            latitude=latitude,
            longitude=longitude,
            donation_radius_km=extra.pop("donation_radius_km", 30),
            is_available=available,
            matching_consent=consent,
            contact_sharing_consent=True,
            verification_status=DonorProfile.VerificationStatus.VERIFIED,
            last_donation_date=last_donation_date,
            **extra,
        )
        for consent_type in ("data_processing", "matching", "contact_sharing"):
            DonorConsent.objects.create(
                profile=profile,
                consent_type=consent_type,
                granted=True,
                granted_at=timezone.now(),
                version="1.0",
            )
        return profile

    return make


@pytest.fixture
def api_client():
    return APIClient()


def login(client: APIClient, user, password: str = TEST_PASSWORD):
    response = client.post("/api/v1/auth/login/", {"email": user.email, "password": password}, format="json")
    if response.status_code == 200:
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    return response


@pytest.fixture
def authed_client(api_client):
    def make(user, password: str = TEST_PASSWORD):
        response = login(api_client, user, password)
        assert response.status_code == 200, response.data
        return api_client

    return make


@pytest.fixture
def request_payload(facility):
    def make(**overrides):
        payload = {
            "facility": str(facility.id),
            "patient_reference": "REF-TEST-1001",
            "component": "rbc",
            "blood_group": "O+",
            "units_required": 2,
            "required_by": (timezone.now() + timedelta(days=1)).isoformat(),
            "urgency": "urgent",
            "description": "Test request. No patient identifiers.",
            "save_as_draft": False,
        }
        payload.update(overrides)
        return payload

    return make


@pytest.fixture
def facility(facility_factory):
    return facility_factory()
