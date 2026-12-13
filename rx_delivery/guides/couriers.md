---
title: Couriers and the driver page
section: Sell
summary: Who delivers, how their runs are recorded (driver page, run link or handover note), and how they're paid.
for: DocType: Rx Courier
order: 41
---

A **courier** is anyone who delivers: an **Employee**, an **External rider**, a **Third
party** (Bolt, Yango) or a **Subcontractor**. Each keeps an ERPNext **Driver** and a
**Vehicle** for trips (made for them: their own bike or car).

## How runs are recorded

**Runs Recorded By:**

- **Driver page** (riders and employees by default): they tick their stops off on their phone.
- **Handover note** (third parties and subcontractors by default): the run is sent to them by
  WhatsApp, and staff record what happened.

Any courier, whatever this says, can also get a **run link** for a trip: the driver page
for that trip, with no account (see below).

## The driver page

Give the courier a **User** (a website user is enough). They get the *Rx Courier* role, open
**/rx-driver** on their phone, and land there when they log in. The trip's **Driver Page
Link** copies the address.

Their stops are in order, each with its delivery number (as on the package label) and, unless
turned off (**Show Items on the Driver Page**, or **Items on Driver Page** on the delivery),
what's in it. Each has **Call**, **WhatsApp**, **On my way** (a message to the
customer) and **Map**.

- **Delivered**: the customer's **delivery code** when asked for (checked there and then; with
  no data, when back online), how they paid (**Cash**, **MoMo**, **Not paid**) and the amount, who received
  it, a **photo** and a **signature** if wanted; controlled drugs: their **ID** and **name**.

- **Not delivered**: why (not home, wrong address, refused, couldn't pay, unreachable, other).

No data? It keeps what they record and sends it when they're back online.

## Run link (no account)

For a courier without a login (a Bolt or Yango rider, a stand-in): on the submitted trip,
**Send Run Link** opens WhatsApp with a message and a private link. They tap it and get the
driver page for that trip only, and record each stop themselves (**Delivered** / **Not
delivered**, with the same checks: delivery code, payment, ID for controlled drugs). Each
delivery's timeline says it was recorded with the run link.

- The link works for **Run Link Works For (Hours)** (Rx Delivery Settings, 24 by default).
- With **One Phone per Run Link** (on by default), it works only on the first phone that opens
  it: a forwarded link doesn't work. A courier who changes phone needs a new link.
- **Send Run Link** again makes a new link and the earlier one stops; **Stop Run Link** stops
  it. Cancelling the trip stops it too (the page tells them to bring the packages back).
- With **Ask for a Delivery Code** on, a link in the wrong hands still can't mark a delivery
  done: it needs the customer's code.

## Third parties (handover note)

On the trip: **Send Run by WhatsApp**: each stop with the customer, phone, directions, GPS,
map link, what to collect and any ID or cold-chain note, and the total to collect. When they
report back, record each stop on the delivery: **Record → Delivered / Not Delivered**.

## Pay

- **Pay Basis**: Per delivery, Per trip, Per km (the trip's estimated distance) or Share of
  fee (%). Empty: not paid per run (employees aren't).

- **Keep Pay Out of Collections**: they keep their pay from the cash they collected.
- **Supplier**: who the pay is owed to; made at their first cash-up when empty.

The **Cash-up** button starts their cash-up.
