const RXD = "rx_delivery.rx_delivery.doctype.rx_delivery.rx_delivery.";

frappe.ui.form.on("Rx Delivery", {
	setup(frm) {
		frm.set_query("address", () => ({ query: "frappe.contacts.doctype.address.address.address_query", filters: { link_doctype: "Customer", link_name: frm.doc.customer } }));
		frm.set_query("zone", () => ({ filters: { disabled: 0 } }));
	},
	refresh(frm) {
		const d = frm.doc;
		const tone = { Pending: "orange", Packed: "blue", "Out for delivery": "yellow", Delivered: "green", Failed: "red", Returned: "gray", Cancelled: "gray" }[d.status];
		frm.page.set_indicator(__(d.status), tone);
		if (frm.is_new()) return;
		const open = ["Pending", "Packed"].includes(d.status);
		if (d.status === "Pending")
			frm.add_custom_button(__("Packed"), () => frappe.call(RXD + "mark_packed", { name: d.name }).then(() => frm.reload_doc()));
		if (open && d.controlled && !d.checked_by)
			frm.add_custom_button(__("Check & Sign"), () =>
				frappe.confirm(__("You checked the controlled drugs in this delivery and sign for them?"), () =>
					frappe.call(RXD + "mark_checked", { name: d.name }).then(() => frm.reload_doc())
				)
			);
		const wa = window.rx_delivery_wa ? rx_delivery_wa(d.whatsapp || d.phone) : (d.whatsapp || d.phone || "").replace(/[^\d]/g, "");
		if (wa) frm.add_custom_button(__("WhatsApp"), () => window.open(`https://wa.me/${wa}`, "_blank", "noopener"), __("Contact"));
		if (d.phone) frm.add_custom_button(__("Call"), () => (window.location.href = `tel:${d.phone}`), __("Contact"));
		const q = d.latitude && d.longitude ? `${d.latitude},${d.longitude}` : d.gps_code || "";
		if (q) frm.add_custom_button(__("Map"), () => window.open(`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(q)}`, "_blank", "noopener"), __("Contact"));
		if (open && !d.trip)
			frm.add_custom_button(__("Cancel Delivery"), () =>
				frappe.confirm(__("Cancel this delivery?"), () => frappe.call(RXD + "cancel", { name: d.name }).then(() => frm.reload_doc()))
			);
		frm.add_custom_button(__("Dispatch Board"), () => frappe.set_route("rx-dispatch"));
		if (d.controlled && !d.checked_by && open) frm.dashboard.set_headline(__("Controlled drugs: a pharmacist must check and sign before this leaves."), "red");
	},
	zone(frm) {
		if (frm.doc.zone && !frm.doc.fee) frappe.db.get_value("Rx Delivery Zone", frm.doc.zone, "fee").then((r) => frm.set_value("fee", r.message?.fee || 0));
	},
	customer(frm) {
		frm.set_value("address", null);
	},
});
