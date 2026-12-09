
"use strict";

/* =========================================
   SABROSO SHARED JAVASCRIPT
   ========================================= */

window.SaBroso = {

    openModal: function (modal) {
        if (!modal) return;

        modal.hidden = false;
        document.body.classList.add("modal-open");

        const firstInput = modal.querySelector(
            "input:not([type='hidden']), select, textarea, button"
        );

        if (firstInput) {
            firstInput.focus();
        }
    },

    closeModal: function (modal) {
        if (!modal) return;

        modal.hidden = true;

        const visibleModal = document.querySelector(
            ".modal-overlay:not([hidden])"
        );

        if (!visibleModal) {
            document.body.classList.remove("modal-open");
        }
    },

    closeAllModals: function () {
        document.querySelectorAll(
            ".modal-overlay"
        ).forEach(function (modal) {
            modal.hidden = true;
        });

        document.body.classList.remove("modal-open");
    },

    formatQuantity: function (value) {
        const number = Number(value);

        if (!Number.isFinite(number)) {
            return "0.000";
        }

        return number.toFixed(3);
    }
};

/* =========================================
   RESPONSIVE TABLES
   On phones, tables are shown as cards (see responsive.css).
   Each cell gets a data-label with its column heading.
   ========================================= */

window.SaBroso.labelTables = function (root) {
    (root || document).querySelectorAll("table").forEach(function (table) {
        const headers = Array.from(
            table.querySelectorAll("thead th")
        ).map(function (th) {
            return th.textContent.trim();
        });

        if (!headers.length) return;

        table.classList.add("rt");

        table.querySelectorAll("tbody tr").forEach(function (row) {
            let column = 0;

            Array.from(row.children).forEach(function (cell) {
                if (!cell.hasAttribute("data-label") && !cell.hasAttribute("colspan")) {
                    cell.setAttribute("data-label", headers[column] || "");

                    // Cells with several text parts (e.g. name + description)
                    // get one wrapper so the parts stack on phones.
                    // Cells with buttons/links keep their own layout.
                    const parts = Array.from(cell.childNodes).filter(function (node) {
                        return node.nodeType === 1 ||
                            (node.nodeType === 3 && node.textContent.trim());
                    });

                    if (
                        parts.length > 1 &&
                        !cell.querySelector("button, a, form, input, select")
                    ) {
                        const wrapper = document.createElement("div");
                        wrapper.className = "rt-value";
                        while (cell.firstChild) {
                            wrapper.appendChild(cell.firstChild);
                        }
                        cell.appendChild(wrapper);
                    }
                }
                column += cell.colSpan || 1;
            });
        });
    });
};

document.addEventListener("DOMContentLoaded", function () {
    window.SaBroso.labelTables();

    // Tables built later by JavaScript (e.g. the "View Batches" popup).
    let pending = false;

    new MutationObserver(function () {
        if (pending) return;
        pending = true;

        requestAnimationFrame(function () {
            pending = false;
            window.SaBroso.labelTables();
        });
    }).observe(document.body, { childList: true, subtree: true });
});
