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
		frm.add_custom_button(__("Tell Customers"), async () => {
			const r = await frappe.call("rx_delivery.messages.for_trip", { trip: frm.doc.name });
			const rows = r.message || [];
			const esc = frappe.utils.escape_html;
			const d = new frappe.ui.Dialog({ title: __("Out for delivery: tell each customer"), size: "large" });
			d.$body.html(
				`<div class="rxd-tell">${rows
					.map(
						(m) => `<div class="rxd-tell-row"><div><b>${m.idx}. ${esc(m.customer)}</b><div class="text-muted small">${esc(m.text)}</div></div>
						${m.url ? `<a class="btn btn-sm btn-default" target="_blank" rel="noopener" href="${esc(m.url)}" data-name="${esc(m.delivery)}">${__("Send")}</a>` : `<span class="text-muted small">${__("No phone")}</span>`}</div>`
					)
					.join("")}</div>
				<style>.rxd-tell-row{display:flex;gap:1rem;align-items:center;justify-content:space-between;padding:.6rem 0;border-bottom:1px solid var(--border-color)}.rxd-tell-row:last-child{border:0}.rxd-tell-row a.sent{opacity:.55}</style>`
			);
			d.$body.find("a[data-name]").on("click", (ev) => {
				ev.currentTarget.classList.add("sent");
				ev.currentTarget.textContent = __("Sent");
				frappe.call("rx_delivery.messages.opened", { name: ev.currentTarget.dataset.name, kind: "out" });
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
