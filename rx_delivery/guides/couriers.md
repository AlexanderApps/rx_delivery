---
title: Couriers and cash-up
section: Sell
summary: Couriers, the driver page, recording a run, and cashing up what they collected.
for: DocType: Rx Courier, DocType: Rx Courier Cash-up, Report: Courier Performance
order: 41
---

A **courier** is anyone who delivers: an employee, an external rider, a third party (Bolt,
Yango) or a subcontractor. Each keeps an ERPNext Driver and Vehicle for trips (made for them).

## Recording a run

- **Driver page** (riders and employees): give the courier a **User**. They open
  `/rx-driver` on their phone (they land there when they log in) and tick each stop off:
  **Delivered** (how it was paid, who took it, photo and signature if wanted; ID and name for
  controlled drugs) or **Not delivered** (why). It works without data and sends later.
- **Handover note** (third parties): send the run by WhatsApp from the trip; when they report
  back, record each stop with **Record → Delivered / Not Delivered** on the delivery.

## Pay

**Pay Basis**: per delivery, per trip, per km (the trip's estimated distance) or a share of
the fee. Employees aren't paid per run. **Keep Pay Out of Collections**: the courier keeps
their pay from the cash they collected.

## Cash-up

New **Rx Courier Cash-up** (or *To cash up* on the dispatch board): pick the courier and their
deliveries since the last cash-up come in, with cash and MoMo collected and their pay. Enter
what they hand in; short or over shows at the top. **Submit** posts:

- their pay: a Purchase Invoice from their Supplier (made at the first cash-up);
- the money in: cash and MoMo accounts; Pay on Delivery sales cleared; a sale not paid at the
  door goes on the customer's account;
- short or over: *Courier Shortfalls*.

Cancel reverses it.
