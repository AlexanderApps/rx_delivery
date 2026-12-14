// Pay on Delivery Reconciliation: the clearing account against the open Pay on Delivery sales
// (rx_delivery/report/pay_on_delivery_reconciliation).
frappe.query_reports["Pay on Delivery Reconciliation"] = {
	filters: [
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company"), reqd: 1 },
		{ fieldname: "to_date", label: __("As At"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "show_settled", label: __("Show Settled Sales"), fieldtype: "Check", default: 0 },
		{
			fieldname: "from_date",
			label: __("Settled Since"),
			fieldtype: "Date",
			default: frappe.datetime.add_days(frappe.datetime.get_today(), -30),
			depends_on: "eval:doc.show_settled",
		},
	],
	formatter(value, row, column, data, default_formatter) {
		if (column.fieldname === "indicator" && data?.indicator) return `<span class="indicator ${data.indicator}"></span>`;
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "open" && data && Math.abs(data.open) > 0.004) value = `<b>${value}</b>`;
		if (column.fieldname === "note" && data && ["red", "orange"].includes(data.indicator))
			value = `<span class="text-${data.indicator === "red" ? "danger" : "warning"}">${value}</span>`;
		return value;
	},
};
