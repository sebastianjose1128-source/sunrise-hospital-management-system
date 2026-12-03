from calendar import monthrange
from datetime import date, datetime, time, timedelta

import frappe
from frappe import _
from frappe.utils import getdate, now_datetime


OPEN_APPOINTMENT_FILTER = ["in", ["Scheduled", "Confirmed", "Checked In"]]


def time_to_minutes(value):
    """Convert Frappe Time values into minutes after midnight."""

    if isinstance(value, timedelta):
        return int(value.total_seconds() // 60)

    if isinstance(value, (time, datetime)):
        return value.hour * 60 + value.minute

    text = str(value).strip()

    for fmt in ("%H:%M:%S", "%H:%M", "%I:%M %p"):
        try:
            parsed = datetime.strptime(text, fmt)
            return parsed.hour * 60 + parsed.minute
        except ValueError:
            continue

    frappe.throw(_("Invalid consultation time: {0}").format(text))


def minutes_to_time(minutes):
    hour, minute = divmod(minutes, 60)
    return f"{hour:02d}:{minute:02d}:00"


def minutes_to_label(minutes):
    hour, minute = divmod(minutes, 60)
    return datetime.strptime(
        f"{hour:02d}:{minute:02d}", "%H:%M"
    ).strftime("%I:%M %p")


def overlaps(start_a, end_a, start_b, end_b):
    return start_a < end_b and start_b < end_a


def fetch_leaves(doctor, first_date, last_date):
    """Return approved leave periods without exposing private leave details."""

    return frappe.get_all(
        "Doctor Leave Application",
        filters={
            "doctor": doctor,
            "docstatus": 1,
            "workflow_state": "Approved",
            "from_date": ["<=", last_date],
            "to_date": [">=", first_date],
        },
        fields=[
            "name",
            "from_date",
            "to_date",
            "is_partial_day",
            "from_time",
            "to_time",
        ],
    )


def fetch_appointments(
    doctor, first_date, last_date, exclude_appointment=None
):
    """Return occupied appointment times, not patient information."""

    filters = {
        "doctor": doctor,
        "appointment_date": ["between", [first_date, last_date]],
        "appointment_status": OPEN_APPOINTMENT_FILTER,
    }

    if exclude_appointment:
        filters["name"] = ["!=", exclude_appointment]

    return frappe.get_all(
        "Doctor Appointment",
        filters=filters,
        fields=[
            "name",
            "appointment_date",
            "appointment_time",
            "appointment_status",
        ],
    )


def leave_blocks_slot(leave, day, slot_start, slot_end):
    if not (
        getdate(leave.from_date) <= day <= getdate(leave.to_date)
    ):
        return False

    if not leave.is_partial_day:
        return True

    # Fail safely if a partial leave has incomplete time information.
    if not leave.from_time or not leave.to_time:
        return True

    leave_start = time_to_minutes(leave.from_time)
    leave_end = time_to_minutes(leave.to_time)

    return overlaps(
        slot_start,
        slot_end,
        leave_start,
        leave_end,
    )


def appointment_blocks_slot(appointment, slot_start, slot_end, duration):
    booked_start = time_to_minutes(appointment.appointment_time)
    booked_end = booked_start + duration

    return overlaps(
        slot_start,
        slot_end,
        booked_start,
        booked_end,
    )


def build_day_availability(
    doctor_doc,
    day,
    leave_rows,
    appointment_rows,
):
    """Build available slots and a public calendar status for one date."""

    day = getdate(day)
    weekday = day.strftime("%A")
    today = getdate()
    now = now_datetime()

    if day < today:
        return {
            "date": str(day),
            "status": "past",
            "total_slots": 0,
            "available_slots": 0,
            "has_leave": False,
            "slots": [],
        }

    sessions = [
        row
        for row in (doctor_doc.get("consultation_schedule") or [])
        if row.day_of_week == weekday and int(row.is_enabled or 0)
    ]

    if not sessions:
        return {
            "date": str(day),
            "status": "no_schedule",
            "total_slots": 0,
            "available_slots": 0,
            "has_leave": False,
            "slots": [],
        }

    day_leaves = [
        leave
        for leave in leave_rows
        if getdate(leave.from_date) <= day <= getdate(leave.to_date)
    ]

    day_appointments = [
        appointment
        for appointment in appointment_rows
        if getdate(appointment.appointment_date) == day
    ]

    slots = []
    total_slots = 0
    leave_blocked = 0
    booking_blocked = 0

    for session in sessions:
        start = time_to_minutes(session.start_time)
        end = time_to_minutes(session.end_time)
        duration = int(session.slot_duration_minutes or 0)

        if duration <= 0 or end <= start:
            continue

        slot_start = start

        while slot_start + duration <= end:
            slot_end = slot_start + duration

            hour, minute = divmod(slot_start, 60)
            slot_datetime = datetime.combine(
                day,
                time(hour, minute),
            )

            # Do not display elapsed slots for today.
            if slot_datetime <= now:
                slot_start += duration
                continue

            total_slots += 1

            blocked_by_leave = any(
                leave_blocks_slot(
                    leave,
                    day,
                    slot_start,
                    slot_end,
                )
                for leave in day_leaves
            )

            if blocked_by_leave:
                leave_blocked += 1
                slot_start += duration
                continue

            blocked_by_booking = any(
                appointment_blocks_slot(
                    appointment,
                    slot_start,
                    slot_end,
                    duration,
                )
                for appointment in day_appointments
            )

            if blocked_by_booking:
                booking_blocked += 1
                slot_start += duration
                continue

            label = minutes_to_label(slot_start)

            slots.append({
                "label": label,
                "value": label,
                "start_time": minutes_to_time(slot_start),
                "end_time": minutes_to_time(slot_end),
            })

            slot_start += duration

    has_leave = bool(day_leaves)
    full_day_leave = any(
        not leave.is_partial_day
        for leave in day_leaves
    )

    if total_slots == 0:
        status = "past" if day == today else "no_slots"
    elif full_day_leave:
        status = "on_leave"
    elif slots and len(slots) == total_slots:
        status = "available"
    elif slots:
        status = "partial"
    elif leave_blocked:
        status = "on_leave"
    elif booking_blocked:
        status = "fully_booked"
    else:
        status = "fully_booked"

    return {
        "date": str(day),
        "status": status,
        "total_slots": total_slots,
        "available_slots": len(slots),
        "has_leave": has_leave,
        "slots": slots,
    }


def validate_public_doctor(doctor):
    if not doctor or not frappe.db.exists("Doctor", doctor):
        frappe.throw(_("Please select a valid doctor."))

    doctor_doc = frappe.get_doc("Doctor", doctor)

    if not doctor_doc.is_active:
        frappe.throw(_("This doctor is currently inactive."))

    return doctor_doc


def is_slot_available(
    doctor, appointment_date, appointment_time, exclude_appointment=None
):
    """
    Internal server-side booking check.
    Returns (is_available, day_availability).
    """

    doctor_doc = validate_public_doctor(doctor)
    day = getdate(appointment_date)

    leaves = fetch_leaves(doctor, day, day)
    appointments = fetch_appointments(
        doctor,
        day,
        day,
        exclude_appointment=exclude_appointment,
    )

    result = build_day_availability(
        doctor_doc,
        day,
        leaves,
        appointments,
    )

    requested_start = time_to_minutes(appointment_time)

    for slot in result["slots"]:
        if time_to_minutes(slot["start_time"]) == requested_start:
            return True, result

    return False, result


@frappe.whitelist(allow_guest=True)
def get_doctor_month_availability(doctor, year, month):
    """Public calendar API. Returns date status and counts only."""

    doctor_doc = validate_public_doctor(doctor)

    try:
        year = int(year)
        month = int(month)
    except (TypeError, ValueError):
        frappe.throw(_("Invalid calendar month."))

    if month < 1 or month > 12 or year < 2000 or year > 2100:
        frappe.throw(_("Invalid calendar month."))

    first_date = date(year, month, 1)
    last_day = monthrange(year, month)[1]
    last_date = date(year, month, last_day)

    leaves = fetch_leaves(doctor, first_date, last_date)
    appointments = fetch_appointments(
        doctor,
        first_date,
        last_date,
    )

    days = []

    for day_number in range(1, last_day + 1):
        day = date(year, month, day_number)

        result = build_day_availability(
            doctor_doc,
            day,
            leaves,
            appointments,
        )

        # The month calendar needs counts, not the full slot list.
        result.pop("slots", None)
        days.append(result)

    return {
        "doctor": doctor,
        "doctor_name": doctor_doc.doctor_name,
        "year": year,
        "month": month,
        "days": days,
    }


@frappe.whitelist(allow_guest=True)
def get_doctor_available_slots(doctor, appointment_date, exclude_appointment=None):
    """Public API for the available times on one selected date."""

    doctor_doc = validate_public_doctor(doctor)
    day = getdate(appointment_date)

    # Exclusion is permitted only for an authenticated user who
    # has write access to the existing appointment.
    if exclude_appointment:
        if frappe.session.user == "Guest":
            frappe.throw(_("Appointment exclusion is not permitted."))

        excluded_doc = frappe.get_doc(
            "Doctor Appointment",
            exclude_appointment
        )

        if not frappe.has_permission(
            "Doctor Appointment",
            ptype="write",
            doc=excluded_doc
        ):
            frappe.throw(
                _("You are not permitted to reschedule this appointment.")
            )

        if excluded_doc.doctor != doctor:
            exclude_appointment = None

    leaves = fetch_leaves(doctor, day, day)
    appointments = fetch_appointments(
        doctor,
        day,
        day,
        exclude_appointment=exclude_appointment
    )

    result = build_day_availability(
        doctor_doc,
        day,
        leaves,
        appointments,
    )

    next_available_dates = []

    if not result["slots"]:
        end_date = day + timedelta(days=60)

        future_leaves = fetch_leaves(
            doctor,
            day + timedelta(days=1),
            end_date,
        )

        future_appointments = fetch_appointments(
            doctor,
            day + timedelta(days=1),
            end_date,
            exclude_appointment=exclude_appointment,
        )

        for offset in range(1, 61):
            candidate_date = day + timedelta(days=offset)

            candidate = build_day_availability(
                doctor_doc,
                candidate_date,
                future_leaves,
                future_appointments,
            )

            if candidate["slots"]:
                next_available_dates.append({
                    "date": candidate["date"],
                    "available_slots": candidate["available_slots"],
                })

                if len(next_available_dates) == 5:
                    break

    return {
        "doctor": doctor,
        "doctor_name": doctor_doc.doctor_name,
        "date": result["date"],
        "status": result["status"],
        "total_slots": result["total_slots"],
        "available_slots": result["available_slots"],
        "has_leave": result["has_leave"],
        "slots": result["slots"],
        "next_available_dates": next_available_dates,
    }
