"""What Rx UI may rely on in rx_delivery: the one surface rx_ui imports or calls.

rx_ui (the /rx app) imports from here only, and its pages call the endpoints here only
(`rx_delivery.ui_api.<name>`). Anything else in rx_delivery may change without notice. A
change here that breaks a caller bumps CONTRACT, and rx_ui's compat check names the version
it needs. tests/test_ui_api.py records every name and signature.
"""

from __future__ import annotations

# ruff: noqa: F401 -- re-exports
CONTRACT = 1

# ---- deliveries ---------------------------------------------------------------------------
from rx_delivery.delivery import OPEN, create_from, is_pharmacist
from rx_delivery.delivery import badge as deliveries_badge

# ---- the rider's steps (whitelisted: rx_ui's Deliveries page calls them) -------------------
from rx_delivery.driver import REASONS as FAIL_REASONS
from rx_delivery.driver import delivered, failed, returned, try_again

# ---- messages to the customer (whitelisted) -----------------------------------------------
from rx_delivery.messages import for_delivery as messages_for
from rx_delivery.messages import opened as message_opened

# ---- packing (whitelisted) ------------------------------------------------------------------
from rx_delivery.rx_delivery.doctype.rx_delivery.rx_delivery import mark_checked, mark_packed

# ---- reports (rx_ui's Reports workspace: how each rx_delivery report is shown) -------------
from rx_delivery.report_defs import report_definitions

# ---- trips ----------------------------------------------------------------------------------
from rx_delivery.trips import heal_cancelled, make_trip
