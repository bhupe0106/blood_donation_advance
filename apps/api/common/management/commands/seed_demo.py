"""Seed a clearly-labelled synthetic demonstration environment.

Idempotent: existing demo records are reused. Credentials are generated unless
``--password`` or ``DEMO_PASSWORD`` is supplied. Never run against production.
"""
from __future__ import annotations

import os
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

DEMO_DOMAIN = "demo.lifelink.local"


class Command(BaseCommand):
    help = "Create synthetic demo facilities, donors, requests, inventory, camps and knowledge articles."

    def add_arguments(self, parser):
        parser.add_argument("--password", default="")
        parser.add_argument("--skip-forecast", action="store_true")
        parser.add_argument("--force", action="store_true", help="Allow seeding when DEBUG is false (explicit opt-in).")

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force"]:
            raise CommandError("Refusing to seed demo data when DEBUG is false. Pass --force only in an isolated demo environment.")

        from modules.accounts.models import Role, User, UserRole
        from modules.ai_assistant.knowledge_seed import ARTICLES
        from modules.ai_assistant.models import KnowledgeArticle
        from modules.appointments.services import book_appointment
        from modules.blood_requests.models import BloodRequest, RequestEvent
        from modules.blood_requests.services import create_request, respond_invitation, verify_request
        from modules.donation_camps.models import CampRegistration, DonationCamp
        from modules.donors.models import DonationRecord, DonorConsent, DonorProfile
        from modules.facilities.models import Facility
        from modules.facilities.services import add_staff
        from modules.inventory.models import BloodUnit
        from modules.inventory.services import register_unit
        from modules.matching.services import invite_candidates, run_matching
        from common.signals import ROLES

        password = options["password"] or os.environ.get("DEMO_PASSWORD", "")
        generated = not bool(password)
        if generated:
            password = secrets.token_urlsafe(9)

        for slug, name, description, privileged in ROLES:
            Role.objects.update_or_create(
                slug=slug, defaults={"name": name, "description": description, "is_privileged": privileged}
            )

        def make_user(email: str, name: str, phone: str, role: str, *, verified: bool = True, staff: bool = False):
            user = User.objects.filter(email=email).first()
            if not user:
                user = User.objects.create_user(
                    email=email,
                    password=password,
                    full_name=name,
                    phone=phone,
                    is_email_verified=verified,
                    is_phone_verified=verified,
                    is_staff=staff,
                    is_superuser=role == "super_admin",
                )
            role_obj = Role.objects.get(slug=role)
            UserRole.objects.get_or_create(user=user, role=role_obj)
            return user

        admin = make_user(f"admin@{DEMO_DOMAIN}", "Platform Administrator", "+919000000001", "super_admin", staff=True)
        hospital_user = make_user(f"hospital@{DEMO_DOMAIN}", "Dr. Priya Raman", "+919000000002", "hospital_staff")
        bloodbank_user = make_user(f"bloodbank@{DEMO_DOMAIN}", "Suresh Nair", "+919000000003", "blood_bank_staff")
        patient = make_user(f"patient@{DEMO_DOMAIN}", "Ananya Krishnan", "+919000000004", "patient")
        volunteer = make_user(f"volunteer@{DEMO_DOMAIN}", "Vikram Raj", "+919000000005", "volunteer")
        donor_users = [
            make_user(f"donor{n}@{DEMO_DOMAIN}", name, f"+91900000010{n}", "donor")
            for n, name in enumerate(
                ["Arun Kumar", "Divya Subramani", "Karthik Raja", "Meena Lakshmi", "Rahul Verma", "Sneha Iyer"], start=1
            )
        ]

        def facility(reg: str, defaults: dict):
            obj, _ = Facility.objects.get_or_create(registration_number=reg, defaults=defaults)
            return obj

        marina = facility(
            "DEMO-HOSP-001",
            {
                "name": "Marina General Hospital (Demo)",
                "facility_type": "hospital",
                "description": "Synthetic demonstration hospital in Chennai.",
                "address_line": "12 Marina Road",
                "city": "Chennai",
                "state": "Tamil Nadu",
                "pincode": "600001",
                "latitude": 13.0604,
                "longitude": 80.2496,
                "phone": "+914400000001",
                "email": f"marina@{DEMO_DOMAIN}",
                "verification_status": "verified",
                "verified_at": timezone.now(),
                "verified_by": admin,
                "created_by": admin,
            },
        )
        coastal = facility(
            "DEMO-BB-002",
            {
                "name": "Coastal Blood Bank (Demo)",
                "facility_type": "blood_bank",
                "description": "Synthetic demonstration blood bank in Chennai.",
                "address_line": "45 Beach Road",
                "city": "Chennai",
                "state": "Tamil Nadu",
                "pincode": "600002",
                "latitude": 13.0827,
                "longitude": 80.2707,
                "phone": "+914400000002",
                "email": f"coastal@{DEMO_DOMAIN}",
                "verification_status": "verified",
                "verified_at": timezone.now(),
                "verified_by": admin,
                "created_by": admin,
            },
        )
        kaveri = facility(
            "DEMO-HOSP-003",
            {
                "name": "Kaveri Medical Centre (Demo)",
                "facility_type": "hospital",
                "description": "Synthetic demonstration hospital in Coimbatore.",
                "address_line": "8 Kaveri Street",
                "city": "Coimbatore",
                "state": "Tamil Nadu",
                "pincode": "641001",
                "latitude": 11.0168,
                "longitude": 76.9558,
                "phone": "+914220000003",
                "email": f"kaveri@{DEMO_DOMAIN}",
                "verification_status": "verified",
                "verified_at": timezone.now(),
                "verified_by": admin,
                "created_by": admin,
            },
        )
        facility(
            "DEMO-HOSP-004",
            {
                "name": "Nilgiri Care Hospital (Demo — pending)",
                "facility_type": "hospital",
                "address_line": "1 Hill Road",
                "city": "Ooty",
                "state": "Tamil Nadu",
                "pincode": "643001",
                "latitude": 11.4102,
                "longitude": 76.6950,
                "phone": "+914230000004",
                "email": f"nilgiri@{DEMO_DOMAIN}",
                "verification_status": "pending",
                "created_by": admin,
            },
        )

        add_staff(facility=marina, actor=admin, user=hospital_user, staff_role="manager")
        add_staff(facility=coastal, actor=admin, user=bloodbank_user, staff_role="technician")
        add_staff(facility=kaveri, actor=admin, user=volunteer, staff_role="volunteer_lead")
        if not volunteer.has_role("volunteer"):
            volunteer.roles.add(Role.objects.get(slug="volunteer"))

        donor_specs = [
            (0, "O-", "1994-04-12", 13.0500, 80.2400, "Chennai", "600004", 200, True),
            (1, "A+", "1998-09-21", 13.0700, 80.2700, "Chennai", "600028", 120, True),
            (2, "B+", "1990-01-15", 13.0200, 80.2200, "Chennai", "600041", None, True),
            (3, "AB+", "1996-06-30", 13.0900, 80.3000, "Chennai", "600090", None, False),
            (4, "O+", "1992-11-05", 13.1100, 80.2600, "Chennai", "600058", None, True),
            (5, "A-", "1999-03-18", 12.9800, 80.1800, "Chennai", "600032", 100, True),
        ]
        profiles = []
        for index, group, dob, lat, lng, city, pincode, last_days, available in donor_specs:
            user = donor_users[index]
            profile, created = DonorProfile.objects.get_or_create(
                user=user,
                defaults={
                    "display_name": user.full_name.split()[0],
                    "date_of_birth": dob,
                    "blood_group": group,
                    "gender": "prefer_not_to_say",
                    "address_line": "Demo address",
                    "city": city,
                    "state": "Tamil Nadu",
                    "pincode": pincode,
                    "latitude": lat,
                    "longitude": lng,
                    "donation_radius_km": 30,
                    "is_available": available,
                    "matching_consent": True,
                    "contact_sharing_consent": True,
                    "verification_status": "verified",
                    "last_donation_date": (timezone.localdate() - timedelta(days=last_days)) if last_days else None,
                    "total_donations": 3 if last_days else 0,
                },
            )
            if created:
                for consent_type in ("data_processing", "matching", "contact_sharing"):
                    DonorConsent.objects.create(
                        profile=profile,
                        consent_type=consent_type,
                        granted=True,
                        granted_at=timezone.now(),
                        version="1.0",
                    )
            profiles.append(profile)

        # Demo donation history for one donor.
        if not DonationRecord.objects.filter(profile=profiles[2]).exists():
            DonationRecord.objects.create(
                profile=profiles[2],
                facility=marina,
                component="whole_blood",
                units=1,
                donated_at=timezone.localdate() - timedelta(days=100),
                status=DonationRecord.Status.VERIFIED,
                created_by=hospital_user,
            )

        # Inventory (only when empty) — created through the real service.
        if not BloodUnit.objects.filter(facility=coastal).exists():
            for i, (group, component, offset) in enumerate(
                [
                    ("O+", "rbc", 12),
                    ("O-", "rbc", 20),
                    ("A+", "rbc", 8),
                    ("A-", "rbc", 30),
                    ("B+", "rbc", 15),
                    ("AB+", "rbc", 25),
                    ("O+", "plasma", 60),
                    ("A+", "plasma", 90),
                    ("B+", "plasma", 45),
                    ("O+", "platelets", 2),
                    ("A+", "platelets", 3),
                    ("B+", "platelets", 1),
                ]
            ):
                register_unit(
                    actor=bloodbank_user,
                    facility=coastal,
                    data={
                        "component": component,
                        "blood_group": group,
                        "collection_date": timezone.localdate() - timedelta(days=offset),
                        "testing_status": "passed",
                        "processing_status": "separated",
                        "current_location": f"Cold room {1 + (i % 3)}",
                        "traceability_reference": f"DEMO-TRACE-{i + 1:03d}",
                    },
                )
            register_unit(
                actor=bloodbank_user,
                facility=coastal,
                data={
                    "component": "rbc",
                    "blood_group": "O-",
                    "collection_date": timezone.localdate(),
                    "testing_status": "pending",
                    "traceability_reference": "DEMO-TRACE-PENDING",
                },
            )
        if not BloodUnit.objects.filter(facility=marina).exists():
            for i, (group, component) in enumerate([("O+", "rbc"), ("A+", "rbc"), ("O-", "rbc")]):
                register_unit(
                    actor=hospital_user,
                    facility=marina,
                    data={
                        "component": component,
                        "blood_group": group,
                        "collection_date": timezone.localdate() - timedelta(days=10 + i),
                        "testing_status": "passed",
                        "processing_status": "separated",
                        "traceability_reference": f"DEMO-HOSP-TRACE-{i + 1:03d}",
                    },
                )

        # Requests through the real workflow.
        if not BloodRequest.objects.filter(requester=patient).exists():
            emergency = create_request(
                actor=patient,
                data={
                    "facility": marina,
                    "patient_reference": "DEMO-REF-1001",
                    "component": "rbc",
                    "blood_group": "O+",
                    "units_required": 2,
                    "required_by": timezone.now() + timedelta(days=1, hours=6),
                    "urgency": "critical",
                    "description": "Synthetic demo request. No real patient data.",
                    "save_as_draft": False,
                },
                emergency=True,
            )
            verify_request(emergency, actor=hospital_user, note="Demo verification by Marina General (synthetic).")
            run = run_matching(emergency, actor=hospital_user, radius_km=40)
            candidates = list(run.candidates.all()[:3])
            if candidates:
                invite_candidates(run, actor=hospital_user, candidate_ids=[str(c.id) for c in candidates])
                accepted = emergency.donor_responses.filter(status="invited").select_related("donor__user").first()
                if accepted:
                    respond_invitation(emergency, actor=accepted.donor.user, decision="accept", note="Happy to help.")
                    book_appointment(
                        actor=accepted.donor.user,
                        donor=accepted.donor,
                        facility=marina,
                        scheduled_at=timezone.now() + timedelta(days=1, hours=2),
                        request_obj=emergency,
                        notes="Demo appointment",
                    )
            pending = create_request(
                actor=patient,
                data={
                    "facility": marina,
                    "patient_reference": "DEMO-REF-1002",
                    "component": "platelets",
                    "blood_group": "A+",
                    "units_required": 1,
                    "required_by": timezone.now() + timedelta(days=3),
                    "urgency": "urgent",
                    "description": "Synthetic demo request awaiting verification.",
                    "save_as_draft": False,
                },
            )
            fulfilled = create_request(
                actor=patient,
                data={
                    "facility": marina,
                    "patient_reference": "DEMO-REF-1003",
                    "component": "plasma",
                    "blood_group": "B+",
                    "units_required": 1,
                    "required_by": timezone.now() + timedelta(days=2),
                    "urgency": "routine",
                    "description": "Synthetic fulfilled demonstration request.",
                    "save_as_draft": False,
                },
            )
            verify_request(fulfilled, actor=hospital_user, note="Demo verification.")
            fulfilled.status = "fulfilled"
            fulfilled.units_fulfilled = 1
            fulfilled.closed_at = timezone.now()
            fulfilled.save()
            RequestEvent.objects.create(
                request=fulfilled,
                event_type="fulfilled",
                actor=hospital_user,
                message="Demo: 1 unit recorded as fulfilled.",
            )
            # Keep a pending verification request in the hospital queue.
            pending.status = "pending_verification"
            pending.save(update_fields=["status"])

        # Camps.
        if not DonationCamp.objects.filter(organizer=marina).exists():
            camp = DonationCamp.objects.create(
                organizer=marina,
                name="Marina Community Donation Camp (Demo)",
                description="Synthetic demonstration camp. Not a real event.",
                address_line="12 Marina Road",
                city="Chennai",
                state="Tamil Nadu",
                pincode="600001",
                latitude=13.0604,
                longitude=80.2496,
                starts_at=timezone.now() + timedelta(days=7, hours=3),
                ends_at=timezone.now() + timedelta(days=7, hours=11),
                capacity=60,
                status=DonationCamp.Status.PUBLISHED,
                verified_by=admin,
                verified_at=timezone.now(),
                created_by=hospital_user,
            )
            CampRegistration.objects.get_or_create(camp=camp, donor=profiles[4])
            DonationCamp.objects.create(
                organizer=kaveri,
                name="Kaveri College Donation Drive (Demo)",
                description="Synthetic demonstration camp. Not a real event.",
                address_line="8 Kaveri Street",
                city="Coimbatore",
                state="Tamil Nadu",
                pincode="641001",
                latitude=11.0168,
                longitude=76.9558,
                starts_at=timezone.now() + timedelta(days=14, hours=2),
                ends_at=timezone.now() + timedelta(days=14, hours=10),
                capacity=100,
                status=DonationCamp.Status.PUBLISHED,
                verified_by=admin,
                verified_at=timezone.now(),
                created_by=admin,
            )

        for article in ARTICLES:
            KnowledgeArticle.objects.update_or_create(
                slug=article["slug"],
                language=article["language"],
                defaults={
                    "title": article["title"],
                    "category": article["category"],
                    "summary": article["summary"],
                    "content": article["content"],
                    "source_title": article["source_title"],
                    "source_url": article["source_url"],
                    "reviewed": True,
                    "reviewed_by": admin,
                },
            )

        forecast_note = "skipped"
        if not options["skip_forecast"]:
            from modules.analytics.forecasting import train_and_store

            snapshot = train_and_store(region="Chennai", component="rbc")
            forecast_note = f"{snapshot.id} (synthetic)"

        self.stdout.write(self.style.SUCCESS("LifeLink AI demo data is ready."))
        self.stdout.write("DEMO DATA ONLY — every facility and record is synthetic.")
        self.stdout.write("")
        self.stdout.write("Accounts (shared demo password):")
        for email in [
            admin.email,
            hospital_user.email,
            bloodbank_user.email,
            patient.email,
            volunteer.email,
            *[u.email for u in donor_users],
        ]:
            self.stdout.write(f"  {email}")
        if generated:
            self.stdout.write(self.style.WARNING(f"Generated demo password: {password}"))
            self.stdout.write("Set DEMO_PASSWORD before seeding to choose a fixed local password.")
        else:
            self.stdout.write(f"Password: {password} (from --password/DEMO_PASSWORD)")
        self.stdout.write("")
        self.stdout.write(f"Forecast: {forecast_note}")
