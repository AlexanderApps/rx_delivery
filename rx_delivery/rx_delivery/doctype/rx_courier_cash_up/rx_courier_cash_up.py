"""A courier's cash-up: what they delivered since the last one, what they collected (cash,
MoMo), what they earned, and what they hand in.

On submit:
- their pay (not employees): a Purchase Invoice from their Supplier (made when empty);
- a Journal Entry:
    Dr cash / MoMo accounts             what was handed in
    Dr their Supplier (payable)         their pay, when it's kept out of collections
    Dr Courier Shortfalls               short (credit when over)
    Dr Debtors (customer, the sale)     a Pay on Delivery sale they didn't collect: now owed
    Cr Pay on Delivery Clearing         each Pay on Delivery sale, in full
    Cr Debtors (customer[, the sale])   collected beyond Pay on Delivery (an invoice due; an order's
                                        is an advance against it)
Cancel reverses both and frees the deliveries."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, fmt_money

from rx_delivery import accounts


class RxCourierCashup(Document):
	def validate(self):
		self._courier()
		self._defaults()
		self._check_lines()
		self.cash_collected = sum(flt(r.collected) for r in self.lines if r.method == "Cash")
		self.momo_collected = sum(flt(r.collected) for r in self.lines if r.method == "MoMo")
		self.total_collected = sum(flt(r.collected) for r in self.lines)
		if self.kind == "Employee":
			self.earned = 0
		self.expected = flt(self.total_collected) - (flt(self.earned) if self.net_at_cashup else 0)
		self.shortfall = flt(self.expected - flt(self.handed_cash) - flt(self.handed_momo), 2)
		if flt(self.handed_cash) and not self.cash_account:
			frappe.throw(_("Say which account the cash goes into."))
		if flt(self.handed_momo) and not self.momo_account:
			frappe.throw(_("Say which account the MoMo goes into."))

	def _courier(self):
		c = frappe.db.get_value("Rx Courier", self.courier, ["kind", "pay_basis", "pay_rate", "net_at_cashup", "supplier"], as_dict=True)
		if not c:
			frappe.throw(_("Courier {0} not found.").format(self.courier))
		self.kind, self.pay_basis, self.pay_rate = c.kind, c.pay_basis, c.pay_rate
		self.net_at_cashup = 0 if c.kind == "Employee" else c.net_at_cashup
		if not self.supplier and c.kind != "Employee":
			self.supplier = c.supplier

	def _defaults(self):
		s = frappe.get_cached_doc("Rx Delivery Settings")
		if not self.cash_account and s.cash_mode:
			self.cash_account = accounts.mode_account(s.cash_mode, self.company)
		if not self.momo_account and s.momo_mode:
			self.momo_account = accounts.mode_account(s.momo_mode, self.company)
		if not self.expense_account:
			self.expense_account = accounts.ensure(self.company, accounts.EXPENSE)
		if not self.shortfall_account:
			self.shortfall_account = accounts.ensure(self.company, accounts.SHORTFALL)

	def _check_lines(self):
		names = [r.delivery for r in self.lines]
		if len(names) != len(set(names)):
			frappe.throw(_("A delivery is in this cash-up twice."))
		for r in self.lines:
			d = frappe.db.get_value("Rx Delivery", r.delivery, ["courier", "status", "cashup", "company"], as_dict=True)
			if not d or d.courier != self.courier or d.status != "Delivered" or d.company != self.company:
				frappe.throw(_("Row {0}: {1} isn't a delivery {2} made for {3}.").format(r.idx, r.delivery, self.courier, self.company))
			if d.cashup and d.cashup != self.name and frappe.db.get_value("Rx Courier Cash-up", d.cashup, "docstatus") == 1:
				frappe.throw(_("Row {0}: {1} is already in cash-up {2}.").format(r.idx, r.delivery, d.cashup))

	@frappe.whitelist()
	def fill(self):
		"""The courier's deliveries since their last cash-up, and their pay."""
		self._courier()
		# the company of what they still have to cash up, when the one given has nothing
		waiting = {"courier": self.courier, "status": "Delivered", "cashup": ("is", "not set")}
		theirs = frappe.db.get_value("Rx Delivery", waiting, "company", order_by="delivered_at asc")
		if theirs and (not self.company or not frappe.db.exists("Rx Delivery", {**waiting, "company": self.company})):
			if self.company != theirs:
				self.cash_account = self.momo_account = self.expense_account = self.shortfall_account = None
			self.company = theirs
		self.company = self.company or frappe.defaults.get_user_default("Company")
		self.set("lines", [])
		rows = frappe.get_all(
			"Rx Delivery",
			{"courier": self.courier, "status": "Delivered", "company": self.company, "cashup": ("is", "not set")},
			["name", "customer_name", "trip", "delivered_at", "collected_method", "collected_amount", "fee", "source_type", "source"],
			order_by="delivered_at asc",
		)
		for r in rows:
			self.append(
				"lines",
				{
					"delivery": r.name,
					"customer_name": r.customer_name,
					"trip": r.trip,
					"delivered_at": r.delivered_at,
					"method": r.collected_method or "",
					"collected": flt(r.collected_amount) if r.collected_method in ("Cash", "MoMo") else 0,
					"pay_on_delivery": accounts.pay_on_delivery(r.source) if r.source_type == "Sales Invoice" else 0,
					"fee": flt(r.fee),
				}
			)
		self.earned, self.pay_note = pay(self)
		self._courier()
		self._defaults()
		self.cash_collected = sum(flt(r.collected) for r in self.lines if r.method == "Cash")
		self.momo_collected = sum(flt(r.collected) for r in self.lines if r.method == "MoMo")
		if not self.handed_cash:
			self.handed_cash = max(0, flt(self.cash_collected) - (flt(self.earned) if self.net_at_cashup else 0))
		self.handed_momo = self.handed_momo or flt(self.momo_collected)
		self.validate()

	def on_submit(self):
		if not self.lines:
			frappe.throw(_("Nothing to cash up."))
		if flt(self.earned) > 0 and self.kind != "Employee":
			self.db_set("purchase_invoice", self._purchase_invoice())
		je = self._journal_entry()
		if je:
			self.db_set("journal_entry", je)
		for r in self.lines:
			frappe.db.set_value("Rx Delivery", r.delivery, "cashup", self.name)

	def on_cancel(self):
		for dt, field in (("Journal Entry", "journal_entry"), ("Purchase Invoice", "purchase_invoice")):
			name = self.get(field)
			if name and frappe.db.get_value(dt, name, "docstatus") == 1:
				frappe.get_doc(dt, name).cancel()
		frappe.db.sql("update `tabRx Delivery` set cashup=null where cashup=%s", self.name)

	# ---- postings ------------------------------------------------------------------------
	def _purchase_invoice(self) -> str:
		if not self.supplier:
			self.db_set("supplier", accounts.supplier_for(self.courier))
		accounts.invoice_without_order(self.supplier)
		pi = frappe.get_doc(
			{
				"doctype": "Purchase Invoice",
				"supplier": self.supplier,
				"company": self.company,
				"posting_date": self.posting_date,
				"set_posting_time": 1,
				"bill_no": self.name,
				"remarks": _("Deliveries, cash-up {0}").format(self.name),
				"items": [
					{
						"item_code": accounts.pay_item(),
						"qty": 1,
						"rate": flt(self.earned),
						"expense_account": self.expense_account,
						"description": _("{0} deliveries: {1}").format(len(self.lines), self.pay_note or ""),
					}
				],
			}
		)
		pi.flags.ignore_permissions = True
		pi.insert()
		pi.submit()
		return pi.name

	def _journal_entry(self) -> str | None:
		company = self.company
		clearing = accounts.clearing(company)
		receivable = frappe.get_cached_value("Company", company, "default_receivable_account")
		rows = []

		def add(account, debit=0, credit=0, **kw):
			if flt(debit, 2) or flt(credit, 2):
				rows.append({"account": account, "debit_in_account_currency": flt(debit, 2), "credit_in_account_currency": flt(credit, 2), **kw})

		add(self.cash_account, debit=self.handed_cash)
		add(self.momo_account, debit=self.handed_momo)
		if self.net_at_cashup and flt(self.earned) and self.purchase_invoice:
			from erpnext.accounts.party import get_party_account

			add(
				get_party_account("Supplier", self.supplier, company),
				debit=self.earned,
				party_type="Supplier",
				party=self.supplier,
				reference_type="Purchase Invoice",
				reference_name=self.purchase_invoice,
			)
		if flt(self.shortfall) > 0:
			add(self.shortfall_account, debit=self.shortfall)
		elif flt(self.shortfall) < 0:
			add(self.shortfall_account, credit=-flt(self.shortfall))
		for r in self.lines:
			d = frappe.db.get_value("Rx Delivery", r.delivery, ["customer", "source_type", "source"], as_dict=True)
			collected, pod = flt(r.collected), flt(r.pay_on_delivery)
			if d.source_type == "Sales Invoice":
				ref = {"reference_type": "Sales Invoice", "reference_name": d.source}
			elif d.source_type == "Sales Order":
				ref = {"reference_type": "Sales Order", "reference_name": d.source, "is_advance": "Yes"}  # paid before it's invoiced
			else:
				ref = {"is_advance": "Yes"}
			party = {"party_type": "Customer", "party": d.customer}
			debit_to = frappe.db.get_value("Sales Invoice", d.source, "debit_to") if d.source_type == "Sales Invoice" else receivable
			if pod:
				if not clearing:
					frappe.throw(_("No Pay on Delivery account for {0}: Rx Delivery Settings → Set Up for the Till.").format(company))
				add(clearing, credit=pod)
				if collected < pod:
					add(debit_to, debit=pod - collected, **party, **ref)  # not paid at the door: the customer owes it
				elif collected > pod:
					add(debit_to, credit=collected - pod, **party, **ref)
			elif collected:
				add(debit_to, credit=collected, **party, **ref)
		if not rows:
			return None
		je = frappe.get_doc(
			{
				"doctype": "Journal Entry",
				"voucher_type": "Journal Entry",
				"company": company,
				"posting_date": self.posting_date,
				"user_remark": _("Courier cash-up {0}: {1}, collected {2}").format(
					self.name, self.courier, fmt_money(self.total_collected, currency=frappe.get_cached_value("Company", company, "default_currency"))
				),
				"accounts": rows,
			}
		)
		je.flags.ignore_permissions = True
		je.insert()
		je.submit()
		return je.name


def pay(doc) -> tuple[float, str]:
	"""What the courier earned for these deliveries, and how it was worked out."""
	basis, rate, n = doc.pay_basis, flt(doc.pay_rate), len(doc.lines)
	if doc.kind == "Employee" or not basis or not rate:
		return 0, _("Not paid per run")
	if basis == "Per delivery":
		return rate * n, _("{0} × {1}").format(n, rate)
	if basis == "Per trip":
		trips = len({r.trip for r in doc.lines if r.trip})
		return rate * trips, _("{0} trip(s) × {1}").format(trips, rate)
	if basis == "Per km":
		trips = {r.trip for r in doc.lines if r.trip}
		km = sum(flt(frappe.db.get_value("Delivery Trip", t, "total_distance")) for t in trips)
		return flt(rate * km, 2), _("{0} km × {1} (the trips' estimated distance)").format(km, rate)
	if basis == "Share of fee":
		fees = sum(flt(r.fee) for r in doc.lines)
		return flt(fees * rate / 100, 2), _("{0}% of fees {1}").format(rate, fees)
	return 0, ""
