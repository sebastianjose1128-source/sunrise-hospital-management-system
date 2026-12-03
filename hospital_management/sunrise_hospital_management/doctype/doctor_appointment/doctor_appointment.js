
// SUNRISE VISUAL APPOINTMENT SLOT PICKER

function sunrise_normalize_time(value) {
    if (!value) return "";

    const parts = String(value).split(":");

    if (parts.length < 2) return String(value);

    return (
        parts[0].padStart(2, "0") + ":" +
        parts[1].padStart(2, "0") + ":00"
    );
}

function sunrise_slot_styles() {
    if (document.getElementById("sunrise-slot-picker-styles")) {
        return;
    }

    const style = document.createElement("style");
    style.id = "sunrise-slot-picker-styles";

    style.textContent = `
        .sunrise-slot-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(105px, 1fr));
            gap: 10px;
            margin-top: 12px;
            max-width: 760px;
        }

        .sunrise-time-slot {
            min-height: 43px;
            border: 1px solid var(--border-color);
            border-radius: 9px;
            background: var(--card-bg);
            font-weight: 600;
            transition: all .15s ease;
        }

        .sunrise-time-slot:hover {
            border-color: var(--primary);
            color: var(--primary);
        }

        .sunrise-time-slot.is-selected {
            background: var(--primary);
            border-color: var(--primary);
            color: white;
        }

        .sunrise-slot-summary {
            margin-top: 6px;
            color: var(--text-muted);
            font-size: 12px;
        }

        .sunrise-slot-message {
            padding: 12px;
            border-radius: 8px;
            background: var(--subtle-fg);
            color: var(--text-color);
        }

        @media (max-width: 600px) {
            .sunrise-slot-grid {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
        }
    `;

    document.head.appendChild(style);
}

function sunrise_slot_message(frm, message) {
    const field = frm.fields_dict.appointment_slot_picker;
    if (!field) return;

    field.$wrapper.empty();

    const $message = $("<div>")
        .addClass("sunrise-slot-message")
        .text(message);

    field.$wrapper.append($message);
}

function sunrise_render_slots(frm, result) {
    const field = frm.fields_dict.appointment_slot_picker;
    if (!field) return;

    field.$wrapper.empty();

    sunrise_slot_styles();

    const slots = result.slots || [];

    if (!slots.length) {
        const messages = {
            no_schedule: "No consultation schedule is configured for this day.",
            on_leave: "The doctor is on approved leave on this date.",
            fully_booked: "All consultation slots are booked.",
            past: "This appointment date has already passed.",
            no_slots: "No appointment times are available."
        };

        sunrise_slot_message(
            frm,
            messages[result.status] ||
                "No appointment times are currently available."
        );

        return;
    }

    const selectedTime = sunrise_normalize_time(
        frm.doc.appointment_time
    );

    const $summary = $("<div>")
        .addClass("sunrise-slot-summary")
        .text(
            `${result.available_slots} available consultation slot(s)`
        );

    const $grid = $("<div>").addClass("sunrise-slot-grid");

    slots.forEach(slot => {
        const value = slot.start_time || slot.value;

        if (!value) return;

        const selected =
            sunrise_normalize_time(value) === selectedTime;

        const $button = $("<button>")
            .attr("type", "button")
            .addClass("btn btn-default sunrise-time-slot")
            .toggleClass("is-selected", selected)
            .attr("aria-pressed", selected ? "true" : "false")
            .text(slot.label);

        $button.on("click", function () {
            frm.set_value("appointment_time", value).then(() => {
                sunrise_render_slots(frm, result);
            });
        });

        $grid.append($button);
    });

    field.$wrapper.append($summary);
    field.$wrapper.append($grid);
}

function sunrise_load_appointment_slots(frm) {
    if (!frm.fields_dict.appointment_slot_picker) return;

    frm.toggle_display("appointment_time", false);

    const requestId = (frm.__sunrise_slot_request || 0) + 1;
    frm.__sunrise_slot_request = requestId;

    if (!frm.doc.doctor || !frm.doc.appointment_date) {
        sunrise_slot_message(
            frm,
            "Select a department, doctor and appointment date to see available times."
        );
        return;
    }

    const terminalStatuses = ["Completed", "Cancelled", "No Show"];

    if (
        !frm.is_new() &&
        terminalStatuses.includes(frm.doc.appointment_status)
    ) {
        const time = frm.doc.appointment_time || "";

        sunrise_slot_message(
            frm,
            `Appointment time: ${time}. Time selection is unavailable for ${frm.doc.appointment_status} appointments.`
        );

        return;
    }

    sunrise_slot_message(frm, "Loading available appointment times...");

    frappe.call({
        method:
            "hospital_management.sunrise_hospital_management.doctor_availability.get_doctor_available_slots",

        args: {
            doctor: frm.doc.doctor,
            appointment_date: frm.doc.appointment_date,
            exclude_appointment: frm.is_new() ? null : frm.doc.name
        },

        callback: function (response) {
            if (requestId !== frm.__sunrise_slot_request) return;

            if (response.message) {
                sunrise_render_slots(frm, response.message);
            } else {
                sunrise_slot_message(
                    frm,
                    "Unable to find available appointment times."
                );
            }
        },

        error: function () {
            if (requestId !== frm.__sunrise_slot_request) return;

            // Fallback: display the native field if the API is unavailable.
            frm.toggle_display("appointment_time", true);

            sunrise_slot_message(
                frm,
                "Availability could not be loaded. You may enter a time manually; server validation will still check it."
            );
        }
    });
}

frappe.ui.form.on("Doctor Appointment", {

    setup(frm) {

        // Filter active doctors according to department
        frm.set_query("doctor", function() {

            if (!frm.doc.department) {
                return {
                    filters: {
                        name: ["=", ""]
                    }
                };
            }

            return {
                filters: {
                    department: frm.doc.department,
                    is_active: 1
                }
            };

        });

    },

    department(frm) {

        frm.set_value("doctor", "");
        frm.set_value("consultation_fee", "");
        frm.set_value("appointment_time", "");

        sunrise_slot_message(
            frm,
            "Choose a doctor and appointment date to see available times."
        );

    },

    doctor(frm) {
        frm.set_value("appointment_time", "");
        sunrise_load_appointment_slots(frm);
    },

    appointment_date(frm) {
        frm.set_value("appointment_time", "");
        sunrise_load_appointment_slots(frm);
    },

    refresh(frm) {

        // SUNRISE APPOINTMENT STATUS GUIDANCE

        const status = frm.doc.appointment_status || "Scheduled";
        const payment = frm.doc.payment_status || "Not Billed";
        const invoice = frm.doc.sales_invoice;

        let message = "";
        let indicator = "blue";

        if (status === "Scheduled") {
            message = __("Appointment scheduled. Use Actions to confirm or cancel.");
            indicator = "blue";

        } else if (status === "Confirmed") {
            message = __("Appointment confirmed. Check in the patient when they arrive.");
            indicator = "green";

        } else if (status === "Checked In") {
            message = __("Patient checked in. Complete the consultation after the visit.");
            indicator = "orange";

        } else if (status === "Completed") {
            indicator = "green";

            if (!invoice) {
                message = __("Consultation completed. Create a Sales Invoice from Billing.");

            } else if (payment === "Paid") {
                message = __("Consultation completed. Invoice {0} is paid in full.", [invoice]);

            } else if (payment === "Partially Paid") {
                message = __("Consultation completed. Invoice {0} is partially paid.", [invoice]);

            } else if (payment === "Unpaid") {
                message = __("Consultation completed. Invoice {0} is awaiting payment.", [invoice]);

            } else {
                message = __("Consultation completed. Invoice {0} is linked. Payment status: {1}.", [invoice, payment]);
            }

        } else if (status === "Cancelled") {
            message = __("Appointment cancelled. The consultation slot is released.");
            indicator = "red";

        } else if (status === "No Show") {
            message = __("Patient did not attend. The consultation slot is released.");
            indicator = "red";

        } else {
            message = __("Review the appointment details.");
        }

        frm.set_intro(__(message), indicator);

        sunrise_load_appointment_slots(frm);


        // Show billing buttons only for saved appointments
        if (frm.is_new()) {
            return;
        }

        // Existing invoice: provide a View button
        if (frm.doc.sales_invoice) {

            frm.add_custom_button(
                __("View Sales Invoice"),
                function() {

                    frappe.set_route(
                        "Form",
                        "Sales Invoice",
                        frm.doc.sales_invoice
                    );

                },
                __("Billing")
            );

        }

        // Completed appointment without an invoice:
        // provide a Create Sales Invoice button
        else if (frm.doc.appointment_status === "Completed") {

            frm.add_custom_button(
                __("Create Sales Invoice"),
                function() {

                    frappe.confirm(
                        __("Create a Sales Invoice for this appointment?"),

                        function() {

                            frm.call("create_sales_invoice").then(function(r) {

                                if (r.message) {

                                    frappe.show_alert({
                                        message: __(
                                            "Sales Invoice {0} created successfully.",
                                            [r.message]
                                        ),
                                        indicator: "green"
                                    });

                                    frm.reload_doc().then(function() {

                                        frappe.set_route(
                                            "Form",
                                            "Sales Invoice",
                                            r.message
                                        );

                                    });

                                }

                            });

                        }
                    );

                },
                __("Billing")
            );

        }

    }

});
