// A phone number as wa.me wants it: digits, local numbers with the country code (024… → 23324…)
window.rx_delivery_wa = function (phone) {
	let d = String(phone || "").replace(/[^\d]/g, "");
	const cc = String(frappe?.boot?.rx_delivery?.cc || "").replace(/[^\d]/g, "");
	if (cc && d.startsWith("0")) d = cc + d.replace(/^0+/, "");
	return d;
};
