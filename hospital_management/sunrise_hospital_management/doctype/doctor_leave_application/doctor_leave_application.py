import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, now_datetime

from datetime import datetime, time, timedelta


# =========================================================
# CONFIGURATION
# =========================================================

ACTIVE_LEAVE_STATES = [
    "Pending Approval",
    "Approved"
]

OPEN_APPOINTMENT_STATUSES = [
    "Scheduled",
    "Confirmed",
    "Checked In"
]


# =========================================================
# TIME UTILITIES
# =========================================================

def parse_time(value):
    """Convert supported time values into datetime.time."""

    if isinstance(value, time):
        return value

    if isinstance(value, timedelta):
        seconds = int(value.total_seconds()) % 86400
        return (datetime.min + timedelta(seconds=seconds)).time()

    if not value:
        frappe.throw(_("Time value is required."))

    value = str(value).strip()

    for fmt in ("%H:%M:%S", "%H:%M", "%I:%M %p"):
        try:
            return datetime.strptime(value, fmt).time()
        except ValueError:
            continue

    frappe.throw(_("Invalid time: {0}").format(value))


# =========================================================
# APPROVED LEAVE SLOT CHECK
# =========================================================

def get_approved_leave_for_slot(
    doctor,
    appointment_date,
    appointment_time
):
    """
    Return the approved leave record blocking an appointment slot.

    Full-day leave blocks every slot.
    Partial-day leave blocks only its specified time range.
    """

    if not doctor or not appointment_date:
        return None

    appointment_date = getdate(appointment_date)

    if appointment_time:
        appointment_time = parse_time(appointment_time)

    leaves = frappe.get_all(
        "Doctor Leave Application",
        filters={
            "doctor": doctor,
            "docstatus": 1,
            "workflow_state": "Approved",
            "from_date": ["<=", appointment_date],
            "to_date": [">=", appointment_date]
        },
        fields=[
            "name",
            "is_partial_day",
            "from_time",
            "to_time"
        ]
    )

    for leave in leaves:

        # Full-day leave blocks all appointment times.
        if not leave.is_partial_day:
            return leave.name

        if not appointment_time:
            continue

        # Treat incomplete legacy partial-day data safely.
        if not leave.from_time or not leave.to_time:
            return leave.name

        start = parse_time(leave.from_time)
        end = parse_time(leave.to_time)

        if start <= appointment_time < end:
            return leave.name

    return None


# =========================================================
# DOCTOR LEAVE APPLICATION CONTROLLER
# =========================================================

class DoctorLeaveApplication(Document):

    # -----------------------------------------------------
    # INITIALIZATION
    # -----------------------------------------------------

    def before_insert(self):

        if not self.workflow_state:
            self.workflow_state = "Draft"

    # -----------------------------------------------------
    # MAIN VALIDATION
    # -----------------------------------------------------

    def validate(self):

        self.validate_doctor_identity()
        self.validate_leave_dates()
        self.validate_workflow_transition()
        self.validate_overlapping_leave()
        self.protect_approval_fields()

    # =====================================================
    # USER AND DOCTOR VALIDATION
    # =====================================================

    def is_admin_user(self):

        roles = set(frappe.get_roles(frappe.session.user))

        return (
            frappe.session.user == "Administrator"
            or "Hospital Administrator" in roles
        )

    def validate_doctor_identity(self):

        user = frappe.session.user
        roles = set(frappe.get_roles(user))

        is_doctor = (
            "Doctor" in roles
            and not self.is_admin_user()
        )

        if is_doctor:

            linked_doctor = frappe.db.get_value(
                "Doctor",
                {"custom_user_account": user},
                "name"
            )

            if not linked_doctor:

                frappe.throw(
                    _("Your login account is not linked to a Doctor record.")
                )

            if self.doctor and self.doctor != linked_doctor:

                frappe.throw(
                    _("You can only apply for leave for your own Doctor profile.")
                )

            self.doctor = linked_doctor

        elif not self.is_admin_user():

            frappe.throw(
                _("You are not authorized to create or manage doctor leave requests.")
            )

        if not self.doctor:
            frappe.throw(_("Please select a Doctor."))

        if not frappe.db.exists("Doctor", self.doctor):
            frappe.throw(_("Selected Doctor does not exist."))

        # Prevent changing the Doctor on an existing application.
        if not self.is_new():

            previous_doctor = frappe.db.get_value(
                self.doctype,
                self.name,
                "doctor"
            )

            if (
                previous_doctor
                and previous_doctor != self.doctor
            ):

                frappe.throw(
                    _("The Doctor linked to a leave request cannot be changed.")
                )

    # =====================================================
    # LEAVE DATE AND TIME VALIDATION
    # =====================================================

    def validate_leave_dates(self):

        if not self.from_date or not self.to_date:

            frappe.throw(
                _("Both leave dates are required.")
            )

        start_date = getdate(self.from_date)
        end_date = getdate(self.to_date)

        # To Date cannot be earlier than From Date.
        if end_date < start_date:

            frappe.throw(
                _("To Date cannot be earlier than From Date.")
            )

        # Identify the previously saved workflow state.
        previous_state = None

        if not self.is_new():

            previous_state = frappe.db.get_value(
                self.doctype,
                self.name,
                "workflow_state"
            )

        current_state = self.workflow_state or "Draft"

        # Past dates are rejected for new requests and
        # requests being edited or resubmitted by doctors.
        is_initial_submission = (
            current_state == "Pending Approval"
            and previous_state in ("Draft", "Rejected")
        )

        is_editable_state = (
            current_state in ("Draft", "Rejected")
        )

        if self.is_new() or is_editable_state or is_initial_submission:

            if start_date < getdate():

                frappe.throw(
                    _(
                        "From Date cannot be in the past. "
                        "Please select today or a future date."
                    )
                )

        # ---------------------------------------------
        # PARTIAL-DAY VALIDATION
        # ---------------------------------------------

        if self.is_partial_day:

            if start_date != end_date:

                frappe.throw(
                    _("Partial-day leave must be for a single date.")
                )

            if not self.from_time or not self.to_time:

                frappe.throw(
                    _(
                        "From Time and To Time are required "
                        "for partial-day leave."
                    )
                )

            start_time = parse_time(self.from_time)
            end_time = parse_time(self.to_time)

            if end_time <= start_time:

                frappe.throw(
                    _("To Time must be later than From Time.")
                )

        else:

            # Full-day leave must not retain partial-day times.
            self.from_time = None
            self.to_time = None

    # =====================================================
    # WORKFLOW SECURITY
    # =====================================================

    def validate_workflow_transition(self):

        user = frappe.session.user
        user_roles = set(frappe.get_roles(user))

        is_doctor = (
            "Doctor" in user_roles
            and not self.is_admin_user()
        )

        is_admin = self.is_admin_user()

        current_state = self.workflow_state or "Draft"

        if self.is_new():

            if current_state != "Draft":

                frappe.throw(
                    _("New leave applications must begin in Draft state.")
                )

            return

        previous_state = frappe.db.get_value(
            self.doctype,
            self.name,
            "workflow_state"
        )

        if not previous_state:
            return

        # ---------------------------------------------
        # NO STATE CHANGE
        # ---------------------------------------------

        if previous_state == current_state:

            if previous_state in ("Draft", "Rejected"):

                if not is_doctor and not is_admin:
                    frappe.throw(
                        _("You are not authorized to edit this request.")
                    )

            elif previous_state == "Pending Approval":

                if not is_admin:
                    frappe.throw(
                        _("Only Hospital Administrators can review pending requests.")
                    )

            elif previous_state == "Approved":

                if not is_admin:
                    frappe.throw(
                        _("Only Hospital Administrators can update administrator remarks.")
                    )

                changed_fields = self._get_changed_fieldnames_from_db()

                if (
                    changed_fields != ["admin_remarks"]
                    or not self.admin_remarks
                    or not self.admin_remarks.strip()
                ):
                    frappe.throw(
                        _("Approved leave records cannot be edited except for Administrator Remarks.")
                    )

            else:
                frappe.throw(
                    _("Approved or cancelled leave records cannot be edited directly.")
                )

            return

        allowed_transitions = {

            ("Draft", "Pending Approval"): "Doctor",

            ("Rejected", "Pending Approval"): "Doctor",

            ("Pending Approval", "Approved"): "Hospital Administrator",

            ("Pending Approval", "Rejected"): "Hospital Administrator",

            ("Approved", "Cancelled"): "Hospital Administrator"

        }

        required_role = allowed_transitions.get(
            (previous_state, current_state)
        )

        if not required_role:

            frappe.throw(
                _("Invalid leave application workflow transition.")
            )

        # System Administrator override.
        if user == "Administrator":
            return

        if required_role == "Doctor" and not is_doctor:

            frappe.throw(
                _(
                    "Only the Doctor can submit or resubmit "
                    "a leave application."
                )
            )

        if (
            required_role == "Hospital Administrator"
            and "Hospital Administrator" not in user_roles
        ):

            frappe.throw(
                _(
                    "Only a Hospital Administrator "
                    "can perform this action."
                )
            )

    # =====================================================
    # OVERLAPPING LEAVE PREVENTION
    # =====================================================

    def validate_overlapping_leave(self):

        if not self.doctor:
            return

        if self.workflow_state in ("Rejected", "Cancelled"):
            return

        filters = {

            "doctor": self.doctor,

            "workflow_state": ["in", ACTIVE_LEAVE_STATES],

            "from_date": ["<=", self.to_date],

            "to_date": [">=", self.from_date]

        }

        if self.name:

            filters["name"] = ["!=", self.name]

        existing_leaves = frappe.get_all(
            "Doctor Leave Application",
            filters=filters,
            fields=[
                "name",
                "from_date",
                "to_date",
                "is_partial_day",
                "from_time",
                "to_time"
            ]
        )

        for leave in existing_leaves:

            overlap_start = max(
                getdate(self.from_date),
                getdate(leave.from_date)
            )

            overlap_end = min(
                getdate(self.to_date),
                getdate(leave.to_date)
            )

            if overlap_start > overlap_end:
                continue

            # Full-day leave conflicts with any overlapping leave.
            if (
                not self.is_partial_day
                or not leave.is_partial_day
            ):

                frappe.throw(
                    _(
                        "This Doctor already has an overlapping "
                        "leave request: {0}"
                    ).format(leave.name)
                )

            # Partial-day leave records must have valid times.
            if not leave.from_time or not leave.to_time:

                frappe.throw(
                    _(
                        "An existing partial-day leave has incomplete "
                        "time information: {0}"
                    ).format(leave.name)
                )

            current_start = parse_time(self.from_time)
            current_end = parse_time(self.to_time)

            existing_start = parse_time(leave.from_time)
            existing_end = parse_time(leave.to_time)

            # Overlapping time ranges are not allowed.
            if (
                current_start < existing_end
                and existing_start < current_end
            ):

                frappe.throw(
                    _(
                        "This Doctor already has an overlapping "
                        "partial-day leave: {0}"
                    ).format(leave.name)
                )

    # =====================================================
    # APPROVAL FIELD PROTECTION
    # =====================================================

    def protect_approval_fields(self):

        if self.workflow_state == "Approved":
            return

        if not self.is_new():

            previous = frappe.db.get_value(
                self.doctype,
                self.name,
                ["approved_by", "approved_on"],
                as_dict=True
            )

            if previous:

                self.approved_by = previous.approved_by
                self.approved_on = previous.approved_on

    # =====================================================
    # EXISTING APPOINTMENT CONFLICT CHECK
    # =====================================================

    def validate_existing_appointments(self):

        appointments = frappe.get_all(
            "Doctor Appointment",
            filters=[
                ["doctor", "=", self.doctor],
                ["appointment_date", ">=", self.from_date],
                ["appointment_date", "<=", self.to_date],
                [
                    "appointment_status",
                    "in",
                    OPEN_APPOINTMENT_STATUSES
                ]
            ],
            fields=[
                "name",
                "appointment_date",
                "appointment_time",
                "appointment_status"
            ]
        )

        conflicts = []

        for appointment in appointments:

            # Full-day leave affects every appointment.
            if not self.is_partial_day:

                conflicts.append(appointment)
                continue

            if not appointment.appointment_time:

                conflicts.append(appointment)
                continue

            appointment_time = parse_time(
                appointment.appointment_time
            )

            if (
                parse_time(self.from_time)
                <= appointment_time
                < parse_time(self.to_time)
            ):

                conflicts.append(appointment)

        if conflicts:

            details = "\n".join(
                [
                    (
                        f"{item.name} - "
                        f"{item.appointment_date} "
                        f"{item.appointment_time}"
                    )
                    for item in conflicts
                ]
            )

            frappe.throw(
                _(
                    "Leave cannot be approved while the following "
                    "appointments are unresolved. Reschedule or "
                    "reassign them before approving leave:"
                )
                + "\n"
                + details
            )

    # =====================================================
    # APPROVAL
    # =====================================================

    def before_submit(self):

        if self.workflow_state != "Approved":

            frappe.throw(
                _("A leave application can only be submitted after approval.")
            )

        previous_state = frappe.db.get_value(
            self.doctype,
            self.name,
            "workflow_state"
        )

        if previous_state != "Pending Approval":

            frappe.throw(
                _("Only pending leave applications can be approved.")
            )

        if not self.is_admin_user():

            frappe.throw(
                _("Only Hospital Administrators can approve leave.")
            )

        # Prevent approval while affected appointments remain unresolved.
        self.validate_existing_appointments()

        self.approved_by = frappe.session.user
        self.approved_on = now_datetime()

    # =====================================================
    # CANCELLATION
    # =====================================================

    def before_cancel(self):

        if self.workflow_state != "Cancelled":

            frappe.throw(
                _("Use the Cancel Approved Leave workflow action.")
            )

        if not self.is_admin_user():

            frappe.throw(
                _("Only Hospital Administrators can cancel approved leave.")
            )

        if (
            not self.admin_remarks
            or not self.admin_remarks.strip()
        ):

            frappe.throw(
                _(
                    "Please enter a cancellation reason "
                    "in Administrator Remarks."
                )
            )

        previous_state = frappe.db.get_value(
            self.doctype,
            self.name,
            "workflow_state"
        )

        if previous_state != "Approved":

            frappe.throw(
                _("Only approved leave applications can be cancelled.")
            )

    # =====================================================
    # PROTECT SUBMITTED RECORDS
    # =====================================================

    def _get_changed_fieldnames_from_db(self):

        previous_doc = frappe.get_doc(
            self.doctype,
            self.name
        )

        return [
            df.fieldname
            for df in self.meta.fields
            if self.get(df.fieldname) != previous_doc.get(df.fieldname)
        ]

    def before_update_after_submit(self):

        changed_fields = self._get_changed_fieldnames_from_db()

        if (
            self.workflow_state == "Approved"
            and self.is_admin_user()
            and changed_fields == ["admin_remarks"]
            and self.admin_remarks
            and self.admin_remarks.strip()
        ):
            return

        frappe.throw(
            _("Approved leave records are locked. Only Administrator Remarks can be updated before cancellation.")
        )

@frappe.whitelist()
def get_logged_in_doctor():

    user = frappe.session.user

    if user == "Guest":

        frappe.throw(
            _("Please log in to access your doctor profile.")
        )

    roles = set(frappe.get_roles(user))

    if (
        "Doctor" not in roles
        or roles.intersection({
            "System Manager",
            "Hospital Administrator"
        })
    ):

        frappe.throw(
            _("This function is available only to doctor accounts.")
        )

    doctor = frappe.db.get_value(
        "Doctor",
        {"custom_user_account": user},
        ["name", "doctor_name", "is_active"],
        as_dict=True
    )

    if not doctor:

        frappe.throw(
            _("Your login account is not linked to a Doctor record.")
        )

    if not doctor.is_active:

        frappe.throw(
            _("Your Doctor profile is inactive.")
        )

    return {
        "name": doctor.name,
        "doctor_name": doctor.doctor_name
    }