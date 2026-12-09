
"use strict";

document.addEventListener("DOMContentLoaded", function () {

    const cycles = JSON.parse(
        document.getElementById("productionCycleData").textContent
    );

    const settings = JSON.parse(
        document.getElementById("productionSettings").textContent
    );

    const available = Number(settings.available);
    const batchWeight = Number(settings.weight);

    const cycleModal = document.getElementById("cycleModal");
    const viewModal = document.getElementById("viewCycleModal");
    const countInput = document.getElementById("batchCount");
    const requiredDisplay = document.getElementById("requiredWeight");
    const submitButton = document.getElementById("submitCycle");

    function openModal(modal) {
        if (!modal) return;

        modal.hidden = false;
        document.body.style.overflow = "hidden";
    }

    function closeModals() {
        document.querySelectorAll(".production-overlay")
            .forEach(modal => modal.hidden = true);

        document.body.style.overflow = "";
    }

    document.querySelectorAll("[data-close-production]")
        .forEach(button => {
            button.addEventListener("click", closeModals);
        });

    document.querySelectorAll(".production-overlay")
        .forEach(modal => {
            modal.addEventListener("click", event => {
                if (event.target === modal) closeModals();
            });
        });

    document.addEventListener("keydown", event => {
        if (event.key === "Escape") closeModals();
    });

    function updateCalculation() {
        if (!countInput) return;

        const count = Number(countInput.value);
        const required = count * batchWeight;

        requiredDisplay.textContent =
            required.toFixed(3) + " kg";

        const valid =
            Number.isInteger(count) &&
            count >= 1 &&
            count <= 24 &&
            required <= available;

        submitButton.disabled = !valid;
        submitButton.title = valid
            ? ""
            : "Check batch count and available cacao inventory.";
    }

    const openButton = document.getElementById("openCycleModal");

    if (openButton) {
        openButton.addEventListener("click", () => {
            updateCalculation();
            openModal(cycleModal);
        });
    }

    if (countInput) {
        countInput.addEventListener("input", updateCalculation);
        updateCalculation();
    }

    function addCell(row, value) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.appendChild(cell);
    }

    function showCycle(cycle) {
        const container = document.getElementById("cycleDetails");
        container.replaceChildren();

        const heading = document.createElement("h3");
        heading.textContent = cycle.cycle_code;
        container.appendChild(heading);

        const summary = document.createElement("p");
        summary.textContent =
            cycle.total_batches + " batches • " +
            Number(cycle.planned_weight_kg).toFixed(3) +
            " kg planned • " + cycle.status;
        container.appendChild(summary);

        const table = document.createElement("table");
        table.className = "production-batch-table";

        const thead = document.createElement("thead");
        const headerRow = document.createElement("tr");

        ["Batch Code", "Weight", "Stage", "Status", ""].forEach(
            title => {
                const th = document.createElement("th");
                th.textContent = title;
                headerRow.appendChild(th);
            }
        );

        thead.appendChild(headerRow);
        table.appendChild(thead);

        const tbody = document.createElement("tbody");

        cycle.batches.forEach(batch => {
            const row = document.createElement("tr");

            addCell(row, batch.batch_code);
            addCell(
                row,
                Number(batch.initial_weight_kg).toFixed(3) + " kg"
            );
            addCell(row, batch.current_stage);
            addCell(row, batch.is_waiting ? "WAITING" : batch.status);

            // Link to the batch's stage tracking page
            // (waiting batches are not open yet).
            const linkCell = document.createElement("td");
            if (!batch.is_waiting) {
                const link = document.createElement("a");
                link.href = settings.batchUrl.replace(
                    /\/0$/, "/" + batch.batch_id
                );
                link.textContent = "Open";
                linkCell.appendChild(link);
            }
            row.appendChild(linkCell);

            tbody.appendChild(row);
        });

        table.appendChild(tbody);
        container.appendChild(table);

        openModal(viewModal);
    }

    document.querySelectorAll(".view-cycle")
        .forEach(button => {
            button.addEventListener("click", () => {
                const cycle = cycles.find(
                    item => String(item.cycle_id) === button.dataset.id
                );

                if (cycle) showCycle(cycle);
            });
        });

    // ========================================
    // CANCEL SORTING CYCLE
    // ========================================

    const cancelModal = document.getElementById("cancelCycleModal");
    const cancelForm = document.getElementById("cancelCycleForm");

    document.querySelectorAll(".cancel-cycle")
        .forEach(button => {
            button.addEventListener("click", () => {
                if (!cancelForm) return;

                cancelForm.action = cancelForm.dataset.actionTemplate
                    .replace(/\/0\/cancel$/, "/" + button.dataset.id + "/cancel");

                document.getElementById("cancelCycleCode")
                    .textContent = button.dataset.code;
                document.getElementById("cancelCycleWeight")
                    .textContent = button.dataset.weight + " kg";

                cancelForm.reset();
                openModal(cancelModal);
            });
        });

    // ========================================
    // PRODUCTION BATCHES: SEARCH AND FILTER
    // ========================================

    const batchRows = Array.from(document.querySelectorAll(".batch-row"));
    const batchSearch = document.getElementById("batchSearch");
    const filterButtons = document.querySelectorAll(".batch-filter");
    const noMatchRow = document.getElementById("batchNoMatch");
    const moreBar = document.getElementById("batchMoreBar");
    const moreButton = document.getElementById("batchShowMore");
    const showingText = document.getElementById("batchShowing");

    const PAGE_SIZE = 10;
    const ACTIVE_STATUSES = ["PENDING", "IN_PROGRESS"];

    // Default view: only batches still in production.
    let activeStatus = "ACTIVE";
    let limit = PAGE_SIZE;

    function statusMatches(status) {
        if (activeStatus === "ALL") return true;
        if (activeStatus === "ACTIVE") return ACTIVE_STATUSES.includes(status);
        return status === activeStatus;
    }

    function applyBatchFilter() {
        const term = batchSearch
            ? batchSearch.value.trim().toLowerCase()
            : "";

        const matches = batchRows.filter(row =>
            statusMatches(row.dataset.status) &&
            (!term || row.dataset.search.includes(term))
        );

        batchRows.forEach(row => { row.hidden = true; });
        matches.slice(0, limit).forEach(row => { row.hidden = false; });

        if (noMatchRow) noMatchRow.hidden = matches.length !== 0;

        // "Show more" only when some matches are still hidden.
        if (moreBar) {
            const shown = Math.min(limit, matches.length);
            moreBar.hidden = matches.length <= limit;
            showingText.textContent =
                "Showing " + shown + " of " + matches.length;
            moreButton.textContent =
                "Show " + Math.min(PAGE_SIZE, matches.length - shown) + " more";
        }
    }

    filterButtons.forEach(button => {
        button.addEventListener("click", () => {
            activeStatus = button.dataset.status;
            limit = PAGE_SIZE;

            filterButtons.forEach(other => {
                other.classList.toggle(
                    "is-active", other === button
                );
            });

            applyBatchFilter();
        });
    });

    if (batchSearch) {
        batchSearch.addEventListener("input", () => {
            limit = PAGE_SIZE;
            applyBatchFilter();
        });
    }

    if (moreButton) {
        moreButton.addEventListener("click", () => {
            limit += PAGE_SIZE;
            applyBatchFilter();
        });
    }

    applyBatchFilter();

    // ========================================
    // SORTING CYCLES: SHOW / HIDE CANCELLED
    // ========================================

    const toggleCancelled = document.getElementById("toggleCancelledCycles");

    if (toggleCancelled) {
        let showing = false;

        toggleCancelled.addEventListener("click", () => {
            showing = !showing;

            document.querySelectorAll(".is-cancelled-cycle")
                .forEach(row => { row.hidden = !showing; });

            const allCancelledRow =
                document.querySelector(".cycle-all-cancelled");
            if (allCancelledRow) allCancelledRow.hidden = showing;

            toggleCancelled.textContent =
                showing ? "Hide cancelled" : "Show cancelled";
        });
    }

});
