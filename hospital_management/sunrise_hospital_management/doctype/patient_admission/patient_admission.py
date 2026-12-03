import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, date_diff, now_datetime


class PatientAdmission(Document):

    def validate(self):
        self.set_default_values()
        self.validate_patient()
        self.validate_doctor()
        self.validate_room_and_bed()
        self.set_room_charge()
        self.calculate_charges()
        self.validate_discharge()

    # Set default values
    def set_default_values(self):
        if not self.admission_status:
            self.admission_status = "Admitted"

        if not self.doctor_approval_status:
            self.doctor_approval_status = "Pending"

        if not self.payment_status:
            self.payment_status = "Not Billed"

    # Validate patient
    def validate_patient(self):

        patient = frappe.get_doc("Patient", self.patient)

        if not patient.is_active:
            frappe.throw(_("This patient is inactive."))

        filters = {
            "patient": self.patient,
            "admission_status": "Admitted"
        }

        if not self.is_new():
            filters["name"] = ["!=", self.name]

        existing = frappe.db.exists("Patient Admission", filters)

        if existing:
            frappe.throw(
                _("This patient already has an active admission: {0}")
                .format(existing)
            )

    # Validate doctor
    def validate_doctor(self):

        doctor = frappe.get_doc("Doctor", self.doctor)

        if not doctor.is_active:
            frappe.throw(_("The selected doctor is inactive."))

        if doctor.department != self.department:
            frappe.throw(
                _("The selected doctor's department does not match "
                  "the admission department.")
            )

    # Validate room and bed
    def validate_room_and_bed(self):

        room = frappe.get_doc("Hospital Room", self.room)
        bed = frappe.get_doc("Hospital Bed", self.bed)

        if not room.is_active:
            frappe.throw(_("The selected room is inactive."))

        if not bed.is_active:
            frappe.throw(_("The selected bed is inactive."))

        if bed.room != self.room:
            frappe.throw(
                _("The selected bed does not belong to this room.")
            )

        # Prevent another active admission from using this bed
        filters = {
            "bed": self.bed,
            "admission_status": "Admitted"
        }

        if not self.is_new():
            filters["name"] = ["!=", self.name]

        existing = frappe.db.exists("Patient Admission", filters)

        if existing:
            frappe.throw(
                _("This bed is already assigned to another patient.")
            )

        # Allow an existing admission to retain its own occupied bed
        current_admission = None

        if not self.is_new():
            current_admission = frappe.db.get_value(
                "Patient Admission",
                self.name,
                ["bed", "admission_status"],
                as_dict=True
            )

        same_active_bed = (
            current_admission
            and current_admission.bed == self.bed
            and current_admission.admission_status == "Admitted"
        )

        if bed.bed_status != "Available" and not same_active_bed:
            frappe.throw(
                _("This bed is not available. Current status: {0}")
                .format(bed.bed_status)
            )

        # Prevent changing the bed of an active admission directly
        if current_admission and current_admission.admission_status == "Admitted":
            if current_admission.bed != self.bed:
                frappe.throw(
                    _("Use a bed transfer process to change an "
                      "active patient's bed.")
                )

    # Automatically fetch daily room charge
    def set_room_charge(self):

        room_charge = frappe.db.get_value(
            "Hospital Room",
            self.room,
            "daily_charge"
        )

        self.daily_room_charge = flt(room_charge)

    # Calculate admission charges
    def calculate_charges(self):

        if self.discharge_date:

            stay_days = date_diff(
                self.discharge_date,
                self.admission_date
            ) + 1

            if stay_days < 1:
                frappe.throw(
                    _("Discharge date cannot be before admission date.")
                )

            self.total_stay_days = stay_days

            self.total_room_charges = (
                flt(self.daily_room_charge) * stay_days
            )

        else:
            self.total_stay_days = 0
            self.total_room_charges = 0

        self.total_admission_charges = (
            flt(self.total_room_charges)
            + flt(self.treatment_charges)
            + flt(self.medicine_charges)
        )

    # Validate discharge conditions
    def validate_discharge(self):

        if self.doctor_approval_status == "Approved":

            if not self.approved_by:
                frappe.throw(
                    _("Select the doctor who approved the discharge.")
                )

            if not self.approval_datetime:
                self.approval_datetime = now_datetime()

        if self.admission_status == "Discharged":

            if not self.discharge_date or not self.discharge_time:
                frappe.throw(
                    _("Discharge date and time are required.")
                )

            if not self.payment_verified:
                frappe.throw(
                    _("Payment must be verified before discharge.")
                )

            if self.doctor_approval_status != "Approved":
                frappe.throw(
                    _("Doctor approval is required before discharge.")
                )

    # Update bed availability after admission changes
    def on_update(self):

        if self.admission_status == "Admitted":

            frappe.db.set_value(
                "Hospital Bed",
                self.bed,
                "bed_status",
                "Occupied"
            )

        elif self.admission_status in ["Discharged", "Cancelled"]:

            frappe.db.set_value(
                "Hospital Bed",
                self.bed,
                "bed_status",
                "Available"
            )

    # --------------------------------------------------
    # FINAL ADMISSION BILLING
    # --------------------------------------------------

    @frappe.whitelist()
    def create_sales_invoice(self):

        self.check_permission("write")

        # Only admitted patients can be billed
        if self.admission_status != "Admitted":
            frappe.throw(
                _("Only admitted patients can be billed.")
            )

        # Discharge date is required for final room charges
        if not self.discharge_date:
            frappe.throw(
                _("Please enter the discharge date before generating the final bill.")
            )

        # Prevent duplicate invoice generation
        if self.sales_invoice:
            if frappe.db.exists("Sales Invoice", self.sales_invoice):
                frappe.throw(
                    _("An invoice is already linked to this admission: {0}")
                    .format(self.sales_invoice)
                )

        # Get patient and linked ERPNext Customer
        patient = frappe.get_doc("Patient", self.patient)

        if not patient.customer:
            frappe.throw(
                _("No ERPNext Customer is linked to this patient.")
            )

        if not frappe.db.exists("Customer", patient.customer):
            frappe.throw(
                _("The linked ERPNext Customer does not exist.")
            )

        # --------------------------------------------------
        # 1. GET SUBMITTED TREATMENT RECORDS
        # --------------------------------------------------

        treatments = frappe.get_all(
            "Treatment Record",
            filters={
                "patient_admission": self.name,
                "docstatus": 1
            },
            fields=[
                "name",
                "treatment_type",
                "treatment_date",
                "treatment_charges"
            ],
            order_by="treatment_date asc, creation asc"
        )

        self.treatment_charges = sum(
            flt(row.treatment_charges)
            for row in treatments
        )

        # --------------------------------------------------
        # 2. GET SUBMITTED MEDICINE USAGE RECORDS
        # --------------------------------------------------

        medicine_usages = frappe.get_all(
            "Medicine Usage",
            filters={
                "patient_admission": self.name,
                "docstatus": 1
            },
            fields=[
                "name",
                "item_code",
                "warehouse",
                "batch_no",
                "qty",
                "rate",
                "total_medicine_charges",
                "usage_date"
            ],
            order_by="usage_date asc, creation asc"
        )

        self.medicine_charges = sum(
            flt(row.total_medicine_charges)
            for row in medicine_usages
        )

        # --------------------------------------------------
        # 3. RECALCULATE ROOM AND ADMISSION CHARGES
        # --------------------------------------------------

        self.set_room_charge()
        self.calculate_charges()

        if flt(self.total_admission_charges) <= 0:
            frappe.throw(
                _("Total admission charges must be greater than zero.")
            )

        # --------------------------------------------------
        # 4. VALIDATE MEDICINE USAGE VALUES
        # Supports multi-item and legacy single-item records.
        # --------------------------------------------------

        medicine_invoice_lines = []

        for usage in medicine_usages:

            # Load the full document because multi-item medicines are stored
            # in the Medicine Usage child table, not in the parent rate field.
            usage_doc = frappe.get_doc("Medicine Usage", usage.name)

            if usage_doc.medicine_items:
                child_amount_total = 0

                for row_no, usage_row in enumerate(
                    usage_doc.medicine_items, start=1
                ):
                    qty = flt(usage_row.qty)
                    rate = flt(usage_row.rate)
                    recorded_amount = flt(usage_row.amount)
                    calculated_amount = flt(qty * rate, 2)

                    if not usage_row.item_code:
                        frappe.throw(
                            _("Medicine Usage {0}, row {1}: select an item.")
                            .format(usage.name, row_no)
                        )

                    if qty <= 0:
                        frappe.throw(
                            _("Medicine Usage {0}, row {1}: invalid quantity.")
                            .format(usage.name, row_no)
                        )

                    if rate <= 0:
                        frappe.throw(
                            _(
                                "Medicine Usage {0}, row {1}: no valid patient "
                                "charge rate is recorded."
                            ).format(usage.name, row_no)
                        )

                    if abs(recorded_amount - calculated_amount) > 0.01:
                        frappe.throw(
                            _(
                                "Medicine Usage {0}, row {1}: patient amount "
                                "does not match quantity multiplied by rate."
                            ).format(usage.name, row_no)
                        )

                    item = frappe.db.get_value(
                        "Item",
                        usage_row.item_code,
                        [
                            "item_name",
                            "disabled",
                            "is_sales_item",
                            "stock_uom"
                        ],
                        as_dict=True
                    )

                    if not item:
                        frappe.throw(
                            _("Medicine item {0} does not exist.")
                            .format(usage_row.item_code)
                        )

                    if item.disabled:
                        frappe.throw(
                            _("Medicine item {0} is disabled.")
                            .format(usage_row.item_code)
                        )

                    if not item.is_sales_item:
                        frappe.throw(
                            _("Medicine item {0} is not enabled as a Sales Item.")
                            .format(usage_row.item_code)
                        )

                    if not usage_row.warehouse:
                        frappe.throw(
                            _(
                                "Medicine Usage {0}, row {1}: source warehouse "
                                "is missing."
                            ).format(usage.name, row_no)
                        )

                    child_amount_total += recorded_amount

                    medicine_invoice_lines.append({
                        "item_code": usage_row.item_code,
                        "qty": qty,
                        "rate": rate,
                        "uom": usage_row.uom or item.stock_uom,
                        "conversion_factor": 1,
                        "warehouse": usage_row.warehouse,
                        "description": (
                            f"Medicine: {item.item_name} | "
                            f"Usage: {usage.name} | "
                            f"Batch: {usage_row.batch_no or '-'} | "
                            f"Date: {usage_doc.usage_date}"
                        )
                    })

                # Confirm that the child-row amounts match the parent total.
                if abs(
                    flt(usage.total_medicine_charges) - child_amount_total
                ) > 0.01:
                    frappe.throw(
                        _(
                            "Medicine Usage {0}: the sum of item-row amounts "
                            "does not match Total Medicine Charges."
                        ).format(usage.name)
                    )

                # Do not process the legacy parent-level rate for this record.
                continue

            # Legacy compatibility: older records store one item on the parent.
            qty = flt(usage.qty)
            rate = flt(usage.rate)
            recorded_amount = flt(usage.total_medicine_charges)
            calculated_amount = flt(qty * rate, 2)

            if qty <= 0:
                frappe.throw(
                    _("Medicine Usage {0} has an invalid quantity.")
                    .format(usage.name)
                )

            if rate <= 0:
                frappe.throw(
                    _(
                        "Medicine Usage {0} has no valid recorded rate. "
                        "Correct the Medicine Usage before generating the bill."
                    ).format(usage.name)
                )

            if abs(recorded_amount - calculated_amount) > 0.01:
                frappe.throw(
                    _(
                        "Medicine Usage {0} has an amount that does not match "
                        "its quantity and rate. Please correct it before billing."
                    ).format(usage.name)
                )

            if not usage.item_code:
                frappe.throw(
                    _("Medicine Usage {0} has no medicine item selected.")
                    .format(usage.name)
                )

            item = frappe.db.get_value(
                "Item",
                usage.item_code,
                [
                    "item_name",
                    "disabled",
                    "is_sales_item",
                    "stock_uom"
                ],
                as_dict=True
            )

            if not item:
                frappe.throw(
                    _("Medicine item {0} does not exist.")
                    .format(usage.item_code)
                )

            if item.disabled:
                frappe.throw(
                    _("Medicine item {0} is disabled.")
                    .format(usage.item_code)
                )

            if not item.is_sales_item:
                frappe.throw(
                    _("Medicine item {0} is not enabled as a Sales Item.")
                    .format(usage.item_code)
                )

            if not usage.warehouse:
                frappe.throw(
                    _("Medicine Usage {0} has no source warehouse.")
                    .format(usage.name)
                )

            medicine_invoice_lines.append({
                "item_code": usage.item_code,
                "qty": qty,
                "rate": rate,
                "uom": item.stock_uom,
                "conversion_factor": 1,
                "warehouse": usage.warehouse,
                "description": (
                    f"Medicine: {item.item_name} | "
                    f"Usage: {usage.name} | "
                    f"Batch: {usage.batch_no or '-'} | "
                    f"Date: {usage.usage_date}"
                )
            })

        # --------------------------------------------------
        # 5. CHECK COMPANY
        # --------------------------------------------------

        company = frappe.defaults.get_user_default("Company")

        if not company or not frappe.db.exists("Company", company):
            frappe.throw(
                _("Please configure a valid default Company.")
            )

        # --------------------------------------------------
        # 6. CREATE SALES INVOICE
        # --------------------------------------------------

        invoice = frappe.new_doc("Sales Invoice")

        invoice.company = company
        invoice.customer = patient.customer
        invoice.posting_date = frappe.utils.today()
        invoice.selling_price_list = "Standard Selling"

        # Medicine Usage already creates Stock Entries.
        # Do not issue stock again from the Sales Invoice.
        invoice.update_stock = 0
        invoice.is_pos = 0

        invoice_lines = []

        # --------------------------------------------------
        # ROOM CHARGE LINE
        # --------------------------------------------------

        stay_days = int(flt(self.total_stay_days))
        daily_rate = flt(self.daily_room_charge)

        if daily_rate > 0 and stay_days > 0:

            if not frappe.db.exists("Item", "ROOM-CHARGE"):
                frappe.throw(
                    _("Billing item ROOM-CHARGE does not exist.")
                )

            invoice_lines.append({
                "item_code": "ROOM-CHARGE",
                "qty": stay_days,
                "rate": daily_rate,
                "description": (
                    f"Room: {self.room or '-'} | "
                    f"Stay: {stay_days} day(s) | "
                    f"Daily charge: {daily_rate}"
                )
            })

        # --------------------------------------------------
        # TREATMENT CHARGE LINES
        # --------------------------------------------------

        for treatment in treatments:

            amount = flt(treatment.treatment_charges)

            if amount < 0:
                frappe.throw(
                    _("Treatment Record {0} has a negative charge.")
                    .format(treatment.name)
                )

            if amount > 0:

                if not frappe.db.exists("Item", "TREATMENT-CHARGE"):
                    frappe.throw(
                        _("Billing item TREATMENT-CHARGE does not exist.")
                    )

                invoice_lines.append({
                    "item_code": "TREATMENT-CHARGE",
                    "qty": 1,
                    "rate": amount,
                    "description": (
                        f"Treatment: {treatment.treatment_type or '-'} | "
                        f"Record: {treatment.name} | "
                        f"Date: {treatment.treatment_date}"
                    )
                })

        # --------------------------------------------------
        # MEDICINE CHARGE LINES
        # --------------------------------------------------

        invoice_lines.extend(medicine_invoice_lines)

        if not invoice_lines:
            frappe.throw(
                _("No billable admission charges were found.")
            )

        # --------------------------------------------------
        # 7. ADD ALL ITEMS TO SALES INVOICE
        # --------------------------------------------------

        for line in invoice_lines:

            invoice_item = {
                "item_code": line["item_code"],
                "qty": line["qty"],
                "rate": line["rate"],
                "price_list_rate": line["rate"],
                "description": line["description"]
            }

            if line.get("uom"):
                invoice_item["uom"] = line["uom"]

            if line.get("conversion_factor"):
                invoice_item["conversion_factor"] = line["conversion_factor"]

            if line.get("warehouse"):
                invoice_item["warehouse"] = line["warehouse"]

            invoice.append("items", invoice_item)

        # Fetch accounting defaults
        invoice.set_missing_values()

        # Ensure invoice item count has not changed
        if len(invoice.items) != len(invoice_lines):
            frappe.throw(
                _(
                    "Invoice item rows changed during calculation. "
                    "Please check the invoice setup."
                )
            )

        # Restore the exact quantities and recorded rates
        for index, line in enumerate(invoice_lines):

            invoice_item = invoice.items[index]

            invoice_item.qty = line["qty"]
            invoice_item.rate = line["rate"]
            invoice_item.price_list_rate = line["rate"]
            invoice_item.discount_percentage = 0
            invoice_item.discount_amount = 0
            invoice_item.description = line["description"]

            if line.get("uom"):
                invoice_item.uom = line["uom"]

            if line.get("conversion_factor"):
                invoice_item.conversion_factor = line["conversion_factor"]

            if line.get("warehouse"):
                invoice_item.warehouse = line["warehouse"]

        # Calculate invoice totals
        invoice.calculate_taxes_and_totals()

        # Verify invoice item total against admission total
        if abs(
            flt(invoice.total) - flt(self.total_admission_charges)
        ) > 0.01:
            frappe.throw(
                _(
                    "The invoice item total does not match the admission "
                    "charge total. Please review all charges."
                )
            )

        # --------------------------------------------------
        # 8. SAVE AS DRAFT
        # --------------------------------------------------

        invoice.insert()

        # Link invoice to Patient Admission
        self.sales_invoice = invoice.name
        self.payment_status = "Not Billed"
        self.payment_verified = 0

        self.save()

        return invoice.name
