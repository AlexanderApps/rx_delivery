frappe.query_reports["Deliveries"] = {
	filters: [
		{ fieldname: "from_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.add_days(frappe.datetime.get_today(), -30), reqd: 1 },
		{ fieldname: "to_date", label: __("To"), fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
		{ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company" },
		{ fieldname: "zone", label: __("Zone"), fieldtype: "Link", options: "Rx Delivery Zone" },
		{ fieldname: "courier", label: __("Courier"), fieldtype: "Link", options: "Rx Courier" },
		{ fieldname: "status", label: __("Status"), fieldtype: "Select", options: ["", "Pending", "Packed", "Out for delivery", "Delivered", "Failed", "Returned"] },
		{ fieldname: "payment", label: __("Payment"), fieldtype: "Select", options: ["", "Prepaid", "Collect on delivery", "On account"] },
	],
	formatter(value, row, column, data, default_formatter) {
		if (column.fieldname === "name" && data?.name)
			return `<a href="/desk/rx-delivery/${encodeURIComponent(data.name)}">${frappe.utils.escape_html(data.name)}</a>`;
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "status" && data) {
			const c = { Pending: "orange", Packed: "cyan", "Out for delivery": "blue", Delivered: "green", Failed: "red", Returned: "purple", Cancelled: "gray" }[data.status];
			if (c) value = `<span class="indicator-pill ${c}">${value}</span>`;
		}
		return value;
	},
};
