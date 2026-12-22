"""A courier: an employee, an external rider, a third party (Bolt, Yango) or a subcontractor.
ERPNext's Delivery Trip needs a Driver and a Vehicle, so each courier keeps one of each in step:
the Driver mirrors the courier; a Vehicle is made for them (their own bike or car) when none is
given."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt

RECORDS = {"Employee": "Driver page", "External rider": "Driver page", "Third party": "Handover note", "Subcontractor": "Handover note"}
FUEL = {"Motorbike": "Petrol", "Car": "Petrol", "Van": "Diesel", "Bicycle": "Electric", "On foot": "Electric"}


class RxCourier(Document):
	def validate(self):
		if not self.records:
			self.records = RECORDS.get(self.kind, "Driver page")
		if self.kind != "Employee":
			self.employee = None
		else:
			self.net_at_cashup = 0
		if flt(self.pay_rate) < 0:
			frappe.throw(_("The pay rate can't be below zero."))
		if self.pay_basis == "Share of fee" and self.pay_rate and not 0 < self.pay_rate <= 100:
			frappe.throw(_("A share of the fee is a percentage between 0 and 100."))

	def on_update(self):
		if self.user and self.records == "Driver page" and not self.disabled:
			from rx_delivery.driver import COURIER_ROLE

			if frappe.db.exists("Role", COURIER_ROLE) and COURIER_ROLE not in frappe.get_roles(self.user):
				frappe.get_doc("User", self.user).add_roles(COURIER_ROLE)  # the driver page
		self.driver = sync_driver(self)
		if not self.vehicle:
			self.vehicle = make_vehicle(self)
		self.db_set({"driver": self.driver, "vehicle": self.vehicle}, update_modified=False)


def sync_driver(c) -> str:
	values = {
		"full_name": c.courier_name,
		"status": "Suspended" if c.disabled else "Active",
		"cell_number": c.phone,
		"employee": c.employee if c.kind == "Employee" else None,
		"user": c.user if c.records == "Driver page" else None,
	}
	if c.driver and frappe.db.exists("Driver", c.driver):
		d = frappe.get_doc("Driver", c.driver)
		d.update(values)
		d.flags.ignore_permissions = True
		d.save()
		return d.name
	d = frappe.get_doc({"doctype": "Driver", **values})
	d.flags.ignore_permissions = True
	d.insert()
	return d.name


def make_vehicle(c) -> str:
	plate = (c.plate or "").strip().upper() or f"{c.courier_name} ({c.vehicle_type or _('own vehicle')})"
	if frappe.db.exists("Vehicle", plate):
		return plate
	uom = next((u for u in ("Litre", "Liter", "Nos") if frappe.db.exists("UOM", u)), None)
	v = frappe.get_doc(
		{
			"doctype": "Vehicle",
			"license_plate": plate,
			"make": c.vehicle_type or "Motorbike",
			"model": _("Courier's own") if c.kind != "Employee" else (c.vehicle_type or "Motorbike"),
			"last_odometer": 0,
			"fuel_type": FUEL.get(c.vehicle_type, "Petrol"),
			"uom": uom,
			"employee": c.employee if c.kind == "Employee" else None,
		}
	)
	v.flags.ignore_permissions = True
	v.flags.ignore_mandatory = not uom
	v.insert()
	return v.name
