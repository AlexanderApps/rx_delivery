"""rx_delivery's reports in RxPharm Plus (rx_ui's Reports workspace): how each is shown — its
filters, the period, what to chart and total, the columns a phone shows. The contract (every
key) is rx_ui.api.reports' docstring; rx_ui runs each report through Frappe's report runner,
so its roles and Rx Delivery's own record rules apply. Reached as
rx_delivery.ui_api.report_definitions. Add a report here, not in rx_ui.
"""

from __future__ import annotations

from frappe import _


def report_definitions() -> list[dict]:
	return [
		{
			"report": "Deliveries",
			"key": "deliveries",
			"label": _("Deliveries"),
			"description": _("Every delivery in a period: where, who took it, how it went, the money and how long it took"),
			"section": "Delivery",
			"period": {"from": "from_date", "to": "to_date", "default": "last_30"},
			"filters": [
				{"fieldname": "status", "label": _("Status"), "type": "select", "options": ["", "Pending", "Packed", "Out for delivery", "Delivered", "Failed", "Returned"]},
				{"fieldname": "zone", "label": _("Zone"), "type": "link", "options": "Rx Delivery Zone"},
				{"fieldname": "courier", "label": _("Courier"), "type": "link", "options": "Rx Courier"},
				{"fieldname": "payment", "label": _("Payment"), "type": "select", "options": ["", "Prepaid", "Collect on delivery", "On account"]},
			],
			"fixed": {"company": "@company"},
			# on screen and printed; Export has every column (fee, time on the road, handling, cash-up)
			"columns": ["name", "posting_date", "customer_name", "zone", "courier", "status", "amount_to_collect", "collected_amount", "collected_method", "minutes", "failure_reason"],
			"chart": "report",
			"cards": "report",
			"totals": ["amount_to_collect", "collected_amount"],
			"links": {"name": "Rx Delivery", "courier": "Rx Courier", "cashup": "Rx Courier Cash-up"},
			"mobile": ["customer_name", "status", "amount_to_collect"],
		},
		{
			"report": "Courier Performance",
			"key": "courier-performance",
			"label": _("Courier performance"),
			"description": _("Each courier's runs: delivered first time, time on the road, cash collected, earned, short and still to cash up"),
			"section": "Delivery",
			"period": {"from": "from_date", "to": "to_date", "default": "this_month"},
			"filters": [
				{"fieldname": "courier", "label": _("Courier"), "type": "link", "options": "Rx Courier"},
			],
			"fixed": {"company": "@company"},
			"chart": {"type": "bar", "x": "courier", "y": ["delivered", "failed"], "label": _("Delivered and not delivered")},
			"cards": [
				{"label": _("Delivered"), "column": "delivered", "agg": "sum"},
				{"label": _("Not delivered"), "column": "failed", "agg": "sum"},
				{"label": _("Collected"), "column": "collected", "agg": "sum"},
				{"label": _("Still to cash up"), "column": "held", "agg": "sum"},
			],
			"totals": ["trips", "delivered", "failed", "collected", "earned", "shortfall", "held"],
			"links": {"courier": "Rx Courier"},
			"mobile": ["courier", "delivered", "held"],
		},
		{
			"report": "Pay on Delivery Reconciliation",
			"key": "pay-on-delivery-reconciliation",
			"label": _("Pay on delivery reconciliation"),
			"description": _("Money waiting on couriers: each open pay-on-delivery sale, where its delivery is and what to do, against the clearing account"),
			"section": "Delivery",
			"filters": [
				{"fieldname": "to_date", "label": _("As at"), "type": "date", "default": "@today"},
				{"fieldname": "show_settled", "label": _("Show settled sales"), "type": "check"},
				{"fieldname": "from_date", "label": _("Settled since"), "type": "date", "when": {"show_settled": [1, True]}},
			],
			"fixed": {"company": "@company"},
			"hide": ["indicator"],
			"cards": "report",
			"totals": ["paid", "returned", "cashed_up", "open"],
			"links": {"sale": "Sales Invoice", "delivery": "Rx Delivery", "courier": "Rx Courier", "voucher_no": "@voucher_type"},
			"mobile": ["customer_name", "open", "note"],
		},
	]
