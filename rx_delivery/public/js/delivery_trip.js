// Delivery Trip: send the run to the courier by WhatsApp (the handover note for third parties,
// handy for anyone), a run link (the driver page for this trip, no account needed), and the
// driver page link for couriers who log in.
frappe.ui.form.on("Delivery Trip", {
	// cancelled: the stops are back on the dispatch board, but a courier on the road doesn't see
	// the trip go, so offer to tell them
	async after_cancel(frm) {
		if (!(frm.doc.delivery_stops || []).some((s) => s.rx_delivery)) return;
		const m = (await frappe.call("rx_delivery.trips.cancelled_notice", { trip: frm.doc.name })).message;
		if (!m?.stops?.length) return;
		const esc = frappe.utils.escape_html;
		const d = new frappe.ui.Dialog({
			title: __("Trip cancelled: tell {0}", [m.courier || __("the courier")]),
			fields: [
				{
					fieldtype: "HTML",
					options: `<p>${__("{0} delivery(ies) are back on the dispatch board:", [m.stops.length])}</p>
						<ul>${m.stops.map((s) => `<li>${esc(s.name)} · ${esc(s.customer_name || "")}</li>`).join("")}</ul>
						<p class="text-muted small">${__("A courier already out won't see the trip go: tell them to bring these back.")}</p>`,
				},
				{ fieldname: "text", fieldtype: "Small Text", label: __("Message"), default: m.text },
			],
			primary_action_label: m.phone ? __("WhatsApp {0}", [m.courier || ""]) : __("Copy"),
			primary_action: (v) => {
				if (m.phone) window.open(`https://wa.me/${m.phone}?text=${encodeURIComponent(v.text)}`, "_blank", "noopener");
				else frappe.utils.copy_to_clipboard(v.text);
				d.hide();
			},
			secondary_action_label: __("Close"),
			secondary_action: () => d.hide(),
		});
		d.show();
	},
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
		// a run link: the driver page for this trip, for a courier without an account
		if (frm.doc.docstatus === 1 && !["Completed", "Cancelled"].includes(frm.doc.status)) {
			frm.add_custom_button(__("Send Run Link"), () => send_run_link(frm));
			if (frm.doc.rx_link_hash && frappe.datetime.str_to_obj(frm.doc.rx_link_expires) > new Date())
				frm.add_custom_button(__("Stop Run Link"), () =>
					frappe.confirm(__("Stop the run link? The courier can't record with it any more."), async () => {
						await frappe.call({ method: "rx_delivery.run_link.stop", args: { trip: frm.doc.name } });
						frm.reload_doc();
					})
				);
		}
		if (frm.doc.docstatus === 1)
			frm.add_custom_button(__("Driver Page Link"), async () => {
				const r = await frappe.call("rx_delivery.driver.driver_link");
				frappe.utils.copy_to_clipboard(r.message);
			});
	},
});

function send_run_link(frm) {
	const make = async () => {
		const m = (await frappe.call({ method: "rx_delivery.run_link.make", args: { trip: frm.doc.name }, freeze: true })).message;
		frm.reload_doc();
		const d = new frappe.ui.Dialog({
			title: __("Run link for {0}", [m.courier || ""]),
			fields: [
				{ fieldname: "text", fieldtype: "Small Text", label: __("Message"), default: m.text },
				{
					fieldtype: "HTML",
					options: `<p class="text-muted small">${__("The link opens this trip's stops on their phone, to record each delivery: no account needed. Sending a new link stops this one.")}</p>`,
				},
			],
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
	};
	// only the newest link works: say so before replacing one that still works
	if (frm.doc.rx_link_hash && frappe.datetime.str_to_obj(frm.doc.rx_link_expires) > new Date())
		frappe.confirm(
			__("A run link sent earlier works until {0}. Send a new one? The earlier link stops working.", [frappe.datetime.str_to_user(frm.doc.rx_link_expires)]),
			make
		);
	else make();
}
