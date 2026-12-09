
"use strict";

document.addEventListener("DOMContentLoaded", function () {

    const records = JSON.parse(
        document.getElementById("deliveryRecordsData").textContent
    );
    const materials = JSON.parse(
        document.getElementById("deliveryMaterialsData").textContent
    );

    const newModal = document.getElementById("newDeliveryModal");
    const viewModal = document.getElementById("viewDeliveryModal");
    const rows = document.getElementById("deliveryItemRows");

    function openModal(modal) {
        if (!modal) return;
        modal.hidden = false;
        document.body.style.overflow = "hidden";
    }

    function closeModals() {
        document.querySelectorAll(".delivery-overlay")
            .forEach(modal => modal.hidden = true);
        document.body.style.overflow = "";
    }

    document.querySelectorAll("[data-close-delivery]")
        .forEach(button => {
            button.addEventListener("click", closeModals);
        });

    document.querySelectorAll(".delivery-overlay")
        .forEach(modal => {
            modal.addEventListener("click", event => {
                if (event.target === modal) closeModals();
            });
        });

    document.addEventListener("keydown", event => {
        if (event.key === "Escape") closeModals();
    });

    function addItemRow() {
        if (!rows || !materials.length) return;

        if (rows.children.length >= 100) {
            alert("Maximum 100 materials per delivery.");
            return;
        }

        const row = document.createElement("div");
        row.className = "delivery-item-row";

        const materialLabel = document.createElement("label");
        materialLabel.textContent = "Material";

        const select = document.createElement("select");
        select.name = "material_id[]";
        select.required = true;

        materials.forEach(material => {
            const option = document.createElement("option");
            option.value = material.material_id;
            option.textContent =
                material.material_name + " (" + material.unit + ")";
            select.appendChild(option);
        });
        materialLabel.appendChild(select);

        const qtyLabel = document.createElement("label");
        qtyLabel.textContent = "Quantity";

        const quantity = document.createElement("input");
        quantity.type = "number";
        quantity.name = "quantity[]";
        quantity.min = "0.001";
        quantity.step = "0.001";
        quantity.required = true;
        qtyLabel.appendChild(quantity);

        const costLabel = document.createElement("label");
        costLabel.textContent = "Unit Cost (₱)";

        const cost = document.createElement("input");
        cost.type = "number";
        cost.name = "unit_cost[]";
        cost.min = "0";
        cost.step = "0.01";
        cost.placeholder = "Optional";
        costLabel.appendChild(cost);

        const note = document.createElement("input");
        note.type = "hidden";
        note.name = "item_notes[]";
        note.value = "";

        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "delivery-danger";
        remove.textContent = "Remove";
        remove.addEventListener("click", () => row.remove());

        row.append(materialLabel, qtyLabel, costLabel, note, remove);
        rows.appendChild(row);
    }

    const newButton = document.getElementById("newDeliveryBtn");
    if (newButton) {
        newButton.addEventListener("click", () => {
            if (!materials.length) {
                alert("Register an active raw material first.");
                return;
            }

            const form = newModal.querySelector("form");
            form.reset();
            rows.replaceChildren();
            addItemRow();
            openModal(newModal);
        });
    }

    const addButton = document.getElementById("addDeliveryItem");
    if (addButton) {
        addButton.addEventListener("click", addItemRow);
    }

    if (newModal) {
        const form = newModal.querySelector("form");

        form.addEventListener("submit", event => {
            const selected = Array.from(
                form.querySelectorAll("[name='material_id[]']")
            ).map(input => input.value);

            if (!selected.length) {
                event.preventDefault();
                alert("Add at least one material.");
                return;
            }

            if (new Set(selected).size !== selected.length) {
                event.preventDefault();
                alert("Each material can only appear once.");
            }
        });
    }

    function line(container, label, value) {
        const div = document.createElement("div");
        div.className = "delivery-detail-line";

        const strong = document.createElement("strong");
        strong.textContent = label + ": ";

        div.append(strong, document.createTextNode(value || "—"));
        container.appendChild(div);
    }

    function showDetails(record) {
        const container = document.getElementById("deliveryDetails");
        container.replaceChildren();

        line(container, "Delivery Number", record.delivery_number);
        line(container, "Supplier", record.supplier_name);
        line(container, "Date", record.delivery_date);
        line(container, "Reference", record.reference_number);
        line(container, "Status", record.status);
        line(container, "Notes", record.notes);

        const table = document.createElement("table");
        table.className = "delivery-detail-table";

        const head = document.createElement("thead");
        const headRow = document.createElement("tr");

        ["Material", "Quantity", "Unit Cost"].forEach(title => {
            const th = document.createElement("th");
            th.textContent = title;
            headRow.appendChild(th);
        });
        head.appendChild(headRow);
        table.appendChild(head);

        const body = document.createElement("tbody");

        record.items.forEach(item => {
            const tr = document.createElement("tr");

            [
                item.material_name,
                Number(item.quantity_received).toFixed(3) +
                    " " + item.unit,
                item.unit_cost === null
                    ? "—"
                    : "₱" + Number(item.unit_cost).toFixed(2)
            ].forEach(value => {
                const td = document.createElement("td");
                td.textContent = value;
                tr.appendChild(td);
            });

            body.appendChild(tr);
        });

        table.appendChild(body);
        container.appendChild(table);
        openModal(viewModal);
    }

    document.querySelectorAll(".view-delivery")
        .forEach(button => {
            button.addEventListener("click", () => {
                const record = records.find(
                    item => String(item.delivery_id) === button.dataset.id
                );
                if (record) showDetails(record);
            });
        });
});
