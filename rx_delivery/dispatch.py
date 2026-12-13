"""The dispatch board (page rx-dispatch): deliveries waiting for a courier, by zone, and the
day's trips."""

import frappe
from frappe import _
from frappe.utils import today

from rx_delivery.delivery import OPEN, is_pharmacist

FIELDS = [
	"name", "status", "customer", "customer_name", "company", "phone", "whatsapp", "zone", "address",
	"address_display", "gps_code", "landmark", "payment", "amount_to_collect", "fee", "grand_total",
	"currency", "items_summary", "controlled", "cold_chain", "checked_by", "posting_date", "source_type", "source",
	"latitude", "longitude",
]  # fmt: skip


@frappe.whitelist()
def board(company: str | None = None) -> dict:
	frappe.has_permission("Rx Delivery", "read", throw=True)
	# Waiting: not on a trip, or on one that was cancelled or discarded (the board only reads;
	# putting those back properly is a background job, so two loads at once can't collide)
	dead = frappe.db.sql_list(
		"""select distinct d.trip from `tabRx Delivery` d join `tabDelivery Trip` t on t.name = d.trip
		where t.docstatus = 2 and d.status in ('Out for delivery', 'Pending', 'Packed')"""
	)
	if dead:
		frappe.enqueue(
			"rx_delivery.trips.heal_cancelled", queue="short", job_id="rx_delivery:heal_cancelled", deduplicate=True,
			enqueue_after_commit=True,
		)
	filters = {"status": ("in", OPEN)}
	if company:
		filters["company"] = company
	or_filters = [["trip", "is", "not set"]] + ([["trip", "in", dead]] if dead else [])
	waiting = frappe.get_list(
		"Rx Delivery", filters=filters, or_filters=or_filters, fields=FIELDS, order_by="posting_date asc, creation asc", limit=500
	)
	zones = frappe.get_all("Rx Delivery Zone", {"disabled": 0}, ["name", "fee", "areas"], order_by="name")
	couriers = frappe.get_all(
		"Rx Courier", {"disabled": 0}, ["name", "kind", "phone", "records", "vehicle_type"], order_by="courier_name"
	)
	trips = []
	if frappe.has_permission("Delivery Trip", "read"):
		tf = {"docstatus": ("<", 2), "status": ("not in", ("Completed", "Cancelled"))}
		if company:
			tf["company"] = company
		for t in frappe.get_list(
			"Delivery Trip", filters=tf, fields=["name", "status", "driver", "driver_name", "departure_time", "docstatus"],
			order_by="departure_time desc", limit=50,
		):  # fmt: skip
			ours = frappe.get_all("Rx Delivery", {"trip": t.name}, ["status"])
			t.update(
				courier=frappe.db.get_value("Rx Courier", {"driver": t.driver}, "name"),
				stops=frappe.db.count("Delivery Stop", {"parent": t.name, "parenttype": "Delivery Trip"}),
				delivered=sum(1 for o in ours if o.status == "Delivered"),
			)
			trips.append(t)
	held = frappe.db.sql(
		"""select courier, count(*) n, sum(case when collected_method in ('Cash','MoMo') then collected_amount else 0 end) amount
		from `tabRx Delivery` where status='Delivered' and courier is not null and (cashup is null or cashup='')
		{0} group by courier order by amount desc""".format("and company=%(company)s" if company else ""),
		{"company": company},
		as_dict=True,
	)
	return {
		"held": held if frappe.has_permission("Rx Courier Cash-up", "create") else [],
		"waiting": waiting,
		"zones": zones,
		"couriers": couriers,
		"trips": trips,
		"pharmacist": is_pharmacist(),
		"can_trip": bool(frappe.has_permission("Delivery Trip", "create")),
		"today": today(),
	}


@frappe.whitelist()
def set_zone(names, zone: str | None = None) -> None:
	"""Move deliveries to a zone (drag on the board); the zone's fee only fills an empty fee."""
	for name in frappe.parse_json(names) if isinstance(names, str) else names:
		d = frappe.get_doc("Rx Delivery", name)
		d.check_permission("write")
		if d.status not in OPEN:
			frappe.throw(_("{0} has left.").format(name))
		d.zone = zone or None
		if zone and not d.fee:
			d.fee = frappe.db.get_value("Rx Delivery Zone", zone, "fee")
		d.save()
