"""Every delivery in a period: where, who, how it went, the money and how long it took."""

import frappe
from frappe import _
from frappe.utils import flt, time_diff_in_seconds


def execute(filters=None):
	f = frappe._dict(filters or {})
	cond = {"posting_date": ("between", (f.from_date, f.to_date)), "status": ("!=", "Cancelled")}
	for k in ("company", "zone", "courier", "status", "payment"):
		if f.get(k):
			cond[k] = f.get(k)
	rows = frappe.get_list(
		"Rx Delivery",
		filters=cond,
		fields=[
			"name", "posting_date", "customer_name", "zone", "courier", "status", "payment", "fee", "amount_to_collect",
			"collected_amount", "collected_method", "creation", "out_at", "delivered_at", "failure_reason", "cashup",
			"controlled", "cold_chain", "currency",
		],
		order_by="posting_date desc, creation desc",
		limit_page_length=0,
	)  # fmt: skip
	data = []
	for r in rows:
		r.minutes = round(time_diff_in_seconds(r.delivered_at, r.creation) / 60) if r.delivered_at else None
		r.road_minutes = round(time_diff_in_seconds(r.delivered_at, r.out_at) / 60) if r.delivered_at and r.out_at else None
		r.handling = ", ".join(x for x in (_("Controlled") if r.controlled else "", _("Cold chain") if r.cold_chain else "") if x)
		data.append(r)
	return columns(), data, None, chart(data), summary(data)


def columns():
	c = lambda fn, label, ft="Data", w=110, opt=None: {"fieldname": fn, "label": _(label), "fieldtype": ft, "width": w, **({"options": opt} if opt else {})}  # noqa: E731
	return [
		c("name", "Delivery", "Data", 140),  # a link drawn by the formatter: Rx Delivery's link shows its title
		c("posting_date", "Date", "Date", 95),
		c("customer_name", "Customer", w=160),
		c("zone", "Zone", "Link", 110, "Rx Delivery Zone"),
		c("courier", "Courier", "Link", 130, "Rx Courier"),
		c("status", "Status", w=120),
		c("fee", "Fee", "Currency", 90),
		c("amount_to_collect", "To Collect", "Currency", 100),
		c("collected_amount", "Collected", "Currency", 100),
		c("collected_method", "As", w=70),
		c("minutes", "Sale → Door (min)", "Int", 120),
		c("road_minutes", "On the Road (min)", "Int", 120),
		c("failure_reason", "Not Delivered Because", w=150),
		c("handling", "Handling", w=130),
		c("cashup", "Cash-up", "Link", 130, "Rx Courier Cash-up"),
	]


def chart(data):
	order = ["Pending", "Packed", "Out for delivery", "Delivered", "Failed", "Returned"]
	counts = {s: sum(1 for r in data if r.status == s) for s in order}
	return {"data": {"labels": [_(s) for s in order], "datasets": [{"name": _("Deliveries"), "values": [counts[s] for s in order]}]}, "type": "bar", "colors": ["#2563eb"]}


def summary(data):
	done = [r for r in data if r.status == "Delivered"]
	tried = [r for r in data if r.status in ("Delivered", "Failed", "Returned")]
	mins = [r.minutes for r in done if r.minutes is not None]
	return [
		{"label": _("Deliveries"), "value": len(data), "datatype": "Int"},
		{"label": _("Delivered first time"), "value": f"{round(100 * len(done) / len(tried))}%" if tried else "-", "indicator": "green"},
		{"label": _("Typical sale → door"), "value": f"{sorted(mins)[len(mins) // 2]} min" if mins else "-", "indicator": "blue"},
		{"label": _("Fees"), "value": sum(flt(r.fee) for r in data), "datatype": "Currency"},
		{"label": _("Collected"), "value": sum(flt(r.collected_amount) for r in done), "datatype": "Currency"},
	]
