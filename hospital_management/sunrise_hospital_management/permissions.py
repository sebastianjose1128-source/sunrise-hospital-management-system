import frappe


def _get_roles(user):
    return set(frappe.get_roles(user or frappe.session.user))


def _get_linked_doctor(user):
    if not user:
        return None

    return frappe.db.get_value(
        "Doctor",
        {"custom_user_account": user},
        "name"
    )


def get_doctor_appointment_query_conditions(user=None):
    """
    Restrict Doctor users to appointments assigned to their linked Doctor.
    Hospital Administrators and System Managers can see all appointments.
    """

    user = user or frappe.session.user

    if user == "Administrator":
        return ""

    roles = _get_roles(user)

    if roles.intersection({"System Manager", "Hospital Administrator"}):
        return ""

    if "Doctor" not in roles:
        return "1=0"

    doctor = _get_linked_doctor(user)

    if not doctor:
        return "1=0"

    return (
        "`tabDoctor Appointment`.`doctor` = "
        + frappe.db.escape(doctor)
    )


def has_doctor_appointment_permission(
    doc,
    user=None,
    ptype=None,
    debug=False
):
    """
    Doctors can read only their own appointments.
    Administrators and other roles proceed to standard DocType permissions.
    """

    user = user or frappe.session.user

    if user == "Administrator":
        return True

    roles = _get_roles(user)

    # True means continue with normal Frappe DocType permissions.
    if roles.intersection({"System Manager", "Hospital Administrator"}):
        return True

    # Do not interfere with standard permissions for other roles.
    if "Doctor" not in roles:
        return True

    doctor = _get_linked_doctor(user)

    if not doctor or not doc or not doc.get("doctor"):
        return False

    if doc.doctor != doctor:
        return False

    if ptype in ("read", "print", "select"):
        return True

    return False
