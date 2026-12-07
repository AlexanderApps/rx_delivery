"""The accounts, items and suppliers deliveries post to."""

import frappe
from frappe import _
from frappe.utils import flt

EXPENSE = ("Courier Expenses", "Expense", ("Indirect Expenses", "Expenses"), None)
SHORTFALL = ("Courier Shortfalls", "Asset", ("Current Assets",), None)
PAY_ITEM = "COURIER-PAY"


def ensure(company: str, spec) -> str | None:
	"""The company's account by that name, made under the first parent group that exists."""
	name, root, parents, account_type = spec
	abbr = frappe.get_cached_value("Company", company, "abbr")
	full = f"{name} - {abbr}"
	if frappe.db.exists("Account", full):
		return full
	parent = None
	for p in parents:
		parent = frappe.db.get_value("Account", {"company": company, "is_group": 1, "account_name": p, "root_type": root}, "name")
		if parent:
			break
	parent = parent or frappe.db.get_value("Account", {"company": company, "is_group": 1, "root_type": root}, "name", order_by="lft desc")
	if not parent:
		return None
	try:
		_make_account(company, name, root, parent, account_type)
	except frappe.DuplicateEntryError:
		pass  # made meanwhile (two requests at once)
	return full


def _make_account(company, name, root, parent, account_type):
	frappe.get_doc(
		{
			"doctype": "Account",
			"account_name": name,
			"company": company,
			"parent_account": parent,
			"is_group": 0,
			"root_type": root,
			"account_type": account_type,
			"account_currency": frappe.get_cached_value("Company", company, "default_currency"),
		}
	).insert(ignore_permissions=True)


def mode_account(mode: str, company: str) -> str | None:
	return frappe.db.get_value("Mode of Payment Account", {"parent": mode, "company": company}, "default_account")


def clearing(company: str) -> str | None:
	mode = frappe.db.get_single_value("Rx Delivery Settings", "pay_on_delivery")
	return mode_account(mode, company) if mode else None


def pay_on_delivery(invoice: str | None) -> float:
	mode = frappe.db.get_single_value("Rx Delivery Settings", "pay_on_delivery")
	if not invoice or not mode:
		return 0
	return flt(
		frappe.db.sql(
			"select sum(amount) from `tabSales Invoice Payment` where parent=%s and parenttype='Sales Invoice' and mode_of_payment=%s",
			(invoice, mode),
		)[0][0]
	)


def pay_item() -> str:
	if not frappe.db.exists("Item", PAY_ITEM):
		group = next((g for g in ("Services", "Service") if frappe.db.exists("Item Group", g)), None) or frappe.db.get_value("Item Group", {"is_group": 0}, "name")
		uom = next((u for u in ("Nos", "Unit") if frappe.db.exists("UOM", u)), None)
		frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": PAY_ITEM,
				"item_name": _("Courier Pay"),
				"item_group": group,
				"stock_uom": uom,
				"is_stock_item": 0,
				"is_sales_item": 0,
				"is_purchase_item": 1,
				"include_item_in_manufacturing": 0,
			}
		).insert(ignore_permissions=True)
	return PAY_ITEM


NO_ORDER = ("allow_purchase_invoice_creation_without_purchase_order", "allow_purchase_invoice_creation_without_purchase_receipt")


def invoice_without_order(supplier: str) -> None:
	"""A courier's pay has no Purchase Order or Receipt: their Supplier may be invoiced without."""
	meta = frappe.get_meta("Supplier")
	values = {f: 1 for f in NO_ORDER if meta.has_field(f) and not frappe.db.get_value("Supplier", supplier, f)}
	if values:
		frappe.db.set_value("Supplier", supplier, values)


def supplier_for(courier: str) -> str:
	"""The courier's Supplier, made from the courier when they have none."""
	c = frappe.get_doc("Rx Courier", courier)
	if c.supplier:
		invoice_without_order(c.supplier)
		return c.supplier
	group = frappe.db.get_single_value("Buying Settings", "supplier_group") or frappe.db.get_value("Supplier Group", {"is_group": 0}, "name")
	s = frappe.get_doc(
		{
			"doctype": "Supplier",
			"supplier_name": c.company_name or c.courier_name if c.kind in ("Third party", "Subcontractor") else c.courier_name,
			"supplier_group": group,
			"supplier_type": "Company" if c.kind in ("Third party", "Subcontractor") else "Individual",
			"mobile_no": c.phone,
		}
	)
	s.flags.ignore_permissions = True
	s.insert()
	invoice_without_order(s.name)
	frappe.db.set_value("Rx Courier", courier, "supplier", s.name)
	return s.name
