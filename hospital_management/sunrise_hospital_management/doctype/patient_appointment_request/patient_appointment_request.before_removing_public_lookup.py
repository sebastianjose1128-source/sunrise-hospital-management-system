import re

import phonenumbers
from phonenumbers import NumberParseException, PhoneNumberFormat, PhoneNumberType
from datetime import datetime

import frappe
from frappe.model.document import Document
from frappe.utils import getdate, get_datetime, now_datetime
from hospital_management.sunrise_hospital_management.doctor_availability import is_slot_available



def is_valid_mobile_number_for_region(parsed, region):
    """Check that a valid number belongs to a mobile-number range."""

    if not phonenumbers.is_valid_number_for_region(parsed, region):
        return False

    # Indian mobile numbers must have 10 digits and begin with 6, 7, 8 or 9.
    if region == "IN":
        national_number = str(parsed.national_number)

        if not re.fullmatch(r"[6-9][0-9]{9}", national_number):
            return False

    number_type = phonenumbers.number_type(parsed)

    return number_type in (
        PhoneNumberType.MOBILE,
        PhoneNumberType.FIXED_LINE_OR_MOBILE,
    )


def parse_mobile_for_country(country_name, mobile_value):
    """Parse and validate a national-format mobile number."""

    if not country_name:
        frappe.throw("Please select a country for the mobile number.")

    country_code = frappe.db.get_value(
        "Country", country_name, "code"
    )

    region = (country_code or "").upper()

    if region not in phonenumbers.SUPPORTED_REGIONS:
        frappe.throw("The selected country does not have a supported phone region.")

    raw = str(mobile_value or "").strip()

    if not raw or raw.startswith(("+", "00")):
        frappe.throw(
            "Enter the national mobile number without the international calling code."
        )

    if not all(char.isdigit() or char.isspace() or char in "().-" for char in raw):
        frappe.throw("Enter a valid mobile number using digits only.")

    try:
        parsed = phonenumbers.parse(raw, region)
    except NumberParseException:
        frappe.throw("The mobile number is not valid for the selected country.")

    if not is_valid_mobile_number_for_region(parsed, region):
        frappe.throw("Enter a valid mobile number for the selected country.")

    return parsed


def get_mobile_e164(country_name, mobile_value):
    parsed = parse_mobile_for_country(country_name, mobile_value)

    return phonenumbers.format_number(
        parsed,
        PhoneNumberFormat.E164
    )



class PatientAppointmentRequest(Document):

    def validate(self):
        self.validate_mobile_number()
        self.validate_booking_details()

    def validate_mobile_number(self):
        parsed = parse_mobile_for_country(
            self.mobile_country,
            self.mobile_number
        )

        # Store the national-format number on the request.
        self.mobile_number = phonenumbers.format_number(
            parsed,
            PhoneNumberFormat.NATIONAL
        ).strip()

    def validate_booking_details(self):

        if not frappe.db.exists("Hospital Department", self.department):
            frappe.throw("Selected department does not exist.")

        department_active = frappe.db.get_value(
            "Hospital Department", self.department, "is_active"
        )

        if not department_active:
            frappe.throw("Selected department is inactive.")

        if not frappe.db.exists("Doctor", self.doctor):
            frappe.throw("Selected doctor does not exist.")

        doctor = frappe.get_doc("Doctor", self.doctor)

        if not doctor.is_active:
            frappe.throw("Selected doctor is currently unavailable.")

        if doctor.department != self.department:
            frappe.throw(
                "The selected doctor does not belong to the selected department."
            )

        # Validate the selected time against the live doctor schedule.
        try:
            appointment_time = datetime.strptime(
                self.appointment_time, "%I:%M %p"
            ).strftime("%H:%M:%S")
        except (TypeError, ValueError):
            frappe.throw("Please select a valid appointment time.")

        is_available, availability = is_slot_available(
            self.doctor,
            self.appointment_date,
            appointment_time,
        )

        if not is_available:
            status = availability.get("status")

            if status == "on_leave":
                frappe.throw(
                    f"{doctor.doctor_name} is on approved leave "
                    f"on {getdate(self.appointment_date)}. "
                    "Please select another available date."
                )

            if status == "no_schedule":
                frappe.throw(
                    "No consultation schedule is configured for this doctor "
                    "on the selected date."
                )

            if status == "fully_booked":
                frappe.throw(
                    "All consultation slots are booked for this date. "
                    "Please select another available date."
                )

            if status == "past":
                frappe.throw(
                    "The selected appointment date or time has already passed."
                )

            frappe.throw(
                "The selected time slot is no longer available. "
                "Please choose another available time."
            )

    def after_insert(self):

        # Only process submissions from the public Web Form.
        if not frappe.flags.in_web_form:
            return

        patient = self.get_or_create_patient()

        appointment_time = datetime.strptime(
            self.appointment_time, "%I:%M %p"
        ).strftime("%H:%M:%S")

        # Create the official Doctor Appointment.
        appointment = frappe.new_doc("Doctor Appointment")

        appointment.patient = patient.name
        appointment.appointment_date = self.appointment_date
        appointment.appointment_time = appointment_time
        appointment.appointment_type = self.appointment_type
        appointment.department = self.department
        appointment.doctor = self.doctor
        appointment.reason_for_visit = self.reason_for_visit
        appointment.appointment_status = "Scheduled"
        appointment.payment_status = "Not Billed"

        # Existing Doctor Appointment validation will:
        # - Check the date and time.
        # - Check doctor availability.
        # - Prevent duplicate bookings.
        # - Automatically fetch the consultation fee.
        appointment.insert(ignore_permissions=True)

        # The workflow requires new documents to begin in Scheduled.
        # The public booking has already passed server-side availability
        # validation, so this trusted server-side operation confirms it.
        appointment.db_set(
            "appointment_status",
            "Confirmed",
            update_modified=False
        )

        # Keep an audit trail for automatic confirmation.
        appointment.add_comment(
            "Workflow",
            "Automatically confirmed from public appointment booking."
        )

        # Link the generated appointment to the booking record.
        self.db_set(
            "doctor_appointment",
            appointment.name,
            update_modified=False
        )

    def get_or_create_patient(self):

        parsed = parse_mobile_for_country(
            self.mobile_country,
            self.mobile_number
        )

        patient_mobile = phonenumbers.format_number(
            parsed,
            PhoneNumberFormat.E164
        )

        national_number = str(parsed.national_number)
        calling_code = str(parsed.country_code)

        national_format = phonenumbers.format_number(
            parsed,
            PhoneNumberFormat.NATIONAL
        )

        # Match the normalized value and common legacy formats.
        mobile_candidates = list({
            patient_mobile,
            self.mobile_number.strip(),
            national_number,
            national_format,
            re.sub(r"\D", "", national_format),
            f"{calling_code}{national_number}",
            f"+{calling_code} {national_number}",
        })

        matches = frappe.get_all(
            "Patient",
            filters={"mobile_number": ["in", mobile_candidates]},
            fields=["name"],
            limit=2
        )

        if len(matches) > 1:
            frappe.throw(
                "Multiple patient records use this mobile number. "
                "Please contact the hospital."
            )

        if matches:
            patient = frappe.get_doc("Patient", matches[0].name)

            # Avoid accidentally linking a family member's record.
            if (
                patient.patient_name.strip().casefold()
                != self.patient_name.strip().casefold()
                or getdate(patient.date_of_birth)
                != getdate(self.date_of_birth)
            ):
                frappe.throw(
                    "This mobile number is already registered to another "
                    "patient. Please contact the hospital."
                )

            if not patient.is_active:
                frappe.throw("This patient record is inactive.")

            if not patient.customer:
                customer = self.create_customer(patient.patient_name)
                patient.customer = customer.name
                patient.save(ignore_permissions=True)

            return patient

        # Create an ERPNext Customer for the new patient.
        customer = self.create_customer(self.patient_name)

        # Create the new Patient record.
        patient = frappe.new_doc("Patient")

        patient.patient_name = self.patient_name
        patient.date_of_birth = self.date_of_birth
        patient.gender = self.gender
        patient.mobile_number = patient_mobile
        patient.email = self.email
        patient.allergy_status = "Not Assessed"
        patient.is_active = 1
        patient.customer = customer.name

        patient.insert(ignore_permissions=True)

        return patient

    def create_customer(self, customer_name):

        customer = frappe.new_doc("Customer")

        customer.customer_name = customer_name
        customer.customer_type = "Individual"
        customer.customer_group = "Individual"
        customer.territory = "India"

        customer.insert(ignore_permissions=True)

        return customer
@frappe.whitelist(allow_guest=True)
def get_active_doctors_for_department(department):

    if not department:
        return []

    if not frappe.db.exists("Hospital Department", department):
        return []

    doctors = frappe.get_all(
        "Doctor",
        filters={
            "department": department,
            "is_active": 1
        },
        fields=["name", "doctor_name"],
        order_by="doctor_name asc",
        limit=100
    )

    return [
        {
            "label": doctor.doctor_name,
            "value": doctor.name
        }
        for doctor in doctors
    ]

@frappe.whitelist(allow_guest=True)
def get_country_calling_details(country):
    """Return calling-code information for a Country record."""

    if not country:
        return None

    region = frappe.db.get_value("Country", country, "code")
    region = (region or "").upper()

    if region not in phonenumbers.SUPPORTED_REGIONS:
        return None

    calling_code = phonenumbers.country_code_for_region(region)

    if not calling_code:
        return None

    return {
        "country": country,
        "region": region,
        "calling_code": f"+{calling_code}",
    }



@frappe.whitelist(allow_guest=True)
def get_mobile_countries():
    """Return supported countries and their international calling codes."""

    countries = frappe.get_all(
        "Country",
        fields=["name", "code"],
        order_by="name asc"
    )

    result = []

    for country in countries:
        region = (country.code or "").upper()

        if region not in phonenumbers.SUPPORTED_REGIONS:
            continue

        calling_code = phonenumbers.country_code_for_region(region)

        if calling_code:
            result.append({
                "name": country.name,
                "region": region,
                "calling_code": f"+{calling_code}",
                "label": f"{country.name} (+{calling_code})",
            })

    return result


@frappe.whitelist(allow_guest=True)
def validate_public_mobile_number(country, mobile_number):
    """
    Live validation only.

    Never use frappe.throw() here because partial numbers are expected
    while the visitor is typing.
    """

    details = get_country_calling_details(country)

    if not details:
        return {"valid": False}

    raw = str(mobile_number or "").strip()
    region = details["region"]

    if (
        not raw
        or raw.startswith(("+", "00"))
        or not re.fullmatch(r"[0-9\s().-]+", raw)
    ):
        return {
            "valid": False,
            "calling_code": details["calling_code"],
        }

    try:
        parsed = phonenumbers.parse(raw, region)
    except NumberParseException:
        return {
            "valid": False,
            "calling_code": details["calling_code"],
        }

    valid = is_valid_mobile_number_for_region(
        parsed, region
    )

    if not valid:
        return {
            "valid": False,
            "calling_code": details["calling_code"],
        }

    return {
        "valid": True,
        "calling_code": details["calling_code"],
        "international_number": phonenumbers.format_number(
            parsed,
            PhoneNumberFormat.E164
        ),
    }



@frappe.whitelist(allow_guest=True)
def lookup_patient_by_mobile(country, mobile_number):
    """
    Look up an existing patient using a validated mobile number.

    Only basic registration details are returned.
    Medical history and treatment information are never exposed.
    """

    details = get_country_calling_details(country)

    if not details:
        return {"status": "invalid_number"}

    raw = str(mobile_number or "").strip()
    region = details["region"]

    if (
        not raw
        or raw.startswith(("+", "00"))
        or not re.fullmatch(r"[0-9\s().-]+", raw)
    ):
        return {"status": "invalid_number"}

    try:
        parsed = phonenumbers.parse(raw, region)
    except NumberParseException:
        return {"status": "invalid_number"}

    if not is_valid_mobile_number_for_region(parsed, region):
        return {"status": "invalid_number"}

    patient_mobile = phonenumbers.format_number(
        parsed,
        PhoneNumberFormat.E164
    )

    national_number = str(parsed.national_number)
    calling_code = str(parsed.country_code)

    national_format = phonenumbers.format_number(
        parsed,
        PhoneNumberFormat.NATIONAL
    )

    mobile_candidates = list({
        patient_mobile,
        raw,
        national_number,
        national_format,
        re.sub(r"\D", "", national_format),
        f"{calling_code}{national_number}",
        f"+{calling_code} {national_number}",
    })

    matches = frappe.get_all(
        "Patient",
        filters={
            "mobile_number": ["in", mobile_candidates]
        },
        fields=["name"],
        limit=2
    )

    if len(matches) > 1:
        return {"status": "multiple_matches"}

    if not matches:
        return {"status": "not_found"}

    patient = frappe.db.get_value(
        "Patient",
        matches[0].name,
        [
            "patient_name",
            "date_of_birth",
            "gender",
            "is_active"
        ],
        as_dict=True
    )

    if not patient or not patient.is_active:
        return {"status": "inactive"}

    return {
        "status": "found",
        "patient": {
            "patient_name": patient.patient_name or "",
            "date_of_birth": (
                getdate(patient.date_of_birth).isoformat()
                if patient.date_of_birth else ""
            ),
            "gender": patient.gender or ""
        }
    }
