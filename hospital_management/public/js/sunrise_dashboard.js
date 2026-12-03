// ============================================================
// SUNRISE HOSPITAL MANAGEMENT SYSTEM
// ADMIN DASHBOARD - FRAPPE V16
// Dashboard + SVG Icons + Branded Sidebar
// ============================================================


// ============================================================
// 1. PAGE INITIALIZATION
// ============================================================

frappe.pages["sunrise-dashboard"] =
    frappe.pages["sunrise-dashboard"] || {};

frappe.pages["sunrise-dashboard"].on_page_load = function (wrapper) {

    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: "Sunrise Hospital Dashboard",
        single_column: true
    });

    wrapper.sunrise_dashboard_page = page;

    sunrise_add_dashboard_styles();
    sunrise_add_sidebar_styles();
    sunrise_apply_sidebar_branding();

    // Reapply branding in case the sidebar finishes rendering later.
    setTimeout(sunrise_apply_sidebar_branding, 300);
    setTimeout(sunrise_apply_sidebar_branding, 1000);

    $(page.main).addClass("sunrise-dashboard-main");

    sunrise_load_dashboard(page);
};


frappe.pages["sunrise-dashboard"].on_page_show = function (wrapper) {

    sunrise_apply_sidebar_branding();

    if (wrapper.sunrise_dashboard_page) {
        sunrise_load_dashboard(wrapper.sunrise_dashboard_page);
    }
};


// ============================================================
// 2. DASHBOARD CSS
// ============================================================

function sunrise_add_dashboard_styles() {

    if (document.getElementById("sunrise-dashboard-styles")) return;

    const style = document.createElement("style");
    style.id = "sunrise-dashboard-styles";

    style.textContent = `

        .sunrise-dashboard-main {
            background: #f4f7fb;
            padding: 22px !important;
            min-height: calc(100vh - 110px);
        }

        .sunrise-dashboard {
            max-width: 1500px;
            margin: 0 auto;
            color: #172b4d;
            font-family: inherit;
        }

        /* WELCOME HEADER */

        .sunrise-welcome {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 15px;
            margin-bottom: 25px;
            flex-wrap: wrap;
        }

        .sunrise-brand {
            display: flex;
            align-items: center;
            gap: 15px;
        }

        .sunrise-brand-icon {
            width: 54px;
            height: 54px;
            border-radius: 15px;
            background: #14213d;
            color: white;
            display: flex;
            align-items: center;
            justify-content: center;
        }

        .sunrise-eyebrow {
            color: #0d9488;
            font-size: 11px;
            font-weight: 800;
            letter-spacing: 1.5px;
        }

        .sunrise-welcome h2 {
            font-size: 25px;
            font-weight: 750;
            margin: 4px 0;
            color: #14213d;
        }

        .sunrise-subtitle {
            font-size: 13px;
            color: #718096;
        }

        .sunrise-brand-icon svg,
        .sunrise-kpi-icon svg,
        .sunrise-quick-icon svg {
            display: block;
            flex-shrink: 0;
        }

        .sunrise-refresh svg {
            display: inline-block;
            vertical-align: -3px;
            margin-right: 4px;
        }

        .sunrise-view-all svg {
            display: inline-block;
            vertical-align: -3px;
            margin-left: 3px;
        }

        .sunrise-top-actions {
            display: flex;
            gap: 9px;
            align-items: center;
        }

        .sunrise-refresh {
            border: 1px solid #dce4ef;
            background: white;
            border-radius: 9px;
            padding: 10px 15px;
            color: #334155;
            font-weight: 600;
            cursor: pointer;
        }

        .sunrise-refresh:hover {
            background: #eaf7f5;
            color: #0d9488;
        }

        /* KPI CARDS */

        .sunrise-kpi-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 17px;
            margin-bottom: 21px;
        }

        .sunrise-kpi {
            background: white;
            padding: 20px;
            border: 1px solid #edf1f6;
            border-radius: 15px;
            box-shadow: 0 3px 12px rgba(20, 33, 61, .035);
            position: relative;
            overflow: hidden;
        }

        .sunrise-kpi-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
        }

        .sunrise-kpi-label {
            font-size: 13px;
            color: #64748b;
            font-weight: 600;
        }

        .sunrise-kpi-icon {
            width: 39px;
            height: 39px;
            border-radius: 11px;
            display: flex;
            align-items: center;
            justify-content: center;
        }

        .sunrise-kpi-value {
            font-size: 30px;
            font-weight: 800;
            margin-top: 14px;
            color: #14213d;
        }

        .sunrise-kpi-note {
            margin-top: 5px;
            font-size: 11px;
            color: #94a3b8;
        }

        .sunrise-blue .sunrise-kpi-icon {
            background: #e8f0ff;
            color: #2563eb;
        }

        .sunrise-teal .sunrise-kpi-icon {
            background: #e0f7f3;
            color: #0d9488;
        }

        .sunrise-orange .sunrise-kpi-icon {
            background: #fff1df;
            color: #ea8a20;
        }

        .sunrise-green .sunrise-kpi-icon {
            background: #e3f7ec;
            color: #15945b;
        }

        /* SECONDARY STATISTICS */

        .sunrise-secondary {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            background: white;
            border: 1px solid #edf1f6;
            border-radius: 14px;
            margin-bottom: 22px;
            overflow: hidden;
        }

        .sunrise-secondary-item {
            padding: 17px 22px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-right: 1px solid #edf1f6;
            gap: 10px;
        }

        .sunrise-secondary-item:last-child {
            border-right: 0;
        }

        .sunrise-secondary-label {
            color: #64748b;
            font-size: 12px;
            font-weight: 600;
            display: flex;
            align-items: center;
            gap: 7px;
        }

        .sunrise-secondary-label svg {
            width: 16px;
            height: 16px;
            flex-shrink: 0;
        }

        .sunrise-secondary-value {
            color: #14213d;
            font-size: 20px;
            font-weight: 800;
        }

        /* CONTENT PANELS */

        .sunrise-content-grid {
            display: grid;
            grid-template-columns: 1.5fr 1fr;
            gap: 20px;
            margin-bottom: 22px;
        }

        .sunrise-panel {
            background: white;
            border: 1px solid #edf1f6;
            border-radius: 15px;
            overflow: hidden;
            box-shadow: 0 3px 12px rgba(20, 33, 61, .035);
        }

        .sunrise-panel-header {
            padding: 19px 21px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid #edf1f6;
            gap: 12px;
        }

        .sunrise-panel-title {
            font-size: 15px;
            color: #14213d;
            font-weight: 750;
        }

        .sunrise-panel-subtitle {
            font-size: 11px;
            color: #94a3b8;
            margin-top: 4px;
        }

        .sunrise-view-all {
            color: #0d9488;
            background: none;
            border: 0;
            font-size: 12px;
            font-weight: 700;
            cursor: pointer;
            white-space: nowrap;
        }

        /* TABLES */

        .sunrise-table-wrap {
            overflow-x: auto;
        }

        .sunrise-table {
            width: 100%;
            border-collapse: collapse;
            min-width: 480px;
        }

        .sunrise-table th {
            font-size: 10px;
            text-align: left;
            color: #94a3b8;
            letter-spacing: .6px;
            text-transform: uppercase;
            padding: 13px 17px;
            background: #fafbfd;
            white-space: nowrap;
        }

        .sunrise-table td {
            padding: 14px 17px;
            border-top: 1px solid #f0f3f7;
            font-size: 12px;
            color: #475569;
            white-space: nowrap;
        }

        .sunrise-table tr[data-appointment]:hover {
            background: #f5faf9;
            cursor: pointer;
        }

        .sunrise-patient-name {
            color: #172b4d;
            font-weight: 700;
        }

        .sunrise-subtext {
            color: #94a3b8;
            font-size: 10px;
            margin-top: 3px;
        }

        /* STATUS BADGES */

        .sunrise-badge {
            display: inline-block;
            border-radius: 20px;
            padding: 5px 9px;
            font-size: 10px;
            font-weight: 750;
        }

        .sunrise-status-Scheduled {
            background: #edf0ff;
            color: #5965c8;
        }

        .sunrise-status-Confirmed {
            background: #e4f2ff;
            color: #2473b8;
        }

        .sunrise-status-Checked-In {
            background: #fff1dc;
            color: #ba751b;
        }

        .sunrise-status-Completed {
            background: #e1f6e9;
            color: #16844b;
        }

        .sunrise-status-Cancelled,
        .sunrise-status-No-Show {
            background: #fee9e9;
            color: #c04a4a;
        }

        .sunrise-payment-Paid {
            background: #e1f6e9;
            color: #16844b;
        }

        .sunrise-payment-Unpaid,
        .sunrise-payment-Partially-Paid {
            background: #fff1dc;
            color: #ba751b;
        }

        .sunrise-payment-Not-Billed {
            background: #eef1f5;
            color: #64748b;
        }

        /* EMPTY STATE */

        .sunrise-empty {
            padding: 35px 18px;
            text-align: center;
            color: #94a3b8;
            font-size: 12px;
        }

        .sunrise-empty svg {
            display: block;
            margin: 0 auto 10px;
            color: #cbd5e1;
        }

        /* QUICK ACTIONS */

        .sunrise-quick-section {
            margin-top: 21px;
        }

        .sunrise-quick-title {
            color: #14213d;
            font-size: 16px;
            font-weight: 750;
            margin-bottom: 13px;
        }

        .sunrise-quick-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 14px;
        }

        .sunrise-quick-action {
            background: white;
            border: 1px solid #edf1f6;
            border-radius: 13px;
            padding: 18px;
            text-align: left;
            transition: .15s ease;
            cursor: pointer;
        }

        .sunrise-quick-action:hover {
            transform: translateY(-2px);
            border-color: #9ddbd2;
            box-shadow: 0 6px 17px rgba(20, 33, 61, .07);
        }

        .sunrise-quick-icon {
            width: 37px;
            height: 37px;
            border-radius: 10px;
            background: #e0f7f3;
            color: #0d9488;
            display: flex;
            align-items: center;
            justify-content: center;
            margin-bottom: 13px;
        }

        .sunrise-quick-action strong {
            display: block;
            color: #172b4d;
            font-size: 12px;
        }

        .sunrise-quick-action span:last-child {
            display: block;
            color: #94a3b8;
            font-size: 10px;
            margin-top: 5px;
        }

        .sunrise-footer {
            text-align: center;
            color: #9aa7b8;
            font-size: 10px;
            padding: 22px 0 8px;
        }

        /* LOADING */

        .sunrise-loading {
            padding: 90px 20px;
            text-align: center;
            color: #64748b;
        }

        .sunrise-loader {
            width: 30px;
            height: 30px;
            border: 3px solid #d9e7e7;
            border-top-color: #0d9488;
            border-radius: 50%;
            animation: sunrise-spin .8s linear infinite;
            margin: 0 auto 15px;
        }

        @keyframes sunrise-spin {
            to {
                transform: rotate(360deg);
            }
        }

        /* RESPONSIVE */

        @media (max-width: 1050px) {
            .sunrise-kpi-grid {
                grid-template-columns: repeat(2, 1fr);
            }

            .sunrise-content-grid {
                grid-template-columns: 1fr;
            }
        }

        @media (max-width: 650px) {
            .sunrise-dashboard-main {
                padding: 12px !important;
            }

            .sunrise-kpi-grid {
                grid-template-columns: 1fr 1fr;
                gap: 9px;
            }

            .sunrise-kpi {
                padding: 13px;
            }

            .sunrise-kpi-value {
                font-size: 24px;
            }

            .sunrise-secondary {
                grid-template-columns: 1fr;
            }

            .sunrise-secondary-item {
                border-right: 0;
                border-bottom: 1px solid #edf1f6;
            }

            .sunrise-quick-grid {
                grid-template-columns: 1fr 1fr;
            }
        }
    `;

    document.head.appendChild(style);
}


// ============================================================
// 3. SUNRISE SIDEBAR DESIGN
// ============================================================

function sunrise_add_sidebar_styles() {

    if (document.getElementById("sunrise-sidebar-styles")) return;

    const style = document.createElement("style");
    style.id = "sunrise-sidebar-styles";

    style.textContent = `

        /* SIDEBAR BACKGROUND */

        .body-sidebar-container.expanded,
        .body-sidebar-container.expanded .body-sidebar,
        .body-sidebar-container.expanded .body-sidebar-top,
        .body-sidebar-container.expanded .sidebar-items {
            background: #14213d !important;
            color: #e2e8f0 !important;
        }

        .body-sidebar-container.expanded {
            border-right: 1px solid #263b5b !important;
        }

        .body-sidebar {
            padding-top: 8px !important;
        }

        /* MENU SPACING */

        .body-sidebar .sidebar-items {
            padding: 10px 9px 20px !important;
        }

        .body-sidebar .sidebar-item-container {
            margin-bottom: 4px !important;
        }

        .body-sidebar .standard-sidebar-item {
            margin: 3px 0 !important;
            border-radius: 9px !important;
            background: transparent !important;
            transition: background .2s ease, color .2s ease;
        }

        /* MENU LINKS */

        .body-sidebar .standard-sidebar-item .item-anchor {
            display: flex !important;
            align-items: center !important;
            min-height: 38px !important;
            padding: 7px 11px !important;
            border-radius: 9px !important;
            color: #cbd5e1 !important;
            background: transparent !important;
            text-decoration: none !important;
        }

        .body-sidebar .sidebar-item-label {
            color: #cbd5e1 !important;
            font-size: 12px !important;
            font-weight: 500 !important;
        }

        /* HOVER */

        .body-sidebar .standard-sidebar-item:hover,
        .body-sidebar .standard-sidebar-item:hover .item-anchor {
            background: #233653 !important;
        }

        .body-sidebar .standard-sidebar-item:hover .sidebar-item-label {
            color: #ffffff !important;
        }

        /* ACTIVE MENU */

        .body-sidebar .standard-sidebar-item.active,
        .body-sidebar .standard-sidebar-item.selected,
        .body-sidebar .standard-sidebar-item.active-sidebar,
        .body-sidebar .standard-sidebar-item:has(.item-anchor[aria-current="page"]),
        .body-sidebar .standard-sidebar-item:has(.item-anchor.active) {
            background: #0d9488 !important;
        }

        .body-sidebar .standard-sidebar-item.active .item-anchor,
        .body-sidebar .standard-sidebar-item.selected .item-anchor,
        .body-sidebar .standard-sidebar-item.active-sidebar .item-anchor,
        .body-sidebar .standard-sidebar-item:has(.item-anchor[aria-current="page"]) .item-anchor,
        .body-sidebar .standard-sidebar-item:has(.item-anchor.active) .item-anchor {
            background: #0d9488 !important;
            color: #ffffff !important;
        }

        .body-sidebar .standard-sidebar-item.active .sidebar-item-label,
        .body-sidebar .standard-sidebar-item.selected .sidebar-item-label,
        .body-sidebar .standard-sidebar-item.active-sidebar .sidebar-item-label {
            color: #ffffff !important;
            font-weight: 700 !important;
        }

        /* SIDEBAR ICONS */

        .body-sidebar .standard-sidebar-item svg,
        .body-sidebar .standard-sidebar-item .icon {
            color: #94a3b8 !important;
        }

        .body-sidebar .standard-sidebar-item:hover svg,
        .body-sidebar .standard-sidebar-item.active svg,
        .body-sidebar .standard-sidebar-item.selected svg {
            color: #ffffff !important;
        }

        /* SEARCH */

        .body-sidebar input,
        .body-sidebar .search-bar {
            background: #233653 !important;
            color: #ffffff !important;
            border: 1px solid #344967 !important;
            border-radius: 8px !important;
        }

        .body-sidebar input::placeholder {
            color: #a0aec0 !important;
        }

        /* SECTION LABELS */

        .body-sidebar .standard-sidebar-label,
        .body-sidebar .section-label {
            color: #7dd3c7 !important;
            font-size: 10px !important;
            font-weight: 800 !important;
            letter-spacing: 1px !important;
            text-transform: uppercase !important;
        }

        /* SCROLLBAR */

        .body-sidebar ::-webkit-scrollbar {
            width: 5px;
        }

        .body-sidebar ::-webkit-scrollbar-track {
            background: #14213d;
        }

        .body-sidebar ::-webkit-scrollbar-thumb {
            background: #344967;
            border-radius: 10px;
        }

        .body-sidebar ::-webkit-scrollbar-thumb:hover {
            background: #0d9488;
        }

        /* NOTIFICATIONS */

        .body-sidebar .badge {
            background: #0d9488 !important;
            color: #ffffff !important;
            border-radius: 20px !important;
        }

        /* USER PROFILE */

        .body-sidebar .body-sidebar-bottom {
            background: #14213d !important;
            border-top: 1px solid #263b5b !important;
            padding: 12px 8px !important;
        }

        .body-sidebar .body-sidebar-bottom .sidebar-user-button {
            background: transparent !important;
            color: #f8fafc !important;
            border-radius: 10px !important;
            padding: 10px !important;
        }

        .body-sidebar .body-sidebar-bottom .sidebar-user-button:hover {
            background: #233653 !important;
        }

        .body-sidebar .body-sidebar-bottom .avatar-name-email,
        .body-sidebar .body-sidebar-bottom .avatar-name-email * {
            color: #f8fafc !important;
        }

        .body-sidebar .body-sidebar-bottom .avatar-name-email .text-muted,
        .body-sidebar .body-sidebar-bottom .avatar-name-email .d-block.text-truncate {
            color: #aebdd0 !important;
        }

        .body-sidebar-container .avatar {
            border: 2px solid #0d9488 !important;
        }


        /* SUNRISE BRAND HEADER */

        .sidebar-header.shell-header.sunrise-shell-brand {
            display: flex !important;
            align-items: center !important;
            gap: 10px !important;
            min-height: 65px !important;
            padding: 10px 12px !important;
            background: #14213d !important;
            color: #ffffff !important;
            border-bottom: 1px solid #263b5b !important;
            text-decoration: none !important;
        }

        .sidebar-header.shell-header.sunrise-shell-brand:hover {
            background: #1b2e4d !important;
        }

        .sunrise-sidebar-brand-mark {
            width: 39px;
            height: 39px;
            min-width: 39px;
            border-radius: 11px;
            display: flex;
            align-items: center;
            justify-content: center;
            background: linear-gradient(135deg, #0d9488, #14b8a6);
            color: #ffffff;
            box-shadow: 0 4px 12px rgba(13, 148, 136, .2);
        }

        .sunrise-sidebar-brand-mark svg {
            width: 23px;
            height: 23px;
        }

        .sidebar-header.sunrise-shell-brand .title-container {
            flex: 1;
            min-width: 0;
            overflow: hidden;
            display: flex !important;
            flex-direction: column !important;
            justify-content: center !important;
            gap: 4px;
        }

        .sunrise-shell-title {
            color: #ffffff !important;
            font-size: 12px !important;
            line-height: 16px;
            letter-spacing: .7px;
            font-weight: 800 !important;
            white-space: nowrap;
        }

        .sunrise-shell-subtitle {
            color: #9fb0c5 !important;
            font-size: 9px !important;
            line-height: 12px;
            font-weight: 500 !important;
            white-space: nowrap;
        }

        /* MOBILE */

        @media (max-width: 768px) {
            .body-sidebar-container.expanded {
                box-shadow: 8px 0 25px rgba(0, 0, 0, .2) !important;
            }
        }
    `;

    document.head.appendChild(style);
}


// ============================================================
// 4. APPLY SUNRISE BRANDING TO FRAPPE SIDEBAR
// ============================================================

function sunrise_apply_sidebar_branding() {

    const header = document.querySelector(
        ".body-sidebar .sidebar-header.shell-header"
    );

    if (!header) return;

    const titleContainer = header.querySelector(".title-container");

    if (!titleContainer) return;

    // Change the original module name into Sunrise branding.
    titleContainer.innerHTML = `
        <div class="sunrise-shell-title">
            SUNRISE HOSPITAL
        </div>

        <div class="sunrise-shell-subtitle">
            Hospital Management System
        </div>
    `;

    header.classList.add("sunrise-shell-brand");

    // Create our custom hospital icon.
    if (!header.querySelector(".sunrise-sidebar-brand-mark")) {

        const logo = document.createElement("span");

        logo.className = "sunrise-sidebar-brand-mark";

        logo.innerHTML = `
            <svg
                xmlns="http://www.w3.org/2000/svg"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                stroke-width="1.8"
                stroke-linecap="round"
                stroke-linejoin="round"
            >
                <path d="M4 21V5a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v16"/>
                <path d="M2 21h20M9 21v-5h6v5"/>
                <path d="M12 6v6M9 9h6"/>
            </svg>
        `;

        header.insertBefore(logo, titleContainer);

    }

    // Replace the old Frappe app logo where it appears
    // as a separate small direct child before the title.
    const oldLogo = Array.from(header.children).find(child => {
        if (child === titleContainer) return false;
        if (child.classList.contains("sunrise-sidebar-brand-mark")) return false;

        const rect = child.getBoundingClientRect();

        return rect.width > 0 && rect.width <= 60;
    });

    if (oldLogo) {
        oldLogo.style.display = "none";
    }
}


// ============================================================
// 5. SVG ICON LIBRARY
// ============================================================

function sunrise_icon(name, size = 18) {

    const icons = {

        hospital: `
            <path d="M4 21V5a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v16"/>
            <path d="M2 21h20M9 21v-5h6v5"/>
            <path d="M12 6v6M9 9h6"/>
        `,

        calendar: `
            <rect x="3" y="5" width="18" height="16" rx="2"/>
            <path d="M16 3v4M8 3v4M3 10h18"/>
            <path d="M8 14h.01M12 14h.01M16 14h.01M8 17h.01M12 17h.01"/>
        `,

        clock: `
            <circle cx="12" cy="12" r="9"/>
            <path d="M12 7v5l3 2"/>
        `,

        user: `
            <circle cx="12" cy="8" r="4"/>
            <path d="M4 21a8 8 0 0 1 16 0"/>
        `,

        check: `
            <circle cx="12" cy="12" r="9"/>
            <path d="m8 12 3 3 5-6"/>
        `,

        users: `
            <path d="M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
            <circle cx="10" cy="7" r="4"/>
            <path d="M20 21v-2a4 4 0 0 0-3-3.87"/>
            <path d="M16 3.13a4 4 0 0 1 0 7.75"/>
        `,

        medical: `
            <circle cx="9" cy="7" r="4"/>
            <path d="M2 21a7 7 0 0 1 14 0"/>
            <path d="M19 8v6M16 11h6"/>
        `,

        card: `
            <rect x="2" y="4" width="20" height="16" rx="3"/>
            <path d="M2 10h20M6 16h4"/>
        `,

        arrow: `
            <path d="M5 12h14M13 6l6 6-6 6"/>
        `,

        alert: `
            <circle cx="12" cy="12" r="9"/>
            <path d="M12 7v6M12 16h.01"/>
        `,

        refresh: `
            <path d="M20 7v5h-5"/>
            <path d="M4 17v-5h5"/>
            <path d="M5.5 9a7 7 0 0 1 12-2L20 12"/>
            <path d="M4 12l2.5 5a7 7 0 0 0 12-2"/>
        `,

        calendarPlus: `
            <rect x="3" y="5" width="18" height="16" rx="2"/>
            <path d="M16 3v4M8 3v4M3 10h18"/>
            <path d="M12 13v5M9.5 15.5h5"/>
        `,

        userPlus: `
            <circle cx="9" cy="8" r="4"/>
            <path d="M2 21a7 7 0 0 1 14 0"/>
            <path d="M19 8v6M16 11h6"/>
        `,

        bed: `
            <path d="M3 18V6M3 16h18v4M21 18v-7a2 2 0 0 0-2-2H9v7"/>
            <path d="M3 11h6v5H3M9 9h3"/>
        `
    };

    return `
        <svg
            xmlns="http://www.w3.org/2000/svg"
            width="${size}"
            height="${size}"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
            focusable="false"
        >${icons[name] || icons.alert}</svg>
    `;
}


// ============================================================
// 6. HELPER FUNCTIONS
// ============================================================

function sunrise_escape(value) {
    return $("<div>").text(value == null ? "" : String(value)).html();
}


function sunrise_status_class(status) {
    return String(status || "")
        .replace(/[^a-zA-Z0-9]+/g, "-")
        .replace(/^-|-$/g, "");
}


function sunrise_money(value) {
    return "₹" + Number(value || 0).toLocaleString("en-IN", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    });
}


// ============================================================
// 7. LOAD DASHBOARD DATA
// ============================================================

function sunrise_load_dashboard(page) {

    $(page.main).html(`
        <div class="sunrise-loading">
            <div class="sunrise-loader"></div>
            Loading live hospital data...
        </div>
    `);

    frappe.call({

        method: "hospital_management.sunrise_hospital_management.dashboard.get_dashboard_data",

        callback(response) {

            if (!response.message) {
                sunrise_dashboard_error(
                    page,
                    "No dashboard data was returned."
                );
                return;
            }

            sunrise_render_dashboard(page, response.message);
        },

        error() {

            sunrise_dashboard_error(
                page,
                "Unable to load dashboard data. Check your access or server connection."
            );
        }

    });
}


// ============================================================
// 8. DASHBOARD ERROR MESSAGE
// ============================================================

function sunrise_dashboard_error(page, message) {

    $(page.main).html(`
        <div class="sunrise-dashboard">
            <div class="sunrise-panel">
                <div class="sunrise-empty">
                    ${sunrise_icon("alert", 24)}
                    ${sunrise_escape(message)}
                    <br><br>

                    <button class="btn btn-primary"
                        data-sunrise-action="refresh">
                        Retry
                    </button>
                </div>
            </div>
        </div>
    `);

    $(page.main).off("click.sunrise")
        .on("click.sunrise", "[data-sunrise-action='refresh']", function () {
            sunrise_load_dashboard(page);
        });

}


// ============================================================
// 9. RENDER DASHBOARD
// ============================================================

function sunrise_render_dashboard(page, data) {

    const m = data.metrics || {};
    const appointments = data.appointments || [];
    const payments = data.pending_payments || [];

    const today = frappe.datetime.str_to_user(data.today) || data.today;
    const name = sunrise_escape(data.user_full_name || "Hospital Team");


    // --------------------------------------------------------
    // APPOINTMENT TABLE
    // --------------------------------------------------------

    const appointmentRows = appointments.length

        ? appointments.map(row => `

            <tr data-appointment="${sunrise_escape(row.name)}">

                <td>
                    <strong>${sunrise_escape(row.time)}</strong>
                </td>

                <td>
                    <div class="sunrise-patient-name">
                        ${sunrise_escape(row.patient_name)}
                    </div>

                    <div class="sunrise-subtext">
                        ${sunrise_escape(row.name)}
                    </div>
                </td>

                <td>
                    ${sunrise_escape(row.doctor_name)}
                </td>

                <td>
                    <span class="sunrise-badge sunrise-status-${sunrise_status_class(row.status)}">
                        ${sunrise_escape(row.status)}
                    </span>
                </td>

            </tr>

        `).join("")

        : `

            <tr>
                <td colspan="4">
                    <div class="sunrise-empty">
                        ${sunrise_icon("calendar", 24)}
                        No appointments scheduled for today.
                    </div>
                </td>
            </tr>

        `;


    // --------------------------------------------------------
    // PAYMENT TABLE
    // --------------------------------------------------------

    const paymentRows = payments.length

        ? payments.map(row => `

            <tr>

                <td>
                    <div class="sunrise-patient-name">
                        ${sunrise_escape(row.patient_name)}
                    </div>

                    <div class="sunrise-subtext">
                        ${sunrise_escape(row.invoice || "Invoice not linked")}
                    </div>
                </td>

                <td>
                    ${sunrise_money(row.amount)}
                </td>

                <td>
                    <span class="sunrise-badge sunrise-payment-${sunrise_status_class(row.payment_status)}">
                        ${sunrise_escape(row.payment_status)}
                    </span>
                </td>

            </tr>

        `).join("")

        : `

            <tr>
                <td colspan="3">
                    <div class="sunrise-empty">
                        ${sunrise_icon("check", 24)}
                        No outstanding invoice-linked payments.
                    </div>
                </td>
            </tr>

        `;


    // --------------------------------------------------------
    // DASHBOARD HTML
    // --------------------------------------------------------

    const html = `

        <div class="sunrise-dashboard">


            <!-- WELCOME HEADER -->

            <div class="sunrise-welcome">

                <div class="sunrise-brand">

                    <div class="sunrise-brand-icon">
                        ${sunrise_icon("hospital", 26)}
                    </div>

                    <div>

                        <div class="sunrise-eyebrow">
                            SUNRISE HOSPITAL
                        </div>

                        <h2>
                            Welcome back, ${name}
                        </h2>

                        <div class="sunrise-subtitle">
                            Here's your hospital's operational overview for ${sunrise_escape(today)}.
                        </div>

                    </div>

                </div>

                <div class="sunrise-top-actions">

                    <button class="sunrise-refresh"
                        data-sunrise-action="refresh">

                        ${sunrise_icon("refresh", 15)}

                        Refresh

                    </button>

                </div>

            </div>


            <!-- KPI CARDS -->

            <div class="sunrise-kpi-grid">


                <div class="sunrise-kpi sunrise-blue">

                    <div class="sunrise-kpi-top">

                        <div class="sunrise-kpi-label">
                            Today's Appointments
                        </div>

                        <div class="sunrise-kpi-icon">
                            ${sunrise_icon("calendar")}
                        </div>

                    </div>

                    <div class="sunrise-kpi-value">
                        ${Number(m.appointments_today || 0)}
                    </div>

                    <div class="sunrise-kpi-note">
                        All appointment statuses for today
                    </div>

                </div>


                <div class="sunrise-kpi sunrise-orange">

                    <div class="sunrise-kpi-top">

                        <div class="sunrise-kpi-label">
                            Waiting for Check-in
                        </div>

                        <div class="sunrise-kpi-icon">
                            ${sunrise_icon("clock")}
                        </div>

                    </div>

                    <div class="sunrise-kpi-value">
                        ${Number(m.waiting_for_checkin || 0)}
                    </div>

                    <div class="sunrise-kpi-note">
                        Scheduled and confirmed appointments
                    </div>

                </div>


                <div class="sunrise-kpi sunrise-teal">

                    <div class="sunrise-kpi-top">

                        <div class="sunrise-kpi-label">
                            Currently Checked-in
                        </div>

                        <div class="sunrise-kpi-icon">
                            ${sunrise_icon("user")}
                        </div>

                    </div>

                    <div class="sunrise-kpi-value">
                        ${Number(m.checked_in || 0)}
                    </div>

                    <div class="sunrise-kpi-note">
                        Patients who have arrived
                    </div>

                </div>


                <div class="sunrise-kpi sunrise-green">

                    <div class="sunrise-kpi-top">

                        <div class="sunrise-kpi-label">
                            Completed Today
                        </div>

                        <div class="sunrise-kpi-icon">
                            ${sunrise_icon("check", 24)}
                        </div>

                    </div>

                    <div class="sunrise-kpi-value">
                        ${Number(m.completed_today || 0)}
                    </div>

                    <div class="sunrise-kpi-note">
                        Completed consultations today
                    </div>

                </div>


            </div>


            <!-- SECONDARY STATISTICS -->

            <div class="sunrise-secondary">

                <div class="sunrise-secondary-item">

                    <span class="sunrise-secondary-label">
                        ${sunrise_icon("users")}
                        Total Patients
                    </span>

                    <span class="sunrise-secondary-value">
                        ${Number(m.total_patients || 0)}
                    </span>

                </div>


                <div class="sunrise-secondary-item">

                    <span class="sunrise-secondary-label">
                        ${sunrise_icon("medical")}
                        Active Doctors
                    </span>

                    <span class="sunrise-secondary-value">
                        ${Number(m.active_doctors || 0)}
                    </span>

                </div>


                <div class="sunrise-secondary-item">

                    <span class="sunrise-secondary-label">
                        ${sunrise_icon("card")}
                        Pending Payments
                    </span>

                    <span class="sunrise-secondary-value">
                        ${Number(m.pending_payments || 0)}
                    </span>

                </div>

            </div>


            <!-- APPOINTMENTS AND PAYMENTS -->

            <div class="sunrise-content-grid">


                <!-- APPOINTMENT SCHEDULE -->

                <section class="sunrise-panel">

                    <div class="sunrise-panel-header">

                        <div>

                            <div class="sunrise-panel-title">
                                Today's Appointment Schedule
                            </div>

                            <div class="sunrise-panel-subtitle">
                                Upcoming and completed appointments
                            </div>

                        </div>

                        <button class="sunrise-view-all"
                            data-sunrise-action="appointments">

                            View all

                            ${sunrise_icon("arrow", 14)}

                        </button>

                    </div>


                    <div class="sunrise-table-wrap">

                        <table class="sunrise-table">

                            <thead>

                                <tr>
                                    <th>Time</th>
                                    <th>Patient</th>
                                    <th>Doctor</th>
                                    <th>Status</th>
                                </tr>

                            </thead>

                            <tbody>
                                ${appointmentRows}
                            </tbody>

                        </table>

                    </div>

                </section>


                <!-- OUTSTANDING PAYMENTS -->

                <section class="sunrise-panel">

                    <div class="sunrise-panel-header">

                        <div>

                            <div class="sunrise-panel-title">
                                Outstanding Payments
                            </div>

                            <div class="sunrise-panel-subtitle">
                                Unpaid and partially paid invoices
                            </div>

                        </div>

                        <button class="sunrise-view-all"
                            data-sunrise-action="payments">

                            View all

                            ${sunrise_icon("arrow", 14)}

                        </button>

                    </div>


                    <div class="sunrise-table-wrap">

                        <table class="sunrise-table">

                            <thead>

                                <tr>
                                    <th>Patient / Invoice</th>
                                    <th>Outstanding</th>
                                    <th>Status</th>
                                </tr>

                            </thead>

                            <tbody>
                                ${paymentRows}
                            </tbody>

                        </table>

                    </div>

                </section>


            </div>


            <!-- QUICK ACTIONS -->

            <section class="sunrise-quick-section">

                <div class="sunrise-quick-title">
                    Quick Actions
                </div>


                <div class="sunrise-quick-grid">


                    <button class="sunrise-quick-action"
                        data-sunrise-action="new-appointment">

                        <span class="sunrise-quick-icon">
                            ${sunrise_icon("calendarPlus")}
                        </span>

                        <strong>
                            New Appointment
                        </strong>

                        <span>
                            Schedule a patient consultation
                        </span>

                    </button>


                    <button class="sunrise-quick-action"
                        data-sunrise-action="new-patient">

                        <span class="sunrise-quick-icon">
                            ${sunrise_icon("userPlus")}
                        </span>

                        <strong>
                            Register Patient
                        </strong>

                        <span>
                            Add a new patient record
                        </span>

                    </button>


                    <button class="sunrise-quick-action"
                        data-sunrise-action="new-admission">

                        <span class="sunrise-quick-icon">
                            ${sunrise_icon("bed")}
                        </span>

                        <strong>
                            New Admission
                        </strong>

                        <span>
                            Start a patient admission
                        </span>

                    </button>


                    <button class="sunrise-quick-action"
                        data-sunrise-action="payments">

                        <span class="sunrise-quick-icon">
                            ${sunrise_icon("card")}
                        </span>

                        <strong>
                            Payment Entries
                        </strong>

                        <span>
                            Review hospital payments
                        </span>

                    </button>


                </div>

            </section>


            <!-- FOOTER -->

            <div class="sunrise-footer">
                Sunrise Hospital Management System · Live operational data
            </div>


        </div>

    `;


    // Insert dashboard HTML.
    $(page.main).html(html);

    const $main = $(page.main);


    // --------------------------------------------------------
    // QUICK ACTION EVENTS
    // --------------------------------------------------------

    $main.off("click.sunrise")
        .on("click.sunrise", "[data-sunrise-action]", function () {

            const action = $(this).attr("data-sunrise-action");


            if (action === "refresh") {

                sunrise_load_dashboard(page);

            } else if (action === "appointments") {

                frappe.set_route("List", "Doctor Appointment");

            } else if (action === "payments") {

                frappe.set_route("List", "Payment Entry");

            } else if (action === "new-appointment") {

                frappe.new_doc("Doctor Appointment");

            } else if (action === "new-patient") {

                frappe.new_doc("Patient");

            } else if (action === "new-admission") {

                frappe.new_doc("Patient Admission");

            }

        });


    // --------------------------------------------------------
    // OPEN APPOINTMENT WHEN TABLE ROW IS CLICKED
    // --------------------------------------------------------

    $main.off("click.sunrise-appointment")
        .on("click.sunrise-appointment", "tr[data-appointment]", function () {

            const appointment = $(this).attr("data-appointment");

            if (appointment) {

                frappe.set_route(
                    "Form",
                    "Doctor Appointment",
                    appointment
                );

            }

        });

}