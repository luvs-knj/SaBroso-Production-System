
"use strict";

/* =========================================
   SABROSO RAW MATERIALS JAVASCRIPT
   ========================================= */

document.addEventListener("DOMContentLoaded", function () {

    const dataElement = document.getElementById("materialsData");

    let materials = [];

    if (dataElement) {
        try {
            materials = JSON.parse(dataElement.textContent);
        } catch (error) {
            console.error("Unable to load material data:", error);
        }
    }

    const materialMap = {};

    materials.forEach(function (material) {
        materialMap[String(material.material_id)] = material;
    });

    function getMaterial(id) {
        return materialMap[String(id)];
    }

    function openModal(id) {
        const modal = document.getElementById(id);

        if (modal) {
            window.SaBroso.openModal(modal);
        }
    }

    function closeModals() {
        window.SaBroso.closeAllModals();
    }

    /* =====================================
       ADD MATERIAL
       ===================================== */

    const addButton = document.getElementById(
        "openMaterialModal"
    );

    if (addButton) {
        addButton.addEventListener("click", function () {
            openModal("materialModal");
        });
    }

    /* =====================================
       VIEW MATERIAL
       ===================================== */

    function showView(material) {
        document.getElementById("viewCode").textContent =
            material.material_code;

        document.getElementById("viewName").textContent =
            material.material_name;

        document.getElementById("viewDescription").textContent =
            material.description || "No description provided";

        document.getElementById("viewUnit").textContent =
            material.unit;

        document.getElementById("viewMinimum").textContent =
            window.SaBroso.formatQuantity(
                material.minimum_stock
            );

        document.getElementById("viewStatus").textContent =
            material.status === "ACTIVE"
                ? "Active"
                : "Inactive";

        openModal("viewModal");
    }

    document.querySelectorAll(".view-btn").forEach(
        function (button) {
            button.addEventListener("click", function () {
                const material = getMaterial(button.dataset.id);

                if (material) {
                    showView(material);
                }
            });
        }
    );

    /* =====================================
       EDIT MATERIAL
       ===================================== */

    function showEdit(material) {
        const form = document.getElementById("editForm");

        if (!form) return;

        form.action =
            "/raw-materials/" +
            encodeURIComponent(material.material_id) +
            "/edit";

        document.getElementById("editCode").textContent =
            material.material_code;

        document.getElementById("editName").value =
            material.material_name;

        document.getElementById("editDescription").value =
            material.description || "";

        document.getElementById("editUnit").value =
            material.unit;

        document.getElementById("editMinimum").value =
            window.SaBroso.formatQuantity(
                material.minimum_stock
            );

        document.getElementById("editStatus").value =
            material.status;

        openModal("editModal");
    }

    document.querySelectorAll(".edit-btn").forEach(
        function (button) {
            button.addEventListener("click", function () {
                const material = getMaterial(button.dataset.id);

                if (material) {
                    showEdit(material);
                }
            });
        }
    );

    /* =====================================
       DELETE / DEACTIVATE MATERIAL
       ===================================== */

    function showDelete(material) {
        const form = document.getElementById("deleteForm");

        if (!form) return;

        form.action =
            "/raw-materials/" +
            encodeURIComponent(material.material_id) +
            "/delete";

        document.getElementById("deleteName").textContent =
            material.material_name;

        openModal("deleteModal");
    }

    document.querySelectorAll(".delete-btn").forEach(
        function (button) {
            button.addEventListener("click", function () {
                const material = getMaterial(button.dataset.id);

                if (material) {
                    showDelete(material);
                }
            });
        }
    );

    /* =====================================
       CLOSE MODALS
       ===================================== */

    document.querySelectorAll("[data-close]").forEach(
        function (button) {
            button.addEventListener("click", closeModals);
        }
    );

    document.querySelectorAll(".modal-overlay").forEach(
        function (modal) {
            modal.addEventListener("click", function (event) {
                if (event.target === modal) {
                    closeModals();
                }
            });
        }
    );

    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape") {
            closeModals();
        }
    });

    /* =====================================
       REOPEN ADD MODAL AFTER VALIDATION ERROR
       ===================================== */

    const addModal = document.getElementById("materialModal");

    if (addModal && !addModal.hidden) {
        document.body.classList.add("modal-open");
    }

});
