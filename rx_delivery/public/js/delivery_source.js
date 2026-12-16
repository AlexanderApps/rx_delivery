// Sales Invoice / Delivery Note / Sales Order, and a transfer sent through transit (Stock Entry):
// "Create → Delivery" (or "Delivery" to open the one it has)
(() => {
	const handler = {
		async refresh(frm) {
			if (frm.doc.docstatus !== 1 || frm.doc.is_return || !frappe.model.can_read("Rx Delivery")) return;
			if (frm.doctype === "Stock Entry" && !(frm.doc.purpose === "Material Transfer" && frm.doc.add_to_transit)) return;
			const found = await frappe.db.get_value("Rx Delivery", { source_type: frm.doctype, source: frm.doc.name, status: ["!=", "Cancelled"] }, ["name", "status"]);
			const d = found.message;
			if (d?.name) {
				frm.add_custom_button(__("Delivery ({0})", [__(d.status)]), () => frappe.set_route("Form", "Rx Delivery", d.name), __("View"));
				return;
			}
			if (!frappe.model.can_create("Rx Delivery")) return;
			frm.add_custom_button(
				__("Delivery"),
				async () => {
					const r = await frappe.call({
						method: "rx_delivery.delivery.create_from",
						args: { source_type: frm.doctype, source: frm.doc.name },
						freeze: true,
					});
					frappe.set_route("Form", "Rx Delivery", r.message);
				},
				__("Create")
			);
		},
	};
	for (const dt of ["Sales Invoice", "Delivery Note", "Sales Order", "Stock Entry"]) frappe.ui.form.on(dt, handler);
})();
