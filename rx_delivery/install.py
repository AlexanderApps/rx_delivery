import frappe

ROLES = {"Rx Dispatcher": 1, "Rx Courier": 0}  # role -> desk access (couriers: the driver page only)
# what a dispatcher works with besides the app's own doctypes
PERMS = {
	"Delivery Trip": ("read", "write", "create", "submit", "cancel", "delete", "print", "email", "report"),
	"Driver": ("read", "write", "create"),
	"Vehicle": ("read", "write", "create"),
	"Address": ("read", "write", "create"),
	"Contact": ("read", "write", "create"),
	"Customer": ("read",),
	"Sales Invoice": ("read",),
	"Delivery Note": ("read",),
	"Sales Order": ("read",),
	"Employee": ("read",),
}


def after_install() -> None:
	after_migrate()


def after_migrate() -> None:
	from rx_delivery.pos import ensure_fields as pos_fields
	from rx_delivery.trips import ensure_fields

	for role, desk in ROLES.items():
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": desk}).insert(ignore_permissions=True)
	_perms("Rx Dispatcher")
	ensure_fields()
	pos_fields()
	from rx_delivery.run_link import ensure_fields as link_fields

	link_fields()
	from rx_delivery.trips import heal_cancelled

	heal_cancelled()  # deliveries a cancelled or discarded trip left behind


def _perms(role: str) -> None:
	from frappe.permissions import add_permission, update_permission_property

	for doctype, rights in PERMS.items():
		if not frappe.db.exists("DocType", doctype):
			continue
		if not frappe.db.exists("Custom DocPerm", {"parent": doctype, "role": role, "permlevel": 0}):
			add_permission(doctype, role, 0)
		for right in rights:
			update_permission_property(doctype, role, 0, right, 1, validate=False)
