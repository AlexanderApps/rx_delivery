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
