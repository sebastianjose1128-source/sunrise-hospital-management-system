from datetime import datetime, timedelta

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate


ALLOWED_ROLES = {"System Manager", "Hospital Administrator"}


def check_dashboard_access():
    user = frappe.session.user

    if user == "Administrator":
        return

    if not ALLOWED_ROLES.intersection(frappe.get_roles(user)):
        frappe.throw(
            _("You are not permitted to access the hospital dashboard."),
            frappe.PermissionError
        )


def format_appointment_time(value):
    if isinstance(value, timedelta):
        minutes = int(value.total_seconds() // 60) % (24 * 60)
        hour, minute = divmod(minutes, 60)
        return datetime.strptime(
            f"{hour:02d}:{minute:02d}", "%H:%M"
        ).strftime("%I:%M %p")

    if hasattr(value, "strftime"):
        return value.strftime("%I:%M %p")

    return str(value or "")


def get_name_maps(rows):
    patient_ids = list({row.patient for row in rows if row.patient})
    doctor_ids = list({row.doctor for row in rows if row.doctor})

    patients = {}
    doctors = {}

    if patient_ids:
        patients = {
            row.name: row.patient_name
            for row in frappe.get_all(
                "Patient",
                filters={"name": ["in", patient_ids]},
                fields=["name", "patient_name"]
            )
        }

    if doctor_ids:
        doctors = {
            row.name: row.doctor_name
            for row in frappe.get_all(
                "Doctor",
                filters={"name": ["in", doctor_ids]},
                fields=["name", "doctor_name"]
            )
        }

    return patients, doctors


@frappe.whitelist()
def get_dashboard_data():
    check_dashboard_access()

    today = getdate(nowdate())

    active_appointments = ["Scheduled", "Confirmed", "Checked In"]
    waiting_statuses = ["Scheduled", "Confirmed"]
    pending_payment_statuses = ["Unpaid", "Partially Paid"]

    # -------------------------------
    # KPI COUNTS
    # -------------------------------

    metrics = {
        "appointments_today": frappe.db.count(
            "Doctor Appointment",
            {"appointment_date": today}
        ),

        "waiting_for_checkin": frappe.db.count(
            "Doctor Appointment",
            {
                "appointment_date": today,
                "appointment_status": ["in", waiting_statuses]
            }
        ),

        "checked_in": frappe.db.count(
            "Doctor Appointment",
            {
                "appointment_date": today,
                "appointment_status": "Checked In"
            }
        ),

        "completed_today": frappe.db.count(
            "Doctor Appointment",
            {
                "appointment_date": today,
                "appointment_status": "Completed"
            }
        ),

        "pending_payments": frappe.db.count(
            "Doctor Appointment",
            {
                "payment_status": ["in", pending_payment_statuses]
            }
        ),

        "total_patients": frappe.db.count("Patient"),

        "active_doctors": frappe.db.count(
            "Doctor",
            {"is_active": 1}
        ),
    }

    # -------------------------------
    # TODAY'S APPOINTMENTS
    # -------------------------------

    appointments = frappe.get_all(
        "Doctor Appointment",
        filters={"appointment_date": today},
        fields=[
            "name",
            "patient",
            "doctor",
            "department",
            "appointment_date",
            "appointment_time",
            "appointment_status",
            "payment_status"
        ],
        order_by="appointment_time asc",
        limit_page_length=15
    )

    patient_map, doctor_map = get_name_maps(appointments)

    appointment_rows = []

    for row in appointments:
        appointment_rows.append({
            "name": row.name,
            "patient": row.patient,
            "patient_name": patient_map.get(
                row.patient, row.patient or "Unknown"
            ),
            "doctor": row.doctor,
            "doctor_name": doctor_map.get(
                row.doctor, row.doctor or "Unassigned"
            ),
            "department": row.department or "",
            "time": format_appointment_time(row.appointment_time),
            "status": row.appointment_status,
            "payment_status": row.payment_status or "Not Billed"
        })

    # -------------------------------
    # OUTSTANDING PAYMENTS
    # -------------------------------

    pending_rows = frappe.get_all(
        "Doctor Appointment",
        filters={
            "payment_status": ["in", pending_payment_statuses]
        },
        fields=[
            "name",
            "patient",
            "doctor",
            "appointment_date",
            "consultation_fee",
            "sales_invoice",
            "payment_status"
        ],
        order_by="appointment_date desc",
        limit_page_length=8
    )

    pending_patients, pending_doctors = get_name_maps(pending_rows)

    invoice_names = list({
        row.sales_invoice
        for row in pending_rows
        if row.sales_invoice
    })

    invoice_map = {}

    if invoice_names:
        invoice_map = {
            row.name: {
                "outstanding": flt(row.outstanding_amount),
                "docstatus": row.docstatus
            }
            for row in frappe.get_all(
                "Sales Invoice",
                filters={"name": ["in", invoice_names]},
                fields=["name", "outstanding_amount", "docstatus"]
            )
        }

    pending_payments = []

    for row in pending_rows:
        invoice = invoice_map.get(row.sales_invoice, {})

        pending_payments.append({
            "patient_name": pending_patients.get(
                row.patient, row.patient or "Unknown"
            ),
            "doctor_name": pending_doctors.get(
                row.doctor, row.doctor or "Unassigned"
            ),
            "appointment": row.name,
            "invoice": row.sales_invoice or "",
            "amount": invoice.get(
                "outstanding", flt(row.consultation_fee)
            ),
            "payment_status": row.payment_status,
            "invoice_docstatus": invoice.get("docstatus")
        })

    # -------------------------------
    # RESPONSE
    # -------------------------------

    full_name = frappe.db.get_value(
        "User",
        frappe.session.user,
        "full_name"
    )

    return {
        "today": str(today),
        "user_full_name": full_name or "Hospital Team",
        "metrics": metrics,
        "appointments": appointment_rows,
        "pending_payments": pending_payments,
    }
