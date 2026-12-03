from datetime import datetime, time, timedelta

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint


WEEK_DAYS = {
    "Monday", "Tuesday", "Wednesday", "Thursday",
    "Friday", "Saturday", "Sunday"
}


def time_to_minutes(value):
    """Convert Frappe Time, timedelta, or string values to minutes."""
    if value is None:
        frappe.throw(_("Consultation start and end times are required."))

    if isinstance(value, timedelta):
        seconds = value.total_seconds()
        if seconds < 0:
            frappe.throw(_("Consultation times cannot be negative."))
        return int(seconds // 60)

    if isinstance(value, time):
        return value.hour * 60 + value.minute

    if isinstance(value, datetime):
        return value.hour * 60 + value.minute

    text = str(value).strip()

    for fmt in ("%H:%M:%S", "%H:%M", "%I:%M %p"):
        try:
            parsed = datetime.strptime(text, fmt)
            return parsed.hour * 60 + parsed.minute
        except ValueError:
            continue

    frappe.throw(_("Invalid consultation time: {0}").format(text))


class Doctor(Document):

    def validate(self):
        self.validate_consultation_schedule()

    def validate_consultation_schedule(self):
        sessions_by_day = {}

        for row in self.get("consultation_schedule") or []:

            # Disabled rows do not contribute to availability.
            if not row.is_enabled:
                continue

            day = (row.day_of_week or "").strip()

            if day not in WEEK_DAYS:
                frappe.throw(
                    _("Consultation session {0}: select a valid weekday.")
                    .format(row.idx)
                )

            start = time_to_minutes(row.start_time)
            end = time_to_minutes(row.end_time)
            duration = cint(row.slot_duration_minutes)

            if end <= start:
                frappe.throw(
                    _("Consultation session {0}: end time must be after start time.")
                    .format(row.idx)
                )

            if duration <= 0:
                frappe.throw(
                    _("Consultation session {0}: slot duration must be greater than zero.")
                    .format(row.idx)
                )

            if duration > end - start:
                frappe.throw(
                    _("Consultation session {0}: slot duration cannot exceed the session length.")
                    .format(row.idx)
                )

            sessions_by_day.setdefault(day, []).append(
                (start, end, row.idx)
            )

        # Prevent overlapping enabled sessions on the same weekday.
        for day, sessions in sessions_by_day.items():

            sessions.sort(key=lambda item: item[0])

            previous_end = None
            previous_row = None

            for start, end, row_number in sessions:

                if previous_end is not None and start < previous_end:
                    frappe.throw(
                        _("{0}: consultation sessions {1} and {2} overlap.")
                        .format(day, previous_row, row_number)
                    )

                previous_end = end
                previous_row = row_number
