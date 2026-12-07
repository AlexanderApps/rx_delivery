"""Courier Performance: no total row (it added up percentages and averages). Frappe keeps a
report's add_total_row on re-import, so sites installed before 0.6.2 need it set here."""

import frappe


def execute():
	if frappe.db.exists("Report", "Courier Performance"):
		frappe.db.set_value("Report", "Courier Performance", "add_total_row", 0, update_modified=False)
