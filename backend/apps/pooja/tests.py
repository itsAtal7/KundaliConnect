import shutil
import tempfile
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.astrologers.models import AstrologerProfile
from apps.audit.models import AuditLog
from apps.notifications.models import Notification
from apps.payments.models import Commission, Payment
from apps.payments.services import fulfil_payment

from .models import PoojaBooking, PoojaCategory, PoojaService
from .services import reveal_birth_details

PASSWORD = "Saffron!2345"
BOOKINGS_URL = "/api/v1/pooja-bookings/"


def make_user(email, role=User.Role.CUSTOMER, verified=True):
    return User.objects.create_user(
        email=email,
        password=PASSWORD,
        full_name=email.split("@")[0].title(),
        role=role,
        is_email_verified=verified,
    )


def make_astrologer(email, name):
    user = make_user(email, role=User.Role.ASTROLOGER)
    return AstrologerProfile.objects.create(
        user=user,
        display_name=name,
        verification_status=AstrologerProfile.Verification.VERIFIED,
    )


class PoojaBase(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = make_user("admin@example.com", role=User.Role.SUPER_ADMIN)
        self.astrologer = make_astrologer("ravi@example.com", "Pandit Ravi")
        self.other_astrologer = make_astrologer("other@example.com", "Pandit Other")
        self.customer = make_user("asha@example.com")
        self.other_customer = make_user("bob@example.com")

        self.category = PoojaCategory.objects.create(
            name="Graha Shanti", slug="graha-shanti", sort_order=1
        )
        self.service = PoojaService.objects.create(
            category=self.category,
            name="Graha Shanti Pooja",
            price="2000.00",
            performed_at="Ujjain temples",
            duration_text="About 2 hours",
            inclusions=["Pandit coordination", "Samagri"],
            proof_policy="Photos are published to your booking timeline.",
            owner=self.astrologer.user,
        )

    def _payload(self, **overrides):
        data = {
            "service_id": str(self.service.id),
            "preferred_date": (timezone.localdate() + timedelta(days=5)).isoformat(),
            "sankalp_details": {"devotee_name": "Asha Verma", "gotra": "Kashyap"},
            "birth_details": {
                "date_of_birth": "1994-07-12",
                "time_of_birth": "06:45",
                "birth_time_unknown": False,
                "birth_place": "Ujjain, Madhya Pradesh",
            },
            "contact": {
                "name": "Asha Verma",
                "email": "asha@example.com",
                "whatsapp": "+919876543210",
            },
            "special_instructions": "Please share the muhurat details on WhatsApp.",
            "policy_acknowledged": True,
        }
        data.update(overrides)
        return data

    def _book(self, customer=None, **overrides):
        self.client.force_authenticate(customer or self.customer)
        return self.client.post(BOOKINGS_URL, self._payload(**overrides), format="json")


class PoojaCatalogueTests(PoojaBase):
    def test_seed_is_idempotent_and_carries_disclaimer(self):
        call_command("seed_pooja")
        call_command("seed_pooja")
        self.assertEqual(PoojaCategory.objects.count(), 8)
        self.assertEqual(PoojaService.objects.count(), 8)
        service = PoojaService.objects.get(slug="rudrabhishek")
        self.assertIn("not medical treatment", service.disclaimer)
        self.assertIn("do not guarantee any outcome", service.disclaimer)

    def test_public_listing_filters_and_detail_contract(self):
        response = self.client.get("/api/v1/pooja-services/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["results"]), 1)

        filtered = self.client.get("/api/v1/pooja-services/?category=graha-shanti")
        self.assertEqual(len(filtered.data["results"]), 1)
        missing = self.client.get("/api/v1/pooja-services/?category=missing")
        self.assertEqual(len(missing.data["results"]), 0)

        detail = self.client.get(f"/api/v1/pooja-services/{self.service.slug}/")
        self.assertEqual(detail.status_code, 200)
        payload = detail.data
        for field in (
            "what_it_is",
            "traditional_significance",
            "suitable_for",
            "inclusions",
            "performed_at",
            "duration_text",
            "what_customer_receives",
            "proof_policy",
            "disclaimer",
            "effective_price",
        ):
            self.assertIn(field, payload)
        self.assertIn("do not guarantee any outcome", payload["disclaimer"])

    def test_any_astrologer_can_edit_another_astrologers_service(self):
        self.client.force_authenticate(self.other_astrologer.user)
        response = self.client.patch(
            f"/api/v1/pooja-services/{self.service.slug}/",
            {"what_it_is": "Updated shared copy."},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.service.refresh_from_db()
        self.assertEqual(self.service.what_it_is, "Updated shared copy.")
        self.assertEqual(self.service.owner, self.astrologer.user)
        self.assertTrue(
            AuditLog.objects.filter(action="pooja_service.update").exists()
        )

    def test_staff_manage_listing_includes_inactive_shared_services(self):
        hidden_service = PoojaService.objects.create(
            category=self.category,
            name="Hidden Shared Pooja",
            price="1800.00",
            is_active=False,
        )

        public = self.client.get("/api/v1/pooja-services/?manage=1")
        self.assertEqual(public.status_code, 200)
        public_names = [row["name"] for row in public.data["results"]]
        self.assertNotIn(hidden_service.name, public_names)

        self.client.force_authenticate(self.other_astrologer.user)
        response = self.client.get("/api/v1/pooja-services/?manage=1")

        self.assertEqual(response.status_code, 200)
        names = [row["name"] for row in response.data["results"]]
        self.assertIn(self.service.name, names)
        self.assertIn(hidden_service.name, names)

        detail = self.client.get(
            f"/api/v1/pooja-services/{hidden_service.slug}/?manage=1"
        )
        self.assertEqual(detail.status_code, 200)
        self.assertFalse(detail.data["is_active"])

    def test_customers_cannot_write_catalogue(self):
        self.client.force_authenticate(self.customer)
        response = self.client.patch(
            f"/api/v1/pooja-services/{self.service.slug}/",
            {"price": "1.00"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)


class PoojaBookingTests(PoojaBase):
    def test_verified_customer_creates_booking_with_fee_and_encrypted_birth(self):
        response = self._book()
        self.assertEqual(response.status_code, 201, response.data)
        data = response.data["data"]
        self.assertEqual(data["status"], "PENDING_PAYMENT")
        self.assertEqual(data["astrologer_price_snapshot"], "2000.00")
        self.assertEqual(data["platform_fee_snapshot"], "200.00")
        self.assertEqual(data["total_amount"], "2200.00")
        self.assertIn("payment", data)
        self.assertFalse(data["payment"]["configured"])

        booking = PoojaBooking.objects.get(pk=data["id"])
        self.assertIn("Kashyap", booking.sankalp_details["gotra"])
        self.assertNotIn("Ujjain, Madhya Pradesh", booking.birth_details_encrypted)
        self.assertEqual(
            reveal_birth_details(booking)["birth_place"], "Ujjain, Madhya Pradesh"
        )
        payment = Payment.objects.get(pooja_booking=booking)
        self.assertEqual(payment.purpose, Payment.Purpose.POOJA)
        self.assertEqual(str(payment.amount), "2200.00")

    def test_unverified_customer_cannot_book(self):
        unverified = make_user("new@example.com", verified=False)
        response = self._book(customer=unverified)
        self.assertEqual(response.status_code, 403)

    def test_preferred_date_must_be_today_or_later(self):
        response = self._book(
            preferred_date=(timezone.localdate() - timedelta(days=1)).isoformat()
        )
        self.assertEqual(response.status_code, 400)

    def test_list_is_scoped_to_owner_but_staff_see_all(self):
        self._book()
        self.client.force_authenticate(self.other_customer)
        self.assertEqual(self.client.get(BOOKINGS_URL).data["results"], [])
        self.client.force_authenticate(self.other_astrologer.user)
        self.assertEqual(len(self.client.get(BOOKINGS_URL).data["results"]), 1)

    def test_other_customer_gets_404_on_detail(self):
        created = self._book().data["data"]
        self.client.force_authenticate(self.other_customer)
        response = self.client.get(f"{BOOKINGS_URL}{created['id']}/")
        self.assertEqual(response.status_code, 404)

    def test_payment_capture_confirms_booking_and_opens_commission(self):
        created = self._book().data["data"]
        booking = PoojaBooking.objects.get(pk=created["id"])
        payment = Payment.objects.get(pooja_booking=booking)

        fulfil_payment(payment, gateway_payment_id="pay_test_1", method="upi")

        booking.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(booking.status, PoojaBooking.Status.CONFIRMED)
        self.assertEqual(payment.status, Payment.Status.PAID)
        self.assertEqual(payment.method, "upi")
        commission = Commission.objects.get(pooja_booking=booking)
        self.assertEqual(commission.source_type, Commission.Source.POOJA)
        # The pooja is owned by an astrologer, so they earn the commission.
        self.assertEqual(commission.astrologer, self.astrologer)
        self.assertIn("Booking confirmed", booking.updates.first().title)

        # Every active astrologer is told about the shared pooja booking.
        for astrologer in (self.astrologer, self.other_astrologer):
            self.assertTrue(
                Notification.objects.filter(
                    user=astrologer.user, type="pooja.new"
                ).exists(),
                f"{astrologer.user.email} was not notified",
            )

    def test_customer_cancel_window_and_staff_override(self):
        created = self._book(
            preferred_date=(timezone.localdate() + timedelta(days=1)).isoformat()
        ).data["data"]
        url = f"{BOOKINGS_URL}{created['id']}/cancel/"

        self.client.force_authenticate(self.customer)
        blocked = self.client.post(url, {"reason": "Change of plan"}, format="json")
        self.assertEqual(blocked.status_code, 422)

        self.client.force_authenticate(self.admin)
        allowed = self.client.post(url, {"reason": "Admin cancellation"}, format="json")
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed.data["data"]["status"], "CANCELLED")


class PoojaOperationsTests(PoojaBase):
    def _confirmed_booking(self):
        created = self._book().data["data"]
        booking = PoojaBooking.objects.get(pk=created["id"])
        fulfil_payment(
            Payment.objects.get(pooja_booking=booking), gateway_payment_id="pay_test_2"
        )
        booking.refresh_from_db()
        return booking

    def test_any_staff_member_can_schedule_and_complete_timeline(self):
        booking = self._confirmed_booking()
        scheduled_date = (timezone.localdate() + timedelta(days=6)).isoformat()

        self.client.force_authenticate(self.other_astrologer.user)
        response = self.client.post(
            f"{BOOKINGS_URL}{booking.id}/status/",
            {
                "status": "SCHEDULED",
                "note": "Muhurat confirmed",
                "confirmed_date": scheduled_date,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        booking.refresh_from_db()
        self.assertEqual(booking.status, PoojaBooking.Status.SCHEDULED)
        self.assertEqual(booking.confirmed_date.isoformat(), scheduled_date)
        self.assertTrue(booking.updates.filter(title="Status: Scheduled").exists())

        completed = self.client.post(
            f"{BOOKINGS_URL}{booking.id}/status/",
            {"status": "COMPLETED", "note": "Pooja performed"},
            format="json",
        )
        self.assertEqual(completed.status_code, 200)
        booking.refresh_from_db()
        self.assertEqual(booking.status, PoojaBooking.Status.COMPLETED)
        self.assertIsNotNone(booking.completed_at)

    def test_scheduling_requires_confirmed_date(self):
        booking = self._confirmed_booking()
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            f"{BOOKINGS_URL}{booking.id}/status/",
            {"status": "SCHEDULED"},
            format="json",
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.data["code"], "CONFIRMED_DATE_REQUIRED")

    def test_invalid_transition_is_rejected(self):
        booking = self._confirmed_booking()
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            f"{BOOKINGS_URL}{booking.id}/status/",
            {"status": "PENDING_PAYMENT"},
            format="json",
        )
        self.assertEqual(response.status_code, 422)

    def test_any_staff_member_can_assign_any_practitioner(self):
        booking = self._confirmed_booking()
        self.client.force_authenticate(self.other_astrologer.user)
        response = self.client.post(
            f"{BOOKINGS_URL}{booking.id}/assign/",
            {"astrologer_id": str(self.astrologer.id)},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        booking.refresh_from_db()
        self.assertEqual(booking.assigned_astrologer_id, self.astrologer.id)

    def test_customer_cannot_change_status_or_assign(self):
        booking = self._confirmed_booking()
        self.client.force_authenticate(self.customer)
        response = self.client.post(
            f"{BOOKINGS_URL}{booking.id}/status/",
            {"status": "COMPLETED"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)


class PoojaProofTests(PoojaBase):
    def setUp(self):
        super().setUp()
        self.media_root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media_root, True)
        self.override = override_settings(PRIVATE_MEDIA_ROOT=self.media_root)
        self.override.enable()
        self.addCleanup(self.override.disable)

        created = self._book().data["data"]
        self.booking = PoojaBooking.objects.get(pk=created["id"])
        fulfil_payment(
            Payment.objects.get(pooja_booking=self.booking),
            gateway_payment_id="pay_test_3",
        )
        self.booking.refresh_from_db()

    def _upload(self, user=None):
        self.client.force_authenticate(user or self.other_astrologer.user)
        proof = SimpleUploadedFile(
            "proof.png", b"\x89PNG\r\n\x1a\n fake", content_type="image/png"
        )
        return self.client.post(
            f"{BOOKINGS_URL}{self.booking.id}/updates/",
            {"title": "Pooja performed", "note": "Photos from the temple.", "proof": proof},
            format="multipart",
        )

    def test_staff_publish_proof_visible_only_to_owner(self):
        response = self._upload()
        self.assertEqual(response.status_code, 201, response.data)
        update = self.booking.updates.get(title="Pooja performed")
        self.assertTrue(update.proof_file)

        self.client.force_authenticate(self.customer)
        detail = self.client.get(f"{BOOKINGS_URL}{self.booking.id}/")
        updates = detail.data["updates"]
        proof_entry = next(item for item in updates if item["title"] == "Pooja performed")
        self.assertTrue(proof_entry["proof_available"])
        self.assertTrue(proof_entry["proof_download_url"])

        self.client.force_authenticate(self.other_customer)
        hidden = self.client.get(f"{BOOKINGS_URL}{self.booking.id}/")
        self.assertEqual(hidden.status_code, 404)

    def test_signed_proof_link_downloads_without_login_and_rejects_tampering(self):
        self._upload()
        update = self.booking.updates.get(title="Pooja performed")
        self.client.force_authenticate(self.customer)
        detail = self.client.get(f"{BOOKINGS_URL}{self.booking.id}/")
        entry = next(
            item for item in detail.data["updates"] if item["proof_available"]
        )

        anonymous = APIClient()
        response = anonymous.get(entry["proof_download_url"])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "private, no-store")

        bad = anonymous.get(f"{BOOKINGS_URL}{self.booking.id}/updates/{update.id}/proof/?token=bad")
        self.assertEqual(bad.status_code, 403)

    def test_customers_cannot_publish_updates(self):
        self.client.force_authenticate(self.customer)
        response = self.client.post(
            f"{BOOKINGS_URL}{self.booking.id}/updates/",
            {"title": "Fake proof"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)


class PoojaAstrologerOfferingTests(PoojaBase):
    def test_astrologer_creates_pooja_and_lists_only_own_services(self):
        self.client.force_authenticate(self.astrologer.user)
        created = self.client.post(
            "/api/v1/pooja-services/",
            {
                "category": str(self.category.id),
                "name": "Navagraha Shanti",
                "price": "1500.00",
                "duration_text": "About 1 hour",
                "performed_at": "Ujjain",
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        service = PoojaService.objects.get(name="Navagraha Shanti")
        self.assertEqual(service.owner, self.astrologer.user)

        self.client.force_authenticate(self.other_astrologer.user)
        listed = self.client.get("/api/v1/pooja-services/?mine=1")
        self.assertEqual(listed.status_code, 200)
        names = [row["name"] for row in listed.data["results"]]
        self.assertNotIn("Navagraha Shanti", names)
        self.assertNotIn("Graha Shanti Pooja", names)

    def test_customer_service_detail_shows_the_astrologer(self):
        detail = self.client.get(f"/api/v1/pooja-services/{self.service.slug}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(
            detail.data["astrologer"]["slug"], self.astrologer.slug
        )

    def test_booking_is_assigned_to_the_pooja_owner(self):
        response = self._book()
        self.assertEqual(response.status_code, 201, response.data)
        booking = PoojaBooking.objects.get(pk=response.data["data"]["id"])
        self.assertEqual(booking.assigned_astrologer, self.astrologer)
        self.assertEqual(
            response.data["data"]["assigned_astrologer"]["slug"],
            self.astrologer.slug,
        )
