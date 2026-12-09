
"use strict";

/* =========================================
   FINISHED LOTS PAGE
   ========================================= */

document.addEventListener("DOMContentLoaded", function () {

    const lots = JSON.parse(
        document.getElementById("lotData").textContent
    );

    // ---------- Dialog helpers ----------

    function openModal(modal) {
        if (!modal) return;
        modal.hidden = false;
        document.body.style.overflow = "hidden";
    }

    function closeModals() {
        document.querySelectorAll(".production-overlay")
            .forEach(modal => { modal.hidden = true; });
        document.body.style.overflow = "";
    }

    document.querySelectorAll("[data-close-production]")
        .forEach(button => button.addEventListener("click", closeModals));

    document.querySelectorAll(".production-overlay")
        .forEach(modal => modal.addEventListener("click", event => {
            if (event.target === modal) closeModals();
        }));

    document.addEventListener("keydown", event => {
        if (event.key === "Escape") closeModals();
    });

    // ---------- New lot dialog ----------

    const lotModal = document.getElementById("lotModal");
    const openLot = document.getElementById("openLotModal");
    const productSelect = document.getElementById("lotProduct");
    const selectAll = document.getElementById("lotSelectAll");
    const quantityInput = document.getElementById("lotQuantity");
    const unitLabel = document.getElementById("lotUnitLabel");
    const submitButton = document.getElementById("lotSubmit");
    const boxes = Array.from(
        document.querySelectorAll("input[name='batch_ids']")
    );

    // Tracks whether the quantity still holds our suggested value,
    // so we never overwrite a number the operator typed.
    let quantityIsSuggested = true;

    function selectedUnit() {
        if (!productSelect) return "";
        const option = productSelect.options[productSelect.selectedIndex];
        return option ? option.dataset.unit : "";
    }

    function updateLotSummary() {
        const chosen = boxes.filter(box => box.checked);
        const totalKg = chosen.reduce(
            (sum, box) => sum + Number(box.dataset.kg), 0
        );

        document.getElementById("lotSelectedCount").textContent = chosen.length;
        document.getElementById("lotSelectedKg").textContent =
            totalKg.toFixed(3) + " kg";

        const unit = selectedUnit();
        unitLabel.textContent = unit ? "(" + unit + ")" : "";

        if (unit === "kg" && quantityIsSuggested) {
            quantityInput.value = chosen.length ? totalKg.toFixed(3) : "";
        }

        if (selectAll) {
            selectAll.checked = chosen.length === boxes.length && boxes.length > 0;
            selectAll.indeterminate =
                chosen.length > 0 && chosen.length < boxes.length;
        }

        submitButton.disabled =
            chosen.length === 0 || !(Number(quantityInput.value) > 0);
    }

    if (openLot && lotModal) {
        openLot.addEventListener("click", () => {
            openModal(lotModal);
            updateLotSummary();
        });

        boxes.forEach(box => box.addEventListener("change", updateLotSummary));

        selectAll.addEventListener("change", () => {
            boxes.forEach(box => { box.checked = selectAll.checked; });
            updateLotSummary();
        });

        productSelect.addEventListener("change", () => {
            quantityIsSuggested = true;
            if (selectedUnit() !== "kg") quantityInput.value = "";
            updateLotSummary();
        });

        quantityInput.addEventListener("input", () => {
            quantityIsSuggested = quantityInput.value === "";
            updateLotSummary();
        });

        document.getElementById("lotForm").addEventListener("submit", event => {
            const count = boxes.filter(box => box.checked).length;
            const message =
                "Record this lot with " + count + " batch" +
                (count === 1 ? "" : "es") + " and a quantity of " +
                quantityInput.value + " " + selectedUnit() + "?";

            if (!confirm(message)) event.preventDefault();
        });
    }

    // ---------- View lot dialog ----------

    const viewModal = document.getElementById("viewLotModal");
    const viewBody = document.getElementById("viewLotBody");
    const cancelForm = document.getElementById("cancelLotForm");

    function addRow(table, label, value) {
        const row = document.createElement("tr");
        const th = document.createElement("th");
        const td = document.createElement("td");
        th.textContent = label;
        td.textContent = value;
        row.append(th, td);
        table.appendChild(row);
    }

    function formatQty(value) {
        const number = Number(value);
        return Number.isInteger(number) ? String(number) : number.toFixed(3);
    }

    function showLot(lot) {
        document.getElementById("viewLotTitle").textContent = lot.lot_code;
        viewBody.replaceChildren();

        const details = document.createElement("table");
        details.className = "lot-details";
        addRow(details, "Product", lot.product_name + " (" + lot.product_code + ")");
        addRow(details, "Production date", lot.production_date);
        addRow(details, "Quantity produced", formatQty(lot.quantity_produced) + " " + lot.unit);
        addRow(details, "Packed weight", Number(lot.packed_kg).toFixed(3) + " kg");
        addRow(details, "Status", lot.status);
        addRow(details, "Recorded by", lot.recorded_by_name || "—");
        viewBody.appendChild(details);

        const heading = document.createElement("h3");
        heading.className = "lot-subheading";
        heading.textContent = "Batches in this lot";
        viewBody.appendChild(heading);

        const table = document.createElement("table");
        table.className = "production-batch-table";
        const thead = document.createElement("thead");
        const headRow = document.createElement("tr");
        ["Batch Code", "Sorting Cycle", "Packed Output"].forEach(title => {
            const th = document.createElement("th");
            th.textContent = title;
            headRow.appendChild(th);
        });
        thead.appendChild(headRow);
        table.appendChild(thead);

        const tbody = document.createElement("tbody");
        lot.batches.forEach(batch => {
            const row = document.createElement("tr");
            [batch.batch_code, batch.cycle_code,
             Number(batch.contributed_quantity).toFixed(3) + " kg"]
                .forEach(value => {
                    const td = document.createElement("td");
                    td.textContent = value;
                    row.appendChild(td);
                });
            tbody.appendChild(row);
        });
        table.appendChild(tbody);
        viewBody.appendChild(table);

        if (lot.notes) {
            const notes = document.createElement("div");
            notes.className = "lot-notes";
            lot.notes.split("\n").filter(Boolean).forEach(line => {
                const p = document.createElement("p");
                p.textContent = line;
                notes.appendChild(p);
            });
            viewBody.appendChild(notes);
        }

        if (cancelForm) {
            cancelForm.hidden = lot.status === "CANCELLED";
            cancelForm.reset();
            cancelForm.action = cancelForm.dataset.actionTemplate
                .replace(/\/0\/cancel$/, "/" + lot.lot_id + "/cancel");
        }

        openModal(viewModal);
    }

    document.querySelectorAll(".view-lot").forEach(button => {
        button.addEventListener("click", () => {
            const lot = lots.find(item => String(item.lot_id) === button.dataset.id);
            if (lot) showLot(lot);
        });
    });

    if (cancelForm) {
        cancelForm.addEventListener("submit", event => {
            if (!confirm("Cancel this lot? Its batches will become available for a new lot.")) {
                event.preventDefault();
            }
        });
    }

    // ---------- Show / hide cancelled lots ----------

    const toggleCancelled = document.getElementById("toggleCancelledLots");

    if (toggleCancelled) {
        let showing = false;

        toggleCancelled.addEventListener("click", () => {
            showing = !showing;
            document.querySelectorAll(".is-cancelled-lot")
                .forEach(row => { row.hidden = !showing; });

            const allCancelled = document.querySelector(".lot-all-cancelled");
            if (allCancelled) allCancelled.hidden = showing;

            toggleCancelled.textContent = showing ? "Hide cancelled" : "Show cancelled";
        });
    }
});
