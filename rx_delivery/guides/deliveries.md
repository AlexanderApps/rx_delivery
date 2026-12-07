---
title: Deliveries
section: Sell
summary: From the sale to the door: the dispatch board, trips, checking controlled drugs, telling customers.
for: Page: rx-dispatch, DocType: Rx Delivery, DocType: Delivery Trip#trips
order: 40
---

Each order to deliver is an **Rx Delivery**. It's made from the till's **Deliver** button, or
**Create → Delivery** on a submitted Sales Invoice, Delivery Note or Sales Order. A customer's
last address, GPS code and zone are filled in again.

## The dispatch board

Waiting deliveries, by zone. On each card: what to collect, *Controlled*, *Cold chain*, and
*No address* when it needs one before it can go out.

- **Packed**: it's ready.
- **Check & sign** (pharmacists): controlled drugs are checked before they leave; the trip
  can't be submitted without it.
- **Zone**: move it to another zone.

## Trips

Tick the deliveries for a run, pick the courier and **Create trip**: an ERPNext Delivery Trip
with them as stops. Put the stops in order (or **Optimize Route** with a Google key), then
**Submit** when the courier leaves: the deliveries are *Out for delivery*.

- **Tell Customers**: a WhatsApp message to each customer that it's on its way.
- **Send Run by WhatsApp**: the stops, directions, map links and what to collect, to the
  courier (third parties use this instead of the driver page).
- A cancelled trip puts what wasn't delivered back on the board.

## Not delivered

**Try Again** puts it back on the board; **Returned** makes a draft return of the sale to
check and submit.
