app_name = "hospital_management"
app_title = "Sunrise Hospital Management"
app_publisher = "Sunrise Hospital"
app_description = "Hospital Management System"
app_email = "sebastianjose1128@gmail.com"
app_license = "mit"

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "hospital_management",
# 		"logo": "/assets/hospital_management/logo.png",
# 		"title": "Sunrise Hospital Management",
# 		"route": "/hospital_management",
# 		"has_permission": "hospital_management.api.permission.has_app_permission",
# 	}
# ]

# The dock, the rail down the left of the desk, is a document rather than a hook. Author it in
# Manage Dock on a developer-mode site and press Export to App, and it is written to
# `hospital_management/dock/hospital_management/hospital_management.json` for git to carry. An app that ships none has no
# rail: its sidebar gets a switcher in the header instead.
#
# A companion app, one that extends a host app rather than standing on its own, says so with
# `mount_on` on that same record, and its entries are appended to the host's rail. Mounting keeps
# the companion off the apps screen, so it takes precedence over any add_to_apps_screen above.

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/hospital_management/css/hospital_management.css"
# app_include_js = "/assets/hospital_management/js/hospital_management.js"

# include js, css files in header of web template
# web_include_css = "/assets/hospital_management/css/hospital_management.css"
# web_include_js = "/assets/hospital_management/js/hospital_management.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "hospital_management/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_kanban_js = {"doctype" : "public/js/doctype_kanban.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "hospital_management/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "hospital_management.utils.jinja_methods",
# 	"filters": "hospital_management.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "hospital_management.install.before_install"
# after_install = "hospital_management.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "hospital_management.uninstall.before_uninstall"
# after_uninstall = "hospital_management.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "hospital_management.utils.before_app_install"
# after_app_install = "hospital_management.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "hospital_management.utils.before_app_uninstall"
# after_app_uninstall = "hospital_management.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "hospital_management.build.after_build"

# To hook into the build process of other apps
# The list of apps being built is passed as an argument

# after_app_build = "hospital_management.build.after_app_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "hospital_management.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["hospital_management.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }


# Document Events
# ----------------

# Payment Synchronisation
doc_events = {
    "Sales Invoice": {
        "on_submit": "hospital_management.payment_sync.sales_invoice_on_submit",
        "on_cancel": "hospital_management.payment_sync.sales_invoice_on_cancel"
    },

    "Payment Entry": {
        "on_submit": "hospital_management.payment_sync.payment_entry_on_submit",
        "on_cancel": "hospital_management.payment_sync.payment_entry_on_cancel"
    }
}
# Scheduled Tasks
# ---------------

# scheduler_events = {
# 	"all": [
# 		"hospital_management.tasks.all"
# 	],
# 	"daily": [
# 		"hospital_management.tasks.daily"
# 	],
# 	"hourly": [
# 		"hospital_management.tasks.hourly"
# 	],
# 	"weekly": [
# 		"hospital_management.tasks.weekly"
# 	],
# 	"monthly": [
# 		"hospital_management.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "hospital_management.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "hospital_management.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "hospital_management.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "hospital_management.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["hospital_management.utils.before_request"]
# after_request = ["hospital_management.utils.after_request"]

# Job Events
# ----------
# before_job = ["hospital_management.utils.before_job"]
# after_job = ["hospital_management.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"hospital_management.auth.validate"
# ]

# on_social_login = "hospital_management.auth.on_social_login"

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

# Sunrise Hospital Fixtures
fixtures = [
    {
        "dt": "Report",
        "filters": [
            ["name", "in", [
                "Doctor Appointment Register",
                "Patient Admission & Discharge Register",
                "Medicine Usage Register",
                "Purchase Order Register"
            ]]
        ]
    },
    {
        "dt": "Print Format",
        "filters": [
            ["name", "in", [
                "Sunrise Hospital Appointment Confirmation",
                "Sunrise Hospital Final Bill",
                "Sunrise Hospital Discharge Summary"
            ]]
        ]

    },
    {
        "dt": "Web Form",
        "filters": [
            ["name", "=", "book-a-doctor-appointment"]
        ]
    },
    {
        "dt": "Notification",
        "filters": [
            ["name", "=", "Hospital Low Stock Alert"]
        ]
    }
]


# Doctor Appointment access restrictions
permission_query_conditions = {
    "Doctor Appointment":
        "hospital_management.sunrise_hospital_management.permissions."
        "get_doctor_appointment_query_conditions"
}

has_permission = {
    "Doctor Appointment":
        "hospital_management.sunrise_hospital_management.permissions."
        "has_doctor_appointment_permission"
}


# Doctor Appointment user-friendly Desk interface

doctype_js = {
    "Doctor Appointment":
        "sunrise_hospital_management/doctype/doctor_appointment/doctor_appointment.js"
}

doctype_list_js = {
    "Doctor Appointment":
        "sunrise_hospital_management/doctype/doctor_appointment/doctor_appointment_list.js"
}


# Sunrise Hospital custom dashboard

page_js = {
    "sunrise-dashboard": "public/js/sunrise_dashboard.js"
}

# Global Sunrise Hospital Desk sidebar branding
app_include_js = [
    "/assets/hospital_management/js/sunrise_sidebar.js"
]
