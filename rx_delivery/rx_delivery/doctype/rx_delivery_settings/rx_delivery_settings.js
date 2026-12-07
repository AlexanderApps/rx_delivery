frappe.ui.form.on("Rx Delivery Settings", {
	refresh(frm) {
		frm.add_custom_button(__("Set Up for the Till"), () =>
			frappe.confirm(
				__("Make what's missing: a Delivery Fee item, a Pay on Delivery payment mode with a clearing account for each company, and add Pay on Delivery to every POS Profile?"),
				async () => {
					const r = await frappe.call({ method: "rx_delivery.pos.set_up", freeze: true });
					frappe.msgprint({ title: __("Set up"), message: (r.message || []).map((x) => `<div>• ${frappe.utils.escape_html(x)}</div>`).join("") || __("Everything was already there."), indicator: "green" });
					frm.reload_doc();
				}
			)
		);
	},
});
