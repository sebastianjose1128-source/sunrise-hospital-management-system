// Sunrise Hospital - Doctor Leave Application
// Automatically identify and restrict the logged-in doctor.

function is_doctor_user() {
    const roles = frappe.user_roles || [];

    return (
        roles.includes("Doctor") &&
        !roles.includes("System Manager") &&
        !roles.includes("Hospital Administrator")
    );
}


// Show or hide partial-day time fields.
function update_partial_day_fields(frm) {
    const is_partial = Boolean(frm.doc.is_partial_day);

    frm.toggle_display("from_time", is_partial);
    frm.toggle_display("to_time", is_partial);

    frm.set_df_property("from_time", "reqd", is_partial);
    frm.set_df_property("to_time", "reqd", is_partial);
}


frappe.ui.form.on("Doctor Leave Application", {

    // Automatically identify the logged-in doctor.
    async onload(frm) {

        if (!is_doctor_user()) {
            return;
        }

        // Prevent selecting another doctor's profile.
        frm.set_df_property("doctor", "read_only", 1);

        // Populate only when creating a new leave application.
        if (!frm.is_new()) {
            return;
        }

        try {

            const response = await frappe.call({
                method: "hospital_management.sunrise_hospital_management.doctype.doctor_leave_application.doctor_leave_application.get_logged_in_doctor",

                freeze: true,
                freeze_message: __("Loading your doctor profile...")
            });

            if (!response.message || !response.message.name) {
                frappe.throw(
                    __("Unable to identify your Doctor profile.")
                );
            }

            const doctor = response.message;

            // Restrict the Doctor Link field to the logged-in doctor.
            frm.set_query("doctor", function () {
                return {
                    filters: {
                        name: doctor.name
                    }
                };
            });

            // Automatically populate the Doctor field.
            await frm.set_value("doctor", doctor.name);

            // Keep the field read-only.
            frm.set_df_property("doctor", "read_only", 1);

        } catch (error) {

            console.error(
                "Doctor profile loading failed:",
                error
            );

            frappe.msgprint({
                title: __("Doctor Profile Error"),
                indicator: "red",
                message: __(
                    "Your Doctor profile could not be loaded. Please contact the hospital administrator."
                )
            });
        }
    },


    // Refresh form settings.
    refresh(frm) {

        if (is_doctor_user()) {
            frm.set_df_property("doctor", "read_only", 1);
        }

        update_partial_day_fields(frm);
    },


    // Handle Partial Day checkbox changes.
    is_partial_day(frm) {

        update_partial_day_fields(frm);

        // Clear times only when Partial Day is unchecked.
        if (!frm.doc.is_partial_day) {

            frm.set_value("from_time", null);
            frm.set_value("to_time", null);
        }
    }

});