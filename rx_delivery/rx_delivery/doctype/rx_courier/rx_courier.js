const RECORDS = { Employee: "Driver page", "External rider": "Driver page", "Third party": "Handover note", Subcontractor: "Handover note" };

frappe.ui.form.on("Rx Courier", {
	kind(frm) {
		frm.set_value("records", RECORDS[frm.doc.kind] || "Driver page");
	},
	refresh(frm) {
		const wa = window.rx_delivery_wa ? rx_delivery_wa(frm.doc.whatsapp || frm.doc.phone) : (frm.doc.whatsapp || frm.doc.phone || "").replace(/[^\d]/g, "");
		if (!frm.is_new() && wa) frm.add_custom_button(__("WhatsApp"), () => window.open(`https://wa.me/${wa}`, "_blank", "noopener"));
	},
});
