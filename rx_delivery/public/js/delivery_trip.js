// Delivery Trip: send the run to the courier by WhatsApp (the handover note for third parties,
// handy for anyone), and the driver page link for couriers who use it.
frappe.ui.form.on("Delivery Trip", {
	refresh(frm) {
		if (frm.is_new() || !(frm.doc.delivery_stops || []).some((s) => s.rx_delivery)) return;
		frm.add_custom_button(__("Send Run by WhatsApp"), async () => {
			const r = await frappe.call("rx_delivery.driver.handover", { trip: frm.doc.name });
			const m = r.message;
			const d = new frappe.ui.Dialog({
				title: __("Run for {0}", [m.courier || frm.doc.driver_name || ""]),
				fields: [{ fieldname: "text", fieldtype: "Long Text", label: __("Message"), default: m.text }],
				primary_action_label: m.phone ? __("Open WhatsApp") : __("Copy"),
				primary_action: (v) => {
					if (m.phone) window.open(`https://wa.me/${m.phone}?text=${encodeURIComponent(v.text)}`, "_blank", "noopener");
					else frappe.utils.copy_to_clipboard(v.text);
					d.hide();
				},
				secondary_action_label: __("Copy"),
				secondary_action: () => frappe.utils.copy_to_clipboard(d.get_value("text")),
			});
			d.show();
		});
		if (frm.doc.docstatus === 1)
			frm.add_custom_button(__("Driver Page Link"), async () => {
				const r = await frappe.call("rx_delivery.driver.driver_link");
				frappe.utils.copy_to_clipboard(r.message);
			});
	},
});
