frappe.ui.form.on("Treatment Record", {

    refresh(frm) {

        // Track the current treatment type
        frm._last_treatment_type = frm.doc.treatment_type;

        // Set consultation charge field behaviour
        set_treatment_charge_mode(frm);

        // Fetch consultation fee when opening an existing record
        if (frm.doc.treatment_type === "Consultation" && frm.doc.doctor) {
            fetch_consultation_fee(frm);
        }
    },

    // Automatically fetch Patient and Doctor
    patient_admission(frm) {

        const admission_name = frm.doc.patient_admission;

        // Clear previous admission details
        frm.set_value({
            patient: "",
            doctor: "",
            treatment_charges: 0
        });

        if (!admission_name) {
            return;
        }

        frappe.db.get_value(
            "Patient Admission",
            admission_name,
            ["patient", "doctor", "admission_status"]
        ).then(r => {

            // Ignore outdated responses
            if (frm.doc.patient_admission !== admission_name) {
                return;
            }

            if (!r.message) {
                frappe.msgprint("Patient Admission not found.");
                return;
            }

            const admission = r.message;

            frm.set_value({
                patient: admission.patient,
                doctor: admission.doctor
            });

            if (admission.admission_status !== "Admitted") {
                frappe.msgprint(
                    "Treatments can only be recorded for admitted patients."
                );
                return;
            }

            // Fetch consultation fee after doctor is populated
            if (frm.doc.treatment_type === "Consultation") {
                fetch_consultation_fee(frm);
            }

        });
    },

    // Handle treatment type changes
    treatment_type(frm) {

        const previous_type = frm._last_treatment_type;
        const current_type = frm.doc.treatment_type;

        frm._last_treatment_type = current_type;

        set_treatment_charge_mode(frm);

        // Remove the old consultation fee when switching treatment type
        if (previous_type === "Consultation" && current_type !== "Consultation") {
            frm.set_value("treatment_charges", 0);
        }

        // Automatically fetch consultation fee
        if (current_type === "Consultation" && frm.doc.doctor) {
            fetch_consultation_fee(frm);
        }
    }

});


// Set Treatment Charges field behaviour
function set_treatment_charge_mode(frm) {

    const is_consultation = frm.doc.treatment_type === "Consultation";

    // Consultation amount cannot be manually edited
    frm.set_df_property(
        "treatment_charges",
        "read_only",
        is_consultation ? 1 : 0
    );
}


// Fetch consultation fee from Doctor master
function fetch_consultation_fee(frm) {

    if (
        frm.doc.treatment_type !== "Consultation" ||
        !frm.doc.doctor
    ) {
        return;
    }

    const doctor_name = frm.doc.doctor;

    frappe.db.get_value(
        "Doctor",
        doctor_name,
        "consultation_fee"
    ).then(r => {

        // Ignore outdated responses
        if (
            frm.doc.doctor !== doctor_name ||
            frm.doc.treatment_type !== "Consultation"
        ) {
            return;
        }

        const fee = Number(r.message?.consultation_fee || 0);

        if (fee <= 0) {

            frm.set_value("treatment_charges", 0);

            frappe.msgprint(
                "The selected doctor does not have a valid consultation fee."
            );

            return;
        }

        frm.set_value("treatment_charges", fee);

    });
}
