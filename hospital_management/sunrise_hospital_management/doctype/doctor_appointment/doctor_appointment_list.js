frappe.listview_settings["Doctor Appointment"] = {

    add_fields: [
        "appointment_status",
        "payment_status",
        "appointment_time",
        "department",
        "doctor"
    ],

    get_indicator(doc) {

        const colors = {
            "Scheduled": "blue",
            "Confirmed": "green",
            "Checked In": "orange",
            "Completed": "green",
            "Cancelled": "red",
            "No Show": "red"
        };

        const status = doc.appointment_status || "Scheduled";
        const color = colors[status] || "grey";

        return [
            __(status),
            color,
            `appointment_status,=,${status}`
        ];
    }
};
