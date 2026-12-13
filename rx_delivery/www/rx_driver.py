"""The driver page: a courier's runs on their phone (rx_delivery.driver), with their login, or
for one trip with a run link (/rx-driver#run=<key>, rx_delivery.run_link). The key is after the
#, which the server never sees: the page itself sends a visitor without a link to log in."""

import frappe
from frappe import _

no_cache = 1


def get_context(context):
	from rx_delivery.driver import courier_of

	guest = frappe.session.user == "Guest"
	context.no_header = 1
	context.no_breadcrumbs = 1
	context.title = _("My deliveries")
	context.guest = guest
	context.linked = bool(not guest and courier_of())
	context.csrf_token = "" if guest else frappe.sessions.get_csrf_token()
	context.lang = frappe.local.lang or "en"
	return context
