app_name = "rx_delivery"
app_title = "Rx Delivery"
app_publisher = "Alexander Appiah"
app_description = "Pharmacy deliveries on ERPNext: from the till to the door, with any courier"
app_email = "alexanderapps6699@gmail.com"
app_license = "Proprietary"
required_apps = ["frappe", "erpnext"]

after_install = "rx_delivery.install.after_install"
after_migrate = "rx_delivery.install.after_migrate"

# WhatsApp links from the desk (the country code for local numbers)
app_include_js = ["/assets/rx_delivery/js/rx_delivery_desk.js"]

# couriers (website users with Rx Courier) land on their driver page; nobody else. Not
# role_home_page: Administrator holds every role, and Frappe sends a desk user with a role home
# page there instead of their default app.
get_website_user_home_page = "rx_delivery.driver.home_page"

# "Create → Delivery" on submitted sales; "Send run by WhatsApp" on Delivery Trip
doctype_js = {
	"Delivery Trip": "public/js/delivery_trip.js",
	"Sales Invoice": "public/js/delivery_source.js",
	"Delivery Note": "public/js/delivery_source.js",
	"Sales Order": "public/js/delivery_source.js",
	"Stock Entry": "public/js/delivery_source.js",  # a transfer sent through transit
}

# ERPNext's Delivery Trip carries the deliveries (Delivery Stop.rx_delivery): rx_delivery.trips
doc_events = {
	# a sale from the till with delivery details (or paid by Pay on Delivery): its Rx Delivery
	"Sales Invoice": {"on_submit": "rx_delivery.pos.on_submit"},
	"Delivery Trip": {
		"validate": "rx_delivery.trips.validate",
		"on_update": "rx_delivery.trips.on_update",
		"before_submit": "rx_delivery.trips.before_submit",
		"on_submit": "rx_delivery.trips.on_submit",
		"on_update_after_submit": "rx_delivery.trips.on_update_after_submit",
		"on_cancel": "rx_delivery.trips.on_cancel",
		"on_discard": "rx_delivery.trips.on_discard",  # a draft trip discarded (docstatus 2, no on_cancel)
		"on_trash": "rx_delivery.trips.on_trash",
	},
}

# the Deliver button on the POS Next screen (rx_setup loads it while Delivery is switched on)
rx_pos_include_js = ["/assets/rx_delivery/js/rx_delivery_pos.js"]
# the delivery details the till sends with a sale (rx_delivery_pos.js), kept through POS Next's
# field allowlist by rx_setup (rx_setup.pos_fields)
rx_pos_invoice_fields = ["rx_delivery_info"]

# WhatsApp links: the country code for local numbers
boot_session = "rx_delivery.pos.boot_session"

# Rx Home (rx_setup): deliveries waiting for a courier
rx_home_tiles = [
	{
		"key": "deliveries",
		"order": 128,
		"label": "Deliveries",
		"section": "Sell",
		"icon": "truck",
		"kind": "route",
		"target": "rx-dispatch",
		"check": "rx_delivery.delivery.show_tile",
		"badge": "rx_delivery.delivery.badge",
	},
]
