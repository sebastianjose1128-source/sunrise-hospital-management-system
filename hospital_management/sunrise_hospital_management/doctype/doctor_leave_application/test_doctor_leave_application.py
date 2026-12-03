import frappe
from frappe.tests import UnitTestCase
from frappe.utils import add_days, today


class TestDoctorLeaveValidation(UnitTestCase):

    def create_leave_doc(
        self,
        from_date=None,
        to_date=None,
        is_partial_day=0,
        from_time=None,
        to_time=None,
    ):
        doc = frappe.new_doc("Doctor Leave Application")

        doc.update({
            "doctor": "DOC-001",
            "leave_type": "Casual Leave",
            "from_date": from_date or add_days(today(), 1),
            "to_date": to_date or add_days(today(), 1),
            "is_partial_day": is_partial_day,
            "from_time": from_time,
            "to_time": to_time,
            "reason": "Automated validation test",
            "workflow_state": "Draft",
        })

        return doc

    def run_validation(self, doc):
        doc.validate_leave_dates()

    def test_valid_full_day_leave(self):
        doc = self.create_leave_doc()

        self.run_validation(doc)

        self.assertFalse(doc.from_time)
        self.assertFalse(doc.to_time)

    def test_end_date_before_start_date(self):
        doc = self.create_leave_doc(
            from_date=add_days(today(), 2),
            to_date=add_days(today(), 1),
        )

        with self.assertRaises(frappe.ValidationError):
            self.run_validation(doc)

    def test_partial_day_must_be_single_date(self):
        doc = self.create_leave_doc(
            from_date=add_days(today(), 1),
            to_date=add_days(today(), 2),
            is_partial_day=1,
            from_time="09:00",
            to_time="13:00",
        )

        with self.assertRaises(frappe.ValidationError):
            self.run_validation(doc)

    def test_partial_day_requires_times(self):
        doc = self.create_leave_doc(
            is_partial_day=1,
        )

        with self.assertRaises(frappe.ValidationError):
            self.run_validation(doc)

    def test_end_time_must_be_after_start_time(self):
        doc = self.create_leave_doc(
            is_partial_day=1,
            from_time="14:00",
            to_time="10:00",
        )

        with self.assertRaises(frappe.ValidationError):
            self.run_validation(doc)

    def test_valid_partial_day_leave(self):
        doc = self.create_leave_doc(
            is_partial_day=1,
            from_time="09:00",
            to_time="13:00",
        )

        self.run_validation(doc)


# Database integration tests
from frappe.tests import IntegrationTestCase

# Use the existing Doctor records instead of generating linked test records.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Doctor", "User"]


class TestDoctorLeaveOverlapIntegration(IntegrationTestCase):

    def setUp(self):
        super().setUp()
        frappe.set_user("Administrator")
        self.created_leave_names = []

    def tearDown(self):
        frappe.set_user("Administrator")

        for name in reversed(self.created_leave_names):
            if frappe.db.exists("Doctor Leave Application", name):
                frappe.delete_doc(
                    "Doctor Leave Application",
                    name,
                    force=True,
                    ignore_permissions=True,
                )

        super().tearDown()

    def create_leave(
        self,
        from_date,
        to_date,
        is_partial_day=0,
        from_time=None,
        to_time=None,
    ):
        doc = frappe.get_doc({
            "doctype": "Doctor Leave Application",
            "doctor": "DOC-001",
            "leave_type": "Casual Leave",
            "from_date": from_date,
            "to_date": to_date,
            "is_partial_day": is_partial_day,
            "from_time": from_time,
            "to_time": to_time,
            "reason": "Automated overlap integration test",
            "workflow_state": "Draft",
        })

        doc.insert(ignore_permissions=True)
        self.created_leave_names.append(doc.name)

        return doc

    def mark_as_pending(self, doc):
        # Simulates the pending state for testing the overlap query.
        # The actual workflow remains inactive.
        frappe.db.set_value(
            "Doctor Leave Application",
            doc.name,
            "workflow_state",
            "Pending Approval",
        )

    def test_overlapping_full_day_leave_is_rejected(self):
        start = add_days(today(), 3650)

        existing = self.create_leave(
            start,
            add_days(start, 2),
        )

        self.mark_as_pending(existing)

        new_leave = frappe.get_doc({
            "doctype": "Doctor Leave Application",
            "doctor": "DOC-001",
            "leave_type": "Casual Leave",
            "from_date": add_days(start, 1),
            "to_date": add_days(start, 3),
            "reason": "Overlapping full-day leave test",
            "workflow_state": "Draft",
        })

        with self.assertRaises(frappe.ValidationError):
            new_leave.insert(ignore_permissions=True)

    def test_overlapping_partial_day_leave_is_rejected(self):
        leave_date = add_days(today(), 3651)

        existing = self.create_leave(
            leave_date,
            leave_date,
            is_partial_day=1,
            from_time="09:00",
            to_time="12:00",
        )

        self.mark_as_pending(existing)

        new_leave = frappe.get_doc({
            "doctype": "Doctor Leave Application",
            "doctor": "DOC-001",
            "leave_type": "Casual Leave",
            "from_date": leave_date,
            "to_date": leave_date,
            "is_partial_day": 1,
            "from_time": "11:00",
            "to_time": "13:00",
            "reason": "Overlapping partial-day leave test",
            "workflow_state": "Draft",
        })

        with self.assertRaises(frappe.ValidationError):
            new_leave.insert(ignore_permissions=True)

    def test_adjacent_partial_day_leave_is_allowed(self):
        leave_date = add_days(today(), 3652)

        existing = self.create_leave(
            leave_date,
            leave_date,
            is_partial_day=1,
            from_time="09:00",
            to_time="12:00",
        )

        self.mark_as_pending(existing)

        new_leave = self.create_leave(
            leave_date,
            leave_date,
            is_partial_day=1,
            from_time="12:00",
            to_time="14:00",
        )

        self.assertTrue(
            frappe.db.exists("Doctor Leave Application", new_leave.name)
        )

    def test_rejected_leave_does_not_block_new_leave(self):
        leave_date = add_days(today(), 3653)

        existing = self.create_leave(
            leave_date,
            leave_date,
        )

        frappe.db.set_value(
            "Doctor Leave Application",
            existing.name,
            "workflow_state",
            "Rejected",
        )

        new_leave = self.create_leave(
            leave_date,
            leave_date,
        )

        self.assertTrue(
            frappe.db.exists("Doctor Leave Application", new_leave.name)
        )


class TestDoctorLeaveAccessIntegration(IntegrationTestCase):

    IGNORE_TEST_RECORD_DEPENDENCIES = ["Doctor", "User"]

    def setUp(self):
        super().setUp()
        frappe.set_user("Administrator")
        self.created_leave_names = []

    def tearDown(self):
        frappe.set_user("Administrator")

        for name in reversed(self.created_leave_names):
            if frappe.db.exists("Doctor Leave Application", name):
                frappe.delete_doc(
                    "Doctor Leave Application",
                    name,
                    force=True,
                    ignore_permissions=True,
                )

        super().tearDown()

    def create_pending_leave(self):
        doc = frappe.get_doc({
            "doctype": "Doctor Leave Application",
            "doctor": "DOC-001",
            "leave_type": "Casual Leave",
            "from_date": "2099-01-01",
            "to_date": "2099-01-01",
            "reason": "Approval permission test",
            "workflow_state": "Draft",
        })

        doc.insert(ignore_permissions=True)
        self.created_leave_names.append(doc.name)

        frappe.db.set_value(
            "Doctor Leave Application",
            doc.name,
            "workflow_state",
            "Pending Approval",
        )

        doc.reload()
        return doc

    def test_doctor_can_use_own_profile(self):
        frappe.set_user("dr.arun@sunrisehospital.test")

        doc = frappe.new_doc("Doctor Leave Application")
        doc.doctor = "DOC-001"

        doc.validate_doctor_identity()

        self.assertEqual(doc.doctor, "DOC-001")

    def test_doctor_cannot_select_another_doctor(self):
        frappe.set_user("dr.arun@sunrisehospital.test")

        doc = frappe.new_doc("Doctor Leave Application")
        doc.doctor = "DOC-002"

        with self.assertRaises(frappe.ValidationError):
            doc.validate_doctor_identity()

    def test_guest_cannot_manage_doctor_leave(self):
        frappe.set_user("Guest")

        doc = frappe.new_doc("Doctor Leave Application")
        doc.doctor = "DOC-001"

        with self.assertRaises(frappe.ValidationError):
            doc.validate_doctor_identity()

    def test_doctor_cannot_approve_leave(self):
        doc = self.create_pending_leave()

        frappe.set_user("dr.arun@sunrisehospital.test")
        doc.workflow_state = "Approved"

        with self.assertRaises(frappe.ValidationError):
            doc.before_submit()

    def test_administrator_approval_sets_audit_fields(self):
        doc = self.create_pending_leave()

        frappe.set_user("Administrator")
        doc.workflow_state = "Approved"

        doc.before_submit()

        self.assertEqual(doc.approved_by, "Administrator")
        self.assertTrue(doc.approved_on)


class TestDoctorLeaveAppointmentBlocking(IntegrationTestCase):

    IGNORE_TEST_RECORD_DEPENDENCIES = ["Doctor", "User"]

    def setUp(self):
        super().setUp()
        frappe.set_user("Administrator")

    def create_approved_leave(
        self,
        day_offset,
        is_partial_day=0,
        from_time=None,
        to_time=None,
    ):
        leave_date = add_days(today(), day_offset)

        leave = frappe.get_doc({
            "doctype": "Doctor Leave Application",
            "doctor": "DOC-001",
            "leave_type": "Casual Leave",
            "from_date": leave_date,
            "to_date": leave_date,
            "is_partial_day": is_partial_day,
            "from_time": from_time,
            "to_time": to_time,
            "reason": "Appointment blocking integration test",
            "workflow_state": "Draft",
        })

        leave.insert(ignore_permissions=True)

        # Prepare a pending application for the approval hook.
        frappe.db.set_value(
            "Doctor Leave Application",
            leave.name,
            "workflow_state",
            "Pending Approval",
        )

        leave.reload()
        leave.workflow_state = "Approved"
        leave.submit()

        return leave, leave_date

    def create_appointment(self, appointment_date, appointment_time):
        doctor = frappe.get_doc("Doctor", "DOC-001")

        appointment = frappe.new_doc("Doctor Appointment")

        appointment.update({
            "doctor": "DOC-001",
            "department": doctor.department,
            "appointment_date": appointment_date,
            "appointment_time": appointment_time,
            "appointment_type": "New Consultation",
            "appointment_status": "Scheduled",
            "reason_for_visit": "Automated leave blocking test",
        })

        return appointment

    def test_full_day_approved_leave_blocks_appointment(self):
        leave, leave_date = self.create_approved_leave(4100)

        appointment = self.create_appointment(
            leave_date,
            "10:00:00",
        )

        with self.assertRaises(frappe.ValidationError):
            appointment.run_method("validate")

    def test_partial_day_leave_blocks_matching_time(self):
        leave, leave_date = self.create_approved_leave(
            4101,
            is_partial_day=1,
            from_time="09:00:00",
            to_time="12:00:00",
        )

        appointment = self.create_appointment(
            leave_date,
            "10:00:00",
        )

        with self.assertRaises(frappe.ValidationError):
            appointment.run_method("validate")

    def test_partial_day_leave_allows_time_after_leave(self):
        leave, leave_date = self.create_approved_leave(
            4102,
            is_partial_day=1,
            from_time="09:00:00",
            to_time="12:00:00",
        )

        appointment = self.create_appointment(
            leave_date,
            "13:00:00",
        )

        appointment.run_method("validate")

        self.assertTrue(appointment.doctor)

    def test_partial_day_leave_allows_exact_end_time(self):
        leave, leave_date = self.create_approved_leave(
            4103,
            is_partial_day=1,
            from_time="09:00:00",
            to_time="12:00:00",
        )

        appointment = self.create_appointment(
            leave_date,
            "12:00:00",
        )

        appointment.run_method("validate")

        self.assertTrue(appointment.doctor)

    def test_cancelled_leave_restores_availability(self):
        leave, leave_date = self.create_approved_leave(4104)

        leave_name = leave.name

        self.assertEqual(leave.docstatus, 1)

        leave.workflow_state = "Cancelled"
        leave.admin_remarks = "Automated cancellation test"
        leave.cancel()

        self.assertEqual(
            frappe.db.get_value(
                "Doctor Leave Application",
                leave_name,
                "docstatus",
            ),
            2,
        )

        from hospital_management.sunrise_hospital_management.doctype.doctor_leave_application.doctor_leave_application import (
            get_approved_leave_for_slot,
        )

        blocked_leave = get_approved_leave_for_slot(
            "DOC-001",
            leave_date,
            "10:00:00",
        )

        self.assertIsNone(blocked_leave)


class TestDoctorLeaveRemarksIntegration(IntegrationTestCase):

    IGNORE_TEST_RECORD_DEPENDENCIES = ["Doctor", "User"]

    def setUp(self):
        super().setUp()
        frappe.set_user("Administrator")
        self.created_leave_names = []

    def tearDown(self):
        frappe.set_user("Administrator")

        for name in reversed(self.created_leave_names):
            if not frappe.db.exists("Doctor Leave Application", name):
                continue

            doc = frappe.get_doc("Doctor Leave Application", name)

            if doc.docstatus == 1 and doc.workflow_state == "Approved":
                doc.workflow_state = "Cancelled"
                doc.admin_remarks = "Automated test cleanup"
                doc.cancel()

            if doc.docstatus != 1:
                frappe.delete_doc(
                    "Doctor Leave Application",
                    name,
                    force=True,
                    ignore_permissions=True,
                )

        super().tearDown()

    def create_approved_leave(self, day_offset):
        leave_date = add_days(today(), day_offset)

        doc = frappe.get_doc({
            "doctype": "Doctor Leave Application",
            "doctor": "DOC-001",
            "leave_type": "Casual Leave",
            "from_date": leave_date,
            "to_date": leave_date,
            "reason": "Administrator remarks test",
            "workflow_state": "Draft",
        })

        doc.insert(ignore_permissions=True)
        self.created_leave_names.append(doc.name)

        frappe.db.set_value(
            "Doctor Leave Application",
            doc.name,
            "workflow_state",
            "Pending Approval",
        )

        doc.reload()
        doc.workflow_state = "Approved"
        doc.submit()

        return doc

    def test_administrator_can_save_remarks_after_submission(self):
        doc = self.create_approved_leave(5000)

        doc.admin_remarks = "Cancellation requested by hospital administration."
        doc.save(ignore_permissions=True)
        doc.reload()

        self.assertEqual(
            doc.admin_remarks,
            "Cancellation requested by hospital administration.",
        )
        self.assertEqual(doc.docstatus, 1)

    def test_administrator_cannot_change_leave_reason_after_submission(self):
        doc = self.create_approved_leave(5001)

        doc.reason = "Unauthorized change after approval"

        with self.assertRaises(frappe.ValidationError):
            doc.save(ignore_permissions=True)
