// Rx Delivery list: a colour per status, the same as the dispatch board and the till
const RX_DELIVERY_COLOURS = {
	Pending: "orange",
	Packed: "cyan",
	"Out for delivery": "blue",
	Delivered: "green",
	Failed: "red",
	Returned: "purple",
	Cancelled: "gray",
};

frappe.listview_settings["Rx Delivery"] = {
	add_fields: ["status"],
	has_indicator_for_draft: true,
	get_indicator(doc) {
		const colour = RX_DELIVERY_COLOURS[doc.status];
		return colour ? [__(doc.status), colour, `status,=,${doc.status}`] : null;
	},
};
