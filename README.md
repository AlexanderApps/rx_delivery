# Rx Delivery

Guides: [admin guide](docs/admin-guide.md) (install, set up, the books, roles) · [user guide](docs/user-guide.md) (cashiers, dispatchers, pharmacists, couriers, cash-up).
In the desk (with rx_setup): the **Guide** button on each delivery screen and report, and the Guide page (`/desk/rx-guide`), from `rx_delivery/guides/`.

Pharmacy deliveries on ERPNext, from the till to the door, with any courier: an employee, an
external rider, a third party (Bolt, Yango) or a subcontractor.

- **Rx Delivery**: one per order to deliver, made from a Sales Invoice (a POS sale), a Delivery
  Note or a Sales Order (Create → Delivery). It carries the address, GhanaPost GPS code,
  landmark, phone, zone and fee, whether to collect on delivery, and flags controlled drugs
  (a pharmacist checks and signs before it leaves) and cold-chain items.
- **Dispatch board** (`/desk/rx-dispatch`): what's waiting, by zone. Tick some, pick a courier
  and a draft **Delivery Trip** is made with them as stops. Trips, drivers, vehicles and route
  planning stay ERPNext's own; each stop links its Rx Delivery.
- **Rx Courier**: keeps an ERPNext Driver and a Vehicle in step (made for couriers using their
  own bike or car), how their runs are recorded (driver page or handover note) and how they're
  paid.

- **At the till** (POS Next): a **Deliver** button on the left rail opens a short form
  (phone, address or directions, landmark, GhanaPost GPS, zone, fee: the zone's price,
  changeable by distance). The fee goes on the cart as the Delivery Fee item; the details go
  with the sale, online or synced later from offline, and its Rx Delivery is made when the
  sale is submitted. If the customer pays the courier, the cashier takes payment as
  **Pay on Delivery** (a Cash-type clearing account, emptied at the courier's cash-up). A sale
  paid by Pay on Delivery always gets a delivery, details or not.
- **Rx Delivery Settings → Set Up for the Till** makes what's missing: the Delivery Fee item,
  the Pay on Delivery payment mode with a clearing account per company, and adds it to every
  POS Profile.

- **Driver page** (`/rx-driver`, on the courier's phone): couriers with a login (Rx Courier
  → User; they get the Rx Courier role, no desk) see their runs with Call, WhatsApp, "On my
  way" and Map, and record each stop: **Delivered** (who received it, cash / MoMo collected,
  photo, signature; ID and name for controlled drugs) or **Not delivered** (why). Offline,
  it keeps what they record and sends it when they're back online.
- **Third parties** (handover note): **Send Run by WhatsApp** on the Delivery Trip sends the
  stops, directions, map links and what to collect; staff record what happened with
  **Record → Delivered / Not Delivered** on each delivery.
- **Not delivered**: **Try Again** puts it back on the board; **Returned** makes a draft
  return of the sale so the stock goes back.

- **Cash-up** (Rx Courier Cash-up; "To cash up" on the dispatch board, or Cash-up on the
  courier): their deliveries since the last one, cash and MoMo collected, their pay (per
  delivery, trip, km or a share of the fee; editable) and what they hand in. On submit:
  - non-employees' pay: a Purchase Invoice from their Supplier (made when empty);
  - a Journal Entry: handed in → cash / MoMo; each Pay on Delivery sale cleared from the
    clearing account (not paid at the door → the customer owes it, on their invoice);
    collected beyond that → the customer's invoice, or an advance on their order; the
    courier's pay kept out of collections when set; short or over → Courier Shortfalls.
  Cancelling reverses both and frees the deliveries.

- **Messages to customers** (WhatsApp links): the wording is in Rx Delivery Settings, with
  fill-ins ({customer} {pharmacy} {courier} {courier_phone} {amount} {reason}).
  **Tell Customers** on a Delivery Trip lists each stop with Send; each delivery has the
  message that fits its status; the driver page's "On my way" uses its own. Opening one notes
  it in the delivery's timeline. An SMS provider can later send the same wording.
- **Reports**: *Deliveries* (each delivery: zone, courier, status, money, sale → door and
  on-the-road minutes; a status chart and summary) and *Courier Performance* (runs,
  delivered / not, delivered %, average time on the road, collected, earned, short, still
  to cash up).

Statuses follow the trip: Pending → Packed → Out for delivery (trip submitted) → Delivered
(stop ticked Visited); a cancelled trip puts what wasn't delivered back on the board.

Switched on and off with rx_setup (Rx Setup Settings → Features → Delivery).

A courier's pay rate and a zone's fees can't be below zero, however they're saved.

## For Rx UI: `rx_delivery.ui_api`

Rx UI (the /rx app) uses rx_delivery only through `rx_delivery/ui_api.py`: what it imports and the endpoints its Deliveries page calls (`rx_delivery.ui_api.<name>`). Everything
else may change freely. `tests/test_ui_api.py` records every name there and its parameters;
a change that breaks it bumps `ui_api.CONTRACT`, updates the record, and raises Rx UI's
minimum for rx_delivery.

`ui_api.report_definitions()` (`report_defs.py`) lists the rx_delivery reports Rx UI shows in its Reports workspace: Deliveries, Courier Performance, Pay on Delivery Reconciliation. rx_ui runs them through Frappe's report runner, so their roles and Rx Delivery's record rules hold. Add a report there.
