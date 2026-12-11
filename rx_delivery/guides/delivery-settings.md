---
title: Delivery settings
section: Settings
summary: Setting up deliveries: the till, zones, couriers, messages, who can do what.
for: DocType: Rx Delivery Settings
order: 40
---

Deliveries come with the **rx_delivery** app, switched on and off in **Rx Setup Settings →
Features → Delivery**. Off: hidden from everyone but Administrator; records are kept.

## Setting up

1. **Set Up for the Till** (on this form). It makes what's missing and lists what it did:
   - the **Delivery Fee** item;
   - the **Pay on Delivery** payment mode, with a *Pay on Delivery Clearing* account (Cash
     type) for each company;
   - Pay on Delivery on every till;
   - where couriers' **cash** and **MoMo** go (used by cash-ups).
2. **Zones**: each area with its suggested fee, per-km rate and neighbourhoods.
3. **Couriers**: see *Couriers and the driver page*.
4. Who dispatches: the **Rx Dispatcher** role (in rx_setup's RxPharm Admin, Owner and
   Branch Manager templates).
5. Reload open POS screens: the **Deliver** button shows.

Or in rx_setup's YAML file, under `delivery:` (zones, couriers, these settings): see
rx_setup's admin guide, *Deliveries*.

## This form

| Setting | |
|---|---|
| **Deliver Button at the Till** | The button on POS Next. Off: deliveries only from desk documents. |
| **Delivery Fee Item** | The non-stock item the fee is charged as. |
| **Pay on Delivery** | The payment mode for customers paying the courier. Its account is a clearing account, emptied at the courier's cash-up. |
| **Default City** | For addresses typed at the till. |
| **Deliveries from Sales Orders** | For an order not yet billed. **On account** (default): tracked only, nothing to collect, no zone fee. **Collect on delivery**: the courier collects the order total. |
| **Phone Country Code** | For WhatsApp links: 024… becomes 23324…. |
| **Cash / MoMo Goes To** | The payment modes whose accounts a cash-up puts the money in. |
| **Show Items on the Driver Page** | On by default. Off: the courier sees each delivery's number (as on the package label), not what's in it. A delivery's **Items on Driver Page** (Show / Hide) overrides it. |
| **Ask for a Delivery Code** | Off by default. Each delivery gets a 4-digit code for the customer; the courier enters it to record it delivered. |
| **Messages to Customers** | Your wording: Out for Delivery, On My Way, Delivered, Not Delivered. |

Fill-ins for the messages: {customer} (first name), {pharmacy}, {courier}, {courier_phone},
{amount}, {amount_line} ("Please have GH₵ 36.00 ready (cash or MoMo)." when there's money
to collect), {reason}, {name}; in Out for Delivery only, {code} and {code_line} ("Your delivery
code is 4821: give it to the courier only when you have your order."), added at the end when
codes are asked for and the wording has neither. A broken message falls back to the standard wording.

## Who can do what

| Role | |
|---|---|
| **Rx Dispatcher** | Everything in deliveries: trips, couriers, zones, settings, cash-ups |
| **Sales User, Stock User** | Make and edit deliveries |
| **Rx Care Pharmacist, Controlled Drugs Officer** | Check & Sign controlled drugs |
| **Accounts User / Manager** | Cash-ups |
| **Rx Courier** (no desk) | Their own runs on the driver page |

## When something's wrong

| What you see | What to do |
|---|---|
| No Deliver button at the till | Delivery switched on? The button on? Reload the POS. |
| The zone list at the till is empty | The zones are for another company: clear their Company. |
| A sale from the till has no delivery | See Error Log (*Rx Delivery: couldn't make the delivery…*); make it with **Create → Delivery** on the invoice. |
| A courier lands on the desk after logging in | Make their user a Website User. |
| *Your account isn't linked to a courier* | Put their user on their Rx Courier. |
| Cash-up: *No Pay on Delivery account* | Run **Set Up for the Till**. |
