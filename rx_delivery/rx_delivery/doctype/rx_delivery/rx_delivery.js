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
		if (wa) frm.add_custom_button(__("Message: {0}", [__({ "Out for delivery": "Out for delivery", Delivered: "Delivered", Failed: "Not delivered" }[d.status] || "Out for delivery")]), () => rxd_message(frm), __("Contact"));
		if (d.phone) frm.add_custom_button(__("Call"), () => (window.location.href = `tel:${d.phone}`), __("Contact"));
		const q = d.latitude && d.longitude ? `${d.latitude},${d.longitude}` : d.gps_code || "";
		if (q) frm.add_custom_button(__("Map"), () => window.open(`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(q)}`, "_blank", "noopener"), __("Contact"));
		if (open && !d.trip)
			frm.add_custom_button(__("Cancel Delivery"), () =>
				frappe.confirm(__("Cancel this delivery?"), () => frappe.call(RXD + "cancel", { name: d.name }).then(() => frm.reload_doc()))
			);
		if (d.status === "Out for delivery") {
			frm.add_custom_button(__("Delivered"), () => rxd_delivered(frm), __("Record"));
			frm.add_custom_button(__("Not Delivered"), () => rxd_failed(frm), __("Record"));
		}
		if (d.status === "Failed") {
			frm.add_custom_button(__("Try Again"), () =>
				frappe.call("rx_delivery.driver.try_again", { name: d.name }).then(() => frm.reload_doc())
			);
			frm.add_custom_button(__("Returned"), () =>
				frappe.confirm(
					d.source_type === "Sales Order"
						? __("Mark it returned? (A Sales Order moved no stock: nothing to reverse.)")
						: __("It came back: mark it returned and make a draft return of {0} to put the stock back?", [d.source]),
					async () => {
						const r = await frappe.call("rx_delivery.driver.returned", { name: d.name });
						if (r.message) frappe.set_route("Form", d.source_type, r.message);
						else frm.reload_doc();
					}
				)
			);
		}
		if (d.return_doc) frm.add_custom_button(__("Return {0}", [d.return_doc]), () => frappe.set_route("Form", d.source_type, d.return_doc), __("View"));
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

// Recording a run from the desk (a third party's handover, or for a courier)
function rxd_delivered(frm) {
	const d = frm.doc;
	const collect = d.payment === "Collect on delivery" && d.amount_to_collect;
	const fields = [];
	if (d.delivery_code && frappe.boot.rx_delivery?.ask_code)
		fields.push({
			fieldname: "code", fieldtype: "Data", label: __("Delivery Code (from the customer)"), length: 4,
			description: __("Leave it empty to record the delivery without the code (noted on the delivery)."),
		});
	if (collect)
		fields.push(
			{ fieldname: "collected_method", fieldtype: "Select", label: __("Paid As"), options: ["", "Cash", "MoMo", "Not collected"], reqd: 1 },
			{ fieldname: "collected_amount", fieldtype: "Currency", label: __("Collected"), default: d.amount_to_collect, depends_on: "eval:doc.collected_method!='Not collected'" }
		);
	fields.push({ fieldname: "received_by", fieldtype: "Data", label: __("Received By"), reqd: d.controlled ? 1 : 0 });
	if (d.controlled) fields.push({ fieldname: "id_checked", fieldtype: "Check", label: __("Their ID was checked") });
	const dlg = new frappe.ui.Dialog({
		title: __("Delivered: {0}", [d.customer_name]),
		fields,
		primary_action_label: __("Delivered"),
		primary_action: async (v) => {
			if (d.controlled && !v.id_checked) return frappe.msgprint(__("Controlled drugs: the recipient's ID must be checked."));
			await frappe.call("rx_delivery.driver.delivered", { name: d.name, ...v });
			dlg.hide();
			frm.reload_doc();
		},
	});
	dlg.show();
}

function rxd_failed(frm) {
	const dlg = new frappe.ui.Dialog({
		title: __("Not delivered: {0}", [frm.doc.customer_name]),
		fields: [
			{ fieldname: "reason", fieldtype: "Select", label: __("Why"), options: ["", "Not home", "Wrong address", "Refused", "Couldn't pay", "Unreachable", "Other"], reqd: 1 },
			{ fieldname: "note", fieldtype: "Small Text", label: __("What happened") },
		],
		primary_action_label: __("Not Delivered"),
		primary_action: async (v) => {
			await frappe.call("rx_delivery.driver.failed", { name: frm.doc.name, ...v });
			dlg.hide();
			frm.reload_doc();
		},
	});
	dlg.show();
}

// The message that fits now (Rx Delivery Settings' wording), checked and sent through WhatsApp
async function rxd_message(frm) {
	const r = await frappe.call("rx_delivery.messages.for_delivery", { name: frm.doc.name });
	const m = (r.message || [])[0];
	if (!m?.phone) return frappe.msgprint(__("No phone number for this delivery."));
	const dlg = new frappe.ui.Dialog({
		title: m.label,
		fields: [{ fieldname: "text", fieldtype: "Small Text", label: __("Message"), default: m.text }],
		primary_action_label: __("Open WhatsApp"),
		primary_action: (v) => {
			window.open(`https://wa.me/${m.phone}?text=${encodeURIComponent(v.text)}`, "_blank", "noopener");
			frappe.call("rx_delivery.messages.opened", { name: frm.doc.name, kind: m.kind });
			dlg.hide();
		},
	});
	dlg.show();
}
