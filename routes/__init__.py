
from .auth import login, logout
from .dashboard import dashboard

from .raw_materials import (
    raw_materials,
    edit_raw_material,
    delete_raw_material,
)

from .deliveries import (
    deliveries,
    add_delivery,
    receive_delivery,
    cancel_delivery,
)

from .production import (
    production,
    create_cycle,
)

from .stage_tracking import (
    batch_stage,
    complete_batch_stage,
)

from .production_corrections import (
    undo_batch_stage,
    cancel_batch,
    cancel_cycle,
)

from .finished_lots import (
    finished_lots,
    create_product,
    toggle_product,
    create_lot,
    cancel_lot,
)

from .reports import reports


def register_routes(app):

    # ======================================
    # AUTHENTICATION ROUTES
    # ======================================

    app.add_url_rule(
        "/login",
        endpoint="login",
        view_func=login,
        methods=["GET", "POST"]
    )

    app.add_url_rule(
        "/logout",
        endpoint="logout",
        view_func=logout,
        methods=["POST"]
    )

    # ======================================
    # DASHBOARD ROUTES
    # ======================================

    app.add_url_rule(
        "/dashboard",
        endpoint="dashboard",
        view_func=dashboard
    )

    # ======================================
    # RAW MATERIAL ROUTES
    # ======================================

    app.add_url_rule(
        "/raw-materials",
        endpoint="raw_materials",
        view_func=raw_materials,
        methods=["GET", "POST"]
    )

    app.add_url_rule(
        "/raw-materials/<int:material_id>/edit",
        endpoint="edit_raw_material",
        view_func=edit_raw_material,
        methods=["POST"]
    )

    app.add_url_rule(
        "/raw-materials/<int:material_id>/delete",
        endpoint="delete_raw_material",
        view_func=delete_raw_material,
        methods=["POST"]
    )

    # ======================================
    # DELIVERY ROUTES
    # ======================================

    app.add_url_rule(
        "/deliveries",
        endpoint="deliveries",
        view_func=deliveries,
        methods=["GET"]
    )

    app.add_url_rule(
        "/deliveries/add",
        endpoint="add_delivery",
        view_func=add_delivery,
        methods=["POST"]
    )

    app.add_url_rule(
        "/deliveries/<int:delivery_id>/receive",
        endpoint="receive_delivery",
        view_func=receive_delivery,
        methods=["POST"]
    )

    app.add_url_rule(
        "/deliveries/<int:delivery_id>/cancel",
        endpoint="cancel_delivery",
        view_func=cancel_delivery,
        methods=["POST"]
    )

    # ======================================
    # PRODUCTION CYCLE ROUTES
    # ======================================

    app.add_url_rule(
        "/production",
        endpoint="production",
        view_func=production,
        methods=["GET"]
    )

    app.add_url_rule(
        "/production/create",
        endpoint="create_cycle",
        view_func=create_cycle,
        methods=["POST"]
    )

    # ======================================
    # PRODUCTION STAGE TRACKING ROUTES
    # ======================================

    app.add_url_rule(
        "/production/batch/<int:batch_id>",
        endpoint="batch_stage",
        view_func=batch_stage,
        methods=["GET"]
    )

    app.add_url_rule(
        "/production/batch/<int:batch_id>/complete",
        endpoint="complete_batch_stage",
        view_func=complete_batch_stage,
        methods=["POST"]
    )

    # ======================================
    # PRODUCTION CORRECTION ROUTES
    # ======================================

    app.add_url_rule(
        "/production/batch/<int:batch_id>/undo-stage",
        endpoint="undo_batch_stage",
        view_func=undo_batch_stage,
        methods=["POST"]
    )

    app.add_url_rule(
        "/production/batch/<int:batch_id>/cancel",
        endpoint="cancel_batch",
        view_func=cancel_batch,
        methods=["POST"]
    )

    app.add_url_rule(
        "/production/cycle/<int:cycle_id>/cancel",
        endpoint="cancel_cycle",
        view_func=cancel_cycle,
        methods=["POST"]
    )

    # ======================================
    # FINISHED LOT ROUTES
    # ======================================

    app.add_url_rule(
        "/finished-lots",
        endpoint="finished_lots",
        view_func=finished_lots,
        methods=["GET"]
    )

    app.add_url_rule(
        "/finished-lots/create",
        endpoint="create_lot",
        view_func=create_lot,
        methods=["POST"]
    )

    app.add_url_rule(
        "/finished-lots/<int:lot_id>/cancel",
        endpoint="cancel_lot",
        view_func=cancel_lot,
        methods=["POST"]
    )

    app.add_url_rule(
        "/products/create",
        endpoint="create_product",
        view_func=create_product,
        methods=["POST"]
    )

    app.add_url_rule(
        "/products/<int:product_id>/toggle",
        endpoint="toggle_product",
        view_func=toggle_product,
        methods=["POST"]
    )

    # ======================================
    # REPORT ROUTES
    # ======================================

    app.add_url_rule(
        "/reports",
        endpoint="reports",
        view_func=reports,
        methods=["GET"]
    )
