import re
import hashlib
import hmac
import secrets

import phonenumbers
from phonenumbers import NumberParseException, PhoneNumberFormat, PhoneNumberType
from datetime import datetime, timedelta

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

        if frappe.flags.in_web_form:
            validate_online_booking_authorization(self)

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
        appointment_type = self.determine_appointment_type(patient.name)

        # Store the automatically determined type.
        self.appointment_type = appointment_type
        self.db_set(
            "appointment_type",
            appointment_type,
            update_modified=False
        )

        appointment.appointment_type = appointment_type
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

        # A successful public booking consumes its one-time PIN token.
        consume_online_booking_token(
            self.custom_patient_fetch_token
        )

    def determine_appointment_type(self, patient_name):
        """Classify first-time and returning patients automatically."""

        today = getdate()

        previous_appointment = frappe.db.exists(
            "Doctor Appointment",
            {
                "patient": patient_name,
                "appointment_date": ["<", today],
                "appointment_status": ["not in", ["Cancelled", "No Show"]]
            }
        )

        # A completed or checked-in appointment earlier today
        # also makes this patient a returning patient.
        if not previous_appointment:
            previous_appointment = frappe.db.exists(
                "Doctor Appointment",
                {
                    "patient": patient_name,
                    "appointment_date": today,
                    "appointment_status": ["in", ["Checked In", "Completed"]]
                }
            )

        return "Follow-up" if previous_appointment else "New Consultation"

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



# ==================================================
# SUNRISE ONLINE BOOKING PIN
# ==================================================

def _online_booking_mobile_candidates(parsed, raw):
    national = phonenumbers.format_number(
        parsed,
        PhoneNumberFormat.NATIONAL
    )

    national_digits = re.sub(r"\D", "", national)
    national_number = str(parsed.national_number)
    calling_code = str(parsed.country_code)

    return list({
        phonenumbers.format_number(parsed, PhoneNumberFormat.E164),
        str(raw or "").strip(),
        national_number,
        national,
        national_digits,
        f"{calling_code}{national_number}",
        f"+{calling_code} {national_number}",
    })


def _online_booking_pin_hash(pin):
    salt = secrets.token_hex(16)
    iterations = 310000

    derived = hashlib.pbkdf2_hmac(
        "sha256",
        pin.encode("utf-8"),
        salt.encode("utf-8"),
        iterations
    )

    return (
        f"pbkdf2_sha256${iterations}${salt}${derived.hex()}"
    )


def _verify_online_booking_pin(pin, stored_hash):
    try:
        algorithm, iterations, salt, expected = stored_hash.split("$")

        if algorithm != "pbkdf2_sha256":
            return False

        derived = hashlib.pbkdf2_hmac(
            "sha256",
            pin.encode("utf-8"),
            salt.encode("utf-8"),
            int(iterations)
        )

        return hmac.compare_digest(
            derived.hex(),
            expected
        )

    except (ValueError, TypeError, AttributeError):
        return False


def _issue_online_booking_token(patient_name, mobile_e164):
    token = secrets.token_urlsafe(32)

    frappe.cache().set_value(
        "sunrise_online_booking_pin:" + token,
        {
            "patient": patient_name,
            "mobile": mobile_e164,
        },
        expires_in_sec=1800
    )

    return token


def validate_online_booking_authorization(request):
    token = str(
        request.get("custom_patient_fetch_token") or ""
    ).strip()

    if not token:
        frappe.throw(
            "Please fetch your patient details or create your online "
            "booking PIN before submitting."
        )

    authorization = frappe.cache().get_value(
        "sunrise_online_booking_pin:" + token
    )

    if not authorization:
        frappe.throw(
            "Your patient verification has expired. "
            "Please fetch your details again."
        )

    mobile_e164 = get_mobile_e164(
        request.mobile_country,
        request.mobile_number
    )

    if authorization.get("mobile") != mobile_e164:
        frappe.throw(
            "Patient verification does not match this mobile number. "
            "Please fetch your details again."
        )

    if not frappe.db.exists(
        "Patient",
        authorization.get("patient")
    ):
        frappe.throw("Patient record could not be verified.")


def consume_online_booking_token(token):
    if token:
        frappe.cache().delete_value(
            "sunrise_online_booking_pin:" + str(token)
        )


def _find_online_booking_patient(parsed, raw):
    candidates = _online_booking_mobile_candidates(
        parsed,
        raw
    )

    matches = frappe.get_all(
        "Patient",
        filters={
            "mobile_number": ["in", candidates]
        },
        fields=["name"],
        limit=2
    )

    return matches


@frappe.whitelist(allow_guest=True)
def validate_patient_registration_contact(
    country, mobile_number, email=None
):
    """Validate registration contact details without creating records."""

    try:
        parse_mobile_for_country(country, mobile_number)
    except Exception:
        return {"status": "invalid_number"}

    email = str(email or "").strip()

    if email:
        try:
            validated_email = frappe.utils.validate_email_address(
                email, throw=True
            )
        except Exception:
            return {"status": "invalid_email"}

        if not validated_email or "," in validated_email:
            return {"status": "invalid_email"}

    return {"status": "success"}


@frappe.whitelist(allow_guest=True)
def setup_online_booking_pin(
    country,
    mobile_number,
    patient_name,
    date_of_birth,
    gender,
    pin,
    confirm_pin,
    email=None
):
    """First-time online PIN setup for an existing or new patient."""

    patient_name = str(patient_name or "").strip()
    pin = str(pin or "").strip()
    confirm_pin = str(confirm_pin or "").strip()
    email = str(email or "").strip()

    # Validate optional email before creating any records.
    if email:
        try:
            email = frappe.utils.validate_email_address(
                email, throw=True
            )
        except Exception:
            return {"status": "invalid_email"}

        if not email or "," in email:
            return {"status": "invalid_email"}

    if not patient_name or not date_of_birth or not gender:
        return {"status": "missing_details"}

    if not re.fullmatch(r"[0-9]{6}", pin):
        return {"status": "invalid_pin"}

    if pin != confirm_pin:
        return {"status": "pin_mismatch"}

    try:
        parsed = parse_mobile_for_country(
            country,
            mobile_number
        )
    except Exception:
        return {"status": "invalid_number"}

    if getdate(date_of_birth) > getdate(now_datetime()):
        return {"status": "invalid_date_of_birth"}

    mobile_e164 = phonenumbers.format_number(
        parsed,
        PhoneNumberFormat.E164
    )

    matches = _find_online_booking_patient(
        parsed,
        mobile_number
    )

    if len(matches) > 1:
        return {"status": "multiple_matches"}

    if matches:
        patient = frappe.get_doc(
            "Patient",
            matches[0].name
        )

        if not patient.is_active:
            return {"status": "inactive"}

        if (
            patient.patient_name.strip().casefold()
            != patient_name.casefold()
            or getdate(patient.date_of_birth)
            != getdate(date_of_birth)
        ):
            return {"status": "details_mismatch"}

        if patient.custom_online_booking_pin_hash:
            return {"status": "pin_already_set"}

    else:
        # First-time registration of a new patient.
        customer = frappe.new_doc("Customer")
        customer.customer_name = patient_name
        customer.customer_type = "Individual"
        customer.customer_group = "Individual"
        customer.territory = "India"
        customer.insert(ignore_permissions=True)

        patient = frappe.new_doc("Patient")
        patient.patient_name = patient_name
        patient.date_of_birth = date_of_birth
        patient.gender = gender
        patient.mobile_number = mobile_e164
        patient.email = email
        patient.allergy_status = "Not Assessed"
        patient.is_active = 1
        patient.customer = customer.name

        patient.insert(ignore_permissions=True)

    patient.custom_online_booking_pin_hash = (
        _online_booking_pin_hash(pin)
    )
    patient.custom_online_booking_pin_failed_attempts = 0
    patient.custom_online_booking_pin_locked_until = None
    patient.save(ignore_permissions=True)

    token = _issue_online_booking_token(
        patient.name,
        mobile_e164
    )
    portal_token = _issue_patient_portal_session(
        patient, mobile_e164, country, mobile_number
    )

    return {
        "status": "success",
        "message": "Online booking PIN created successfully.",
        "portal_token": portal_token,
        "token": token,
        "patient": {
            "patient_name": patient.patient_name,
            "date_of_birth": str(patient.date_of_birth),
            "gender": patient.gender,
            "email": patient.email or "",
        }
    }


@frappe.whitelist(allow_guest=True)
def fetch_patient_by_mobile_and_pin(
    country,
    mobile_number,
    pin
):
    """Verify returning patient's mobile number and booking PIN."""

    pin = str(pin or "").strip()

    if not re.fullmatch(r"[0-9]{6}", pin):
        return {"status": "invalid_credentials"}

    try:
        parsed = parse_mobile_for_country(
            country,
            mobile_number
        )
    except Exception:
        return {"status": "invalid_credentials"}

    mobile_e164 = phonenumbers.format_number(
        parsed,
        PhoneNumberFormat.E164
    )

    matches = _find_online_booking_patient(
        parsed,
        mobile_number
    )

    # Do not reveal whether a phone number is registered.
    if len(matches) != 1:
        return {"status": "invalid_credentials"}

    patient = frappe.get_doc(
        "Patient",
        matches[0].name
    )

    if not patient.is_active:
        return {"status": "invalid_credentials"}

    stored_hash = patient.custom_online_booking_pin_hash

    if not stored_hash:
        return {"status": "pin_not_set"}

    locked_until = patient.custom_online_booking_pin_locked_until

    if locked_until:
        if get_datetime(locked_until) > now_datetime():
            return {"status": "temporarily_locked"}

    if not _verify_online_booking_pin(
        pin,
        stored_hash
    ):
        attempts = (
            patient.custom_online_booking_pin_failed_attempts or 0
        ) + 1

        updates = {
            "custom_online_booking_pin_failed_attempts": attempts
        }

        if attempts >= 5:
            updates.update({
                "custom_online_booking_pin_locked_until":
                    now_datetime() + timedelta(minutes=15),
                "custom_online_booking_pin_failed_attempts": 0
            })

        frappe.db.set_value(
            "Patient",
            patient.name,
            updates,
            update_modified=False
        )

        if attempts >= 5:
            return {"status": "temporarily_locked"}

        return {"status": "invalid_credentials"}

    frappe.db.set_value(
        "Patient",
        patient.name,
        {
            "custom_online_booking_pin_failed_attempts": 0,
            "custom_online_booking_pin_locked_until": None
        },
        update_modified=False
    )

    token = _issue_online_booking_token(
        patient.name,
        mobile_e164
    )
    portal_token = _issue_patient_portal_session(
        patient, mobile_e164, country, mobile_number
    )

    return {
        "status": "success",
        "portal_token": portal_token,
        "token": token,
        "patient": {
            "patient_name": patient.patient_name,
            "date_of_birth": str(patient.date_of_birth),
            "gender": patient.gender,
            "email": patient.email or "",
        }
    }



# SUNRISE VERIFIED PATIENT IDENTITY CHECK
def validate_online_booking_authorization(request):
    token = str(
        request.get("custom_patient_fetch_token") or ""
    ).strip()

    if not token:
        frappe.throw(
            "Please create your booking PIN or fetch your patient details first."
        )

    authorization = frappe.cache().get_value(
        "sunrise_online_booking_pin:" + token
    )

    if not authorization:
        frappe.throw(
            "Patient verification expired. Please verify again."
        )

    patient_name = authorization.get("patient")

    if not patient_name or not frappe.db.exists("Patient", patient_name):
        frappe.throw("Patient verification could not be completed.")

    patient = frappe.get_doc("Patient", patient_name)

    if not patient.is_active:
        frappe.throw("This patient record is inactive.")

    parsed = parse_mobile_for_country(
        request.mobile_country,
        request.mobile_number
    )

    mobile_e164 = phonenumbers.format_number(
        parsed,
        PhoneNumberFormat.E164
    )

    if authorization.get("mobile") != mobile_e164:
        frappe.throw(
            "The verified mobile number does not match the booking."
        )

    mobile_candidates = _online_booking_mobile_candidates(
        parsed,
        request.mobile_number
    )

    if str(patient.mobile_number or "").strip() not in mobile_candidates:
        frappe.throw(
            "This booking PIN belongs to a different patient record."
        )

    if (
        patient.patient_name.strip().casefold()
        != str(request.patient_name or "").strip().casefold()
    ):
        frappe.throw("Patient name does not match the verified record.")

    if (
        not patient.date_of_birth
        or getdate(patient.date_of_birth)
        != getdate(request.date_of_birth)
    ):
        frappe.throw("Date of birth does not match the verified record.")

    if (
        str(patient.gender or "").strip().casefold()
        != str(request.gender or "").strip().casefold()
    ):
        frappe.throw("Gender does not match the verified record.")



# ==================================================
# SUNRISE PATIENT PORTAL SESSION
# ==================================================

def _issue_patient_portal_session(
    patient,
    mobile_e164,
    country,
    mobile_number
):
    token = secrets.token_urlsafe(48)

    frappe.cache().set_value(
        "sunrise_patient_portal_session:" + token,
        {
            "patient": patient.name,
            "mobile": mobile_e164,
            "country": country,
            "mobile_number": mobile_number,
        },
        expires_in_sec=28800
    )

    return token


def _get_patient_portal_session(portal_token):
    portal_token = str(portal_token or "").strip()

    if not portal_token:
        return None

    session = frappe.cache().get_value(
        "sunrise_patient_portal_session:" + portal_token
    )

    if not session:
        return None

    patient_name = session.get("patient")

    if not patient_name:
        return None

    if not frappe.db.exists("Patient", patient_name):
        return None

    patient = frappe.get_doc("Patient", patient_name)

    if not patient.is_active:
        return None

    return session, patient


@frappe.whitelist(allow_guest=True)
def get_patient_portal_dashboard(portal_token):
    """Return basic patient details and their own appointments."""

    verified = _get_patient_portal_session(portal_token)

    if not verified:
        return {"status": "session_expired"}

    session, patient = verified

    appointments = frappe.get_all(
        "Doctor Appointment",
        filters={
            "patient": patient.name
        },
        fields=[
            "name",
            "appointment_date",
            "appointment_time",
            "doctor",
            "department",
            "appointment_type",
            "appointment_status",
            "payment_status"
        ],
        order_by="appointment_date desc, appointment_time desc",
        limit=50
    )

    return {
        "status": "success",
        "patient": {
            "name": patient.name,
            "patient_name": patient.patient_name,
            "date_of_birth": str(patient.date_of_birth or ""),
            "gender": patient.gender or "",
            "email": patient.email or "",
        },
        "mobile_country": session.get("country"),
        "mobile_number": session.get("mobile_number"),
        "appointments": appointments
    }


@frappe.whitelist(allow_guest=True)
def get_patient_portal_booking_token(portal_token):
    """Issue a separate short-lived token for a new booking."""

    verified = _get_patient_portal_session(portal_token)

    if not verified:
        return {"status": "session_expired"}

    session, patient = verified

    booking_token = _issue_online_booking_token(
        patient.name,
        session["mobile"]
    )

    return {
        "status": "success",
        "booking_token": booking_token,
        "prefill": {
            "patient_name": patient.patient_name,
            "date_of_birth": str(patient.date_of_birth or ""),
            "gender": patient.gender or "",
            "email": patient.email or "",
            "mobile_country": session.get("country"),
            "mobile_number": session.get("mobile_number"),
        }
    }


@frappe.whitelist(allow_guest=True)
def logout_patient_portal(portal_token):
    """Remove the current patient portal session."""

    portal_token = str(portal_token or "").strip()

    if portal_token:
        frappe.cache().delete_value(
            "sunrise_patient_portal_session:" + portal_token
        )

    return {"status": "success"}



@frappe.whitelist(allow_guest=True)
def get_bookable_departments_for_public_booking():
    """Return active clinical departments that have active doctors."""

    doctor_departments = frappe.get_all(
        "Doctor",
        filters={"is_active": 1},
        pluck="department"
    )

    doctor_departments = sorted(set(
        department for department in doctor_departments
        if department
    ))

    if not doctor_departments:
        return []

    departments = frappe.get_all(
        "Hospital Department",
        filters={
            "name": ["in", doctor_departments],
            "is_active": 1
        },
        fields=["name", "department_name"],
        order_by="department_name asc"
    )

    return [
        {
            "label": department.department_name or department.name,
            "value": department.name
        }
        for department in departments
    ]



@frappe.whitelist()
def get_patient_appointment_summary(patient):
    """Return basic patient details for authorized hospital staff."""

    if not patient or not frappe.db.exists("Patient", patient):
        frappe.throw("Patient record not found.")

    patient_doc = frappe.get_doc("Patient", patient)

    # Respect the logged-in staff member's Patient read permission.
    patient_doc.check_permission("read")

    return {
        "patient_id": patient_doc.name,
        "patient_name": patient_doc.patient_name or "",
        "mobile_number": patient_doc.mobile_number or "",
        "date_of_birth": str(patient_doc.date_of_birth or ""),
        "gender": patient_doc.gender or "",
        "email": patient_doc.email or "",
        "blood_group": patient_doc.blood_group or "",
        "marital_status": patient_doc.marital_status or "",
    }



@frappe.whitelist()
def search_patients_for_doctor_appointment(
    doctype, txt, searchfield, start, page_len, filters=None
):
    """
    Search active patients by Patient ID, name or mobile number.
    Mobile search supports numbers entered without +country code.
    Frappe get_list respects the user's Patient read permissions.
    """

    if not frappe.has_permission("Patient", "read"):
        return []

    txt = str(txt or "").strip()

    if not txt:
        return []

    search_term = f"%{txt}%"

    # The stored number may look like +918745409391,
    # while staff may search using only 8745409391.
    digits = re.sub(r"\D", "", txt)

    or_filters = [
        ["Patient", "name", "like", search_term],
        ["Patient", "patient_name", "like", search_term],
        ["Patient", "mobile_number", "like", search_term],
    ]

    if digits and digits != txt:
        or_filters.append(
            ["Patient", "mobile_number", "like", f"%{digits}%"]
        )

    rows = frappe.get_list(
        "Patient",
        filters={"is_active": 1},
        or_filters=or_filters,
        fields=[
            "name",
            "patient_name",
            "mobile_number"
        ],
        order_by="patient_name asc",
        start=max(int(start or 0), 0),
        page_length=min(max(int(page_len or 20), 1), 30)
    )

    return [
        [
            row.name,
            row.patient_name or "",
            row.mobile_number or ""
        ]
        for row in rows
    ]



# SUNRISE_BOOKABLE_DEPARTMENTS_API_V1

@frappe.whitelist(allow_guest=True)
def get_bookable_departments():
    """Return active hospital departments with active doctors."""

    rows = frappe.db.sql(
        """
        SELECT
            hd.name AS value,
            hd.department_name AS label
        FROM `tabHospital Department` hd
        INNER JOIN `tabDoctor` d
            ON d.department = hd.name
        WHERE
            hd.is_active = 1
            AND d.is_active = 1
        GROUP BY
            hd.name,
            hd.department_name
        ORDER BY hd.department_name ASC
        """,
        as_dict=True
    )

    result = []

    for row in rows:
        result.append({
            "label": row.label,
            "value": row.value
        })

    return result

