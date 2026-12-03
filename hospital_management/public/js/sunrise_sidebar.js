
(function () {
    "use strict";

    const STYLE_ID = "sunrise-global-sidebar-styles";

    function installStyles() {
        if (document.getElementById(STYLE_ID)) return;

        const css = `
            /* GLOBAL SUNRISE HOSPITAL SIDEBAR */

            .body-sidebar-container,
            .body-sidebar-container.expanded,
            .body-sidebar,
            .layout-side-section,
            .desk-sidebar {
                background: #10213d !important;
                color: #e5edf7 !important;
            }

            .body-sidebar-container {
                border-right: 1px solid #263c58 !important;
            }

            .sidebar-header.shell-header,
            .sidebar-header {
                background: #10213d !important;
                border-bottom: 1px solid #263c58 !important;
                min-height: 72px;
            }

            .sidebar-header .title-container {
                padding: 12px !important;
                color: #fff !important;
            }

            .sunrise-global-brand {
                display: flex;
                align-items: center;
                gap: 11px;
                padding: 7px 3px;
                color: #fff;
            }

            .sunrise-global-logo {
                width: 39px;
                height: 39px;
                min-width: 39px;
                display: flex;
                align-items: center;
                justify-content: center;
                border-radius: 11px;
                background: #0f9c91;
                color: #fff;
                font-size: 21px;
                font-weight: 800;
            }

            
            /* SUNRISE LOGO HEADER FIX */

            /* Keep the existing hospital icon; remove duplicate S+ logo */
            .sunrise-global-logo {
                display: none !important;
            }

            .sunrise-global-brand {
                gap: 0 !important;
                padding-left: 3px !important;
                width: 100%;
                min-width: 0;
            }

            .sidebar-header .title-container {
                flex: 1 1 auto !important;
                min-width: 0 !important;
                width: auto !important;
            }

            .sunrise-global-brand-text {
                flex: 1 1 auto;
                min-width: 0;
                overflow: visible !important;
            }

            .sunrise-global-brand-text strong {
                font-size: 10px !important;
                letter-spacing: .4px !important;
                white-space: nowrap !important;
                overflow: visible !important;
            }

            .sunrise-global-brand-text small {
                font-size: 8px !important;
                white-space: nowrap !important;
            }

.sunrise-global-brand-text {
                display: flex;
                flex-direction: column;
                gap: 4px;
                min-width: 0;
            }

            .sunrise-global-brand-text strong {
                color: #fff;
                font-size: 12px;
                font-weight: 800;
                letter-spacing: .6px;
                white-space: nowrap;
            }

            .sunrise-global-brand-text small {
                color: #a9bfd5;
                font-size: 9px;
                white-space: nowrap;
            }

            /* Sidebar search and notification */

            .body-sidebar-container input,
            .body-sidebar input,
            .body-sidebar-container .form-control {
                background: #192d4c !important;
                border-color: #304765 !important;
                color: #fff !important;
                border-radius: 8px !important;
            }

            .body-sidebar-container input::placeholder {
                color: #a7b8ca !important;
            }

            /* Navigation labels */

            .body-sidebar-container .sidebar-item-container,
            .body-sidebar-container .sidebar-item,
            .body-sidebar-container .standard-sidebar-item,
            .body-sidebar .sidebar-item-container,
            .body-sidebar .standard-sidebar-item {
                color: #c3d0df !important;
                border-radius: 8px !important;
                transition: background .18s ease, color .18s ease;
            }

            .body-sidebar-container .sidebar-item-container:hover,
            .body-sidebar-container .standard-sidebar-item:hover,
            .body-sidebar .sidebar-item-container:hover,
            .body-sidebar .standard-sidebar-item:hover {
                background: #203b5d !important;
                color: #fff !important;
            }

            /* Selected navigation item */

            .body-sidebar-container .sidebar-item-container.selected,
            .body-sidebar-container .sidebar-item-container.active,
            .body-sidebar-container .standard-sidebar-item.selected,
            .body-sidebar-container .standard-sidebar-item.active,
            .body-sidebar .sidebar-item-container.selected,
            .body-sidebar .standard-sidebar-item.selected {
                background: #0e948a !important;
                color: #fff !important;
                box-shadow: 0 3px 10px rgba(0, 0, 0, .13);
            }

            /* Sidebar section headings */

            .body-sidebar-container .sidebar-section .section-title,
            .body-sidebar-container .sidebar-item-container .section-title,
            .body-sidebar .sidebar-section .section-title {
                color: #91a9c2 !important;
                font-size: 10px !important;
                font-weight: 800 !important;
                letter-spacing: 1px;
                text-transform: uppercase;
            }

            /* Navigation text and icons */

            .body-sidebar-container .sidebar-item-label,
            .body-sidebar-container .item-anchor,
            .body-sidebar-container .sidebar-item-container a,
            .body-sidebar-container .standard-sidebar-item a,
            .body-sidebar .sidebar-item-label {
                color: inherit !important;
            }

            .body-sidebar-container svg,
            .body-sidebar svg {
                color: #a9bfd5;
            }

            /* User profile area */

            .body-sidebar-container .sidebar-footer,
            .body-sidebar-container .user-profile,
            .body-sidebar .sidebar-footer {
                background: #0c1b33 !important;
                border-top: 1px solid #263c58 !important;
                color: #fff !important;
            }

            /* Prevent default white backgrounds on nested sections */

            .body-sidebar-container .sidebar-menu,
            .body-sidebar-container .sidebar-items,
            .body-sidebar .sidebar-menu {
                background: transparent !important;
            }

            /* Scrollbar */

            .body-sidebar-container::-webkit-scrollbar,
            .body-sidebar::-webkit-scrollbar {
                width: 5px;
            }

            .body-sidebar-container::-webkit-scrollbar-thumb,
            .body-sidebar::-webkit-scrollbar-thumb {
                background: #38516e;
                border-radius: 10px;
            }

            @media(max-width: 700px) {
                .sunrise-global-brand-text strong {
                    font-size: 11px;
                }
            }
        `;

        const style = document.createElement("style");
        style.id = STYLE_ID;
        style.textContent = css;
        document.head.appendChild(style);
    }

    function applyBranding() {
        const titleContainer = document.querySelector(
            ".sidebar-header.shell-header .title-container, " +
            ".sidebar-header .title-container"
        );

        if (!titleContainer) return;

        if (titleContainer.querySelector(".sunrise-global-brand")) {
            return;
        }

        titleContainer.innerHTML = `
            <div class="sunrise-global-brand">
                <div class="sunrise-global-logo">S+</div>
                <div class="sunrise-global-brand-text">
                    <strong>SUNRISE HOSPITAL</strong>
                    <small>Hospital Management System</small>
                </div>
            </div>
        `;
    }

    function applySidebar() {
        installStyles();
        applyBranding();
    }

    function start() {
        applySidebar();

        // Sidebar may be rendered again during Desk navigation.
        if (!window.sunriseGlobalSidebarObserver) {
            let timer;

            window.sunriseGlobalSidebarObserver =
                new MutationObserver(function () {
                    clearTimeout(timer);

                    timer = setTimeout(
                        applySidebar,
                        120
                    );
                });

            window.sunriseGlobalSidebarObserver.observe(
                document.body,
                {
                    childList: true,
                    subtree: true
                }
            );
        }

        // Handle delayed sidebar rendering.
        setTimeout(applySidebar, 400);
        setTimeout(applySidebar, 1200);
    }

    if (document.readyState === "loading") {
        document.addEventListener(
            "DOMContentLoaded",
            start,
            { once: true }
        );
    } else {
        start();
    }
})();
