# Rx Delivery: user guide

Delivering pharmacy orders: at the till, on the dispatch board, on the courier's phone, and
at the end of the day. Setting it up: see the [admin guide](admin-guide.md).

## Contents

1. [At the till (cashiers)](#1-at-the-till-cashiers)
2. [From an invoice or order](#2-from-an-invoice-or-order)
3. [The dispatch board (dispatchers)](#3-the-dispatch-board-dispatchers)
4. [Controlled drugs and cold chain (pharmacists)](#4-controlled-drugs-and-cold-chain-pharmacists)
5. [Trips](#5-trips)
6. [On the road (couriers)](#6-on-the-road-couriers)
7. [Third parties (Bolt, Yango…)](#7-third-parties-bolt-yango)
8. [When it isn't delivered](#8-when-it-isnt-delivered)
9. [Cash-up](#9-cash-up)
10. [Messages to customers](#10-messages-to-customers)
11. [Reports](#11-reports)

---

## 1. At the till (cashiers)

1. Add the items as usual and pick the customer.
2. Press **Deliver** (the van on the left rail; on a small screen, beside the theme button).
3. Fill in:
   - **Phone** (required) and **WhatsApp** if different;
   - **Address or directions** (required): house, street, area;
   - **Landmark**: "blue gate after the Total station";
   - **GhanaPost GPS**: e.g. GA-183-8164;
   - **Zone**: its fee is suggested. For a far address, type the **km** and the fee is
     worked out from the zone's per-km rate. You can type any fee.
4. **Deliver.** The fee goes on the cart as a *Delivery Fee* line and the button turns blue.
5. Take payment:
   - paid now: as usual;
   - **the customer pays the courier**: tap **Pay on Delivery**. What's left to pay goes on it
     straight away, ready for **Complete Payment**. To split, add the cash or MoMo part first:
     Pay on Delivery then takes the rest. The keypad still edits the amount.
6. Complete the sale. The delivery is on the dispatch board.

- A returning customer's last address, GPS code and zone are filled in.
- Changed your mind? Open **Deliver** again and press **Not a delivery** (the fee line goes).
- **Offline:** it works the same; the delivery is made when the sale syncs.
- The next sale starts as a normal sale.

## 2. From an invoice or order

On a submitted **Sales Invoice**, **Delivery Note** or **Sales Order**: **Create →
Delivery**. It fills in the customer, address, phone, items and whether to collect (what's
still unpaid). Once made, **View → Delivery** opens it.

Or **New Delivery** on the dispatch board, for anything else.

## 3. The dispatch board (dispatchers)

Rx Home → **Deliveries** (or Sell → Deliveries).

**Waiting**, by zone. Each card shows the customer, phone, directions, items and:
- **Collect GH₵…**, **Prepaid** or **On account** (nothing to collect);
- **Controlled · needs a pharmacist** / **Controlled · checked**;
- **Cold chain**;
- **No address**: it can't go on a trip until it has one (open it and pick or add an
  address).

On each card: **Packed** (ready to go), **Check & sign** (pharmacists), **Zone** (move it),
**WhatsApp**.

**To make a run:** tick the deliveries (or a zone's box for all of it), pick the **courier**,
**Create trip**. See [Trips](#5-trips).

On the right: **To cash up** (couriers holding money) and **Trips under way** with how many
are delivered.

## 4. Controlled drugs and cold chain (pharmacists)

A delivery with a controlled drug is marked **Controlled**. Before it leaves, a pharmacist
checks the bag and presses **Check & Sign** (on the board or the delivery): the trip can't be
submitted until every controlled delivery on it is signed. At the door, the courier must
check the recipient's **ID** and write their **name**.

**Cold chain** items: pack in an icebox; the courier sees *Keep cold*.

## 5. Trips

**Create trip** makes a draft **Delivery Trip** for the courier with the deliveries as stops.

1. Put the stops in order (drag the rows), or **Optimize Route** if a Google Maps key is set.
2. **Tell Customers**: a WhatsApp message to each customer that it's on its way (press
   *Send* for each).
3. **Submit** when the courier leaves: the deliveries are *Out for delivery*.
4. For a third party: **Send Run by WhatsApp** ([section 7](#7-third-parties-bolt-yango)).

Taken off a draft trip, a delivery goes back on the board. Cancelling a submitted trip puts
what wasn't delivered back on the board (noted in each delivery's timeline) and offers a WhatsApp
to the courier listing the stops to bring back. The trip completes by itself when every stop is
done.

## 6. On the road (couriers)

Open **/rx-driver** on your phone (the pharmacy gives you the link and a login; you land there
when you log in). Your stops are in order.

Each stop shows its **delivery number** (the same as on the package label, e.g.
RXD-2026-00004) and, if the pharmacy shows them, the **items** to check with the customer.

On each stop: **Call**, **WhatsApp**, **On my way** (a message to the customer), **Map**.

**Delivered:**
- the customer's **delivery code**, when the pharmacy uses codes: ask them for it (it was in
  their message). A wrong code is refused; after 5 wrong tries, call the pharmacy;
- how they paid: **Cash**, **MoMo** or **Not paid**, and the amount;
- **who received it**;
- **Take photo** and a **signature** if wanted;
- controlled drugs: **check their ID** and write their **name** (required).

**Not delivered:** why (not home, wrong address, refused, couldn't pay, unreachable, other)
and what happened.

**No data?** Keep going: what you record is kept on the phone (*Offline · 2 to send*) and
sent when you're back online. Finished runs stay on the page for the day.

## 7. Third parties (Bolt, Yango…)

1. On the trip: **Send Run by WhatsApp**. The message lists each stop (customer, phone,
   directions, GPS, map link, what to collect, ID and cold-chain notes) and the total to
   collect. Edit it if needed, then **Open WhatsApp**.
2. When they report back, on each delivery: **Record → Delivered** (how it was paid, who
   received it, ID for controlled drugs) or **Record → Not Delivered** (why).

## 8. When it isn't delivered

On a **Failed** delivery:
- **Try Again**: back on the board for another run (the failure stays in its timeline);
- **Returned** (it came back): marked Returned, and a draft **return** of the sale opens:
  check it and submit to put the stock back. A Sales Order moved no stock: nothing to
  reverse.

## 9. Cash-up

At the end of a shift, for each courier who collected money: the board's **To cash up**, or
**Cash-up** on the courier, or **New Rx Courier Cash-up**.

1. Pick the **courier**: their deliveries since the last cash-up come in, with **Cash** and
   **MoMo** collected.
2. Their **Earned** pay is worked out (how is shown underneath); change it if needed.
3. **To Hand In**: what they collected, less their pay if they keep it from the cash.
4. Enter the **Cash Handed In** and **MoMo Received**. The top shows *Handed in what was
   expected*, or short or over by how much.
5. **Submit.** Their pay, the money in and any shortfall are posted. Cancel to undo.

## 10. Messages to customers

WhatsApp messages with the pharmacy's wording (set in Rx Delivery Settings):
- **Out for delivery**: Delivery Trip → **Tell Customers**, or Rx Delivery → **Contact →
  Message**;
- **On my way**: the courier's button;
- **Delivered** / **Not delivered**: Rx Delivery → **Contact → Message**.

When there's money to collect, the message asks the customer to have it ready (cash or
MoMo). Each one opened is noted on the delivery.

## 11. Reports

From the dispatch board's menu:
- **Deliveries**: each delivery with its zone, courier, status, fee, amount to collect and
  collected, minutes from sale to door and on the road; at the top, how many were delivered
  the first time and the typical sale-to-door time.
- **Courier Performance**: each courier's runs, delivered and not, delivered %, average time
  on the road, collected, earned, short or over, and still to cash up.
