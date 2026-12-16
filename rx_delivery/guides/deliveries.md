---
title: Deliveries
section: Sell
summary: From the sale to the door: the dispatch board, controlled drugs, trips, telling customers, what wasn't delivered.
for: Page: rx-dispatch, DocType: Rx Delivery, DocType: Delivery Trip#trips
order: 40
---

Each order to deliver is an **Rx Delivery**: made from the till's **Deliver** button, or
**Create → Delivery** on a submitted Sales Invoice, Delivery Note or Sales Order (it fills in
the customer, address, phone, items and whether to collect what's unpaid). Or **New
Delivery** on the dispatch board.

**Sales Orders, tracked only** (wholesale, special orders): a delivery made from a Sales Order
that isn't billed yet is **On account** by default: nothing to collect, no zone fee. It goes
through the board, trips, the driver page and the delivery code like any other; it moves no
stock and bills nothing, so make the Delivery Note and Sales Invoice as usual. To have couriers
collect the order total instead: **Deliveries from Sales Orders → Collect on delivery** in Rx
Delivery Settings. **Payment** on the delivery can always be changed.

**Transfers between branches** (with RxPharm's Rx Setup): **Create → Delivery** on a Stock
Entry sent through transit (Add to Transit, as a branch's stock request is). The delivery goes
to the receiving branch: its name, shop address and phone, nothing to collect. **Delivered**
only records the hand-over: the stock reaches the branch's shelf when its Branch Manager or
Pharmacist presses **Receive** on the Stock Entry, and the branch is told in chat to do so.

| Status | Means |
|---|---|
| **Pending** | Waiting for a courier |
| **Packed** | Ready to go |
| **Out for delivery** | On a submitted trip |
| **Delivered** | Recorded at the door (by the courier, or staff for a third party) |
| **Failed** | Not delivered, with why |
| **Returned** | It came back; the sale's return puts the stock back |

## The dispatch board

Rx Home → **Deliveries**. Waiting deliveries, by zone. On each card:

- **Collect GH₵…**, **Prepaid** or **On account** (nothing to collect);
- **Controlled · needs a pharmacist** / **Controlled · checked**; **Cold chain**;
- **No address**: it can't go on a trip until it has one.

Buttons: **Packed**, **Check & sign** (pharmacists), **Zone** (move it), **WhatsApp**.

On the right: **To cash up** (couriers holding money) and **Trips under way**. The menu has
Couriers, Zones, all deliveries, cash-ups and the reports.

## Controlled drugs and cold chain

A delivery with a controlled drug is marked **Controlled**. A pharmacist (Rx Care
Pharmacist, Controlled Drugs Officer) checks the bag and presses **Check & Sign**: a trip
can't be submitted until each controlled delivery on it is signed. At the door the courier
checks the recipient's **ID** and writes their **name**.

**Cold chain** items: pack in an icebox; the courier sees *Keep cold*.

## Trips

Tick the deliveries (or a zone's box), pick the **courier**, **Create trip**: a draft
**Delivery Trip** with them as stops.

1. Put the stops in order, or **Optimize Route** if a Google Maps key is set.
2. **Tell Customers**: a WhatsApp message to each customer that it's on its way.
3. **Submit** when the courier leaves: the deliveries are *Out for delivery*.
4. Third parties: **Send Run by WhatsApp** (see *Couriers and the driver page*).

Taken off a draft trip, a delivery goes back on the board. Cancelling a submitted trip puts
what wasn't delivered back on the board, with a note in each delivery's timeline, and offers a
WhatsApp to the courier listing the stops to bring back. The trip completes by itself when every stop is done.

## Delivery code (optional)

Off unless **Ask for a Delivery Code** is ticked in Rx Delivery Settings. Then each delivery
gets a 4-digit **Delivery Code** (on the delivery). The customer gets it in the **Out for
Delivery** message (or you tell them); the courier never sees it. At the door the courier asks
for it and enters it to record **Delivered**: a wrong code is refused, and after 5 wrong tries
the courier must call the pharmacy. Staff recording a delivery can enter the code, or leave it
empty: the delivery is then noted *without the delivery code*. **Code Confirmed** shows which.

## Recording at the door

Couriers with a login record it on their phone. For others, on the delivery: **Record →
Delivered** (the delivery code if asked for, how it was paid, who received it, ID for
controlled drugs) or **Record → Not
Delivered** (why).

## When it isn't delivered

On a **Failed** delivery:

- **Try Again**: back on the board (the failure stays in its timeline);
- **Returned**: it came back. A draft return of the sale opens; check it and submit to put the
  stock back. A Sales Order moved no stock: nothing to reverse. A transfer's stock stays in
  the receiving branch's In Transit warehouse until it's sent again or received.

## Messages to customers

**Contact → Message** offers the message for the delivery's status (out for delivery,
delivered, not delivered), with the pharmacy's wording, to check and send by WhatsApp. When
there's money to collect, it asks the customer to have it ready. Each one opened is noted in
the timeline.
