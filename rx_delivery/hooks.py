app_name = "rx_delivery"
app_title = "Rx Delivery"
app_publisher = "Alexander Appiah"
app_description = "Pharmacy deliveries on ERPNext: from the till to the door, with any courier"
app_email = "alexanderapps6699@gmail.com"
app_license = "Proprietary"
required_apps = ["frappe", "erpnext"]

after_install = "rx_delivery.install.after_install"
after_migrate = "rx_delivery.install.after_migrate"

# "Create → Delivery" on submitted sales
doctype_js = {
	"Sales Invoice": "public/js/delivery_source.js",
	"Delivery Note": "public/js/delivery_source.js",
	"Sales Order": "public/js/delivery_source.js",
}

# ERPNext's Delivery Trip carries the deliveries (Delivery Stop.rx_delivery): rx_delivery.trips
doc_events = {
	"Delivery Trip": {
		"validate": "rx_delivery.trips.validate",
		"on_update": "rx_delivery.trips.on_update",
		"before_submit": "rx_delivery.trips.before_submit",
		"on_submit": "rx_delivery.trips.on_submit",
		"on_update_after_submit": "rx_delivery.trips.on_update_after_submit",
		"on_cancel": "rx_delivery.trips.on_cancel",
		"on_trash": "rx_delivery.trips.on_trash",
	},
}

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
