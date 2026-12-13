import shutil
import tempfile
from datetime import time, timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.astrologers.models import AstrologerAvailability, AstrologerProfile
from apps.notifications.models import Notification

from .models import (
    BookingReschedule,
    ConsultationBooking,
    ConsultationCategory,
    ConsultationService,
    ConsultationSlot,
    KundaliDetail,
)
from .services import expire_pending_holds, generate_slots

PASSWORD = "Saffron!2345"
BOOKING_URL = "/api/v1/bookings/"


def make_user(email, role=User.Role.CUSTOMER, verified=True):
    return User.objects.create_user(
        email=email,
        password=PASSWORD,
        full_name=email.split("@")[0].title(),
        role=role,
        is_email_verified=verified,
    )


def make_astrologer(email, name, verified=True):
    user = make_user(email, role=User.Role.ASTROLOGER)
    return AstrologerProfile.objects.create(
        user=user,
        display_name=name,
        verification_status=(
            AstrologerProfile.Verification.VERIFIED
            if verified
            else AstrologerProfile.Verification.PENDING
        ),
        consultation_modes=["VIDEO"],
    )


class ConsultationBookingTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.astrologer = make_astrologer("ravi@example.com", "Pandit Ravi")
        self.other_astrologer = make_astrologer("other@example.com", "Pandit Other")
        self.customer = make_user("asha@example.com")
        self.other_customer = make_user("bob@example.com")

        self.category = ConsultationCategory.objects.create(
            name="Career & Profession", slug="career-profession", sort_order=1
        )
        self.service = ConsultationService.objects.create(
            astrologer=self.astrologer,
            category=self.category,
            title="45-min Career Reading",
            mode="VIDEO",
            duration_minutes=45,
            price="1000.00",
            preparation_instructions="Have your birth details ready.",
        )
        for weekday in range(7):
            AstrologerAvailability.objects.create(
                astrologer=self.astrologer,
                weekday=weekday,
                start_time=time(9, 0),
                end_time=time(18, 0),
                slot_minutes=60,
                mode="VIDEO",
            )

        self.target_date = (timezone.now() + timedelta(days=3)).date()
        self.slots = generate_slots(self.astrologer, self.service, self.target_date)
        assert self.slots, "fixture must produce bookable slots"

    def _payload(self, slot=None, service=None):
        slot = slot or self.slots[0]
        return {
            "service_id": str((service or self.service).id),
            "slot_id": slot["id"],
            "birth_details": {
                "full_name": "Asha Verma",
                "date_of_birth": "1994-07-12",
                "time_of_birth": "06:45",
                "birth_time_unknown": False,
                "birth_place": "Ujjain, Madhya Pradesh, India",
                "current_location": "Pune, Maharashtra",
                "gender": "FEMALE",
            },
            "questions": "Career direction after July 2026; marriage timing.",
            "contact": {
                "name": "Asha Verma",
                "email": "asha@example.com",
                "whatsapp": "+919876543210",
            },
            "policy_acknowledged": True,
        }

    def _book(self, customer=None, slot=None, service=None):
        self.client.force_authenticate(customer or self.customer)
        return self.client.post(
            BOOKING_URL, self._payload(slot=slot, service=service), format="json"
        )

    def test_booking_holds_slot_and_creates_pending_booking(self):
        response = self._book()
        assert response.status_code == 201, response.json()
        data = response.json()["data"]
        assert data["status"] == "PENDING_PAYMENT"
        assert data["astrologer_price_snapshot"] == "1000.00"
        assert data["platform_fee_snapshot"] == "100.00"
        assert data["total_amount"] == "1100.00"
        assert data["booking_number"].startswith("CONS-")
        assert data["payment"]["configured"] is False

        slot = ConsultationSlot.objects.get(pk=self.slots[0]["id"])
        assert slot.status == ConsultationSlot.Status.HELD
        assert slot.held_until > timezone.now()

    def test_second_service_gets_its_own_slots_and_can_be_booked(self):
        second = ConsultationService.objects.create(
            astrologer=self.astrologer,
            category=self.category,
            title="30-min Follow-up",
            mode="VIDEO",
            duration_minutes=30,
            price="500.00",
        )
        second_slots = generate_slots(self.astrologer, second, self.target_date)
        assert second_slots, "second service must produce bookable slots"
        assert not {item["id"] for item in self.slots} & {
            item["id"] for item in second_slots
        }

        response = self._book(slot=second_slots[0], service=second)
        assert response.status_code == 201, response.json()
        assert response.json()["data"]["service_id"] == str(second.id)

    def test_kundali_is_encrypted_at_rest_and_not_in_list(self):
        booking_id = self._book().json()["data"]["id"]
        kundali = KundaliDetail.objects.get(booking_id=booking_id)
        assert "Asha Verma" not in kundali.full_name_encrypted
        assert "Ujjain" not in kundali.birth_place_encrypted
        assert "marriage" not in kundali.questions_encrypted
        assert kundali.full_name == "Asha Verma"
        assert kundali.questions.startswith("Career direction")

        listing = self.client.get(BOOKING_URL)
        assert listing.status_code == 200
        payload = listing.content.decode()
        assert "Asha Verma" not in payload
        assert "birth_place" not in payload
        assert "questions" not in payload

        detail = self.client.get(f"{BOOKING_URL}{booking_id}/")
        assert detail.status_code == 200
        assert "kundali" not in detail.json()["data"]

    def test_kundali_detail_visible_to_owner_and_assigned_astrologer_only(self):
        booking_id = self._book().json()["data"]["id"]
        url = f"{BOOKING_URL}{booking_id}/kundali/"

        assert self.client.get(url).status_code == 200
        data = self.client.get(url).json()["data"]
        assert data["full_name"] == "Asha Verma"
        assert data["birth_time_unknown"] is False

        self.client.force_authenticate(self.other_customer)
        assert self.client.get(url).status_code == 404

        self.client.force_authenticate(self.other_astrologer.user)
        assert self.client.get(url).status_code == 404

        self.client.force_authenticate(self.astrologer.user)
        assert self.client.get(url).status_code == 200
        assert self.client.get(url)["Cache-Control"] == "no-store, private"

    def test_slot_cannot_be_double_booked(self):
        first = self._book()
        assert first.status_code == 201

        second = self._book(customer=self.other_customer)
        assert second.status_code == 409
        assert second.json()["code"] == "BOOKING_SLOT_UNAVAILABLE"

    def test_unverified_customer_cannot_book(self):
        unverified = make_user("new@example.com", verified=False)
        response = self._book(customer=unverified)
        assert response.status_code == 403
        assert response.json()["code"] == "PERMISSION_DENIED"

    def test_customer_cannot_read_another_customers_booking(self):
        booking_id = self._book().json()["data"]["id"]
        self.client.force_authenticate(self.other_customer)
        assert self.client.get(f"{BOOKING_URL}{booking_id}/").status_code == 404

        listing = self.client.get(BOOKING_URL)
        assert listing.json()["meta"]["total_items"] == 0

    def test_astrologers_share_booking_visibility(self):
        self._book()
        self.client.force_authenticate(self.other_astrologer.user)
        listing = self.client.get(BOOKING_URL)
        assert listing.status_code == 200
        assert listing.json()["meta"]["total_items"] == 1
        assert listing.json()["data"][0]["status"] == "PENDING_PAYMENT"

    def test_booking_requires_policy_acknowledgement(self):
        self.client.force_authenticate(self.customer)
        payload = self._payload()
        payload["policy_acknowledged"] = False
        response = self.client.post(BOOKING_URL, payload, format="json")
        assert response.status_code == 400, response.json()

    def test_birth_time_required_unless_marked_unknown(self):
        self.client.force_authenticate(self.customer)
        payload = self._payload()
        payload["birth_details"]["time_of_birth"] = None
        response = self.client.post(BOOKING_URL, payload, format="json")
        assert response.status_code == 400, response.json()
        assert "birth_details" in response.json()["errors"]

        payload["birth_details"]["birth_time_unknown"] = True
        response = self.client.post(BOOKING_URL, payload, format="json")
        assert response.status_code == 201

    def test_customer_cancels_and_slot_is_released(self):
        booking_id = self._book().json()["data"]["id"]
        response = self.client.post(
            f"{BOOKING_URL}{booking_id}/cancel/", {"reason": "Change of plans"}, format="json"
        )
        assert response.status_code == 200
        assert response.json()["data"]["status"] == "CANCELLED"

        slot = ConsultationSlot.objects.get(pk=self.slots[0]["id"])
        assert slot.status == ConsultationSlot.Status.AVAILABLE
        assert slot.booking_id is None

    def test_cancel_window_blocks_last_minute_customer_cancellation(self):
        booking_id = self._book().json()["data"]["id"]
        booking = ConsultationBooking.objects.get(pk=booking_id)
        booking.starts_at = timezone.now() + timedelta(hours=2)
        booking.save(update_fields=["starts_at"])

        response = self.client.post(f"{BOOKING_URL}{booking_id}/cancel/", {}, format="json")
        assert response.status_code == 422
        assert response.json()["code"] == "CANCEL_WINDOW_CLOSED"

    def test_status_transitions_are_allowlisted_and_assignment_scoped(self):
        booking_id = self._book().json()["data"]["id"]
        ConsultationBooking.objects.filter(pk=booking_id).update(status="CONFIRMED")

        self.client.force_authenticate(self.customer)
        denied = self.client.post(
            f"{BOOKING_URL}{booking_id}/status/", {"status": "COMPLETED"}, format="json"
        )
        assert denied.status_code == 403

        self.client.force_authenticate(self.other_astrologer.user)
        not_assigned = self.client.post(
            f"{BOOKING_URL}{booking_id}/status/", {"status": "COMPLETED"}, format="json"
        )
        assert not_assigned.status_code == 403

        self.client.force_authenticate(self.astrologer.user)
        invalid = self.client.post(
            f"{BOOKING_URL}{booking_id}/status/", {"status": "PENDING_PAYMENT"}, format="json"
        )
        assert invalid.status_code == 422
        assert invalid.json()["code"] == "INVALID_TRANSITION"

        completed = self.client.post(
            f"{BOOKING_URL}{booking_id}/status/", {"status": "COMPLETED"}, format="json"
        )
        assert completed.status_code == 200
        assert completed.json()["data"]["status"] == "COMPLETED"

    def test_meeting_link_only_for_assigned_astrologer(self):
        booking_id = self._book().json()["data"]["id"]
        self.client.force_authenticate(self.astrologer.user)
        response = self.client.post(
            f"{BOOKING_URL}{booking_id}/meeting-link/",
            {"meeting_link": "https://meet.example.com/abc"},
            format="json",
        )
        assert response.status_code == 200
        assert response.json()["data"]["meeting_link"] == "https://meet.example.com/abc"

        self.client.force_authenticate(self.customer)
        denied = self.client.post(
            f"{BOOKING_URL}{booking_id}/meeting-link/",
            {"meeting_link": "https://evil.example.com"},
            format="json",
        )
        assert denied.status_code == 403

    def test_expired_holds_are_released(self):
        booking_id = self._book().json()["data"]["id"]
        ConsultationBooking.objects.filter(pk=booking_id).update(
            hold_expires_at=timezone.now() - timedelta(minutes=1)
        )
        assert expire_pending_holds() == 1
        booking = ConsultationBooking.objects.get(pk=booking_id)
        assert booking.status == ConsultationBooking.Status.CANCELLED
        slot = ConsultationSlot.objects.get(pk=self.slots[0]["id"])
        assert slot.status == ConsultationSlot.Status.AVAILABLE

    def test_cannot_book_unverified_astrologer(self):
        pending = make_astrologer("pending@example.com", "Pending", verified=False)
        service = ConsultationService.objects.create(
            astrologer=pending,
            category=self.category,
            title="Pending reading",
            mode="VIDEO",
            duration_minutes=45,
            price="500.00",
        )
        for weekday in range(7):
            AstrologerAvailability.objects.create(
                astrologer=pending,
                weekday=weekday,
                start_time=time(9, 0),
                end_time=time(18, 0),
                slot_minutes=60,
                mode="VIDEO",
            )
        slots = generate_slots(pending, service, self.target_date)
        response = self._book(slot=slots[0], service=service)
        assert response.status_code == 422
        assert response.json()["code"] == "ASTROLOGER_UNAVAILABLE"

    def _confirmed_booking(self):
        booking_id = self._book().json()["data"]["id"]
        ConsultationBooking.objects.filter(pk=booking_id).update(status="CONFIRMED")
        return booking_id

    def test_customer_reschedules_and_slots_swap(self):
        booking_id = self._confirmed_booking()
        new_slot = self.slots[1]
        response = self.client.post(
            f"{BOOKING_URL}{booking_id}/reschedule/",
            {"new_slot_id": new_slot["id"], "reason": "Travel"},
            format="json",
        )
        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert data["status"] == "CONFIRMED"
        assert data["reschedule_count"] == 1

        booking = ConsultationBooking.objects.get(pk=booking_id)
        booked_slot = ConsultationSlot.objects.get(pk=new_slot["id"])
        assert booking.starts_at == booked_slot.starts_at
        assert booked_slot.status == ConsultationSlot.Status.BOOKED
        assert booked_slot.booking_id == booking.id

        old_slot = ConsultationSlot.objects.get(pk=self.slots[0]["id"])
        assert old_slot.status == ConsultationSlot.Status.AVAILABLE
        assert old_slot.booking_id is None

        record = BookingReschedule.objects.get(booking=booking)
        assert record.requested_by_id == self.customer.id
        assert record.reason == "Travel"
        assert Notification.objects.filter(
            user=self.customer, type="booking.rescheduled"
        ).exists()

    def test_reschedule_limit_is_enforced(self):
        booking_id = self._confirmed_booking()
        ConsultationBooking.objects.filter(pk=booking_id).update(reschedule_count=2)
        response = self.client.post(
            f"{BOOKING_URL}{booking_id}/reschedule/",
            {"new_slot_id": self.slots[1]["id"]},
            format="json",
        )
        assert response.status_code == 422
        assert response.json()["code"] == "RESCHEDULE_LIMIT_REACHED"

    def test_customer_reschedule_window_closes(self):
        booking_id = self._confirmed_booking()
        booking = ConsultationBooking.objects.get(pk=booking_id)
        booking.starts_at = timezone.now() + timedelta(hours=2)
        booking.save(update_fields=["starts_at"])
        response = self.client.post(
            f"{BOOKING_URL}{booking_id}/reschedule/",
            {"new_slot_id": self.slots[1]["id"]},
            format="json",
        )
        assert response.status_code == 422
        assert response.json()["code"] == "RESCHEDULE_WINDOW_CLOSED"

    def test_reschedule_is_scoped_to_participants(self):
        booking_id = self._confirmed_booking()
        self.client.force_authenticate(self.other_astrologer.user)
        denied = self.client.post(
            f"{BOOKING_URL}{booking_id}/reschedule/",
            {"new_slot_id": self.slots[1]["id"]},
            format="json",
        )
        assert denied.status_code == 403

        self.client.force_authenticate(self.other_customer)
        hidden = self.client.post(
            f"{BOOKING_URL}{booking_id}/reschedule/",
            {"new_slot_id": self.slots[1]["id"]},
            format="json",
        )
        assert hidden.status_code == 404

    def test_reschedule_rejects_a_held_slot(self):
        booking_id = self._confirmed_booking()
        assert self._book(customer=self.other_customer, slot=self.slots[1]).status_code == 201
        self.client.force_authenticate(self.customer)
        response = self.client.post(
            f"{BOOKING_URL}{booking_id}/reschedule/",
            {"new_slot_id": self.slots[1]["id"]},
            format="json",
        )
        assert response.status_code == 409
        assert response.json()["code"] == "BOOKING_SLOT_UNAVAILABLE"

    def test_reschedule_rejects_slot_from_another_service(self):
        booking_id = self._confirmed_booking()
        other_service = ConsultationService.objects.create(
            astrologer=self.other_astrologer,
            category=self.category,
            title="Other service",
            mode="VIDEO",
            duration_minutes=45,
            price="800.00",
        )
        for weekday in range(7):
            AstrologerAvailability.objects.create(
                astrologer=self.other_astrologer,
                weekday=weekday,
                start_time=time(9, 0),
                end_time=time(18, 0),
                slot_minutes=60,
                mode="VIDEO",
            )
        foreign_slots = generate_slots(
            self.other_astrologer, other_service, self.target_date
        )
        response = self.client.post(
            f"{BOOKING_URL}{booking_id}/reschedule/",
            {"new_slot_id": foreign_slots[0]["id"]},
            format="json",
        )
        assert response.status_code == 404

    def test_detail_exposes_reschedule_eligibility(self):
        booking_id = self._confirmed_booking()
        detail = self.client.get(f"{BOOKING_URL}{booking_id}/").json()["data"]
        assert detail["viewer_can_reschedule"] is True
        assert detail["viewer_can_manage"] is False
        assert detail["service_id"] == str(self.service.id)


class ReportUploadTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.media_root = tempfile.mkdtemp(prefix="astro-reports-")
        cls.override = override_settings(PRIVATE_MEDIA_ROOT=cls.media_root)
        cls.override.enable()

    @classmethod
    def tearDownClass(cls):
        cls.override.disable()
        shutil.rmtree(cls.media_root, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.client = APIClient()
        self.astrologer = make_astrologer("writer@example.com", "Pandit Writer")
        self.astrologer.consultation_modes = ["REPORT"]
        self.astrologer.save(update_fields=["consultation_modes", "updated_at"])
        self.other_astrologer = make_astrologer("otherwriter@example.com", "Other")
        self.customer = make_user("report@example.com")
        self.other_customer = make_user("report2@example.com")
        self.category = ConsultationCategory.objects.create(
            name="General Kundali Reading", slug="general-report"
        )
        self.service = ConsultationService.objects.create(
            astrologer=self.astrologer,
            category=self.category,
            title="Written Kundali Report",
            mode="REPORT",
            duration_minutes=60,
            price="1500.00",
        )
        for weekday in range(7):
            AstrologerAvailability.objects.create(
                astrologer=self.astrologer,
                weekday=weekday,
                start_time=time(9, 0),
                end_time=time(18, 0),
                slot_minutes=60,
                mode="REPORT",
            )
        target_date = (timezone.now() + timedelta(days=3)).date()
        self.slot = generate_slots(self.astrologer, self.service, target_date)[0]

        self.client.force_authenticate(self.customer)
        payload = {
            "service_id": str(self.service.id),
            "slot_id": self.slot["id"],
            "birth_details": {
                "full_name": "Asha Verma",
                "date_of_birth": "1994-07-12",
                "time_of_birth": "06:45",
                "birth_time_unknown": False,
                "birth_place": "Ujjain",
            },
            "questions": "Marriage timing",
            "contact": {
                "name": "Asha Verma",
                "email": "report@example.com",
                "whatsapp": "+919876543210",
            },
            "policy_acknowledged": True,
        }
        response = self.client.post(BOOKING_URL, payload, format="json")
        assert response.status_code == 201, response.json()
        self.booking_id = response.json()["data"]["id"]
        ConsultationBooking.objects.filter(pk=self.booking_id).update(status="CONFIRMED")

    def _pdf(self, name="report.pdf", content=b"%PDF-1.4 report body"):
        return SimpleUploadedFile(name, content, content_type="application/pdf")

    def test_astrologer_uploads_report_and_booking_completes(self):
        self.client.force_authenticate(self.astrologer.user)
        response = self.client.post(
            f"{BOOKING_URL}{self.booking_id}/report/",
            {"file": self._pdf()},
            format="multipart",
        )
        assert response.status_code == 200, response.json()
        data = response.json()["data"]
        assert data["report_available"] is True
        assert data["report_download_url"].startswith("/api/v1/bookings/")
        assert data["status"] == "COMPLETED"

        booking = ConsultationBooking.objects.get(pk=self.booking_id)
        assert booking.completed_at is not None
        assert booking.report_file.size == len(b"%PDF-1.4 report body")
        assert Notification.objects.filter(
            user=self.customer, type="booking.report_ready"
        ).exists()

    def test_customer_downloads_report_but_outsiders_cannot(self):
        self.client.force_authenticate(self.astrologer.user)
        self.client.post(
            f"{BOOKING_URL}{self.booking_id}/report/",
            {"file": self._pdf()},
            format="multipart",
        )
        url = f"{BOOKING_URL}{self.booking_id}/report/"

        self.client.force_authenticate(self.customer)
        download = self.client.get(url)
        assert download.status_code == 200
        assert download["Content-Type"] == "application/pdf"
        assert download["Cache-Control"] == "private, no-store"
        assert b"".join(download.streaming_content).startswith(b"%PDF")

        self.client.force_authenticate(self.other_customer)
        assert self.client.get(url).status_code == 404

        self.client.force_authenticate(self.other_astrologer.user)
        assert self.client.get(url).status_code == 404

    def test_signed_url_works_without_a_session(self):
        self.client.force_authenticate(self.astrologer.user)
        uploaded = self.client.post(
            f"{BOOKING_URL}{self.booking_id}/report/",
            {"file": self._pdf()},
            format="multipart",
        ).json()["data"]
        signed_url = uploaded["report_download_url"]

        self.client.force_authenticate(None)
        response = self.client.get(signed_url)
        assert response.status_code == 200
        assert b"".join(response.streaming_content).startswith(b"%PDF")

        tampered = self.client.get(signed_url.replace("token=", "token=x"))
        assert tampered.status_code == 403

    def test_upload_requires_assigned_astrologer_and_report_mode(self):
        self.client.force_authenticate(self.other_astrologer.user)
        denied = self.client.post(
            f"{BOOKING_URL}{self.booking_id}/report/",
            {"file": self._pdf()},
            format="multipart",
        )
        assert denied.status_code == 403

        video_service = ConsultationService.objects.create(
            astrologer=self.astrologer,
            category=self.category,
            title="Video reading",
            mode="VIDEO",
            duration_minutes=45,
            price="900.00",
        )
        booking = ConsultationBooking.objects.get(pk=self.booking_id)
        booking.mode = "VIDEO"
        booking.service = video_service
        booking.save(update_fields=["mode", "service"])

        self.client.force_authenticate(self.astrologer.user)
        wrong_mode = self.client.post(
            f"{BOOKING_URL}{self.booking_id}/report/",
            {"file": self._pdf()},
            format="multipart",
        )
        assert wrong_mode.status_code == 422
        assert wrong_mode.json()["code"] == "INVALID_REPORT_MODE"

    def test_upload_validates_file_type_and_size(self):
        self.client.force_authenticate(self.astrologer.user)
        url = f"{BOOKING_URL}{self.booking_id}/report/"
        wrong_type = self.client.post(
            url,
            {"file": SimpleUploadedFile("report.txt", b"nope", content_type="text/plain")},
            format="multipart",
        )
        assert wrong_type.status_code == 400
        assert "file" in wrong_type.json()["errors"]

        with override_settings(REPORT_MAX_BYTES=4):
            too_big = self.client.post(
                url,
                {"file": self._pdf(content=b"%PDF-1.4 too large")},
                format="multipart",
            )
        assert too_big.status_code == 422
        assert too_big.json()["code"] == "FILE_TOO_LARGE"

    def test_download_before_upload_returns_not_found(self):
        self.client.force_authenticate(self.customer)
        response = self.client.get(f"{BOOKING_URL}{self.booking_id}/report/")
        assert response.status_code == 404
