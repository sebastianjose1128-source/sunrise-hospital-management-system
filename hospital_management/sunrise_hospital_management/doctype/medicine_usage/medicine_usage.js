
(function () {

    function recalculate_total(frm) {
        let total = 0;

        (frm.doc.medicine_items || []).forEach(row => {
            const qty = Number(row.qty || 0);
            const rate = Number(row.rate || 0);

            row.amount = qty * rate;
            total += row.amount;
        });

        frm.refresh_field("medicine_items");
        frm.set_value("total_medicine_charges", total);
    }

    function refresh_row_stock(frm, cdt, cdn) {
        const row = locals[cdt][cdn];

        if (!row.item_code || !row.warehouse) {
            row.available_qty = 0;
            row.stock_valuation_rate = 0;
            row.rate = 0;
            row.amount = 0;
            frm.refresh_field("medicine_items");
            recalculate_total(frm);
            return;
        }

        const selected_item = row.item_code;
        const selected_warehouse = row.warehouse;
        const selected_batch = row.batch_no || "";
        const selected_date = frm.doc.usage_date || frappe.datetime.get_today();

        function is_current_row() {
            const current = locals[cdt][cdn];

            return current &&
                current.item_code === selected_item &&
                current.warehouse === selected_warehouse &&
                (current.batch_no || "") === selected_batch &&
                (frm.doc.usage_date || frappe.datetime.get_today()) === selected_date;
        }

        // Clear old values while fresh details are being fetched.
        row.available_qty = 0;
        row.stock_valuation_rate = 0;
        row.rate = 0;
        row.amount = 0;

        frm.refresh_field("medicine_items");
        recalculate_total(frm);

        // Fetch stock balance and actual ERPNext stock valuation.
        frappe.call({
            method: "erpnext.stock.utils.get_stock_balance",
            args: {
                item_code: selected_item,
                warehouse: selected_warehouse,
                posting_date: selected_date,
                posting_time: frappe.datetime.now_time(),
                with_valuation_rate: 1
            },
            callback: function (r) {
                if (!is_current_row()) {
                    return;
                }

                const current = locals[cdt][cdn];
                const result = r.message || [0, 0];

                current.stock_valuation_rate = Number(result[1] || 0);

                if (selected_batch) {
                    frappe.call({
                        method: "erpnext.stock.doctype.batch.batch.get_batch_qty",
                        args: {
                            batch_no: selected_batch,
                            warehouse: selected_warehouse,
                            item_code: selected_item,
                            posting_date: selected_date,
                            posting_time: frappe.datetime.now_time()
                        },
                        callback: function (batch_result) {
                            if (!is_current_row()) {
                                return;
                            }

                            current.available_qty = Number(batch_result.message || 0);
                            frm.refresh_field("medicine_items");
                        }
                    });
                } else {
                    current.available_qty = Number(result[0] || 0);
                    frm.refresh_field("medicine_items");
                }

                frm.refresh_field("medicine_items");
            }
        });

        // Fetch patient selling price separately from stock valuation.
        frappe.call({
            method: "hospital_management.sunrise_hospital_management.doctype.medicine_usage.medicine_usage.get_medicine_patient_charge_rate",
            args: {
                item_code: selected_item,
                usage_date: selected_date,
                batch_no: selected_batch || null
            },
            callback: function (r) {
                if (!is_current_row()) {
                    return;
                }

                const current = locals[cdt][cdn];
                current.rate = Number(r.message || 0);

                if (current.rate <= 0) {
                    current.amount = 0;

                    frappe.show_alert({
                        message: __("No Standard Selling price configured for {0}. Configure its Item Price before submission.", [selected_item]),
                        indicator: "orange"
                    });
                }

                recalculate_total(frm);
            }
        });
    }

    frappe.ui.form.on("Medicine Usage", {

        setup(frm) {

            // New multi-item table: active stock items only.
            // Only allow the three hospital inventory categories.
            frm.set_query("item_group", "medicine_items", function () {
                return {
                    filters: {
                        name: ["in", ["Medicines", "Consumable", "Medical Supplies"]]
                    }
                };
            });

            // Show items only from the category selected in this row.
            frm.set_query("item_code", "medicine_items", function (doc, cdt, cdn) {
                const row = locals[cdt][cdn];

                return {
                    filters: {
                        item_group: row.item_group || "",
                        disabled: 0,
                        is_stock_item: 1,
                        has_serial_no: 0
                    }
                };
            });

            // Actual warehouses, not warehouse groups.
            frm.set_query("warehouse", "medicine_items", function () {
                return {
                    filters: {
                        is_group: 0
                    }
                };
            });

            // Only batches belonging to the selected item.
            frm.set_query("batch_no", "medicine_items", function (doc, cdt, cdn) {
                const row = locals[cdt][cdn];

                return {
                    filters: {
                        item: row.item_code || "",
                        disabled: 0
                    }
                };
            });

            // Preserve filters for historical single-item records.
            frm.set_query("item_code", function () {
                return {
                    filters: {
                        disabled: 0,
                        is_stock_item: 1,
                        has_batch_no: 1
                    }
                };
            });

            frm.set_query("warehouse", function () {
                return {
                    filters: {
                        is_group: 0
                    }
                };
            });

            frm.set_query("batch_no", function () {
                return {
                    filters: {
                        item: frm.doc.item_code || "",
                        disabled: 0
                    }
                };
            });
        },

        usage_date(frm) {
            (frm.doc.medicine_items || []).forEach(row => {
                refresh_row_stock(frm, row.doctype, row.name);
            });
        },

        patient_admission(frm) {

            frm.set_value("patient", "");
            frm.set_value("doctor", "");

            if (!frm.doc.patient_admission) {
                return;
            }

            const admission = frm.doc.patient_admission;

            frappe.db.get_value(
                "Patient Admission",
                admission,
                ["patient", "doctor", "admission_status"]
            ).then(r => {

                if (frm.doc.patient_admission !== admission) {
                    return;
                }

                if (r.message) {
                    frm.set_value("patient", r.message.patient);
                    frm.set_value("doctor", r.message.doctor);

                    if (r.message.admission_status !== "Admitted") {
                        frappe.msgprint(
                            "Medicine can only be issued for an active admission."
                        );
                    }
                }
            });
        },

        refresh(frm) {

            frm.toggle_display(
                "stock_entry",
                frm.doc.docstatus === 1 && !!frm.doc.stock_entry
            );

            frm.refresh_field("medicine_items");
        },

        on_submit(frm) {
            frm.reload_doc();
        },

        // Preserve the old single-item field behaviour.
        item_code(frm) {
            frm.set_value("batch_no", "");
            frm.set_value("rate", 0);
            frm.set_value("total_medicine_charges", 0);
        },

        warehouse(frm) {
            frm.set_value("batch_no", "");
            frm.set_value("rate", 0);
            frm.set_value("total_medicine_charges", 0);
        }
    });


    frappe.ui.form.on("Medicine Usage Item", {

        item_group(frm, cdt, cdn) {

            const row = locals[cdt][cdn];

            // Clear selections from the previous category.
            row.item_code = "";
            row.item_name = "";
            row.warehouse = "";
            row.batch_no = "";
            row.has_batch_no = 0;
            row.uom = "";
            row.available_qty = 0;
            row.rate = 0;
            row.amount = 0;

            frm.refresh_field("medicine_items");
            recalculate_total(frm);
        },

        item_code(frm, cdt, cdn) {

            const row = locals[cdt][cdn];

            row.batch_no = "";
            row.has_batch_no = 0;
            row.item_name = "";
            row.uom = "";
            row.available_qty = 0;
            row.rate = 0;
            row.amount = 0;

            if (!row.item_code) {
                frm.refresh_field("medicine_items");
                recalculate_total(frm);
                return;
            }

            const selected_item = row.item_code;

            frappe.db.get_value(
                "Item",
                selected_item,
                ["item_name", "stock_uom", "has_batch_no", "has_serial_no"]
            ).then(r => {

                if (
                    !r.message ||
                    row.item_code !== selected_item
                ) {
                    return;
                }

                if (r.message.has_serial_no) {
                    frappe.msgprint(
                        "Serialized items are not supported in Medicine Usage."
                    );
                    row.item_code = "";
                    frm.refresh_field("medicine_items");
                    return;
                }

                row.item_name = r.message.item_name;
                row.uom = r.message.stock_uom;
                row.has_batch_no = Number(r.message.has_batch_no || 0) ? 1 : 0;

                if (!row.has_batch_no) {
                    row.batch_no = "";
                }

                // Fetch the configured default warehouse if available.
                const company = frappe.defaults.get_default("company");

                if (!row.warehouse && company) {
                    frappe.db.get_value(
                        "Item Default",
                        {
                            parent: selected_item,
                            company: company
                        },
                        "default_warehouse"
                    ).then(default_result => {

                        if (
                            row.item_code === selected_item &&
                            !row.warehouse &&
                            default_result.message
                        ) {
                            row.warehouse = default_result.message.default_warehouse;
                            frm.refresh_field("medicine_items");
                            refresh_row_stock(frm, cdt, cdn);
                        }
                    });
                }

                frm.refresh_field("medicine_items");

                if (row.warehouse) {
                    refresh_row_stock(frm, cdt, cdn);
                }
            });
        },

        warehouse(frm, cdt, cdn) {

            const row = locals[cdt][cdn];

            row.batch_no = "";
            row.available_qty = 0;
            row.rate = 0;
            row.amount = 0;

            frm.refresh_field("medicine_items");
            refresh_row_stock(frm, cdt, cdn);
        },

        batch_no(frm, cdt, cdn) {
            refresh_row_stock(frm, cdt, cdn);
        },

        qty(frm, cdt, cdn) {
            recalculate_total(frm);
        }
    });

})();
