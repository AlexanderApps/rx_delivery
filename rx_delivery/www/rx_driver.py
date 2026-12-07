"""The driver page: a courier's runs on their phone (rx_delivery.driver)."""

import frappe
from frappe import _

no_cache = 1


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/rx-driver"
		raise frappe.Redirect
	from rx_delivery.driver import courier_of

	context.no_header = 1
	context.no_breadcrumbs = 1
	context.title = _("My deliveries")
	context.linked = bool(courier_of())
	context.csrf_token = frappe.sessions.get_csrf_token()
	context.lang = frappe.local.lang or "en"
	return context
