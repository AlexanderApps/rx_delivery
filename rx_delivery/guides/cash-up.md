---
title: Courier cash-up
section: Money
summary: What a courier collected and earned, what they hand in, and what's posted.
for: DocType: Rx Courier Cash-up
order: 30
---

At the end of a shift, for each courier who collected money: the dispatch board's **To cash
up**, the courier's **Cash-up** button, or **New Rx Courier Cash-up**.

## Doing a cash-up

1. Pick the **courier**: their deliveries since the last cash-up come in, with **Cash** and
   **MoMo** collected.
2. Their **Earned** pay is worked out from their pay basis (how is shown underneath). Change
   it if needed.
3. **To Hand In**: what they collected, less their pay when they keep it from the cash.
4. Enter the **Cash Handed In** and **MoMo Received** (and the accounts they go into). The top
   shows *Handed in what was expected*, or short or over by how much.
5. **Submit.**

## What's posted

Their **pay** (not employees): a Purchase Invoice from their Supplier (item Courier Pay,
account *Courier Expenses*).

A **Journal Entry**:

| | Debit | Credit |
|---|---|---|
| Cash handed in | the cash account | |
| MoMo received | the MoMo account | |
| Pay kept out of collections | the courier's Supplier (settles their invoice) | |
| Short | Courier Shortfalls | |
| Over | | Courier Shortfalls |
| Each Pay on Delivery sale | | Pay on Delivery Clearing (in full) |
| Pay on Delivery not paid at the door | the customer, on their invoice (now owed) | |
| Collected on an invoice beyond that | | the customer, on that invoice |
| Collected on a Sales Order | | the customer: an advance on the order |

**Cancel** reverses both and frees the deliveries for another cash-up.

## Checking the Pay on Delivery account

A Pay on Delivery sale puts its amount into **Pay on Delivery Clearing**; the cash-up (or the
sale's return) takes it out. So the account should hold exactly the Pay on Delivery sales not
cashed up yet. **Pay on Delivery Reconciliation** (Money → Reports) checks that, as at a date:

- each open sale with what's going on and what to do: *On the road*, *Delivered: cash up
  Kofi*, *Not delivered: Try Again or Returned*, *Returned: submit the sale's return*;
- in red: a sale taken out twice, open after its cash-up, or with no delivery; anything else
  posted to the account (a journal entry by hand);
- at the top: the **account balance**, what the **open sales** explain, **other postings**
  and the **unexplained difference** (zero when it all agrees).

Run it weekly (and before closing a month): cash up every courier, clear failed deliveries,
and the open sales are only what's still on the road.
