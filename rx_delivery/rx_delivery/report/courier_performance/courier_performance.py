"""Each courier over a period: runs, delivered and failed, how long a delivery takes, what
they collected and earned, how short they were, and what they still hold."""

import frappe
from frappe import _
from frappe.utils import flt, time_diff_in_seconds


def execute(filters=None):
	f = frappe._dict(filters or {})
	cond = {"posting_date": ("between", (f.from_date, f.to_date)), "courier": ("is", "set")}
	if f.company:
		cond["company"] = f.company
	if f.courier:
		cond["courier"] = f.courier
	rows = frappe.get_list(
		"Rx Delivery",
		filters=cond,
		fields=["courier", "status", "trip", "out_at", "delivered_at", "collected_amount", "collected_method", "cashup"],
		limit_page_length=0,
	)
	by = {}
	for r in rows:
		c = by.setdefault(r.courier, frappe._dict(courier=r.courier, trips=set(), delivered=0, failed=0, mins=[], collected=0, held=0))
		if r.trip:
			c.trips.add(r.trip)
		if r.status == "Delivered":
			c.delivered += 1
			if r.out_at and r.delivered_at:
				c.mins.append(time_diff_in_seconds(r.delivered_at, r.out_at) / 60)
			amount = flt(r.collected_amount) if r.collected_method in ("Cash", "MoMo") else 0
			c.collected += amount
			if not r.cashup:
				c.held += amount
		elif r.status in ("Failed", "Returned"):
			c.failed += 1
	cu = {"posting_date": ("between", (f.from_date, f.to_date)), "docstatus": 1}
	if f.company:
		cu["company"] = f.company
	money = {}
	for x in frappe.get_list("Rx Courier Cash-up", filters=cu, fields=["courier", "earned", "shortfall"], limit_page_length=0):
		m = money.setdefault(x.courier, [0, 0])
		m[0] += flt(x.earned)
		m[1] += flt(x.shortfall)
	kinds = dict(frappe.get_all("Rx Courier", fields=["name", "kind"], as_list=True))
	data = []
	for c in sorted(by.values(), key=lambda c: -c.delivered):
		tried = c.delivered + c.failed
		earned, short = money.get(c.courier, [0, 0])
		data.append(
			{
				"courier": c.courier,
				"kind": kinds.get(c.courier),
				"trips": len(c.trips),
				"delivered": c.delivered,
				"failed": c.failed,
				"rate": round(100 * c.delivered / tried, 1) if tried else None,
				"avg_minutes": round(sum(c.mins) / len(c.mins)) if c.mins else None,
				"collected": c.collected,
				"earned": earned,
				"shortfall": short,
				"held": c.held,
			}
		)
	return columns(), data


def columns():
	c = lambda fn, label, ft="Data", w=110, opt=None: {"fieldname": fn, "label": _(label), "fieldtype": ft, "width": w, **({"options": opt} if opt else {})}  # noqa: E731
	return [
		c("courier", "Courier", "Link", 150, "Rx Courier"),
		c("kind", "Kind", w=110),
		c("trips", "Runs", "Int", 70),
		c("delivered", "Delivered", "Int", 90),
		c("failed", "Not Delivered", "Int", 110),
		c("rate", "Delivered %", "Percent", 100),
		c("avg_minutes", "Avg. on the Road (min)", "Int", 150),
		c("collected", "Collected", "Currency", 110),
		c("earned", "Earned", "Currency", 100),
		c("shortfall", "Short (Over)", "Currency", 110),
		c("held", "Still to Cash Up", "Currency", 130),
	]
