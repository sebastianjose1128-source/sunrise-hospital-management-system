
import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate, nowdate, nowtime
from collections import defaultdict

from erpnext.stock.doctype.batch.batch import get_batch_qty
from erpnext.stock.utils import get_stock_balance
from erpnext.stock import get_item_details


def update_admission_medicine_charges(admission_name):
    """Recalculate medicine and total admission charges."""

    if not admission_name:
        return

    result = frappe.db.sql(
        """
        SELECT COALESCE(SUM(total_medicine_charges), 0)
        FROM `tabMedicine Usage`
        WHERE patient_admission = %s
        AND docstatus = 1
        """,
        (admission_name,),
        as_list=True
    )

    total_medicine = flt(result[0][0])

    admission = frappe.get_doc(
        "Patient Admission",
        admission_name
    )

    total_admission = (
        flt(admission.total_room_charges)
        + flt(admission.treatment_charges)
        + total_medicine
    )

    frappe.db.set_value(
        "Patient Admission",
        admission_name,
        {
            "medicine_charges": total_medicine,
            "total_admission_charges": total_admission
        },
        update_modified=False
    )




def get_standard_selling_rate(item_code, usage_date=None, batch_no=None):
    """Return the active Standard Selling price in the item's stock UOM."""

    item = frappe.get_cached_doc("Item", item_code)

    price_list_name = (
        frappe.db.get_single_value("Selling Settings", "selling_price_list")
        or "Standard Selling"
    )

    price_list = frappe.db.get_value(
        "Price List",
        price_list_name,
        ["selling", "enabled"],
        as_dict=True
    )

    if not price_list or not price_list.selling or not price_list.enabled:
        frappe.throw(
            _("The configured Selling Price List is missing, disabled, or not a selling list.")
        )

    context = frappe._dict({
        "price_list": price_list_name,
        "uom": item.stock_uom,
        "transaction_date": usage_date or nowdate(),
        "customer": None,
        "supplier": None,
        "batch_no": batch_no
    })

    prices = get_item_details.get_item_price(
        context,
        item_code,
        limit=None
    )

    for price in prices:
        if price.get("uom") == item.stock_uom:
            return flt(price.get("price_list_rate"))

    return 0


@frappe.whitelist()
def get_medicine_patient_charge_rate(item_code, usage_date=None, batch_no=None):
    """Fetch the patient charge rate for the Medicine Usage form."""

    if not frappe.has_permission("Item", "read"):
        frappe.throw(_("You do not have permission to read Item prices."))

    if not item_code:
        return 0

    return get_standard_selling_rate(
        item_code,
        usage_date,
        batch_no
    )


class MedicineUsage(Document):

    def validate(self):
        self.set_default_values()
        self.validate_admission()
        self.fetch_patient_and_doctor()
        self.validate_usage_date()

        if self.medicine_items:
            self.validate_medicine_items()
        else:
            # Compatibility for existing single-item documents.
            self.validate_legacy_item()

    def set_default_values(self):
        if not self.usage_date:
            self.usage_date = nowdate()

    def validate_admission(self):
        if not self.patient_admission:
            frappe.throw(_("Please select a Patient Admission."))

        admission = frappe.get_doc(
            "Patient Admission",
            self.patient_admission
        )

        if admission.admission_status != "Admitted":
            frappe.throw(
                _("Medicine can only be issued for an active admission.")
            )

    def fetch_patient_and_doctor(self):
        admission = frappe.get_doc(
            "Patient Admission",
            self.patient_admission
        )

        self.patient = admission.patient
        self.doctor = admission.doctor

    def validate_usage_date(self):
        admission_date = frappe.db.get_value(
            "Patient Admission",
            self.patient_admission,
            "admission_date"
        )

        if getdate(self.usage_date) < getdate(admission_date):
            frappe.throw(
                _("Usage date cannot be before the admission date.")
            )

        if getdate(self.usage_date) > getdate(nowdate()):
            frappe.throw(
                _("Usage date cannot be in the future.")
            )

    # --------------------------------------------------
    # LEGACY SINGLE ITEM VALIDATION
    # --------------------------------------------------

    def validate_legacy_item(self):
        if not self.item_code:
            frappe.throw(
                _("Please add at least one medicine or consumable item.")
            )

        self.validate_item()
        self.validate_warehouse()
        self.validate_batch()
        self.validate_qty()
        self.validate_available_stock()

    def validate_item(self):
        if not self.item_code:
            frappe.throw(_("Please select a medicine."))

        item = frappe.get_doc("Item", self.item_code)

        if item.disabled:
            frappe.throw(_("This medicine is disabled."))

        if not item.is_stock_item:
            frappe.throw(_("Please select a stock item."))

        if not item.has_batch_no:
            frappe.throw(
                _("The legacy single-item record requires batch tracking.")
            )

    def validate_warehouse(self):
        if not self.warehouse:
            frappe.throw(_("Please select a warehouse."))

        warehouse = frappe.db.get_value(
            "Warehouse",
            self.warehouse,
            ["company", "is_group"],
            as_dict=True
        )

        if not warehouse:
            frappe.throw(_("Selected warehouse does not exist."))

        if warehouse.is_group:
            frappe.throw(
                _("Please select an actual warehouse, not a warehouse group.")
            )

    def validate_batch(self):
        if not self.batch_no:
            frappe.throw(_("Please select a medicine batch."))

        batch = frappe.db.get_value(
            "Batch",
            self.batch_no,
            ["item", "expiry_date", "disabled"],
            as_dict=True
        )

        if not batch:
            frappe.throw(_("Selected batch does not exist."))

        if batch.item != self.item_code:
            frappe.throw(
                _("The selected batch does not belong to this medicine.")
            )

        if batch.disabled:
            frappe.throw(_("This medicine batch is disabled."))

        if batch.expiry_date:
            if getdate(self.usage_date) > getdate(batch.expiry_date):
                frappe.throw(
                    _("The selected medicine batch has expired.")
                )

    def validate_qty(self):
        if flt(self.qty) <= 0:
            frappe.throw(
                _("Medicine quantity must be greater than zero.")
            )

    def validate_available_stock(self):
        available_qty = get_batch_qty(
            batch_no=self.batch_no,
            warehouse=self.warehouse,
            item_code=self.item_code,
            posting_date=self.usage_date,
            posting_time=nowtime()
        )

        if flt(self.qty) > flt(available_qty):
            frappe.throw(
                _(
                    "Insufficient batch stock. Available: {0}, Requested: {1}"
                ).format(
                    available_qty,
                    self.qty
                )
            )

    # --------------------------------------------------
    # MULTI-ITEM VALIDATION
    # --------------------------------------------------

    def validate_medicine_items(self):

        if not self.medicine_items:
            frappe.throw(
                _("Please add at least one medicine or consumable.")
            )

        companies = set()
        allocated_quantities = defaultdict(float)

        for index, row in enumerate(self.medicine_items, start=1):

            if not row.item_code:
                frappe.throw(
                    _("Please select an item in row {0}.").format(index)
                )

            item = frappe.get_doc("Item", row.item_code)

            if item.disabled:
                frappe.throw(
                    _("Item {0} is disabled.").format(row.item_code)
                )

            if not item.is_stock_item:
                frappe.throw(
                    _("Item {0} is not a stock item.").format(row.item_code)
                )

            if item.has_serial_no:
                frappe.throw(
                    _(
                        "Serialized item {0} is not supported in Medicine Usage. "
                        "Use a non-serialized stock item."
                    ).format(row.item_code)
                )

            if flt(row.qty) <= 0:
                frappe.throw(
                    _("Quantity must be greater than zero in row {0}.").format(index)
                )

            if not row.warehouse:
                frappe.throw(
                    _("Please select a warehouse in row {0}.").format(index)
                )

            warehouse = frappe.db.get_value(
                "Warehouse",
                row.warehouse,
                ["company", "is_group"],
                as_dict=True
            )

            if not warehouse:
                frappe.throw(
                    _("Warehouse in row {0} does not exist.").format(index)
                )

            if warehouse.is_group:
                frappe.throw(
                    _("Select an actual warehouse in row {0}.").format(index)
                )

            if not warehouse.company:
                frappe.throw(
                    _("Warehouse {0} has no company assigned.").format(row.warehouse)
                )

            companies.add(warehouse.company)

            row.item_name = item.item_name
            row.uom = item.stock_uom

            if item.has_batch_no:

                if not row.batch_no:
                    frappe.throw(
                        _("Batch number is required for {0}.").format(item.item_name)
                    )

                batch = frappe.db.get_value(
                    "Batch",
                    row.batch_no,
                    ["item", "expiry_date", "disabled"],
                    as_dict=True
                )

                if not batch:
                    frappe.throw(
                        _("Selected batch does not exist in row {0}.").format(index)
                    )

                if batch.item != row.item_code:
                    frappe.throw(
                        _("Batch in row {0} does not belong to the selected item.").format(index)
                    )

                if batch.disabled:
                    frappe.throw(
                        _("Batch {0} is disabled.").format(row.batch_no)
                    )

                if batch.expiry_date:
                    if getdate(self.usage_date) > getdate(batch.expiry_date):
                        frappe.throw(
                            _("Batch {0} has expired.").format(row.batch_no)
                        )

                available_qty = flt(
                    get_batch_qty(
                        batch_no=row.batch_no,
                        warehouse=row.warehouse,
                        item_code=row.item_code,
                        posting_date=self.usage_date,
                        posting_time=nowtime()
                    )
                )

                allocation_key = (
                    row.item_code,
                    row.warehouse,
                    row.batch_no
                )

            else:

                if row.batch_no:
                    frappe.throw(
                        _(
                            "Remove the batch number from {0}; "
                            "this item does not use batch tracking."
                        ).format(item.item_name)
                    )

                available_qty = flt(
                    get_stock_balance(
                        row.item_code,
                        row.warehouse,
                        posting_date=self.usage_date,
                        posting_time=nowtime()
                    )
                )

                allocation_key = (
                    row.item_code,
                    row.warehouse,
                    None
                )

            allocated_quantities[allocation_key] += flt(row.qty)

            if allocated_quantities[allocation_key] > available_qty:
                frappe.throw(
                    _(
                        "Insufficient stock for {0}. Available: {1}, "
                        "Total requested across rows: {2}"
                    ).format(
                        item.item_name,
                        available_qty,
                        allocated_quantities[allocation_key]
                    )
                )

            row.available_qty = available_qty
            row.rate = get_standard_selling_rate(
                row.item_code, self.usage_date, row.batch_no
            )
            row.amount = flt(row.qty) * flt(row.rate)

        if len(companies) != 1:
            frappe.throw(
                _(
                    "All items in one Medicine Usage document must come "
                    "from warehouses belonging to the same company."
                )
            )

    # --------------------------------------------------
    # LEGACY STOCK ENTRY
    # --------------------------------------------------

    def create_legacy_stock_entry(self):

        company = frappe.db.get_value(
            "Warehouse",
            self.warehouse,
            "company"
        )

        if not company:
            frappe.throw(
                _("The selected warehouse has no company assigned.")
            )

        company_doc = frappe.get_doc("Company", company)

        expense_account = frappe.db.get_value(
            "Item Default",
            {
                "parent": self.item_code,
                "company": company
            },
            "default_cogs_account"
        )

        if not expense_account:
            frappe.throw(
                _("Please configure a default COGS account for this medicine.")
            )

        if not company_doc.cost_center:
            frappe.throw(
                _("Please configure the default cost center for the company.")
            )

        item = frappe.get_doc("Item", self.item_code)

        stock_entry = frappe.new_doc("Stock Entry")
        stock_entry.stock_entry_type = "Material Issue"
        stock_entry.company = company
        stock_entry.posting_date = self.usage_date
        stock_entry.set_posting_time = 1
        stock_entry.posting_time = nowtime()

        stock_entry.remarks = (
            f"Medicine Usage {self.name} "
            f"for Patient Admission {self.patient_admission}"
        )

        stock_entry.append(
            "items",
            {
                "item_code": self.item_code,
                "qty": self.qty,
                "uom": item.stock_uom,
                "stock_uom": item.stock_uom,
                "conversion_factor": 1,
                "s_warehouse": self.warehouse,
                "batch_no": self.batch_no,
                "use_serial_batch_fields": 1,
                "expense_account": expense_account,
                "cost_center": company_doc.cost_center
            }
        )

        stock_entry.set_missing_values()
        stock_entry.flags.ignore_permissions = True
        stock_entry.insert(ignore_permissions=True)
        stock_entry.submit()

        issued_item = stock_entry.items[0]

        self.db_set(
            {
                "stock_entry": stock_entry.name,
                "rate": flt(issued_item.basic_rate),
                "total_medicine_charges": flt(issued_item.basic_amount)
            },
            update_modified=False
        )

        return stock_entry.name

    # --------------------------------------------------
    # MULTI-ITEM STOCK ENTRY
    # --------------------------------------------------

        total_patient_charges = 0
        for usage_row in self.medicine_items:
            total_patient_charges += flt(usage_row.amount)
        self.total_medicine_charges = total_patient_charges



    def before_submit(self):
        if not self.medicine_items:
            return

        total_patient_charges = 0

        for index, row in enumerate(self.medicine_items, start=1):
            patient_rate = get_standard_selling_rate(
                row.item_code,
                self.usage_date,
                row.batch_no
            )

            if patient_rate <= 0:
                frappe.throw(
                    _("No active Standard Selling price is configured for {0} ({1}). "
                      "Configure its Item Price before submitting this Medicine Usage.")
                    .format(row.item_name or row.item_code, row.uom)
                )

            row.rate = patient_rate
            row.amount = flt(row.qty) * patient_rate
            total_patient_charges += flt(row.amount)

        self.total_medicine_charges = total_patient_charges

    def create_multi_item_stock_entry(self):

        company = frappe.db.get_value(
            "Warehouse",
            self.medicine_items[0].warehouse,
            "company"
        )

        if not company:
            frappe.throw(_("Unable to determine warehouse company."))

        company_doc = frappe.get_doc("Company", company)

        if not company_doc.cost_center:
            frappe.throw(
                _("Please configure the company's default cost center.")
            )

        stock_entry = frappe.new_doc("Stock Entry")
        stock_entry.stock_entry_type = "Material Issue"
        stock_entry.company = company
        stock_entry.posting_date = self.usage_date
        stock_entry.set_posting_time = 1
        stock_entry.posting_time = nowtime()

        stock_entry.remarks = (
            f"Medicine Usage {self.name} "
            f"for Patient Admission {self.patient_admission}"
        )

        for row in self.medicine_items:

            item = frappe.get_doc("Item", row.item_code)

            expense_account = frappe.db.get_value(
                "Item Default",
                {
                    "parent": row.item_code,
                    "company": company
                },
                "default_cogs_account"
            )

            if not expense_account:
                frappe.throw(
                    _(
                        "Please configure a default COGS account "
                        "for item {0}."
                    ).format(row.item_code)
                )

            stock_entry.append(
                "items",
                {
                    "item_code": row.item_code,
                    "qty": flt(row.qty),
                    "uom": item.stock_uom,
                    "stock_uom": item.stock_uom,
                    "conversion_factor": 1,
                    "s_warehouse": row.warehouse,
                    "batch_no": row.batch_no if item.has_batch_no else None,
                    "use_serial_batch_fields": 1 if item.has_batch_no else 0,
                    "expense_account": expense_account,
                    "cost_center": company_doc.cost_center
                }
            )

        stock_entry.set_missing_values()
        stock_entry.flags.ignore_permissions = True
        stock_entry.insert(ignore_permissions=True)
        stock_entry.submit()

        if len(stock_entry.items) != len(self.medicine_items):
            frappe.throw(
                _("Stock Entry item count does not match Medicine Usage rows.")
            )

        total_medicine_charges = 0

        for usage_row, issued_row in zip(
            self.medicine_items,
            stock_entry.items
        ):

            stock_valuation_rate = flt(issued_row.basic_rate)
            patient_rate = flt(usage_row.rate)
            patient_amount = flt(usage_row.qty) * patient_rate

            frappe.db.set_value(
                "Medicine Usage Item",
                usage_row.name,
                {
                    "stock_valuation_rate": stock_valuation_rate,
                    "amount": patient_amount
                },
                update_modified=False
            )

            usage_row.stock_valuation_rate = stock_valuation_rate
            usage_row.amount = patient_amount

            total_medicine_charges += patient_amount

        self.db_set(
            {
                "stock_entry": stock_entry.name,
                "total_medicine_charges": total_medicine_charges
            },
            update_modified=False
        )

        return stock_entry.name

    # --------------------------------------------------
    # STOCK ENTRY ROUTER
    # --------------------------------------------------

    def create_stock_entry(self):

        if self.medicine_items:
            return self.create_multi_item_stock_entry()

        return self.create_legacy_stock_entry()

    # --------------------------------------------------
    # SUBMIT WORKFLOW
    # --------------------------------------------------

    def on_submit(self):

        self.create_stock_entry()

        update_admission_medicine_charges(
            self.patient_admission
        )

        check_and_create_low_stock_requests(self)

    # --------------------------------------------------
    # CANCEL WORKFLOW
    # --------------------------------------------------

    def on_cancel(self):

        if self.stock_entry:
            stock_entry = frappe.get_doc(
                "Stock Entry",
                self.stock_entry
            )

            stock_entry.flags.ignore_permissions = True

            if stock_entry.docstatus == 1:
                stock_entry.cancel()

            elif stock_entry.docstatus == 0:
                stock_entry.delete(ignore_permissions=True)

        update_admission_medicine_charges(
            self.patient_admission
        )



def check_and_create_low_stock_requests(medicine_usage):
    """Check only the items/warehouses issued and create low-stock requests."""
    try:
        from erpnext.stock import reorder_item

        if not frappe.db.get_single_value("Stock Settings", "auto_indent"):
            return []

        usage_lines = []
        if medicine_usage.medicine_items:
            for row in medicine_usage.medicine_items:
                usage_lines.append((row.item_code, row.warehouse))
        else:
            usage_lines.append((medicine_usage.item_code, medicine_usage.warehouse))

        configured_items = reorder_item.get_items_for_reorder()
        requests_to_create = {
            "Purchase": {},
            "Transfer": {},
            "Material Issue": {},
            "Manufacture": {},
        }
        checked_pairs = set()
        queued_pairs = set()

        for item_code, warehouse in usage_lines:
            pair = (item_code, warehouse)
            if not item_code or not warehouse or pair in checked_pairs:
                continue
            checked_pairs.add(pair)

            item = frappe.get_cached_doc("Item", item_code)
            if item.disabled or not item.is_stock_item or item.has_variants:
                continue

            configs = []
            for config in configured_items.get(item_code, []):
                if config.warehouse == warehouse:
                    configs.append(config)
            if not configs:
                continue

            projected_map = reorder_item.get_item_warehouse_projected_qty(
                {item_code: configs}
            )

            warehouse_info = frappe.db.get_value(
                "Warehouse",
                warehouse,
                ["company", "disabled", "is_group"],
                as_dict=True,
            )
            if (
                not warehouse_info
                or warehouse_info.disabled
                or warehouse_info.is_group
            ):
                continue

            company = warehouse_info.company
            if not company:
                company_rows = frappe.db.sql(
                    "SELECT name FROM `tabCompany` ORDER BY name LIMIT 1",
                    as_list=True,
                )
                if company_rows:
                    company = company_rows[0][0]
            if not company:
                continue

            for config in configs:
                request_type = config.material_request_type
                if request_type not in requests_to_create:
                    continue

                projected_key = config.warehouse_group or config.warehouse
                projected_qty = flt(
                    projected_map.get(item_code, {}).get(projected_key)
                )
                reorder_level = flt(config.warehouse_reorder_level)
                reorder_qty = flt(config.warehouse_reorder_qty)

                if not (reorder_level or reorder_qty):
                    continue
                if projected_qty > reorder_level:
                    continue

                request_label = (
                    "Material Transfer" if request_type == "Transfer" else request_type
                )

                # A draft or submitted request for the same item, target
                # warehouse and request type prevents duplicate requests.
                existing = frappe.db.sql(
                    """
                    SELECT mr.name
                    FROM `tabMaterial Request` mr
                    INNER JOIN `tabMaterial Request Item` mri
                        ON mri.parent = mr.name
                    WHERE mri.item_code = %s
                      AND mri.warehouse = %s
                      AND mr.material_request_type = %s
                      AND mr.docstatus IN (0, 1)
                      AND COALESCE(mr.status, '') NOT IN (
                          'Stopped', 'Cancelled', 'Transferred', 'Received', 'Issued'
                      )
                    LIMIT 1
                    """,
                    (item_code, warehouse, request_label),
                    as_list=True,
                )
                if existing or pair in queued_pairs:
                    continue

                original_qty = reorder_qty
                if projected_qty + reorder_qty <= reorder_level:
                    reorder_qty += reorder_level - projected_qty

                requests_to_create[request_type].setdefault(company, []).append(
                    {
                        "item_code": item_code,
                        "warehouse": warehouse,
                        "reorder_qty": reorder_qty,
                        "original_reorder_qty": original_qty,
                        "projected_on_hand": projected_qty,
                        "reorder_level": reorder_level,
                        "item_details": frappe._dict(
                            {
                                "item_code": item_code,
                                "name": item.name,
                                "item_name": item.item_name,
                                "item_group": item.item_group,
                                "brand": item.brand,
                                "description": item.description,
                                "stock_uom": item.stock_uom,
                                "purchase_uom": item.purchase_uom,
                                "lead_time_days": item.lead_time_days,
                            }
                        ),
                    }
                )
                queued_pairs.add(pair)

        has_requests = False
        for grouped_requests in requests_to_create.values():
            for company_requests in grouped_requests.values():
                if company_requests:
                    has_requests = True
        if not has_requests:
            return []

        # Uses ERPNext's own Material Request insert/submit and notification flow.
        return reorder_item.create_material_request(requests_to_create) or []

    except Exception:
        # Do not break medicine issue/billing if the alert mechanism fails.
        frappe.log_error(
            frappe.get_traceback(),
            "Medicine Usage Immediate Low Stock Check Failed",
        )
        return []
