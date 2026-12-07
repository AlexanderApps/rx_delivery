frappe.ui.form.on("Rx Courier Cash-up", {
	setup(frm) {
		for (const f of ["cash_account", "momo_account"])
			frm.set_query(f, () => ({ filters: { company: frm.doc.company, is_group: 0, account_type: ["in", ["Cash", "Bank"]] } }));
		for (const f of ["expense_account", "shortfall_account"]) frm.set_query(f, () => ({ filters: { company: frm.doc.company, is_group: 0 } }));
	},
	onload(frm) {
		// the company comes from the courier's deliveries (fill)
		if (frm.is_new() && frm.doc.courier && !(frm.doc.lines || []).length) frm.trigger("fill");
	},
	refresh(frm) {
		if (frm.doc.docstatus === 0 && frm.doc.courier) frm.add_custom_button(__("Get Deliveries"), () => frm.trigger("fill"));
		frm.dashboard.clear_headline();
		const s = frm.doc.shortfall;
		if (frm.doc.docstatus < 2 && (frm.doc.lines || []).length) {
			const cur = frappe.get_doc(":Company", frm.doc.company)?.default_currency;
			const msg = !s
				? __("Handed in what was expected.")
				: s > 0
					? __("Short by {0}: posted to Courier Shortfalls.", [format_currency(s, cur)])
					: __("Over by {0}: posted to Courier Shortfalls.", [format_currency(-s, cur)]);
			frm.dashboard.set_headline(msg, !s ? "green" : s > 0 ? "red" : "orange");
		}
	},
	courier(frm) {
		if (frm.is_new()) frm.doc.company = null; // theirs
		frm.trigger("fill");
	},
	company(frm) {
		if (frm.doc.courier) frm.trigger("fill");
	},
	async fill(frm) {
		if (!frm.doc.courier || frm.doc.docstatus !== 0 || frm._rx_filling) return;
		frm._rx_filling = true;
		frm.doc.handed_cash = 0;
		frm.doc.handed_momo = 0;
		try {
			await frm.call({ method: "fill", doc: frm.doc, freeze: true });
		} catch (e) {
			/* the message is shown */
		} finally {
			frm._rx_filling = false;
		}
		frm.refresh_fields();
		frm.trigger("refresh");
	},
	earned: (frm) => frm.trigger("recalc"),
	handed_cash: (frm) => frm.trigger("recalc"),
	handed_momo: (frm) => frm.trigger("recalc"),
	recalc(frm) {
		const expected = (frm.doc.total_collected || 0) - (frm.doc.net_at_cashup ? frm.doc.earned || 0 : 0);
		frm.set_value("expected", expected);
		frm.set_value("shortfall", Math.round((expected - (frm.doc.handed_cash || 0) - (frm.doc.handed_momo || 0)) * 100) / 100);
	},
});
