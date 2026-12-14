"""Pay on Delivery Reconciliation: the Pay on Delivery Clearing account against the sales it holds.

A Pay on Delivery sale puts its amount into the clearing account (the payment mode's account);
the courier's cash-up takes it out (in full), or the sale's return does. So, at any date, the
account's balance should be exactly the Pay on Delivery still open on sales:

    open = paid by Pay on Delivery - returned - cashed up            (per sale)
    account balance = sum of open + other postings (anything else posted to the account)

Each sale still open says why (on the road, delivered and waiting for the cash-up, failed...)
and what to do; a sale taken out twice, or open after its cash-up, is a problem. The summary
shows the balance, what the open sales explain, and the difference (zero when it all agrees)."""

import frappe
from frappe import _
from frappe.utils import date_diff, flt, getdate, nowdate

from rx_delivery import accounts

# what each state needs (indicator, note)
OK, MOVING, ACT, PROBLEM = "green", "blue", "orange", "red"


def execute(filters=None):
	f = frappe._dict(filters or {})
	if not f.company:
		frappe.throw(_("Pick a company."))
	f.to_date = getdate(f.to_date or nowdate())
	account = accounts.clearing(f.company)
	if not account:
		frappe.msgprint(_("No Pay on Delivery account for {0}: Rx Delivery Settings → Set Up for the Till.").format(f.company))
		return columns(), [], None, None, []

	sales = _sales(f, account)
	_cashed_up(f, sales)
	_deliveries(sales)
	balance = flt(
		frappe.db.sql(
			"select sum(debit - credit) from `tabGL Entry` where account=%s and company=%s and is_cancelled=0 and posting_date<=%s",
			(account, f.company, f.to_date),
		)[0][0]
	)
	other = _other_postings(f, account, sales)

	data = []
	for s in sorted(sales.values(), key=lambda s: (s.posting_date, s.sale)):
		s.open = flt(s.paid - s.returned - s.cashed_up, 2)
		s.age = date_diff(f.to_date, s.posting_date)
		s.indicator, s.note = _state(s)
		if s.open or s.indicator != OK or f.show_settled and getdate(s.posting_date) >= getdate(f.from_date or "1900-01-01"):
			data.append(s)
	for o in other:
		data.append(o)

	open_total = flt(sum(s.open for s in sales.values()), 2)
	other_total = flt(sum(o.open for o in other), 2)
	difference = flt(balance - open_total - other_total, 2)
	summary = [
		{"label": _("Account balance"), "value": balance, "datatype": "Currency", "indicator": "blue"},
		{"label": _("Open on sales"), "value": open_total, "datatype": "Currency", "indicator": "blue"},
		{"label": _("Other postings"), "value": other_total, "datatype": "Currency", "indicator": "red" if other_total else "green"},
		{"label": _("Unexplained difference"), "value": difference, "datatype": "Currency", "indicator": "red" if difference else "green"},
		{
			"label": _("Sales needing action"),
			"value": sum(1 for s in sales.values() if s.indicator in (ACT, PROBLEM)),
			"datatype": "Int",
			"indicator": "orange" if any(s.indicator in (ACT, PROBLEM) for s in sales.values()) else "green",
		},
	]
	message = None
	if not difference and not other_total and not any(s.indicator == PROBLEM for s in sales.values()):
		message = _("{0} agrees with the open Pay on Delivery sales.").format(account)
	return columns(), data, message, None, summary


def _sales(f, account) -> dict:
	"""Pay on Delivery paid on each sale (to the clearing account), less its returns'."""
	rows = frappe.db.sql(
		"""select si.name, si.posting_date, si.customer, si.customer_name, si.is_return, si.return_against,
			sum(p.amount) as amount
		from `tabSales Invoice` si join `tabSales Invoice Payment` p on p.parent = si.name and p.parenttype = 'Sales Invoice'
		where si.docstatus = 1 and si.company = %s and si.posting_date <= %s and p.account = %s
		group by si.name""",
		(f.company, f.to_date, account),
		as_dict=True,
	)
	sales = {}
	for r in sorted(rows, key=lambda r: r.is_return):  # sales first, then their returns
		if r.is_return and r.return_against:
			s = sales.get(r.return_against) or _sale(r.return_against)
			if not s:
				continue
			sales[s.sale] = s
			s.returned += -flt(r.amount)  # a return pays back: negative
			s.return_docs.append(r.name)
		else:
			sales[r.name] = frappe._dict(
				sale=r.name, posting_date=r.posting_date, customer=r.customer, customer_name=r.customer_name,
				paid=flt(r.amount), returned=0, cashed_up=0, return_docs=[], cashups=[],
			)  # fmt: skip
	return sales


def _sale(name):
	"""A sale returned in the period whose own Pay on Delivery was before it, or not to this account."""
	r = frappe.db.get_value("Sales Invoice", name, ["name", "posting_date", "customer", "customer_name"], as_dict=True)
	if not r:
		return None
	return frappe._dict(
		sale=r.name, posting_date=r.posting_date, customer=r.customer, customer_name=r.customer_name,
		paid=0, returned=0, cashed_up=0, return_docs=[], cashups=[],
	)  # fmt: skip


def _cashed_up(f, sales) -> None:
	rows = frappe.db.sql(
		"""select l.pay_on_delivery, c.name, d.source
		from `tabRx Cash-up Line` l join `tabRx Courier Cash-up` c on c.name = l.parent
		join `tabRx Delivery` d on d.name = l.delivery
		where c.docstatus = 1 and c.company = %s and c.posting_date <= %s and l.pay_on_delivery != 0 and d.source_type = 'Sales Invoice'""",
		(f.company, f.to_date),
		as_dict=True,
	)
	for r in rows:
		s = sales.get(r.source) or _sale(r.source)
		if not s:
			continue
		sales[s.sale] = s
		s.cashed_up += flt(r.pay_on_delivery)
		s.cashups.append(r.name)


def _deliveries(sales) -> None:
	rows = frappe.get_all(
		"Rx Delivery",
		{"source_type": "Sales Invoice", "source": ("in", list(sales) or [""])},
		["name", "source", "status", "courier", "cashup", "return_doc", "trip", "modified"],
		order_by="modified asc",
	)
	for r in rows:  # the latest delivery of a sale wins (a cancelled one, then a new one)
		s = sales[r.source]
		if not s.get("delivery") or s.delivery_status == "Cancelled" or r.status != "Cancelled":
			s.update(delivery=r.name, delivery_status=r.status, courier=r.courier, delivery_cashup=r.cashup, return_doc=r.return_doc)


def _other_postings(f, account, sales) -> list:
	"""Posted to the clearing account by anything other than these sales, their returns and
	cash-ups: each should be looked at (a hand-made journal entry, a payment...)."""
	known = set(sales)
	for s in sales.values():
		known.update(s.return_docs)
	jes = set(
		frappe.get_all(
			"Rx Courier Cash-up", {"docstatus": 1, "company": f.company, "journal_entry": ("is", "set")}, pluck="journal_entry"
		)
	)
	rows = frappe.db.sql(
		"""select voucher_type, voucher_no, posting_date, sum(debit - credit) as amount, max(remarks) as remarks
		from `tabGL Entry` where account=%s and company=%s and is_cancelled=0 and posting_date<=%s
		group by voucher_type, voucher_no, posting_date""",
		(account, f.company, f.to_date),
		as_dict=True,
	)
	out = []
	for r in rows:
		if (r.voucher_type == "Sales Invoice" and r.voucher_no in known) or (r.voucher_type == "Journal Entry" and r.voucher_no in jes):
			continue
		if not flt(r.amount, 2):
			continue
		out.append(
			frappe._dict(
				sale=None, voucher_type=r.voucher_type, voucher_no=r.voucher_no, posting_date=r.posting_date,
				customer_name=None, open=flt(r.amount, 2), indicator=PROBLEM,
				note=_("Posted to the clearing account by hand or by another document: check it ({0}).").format((r.remarks or "")[:80]),
			)
		)  # fmt: skip
	return out


def _state(s):
	"""(indicator, what's going on / what to do)."""
	if s.open < 0:
		return PROBLEM, _("Taken out more than was paid in (cashed up {0}, returned {1}): check the cash-up and the return.").format(
			flt(s.cashed_up), flt(s.returned)
		)
	if not s.open:
		return OK, _("Settled")
	st, courier = s.get("delivery_status"), s.get("courier") or _("the courier")
	if not s.get("delivery"):
		return PROBLEM, _("No delivery for this sale: make one, or return the sale.")
	if st == "Cancelled":
		return PROBLEM, _("Its delivery was cancelled: deliver it again, or return the sale.")
	if st in ("Pending", "Packed"):
		return MOVING, _("Not sent yet ({0}).").format(_(st))
	if st == "Out for delivery":
		return (ACT if s.age > 1 else MOVING), _("On the road with {0}.").format(courier)
	if st == "Delivered":
		if s.get("delivery_cashup") and frappe.db.get_value("Rx Courier Cash-up", s.delivery_cashup, "docstatus") == 1:
			return PROBLEM, _("Cashed up in {0} but still open: check that cash-up.").format(s.delivery_cashup)
		return ACT, _("Delivered: cash up {0}.").format(courier)
	if st == "Failed":
		return ACT, _("Not delivered: Try Again or Returned on the delivery.")
	if st == "Returned":
		if s.get("return_doc") and frappe.db.get_value("Sales Invoice", s.return_doc, "docstatus") == 0:
			return ACT, _("Returned: submit the sale's return {0}.").format(s.return_doc)
		return ACT, _("Returned: make the sale's return (the money goes back out of the account).")
	return ACT, _("Check the delivery.")


def columns():
	c = lambda fn, label, ft="Data", w=110, opt=None: {"fieldname": fn, "label": _(label), "fieldtype": ft, "width": w, **({"options": opt} if opt else {})}  # noqa: E731
	return [
		c("indicator", "", "Data", 40),
		c("sale", "Sale", "Link", 170, "Sales Invoice"),
		c("posting_date", "Date", "Date", 100),
		c("age", "Days", "Int", 60),
		c("customer_name", "Customer", "Data", 160),
		c("paid", "Pay on Delivery", "Currency", 120),
		c("returned", "Returned", "Currency", 100),
		c("cashed_up", "Cashed Up", "Currency", 100),
		c("open", "Open", "Currency", 110),
		c("delivery", "Delivery", "Link", 140, "Rx Delivery"),
		c("delivery_status", "Delivery Status", "Data", 120),
		c("courier", "Courier", "Link", 130, "Rx Courier"),
		c("note", "What to do", "Data", 360),
		c("voucher_type", "Other: Type", "Data", 120),
		c("voucher_no", "Other: Document", "Dynamic Link", 160, "voucher_type"),
	]
