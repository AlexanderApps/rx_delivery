---
title: Couriers and the driver page
section: Sell
summary: Who delivers, how their runs are recorded (driver page or handover note), and how they're paid.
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
