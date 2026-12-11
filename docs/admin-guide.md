# Rx Delivery: admin guide

Installing **rx_delivery**, setting it up, how it posts to the books, and who can do what.
For day-to-day use, see the [user guide](user-guide.md). In the desk, the **Guide** button (the
book icon) on each delivery screen and report opens its guide; all of them are on the Guide
page (`/desk/rx-guide`): Deliveries at the till, Deliveries, Couriers and the driver page,
Courier cash-up, Delivery reports, Delivery settings.

## Contents

1. [What it is](#1-what-it-is)
2. [Install and update](#2-install-and-update)
3. [Switching it on and off](#3-switching-it-on-and-off)
4. [Setting up](#4-setting-up)
5. [Setting up from the YAML file (rx_setup)](#5-setting-up-from-the-yaml-file-rx_setup)
6. [Couriers](#6-couriers)
7. [Money and the books](#7-money-and-the-books)
8. [Messages to customers](#8-messages-to-customers)
9. [Who can do what](#9-who-can-do-what)
10. [What it adds to ERPNext](#10-what-it-adds-to-erpnext)
11. [Troubleshooting](#11-troubleshooting)

---

## 1. What it is

Pharmacy deliveries on ERPNext, from the till to the customer's door, with any courier: an
employee, an external rider, a third party (Bolt, Yango) or a subcontractor.

```
Sale (POS Next, Sales Invoice, Delivery Note, Sales Order)
  → Rx Delivery (address, zone, fee, collect / prepaid / on account, controlled / cold chain)
  → dispatch board → Delivery Trip (ERPNext's own: driver, vehicle, stops)
  → the courier: driver page on their phone, or a WhatsApp handover note
  → delivered / not delivered (proof, money collected)
  → courier cash-up (their pay, the money in, short or over)
```

ERPNext's Delivery Trip, Driver and Vehicle are used as they are: a trip's stop only needs an
address, so each stop links its Rx Delivery and POS sales need no Delivery Note.

## 2. Install and update

- **Docker installs:** add `rx_delivery` to the image's apps (rxpharm-infra) and rebuild.
- **Bench:**

```bash
bench get-app <repo-url> --branch <tag>        # app name: rx_delivery
bench --site <site> install-app rx_delivery
bench --site <site> migrate
bench build --app rx_delivery                  # the till's script and the desk helpers
```

After an update: `migrate`, `build --app rx_delivery`, then reload open POS screens.

Works best with **rx_setup** (the Features switch, the till scripts, role templates, Rx Home,
in-app guides) and **rxpharm** (the Sell sidebar's *Deliveries*). Without rx_setup, the
desk parts work; the till's Deliver button needs rx_setup to load it into POS Next.

## 3. Switching it on and off

**Rx Setup Settings → Features → Delivery** (on once installed).

- **Off:** hidden from everyone but Administrator (sidebars, Apps screen, Rx Home), the
  Rx Dispatcher role isn't given, and the till doesn't load the Deliver button. Records are
  kept.
- **Only the till's button:** Rx Delivery Settings → **Deliver Button at the Till** off.
  Deliveries can still be made from desk documents.

## 4. Setting up

1. **Rx Delivery Settings → Set Up for the Till.** It makes what's missing and lists what it
   did:
   - the **Delivery Fee** item (`DELIVERY-FEE`, non-stock, in Services);
   - the **Pay on Delivery** payment mode, with a **Pay on Delivery Clearing** account (Cash
     type, under Current Assets) for every company;
   - Pay on Delivery on every enabled **POS Profile**;
   - where couriers' **cash** and **MoMo** go (the *Cash* and *Mobile Money* modes'
     accounts), used by cash-ups.
2. **Rx Delivery Zone**: each area deliveries go to, with the **Suggested Fee**, a **Per
   km** rate (for far addresses) and its **Areas** (neighbourhoods, landmarks). Leave
   **Company** empty for every company.
3. **Rx Courier**: each courier (see [section 6](#6-couriers)).
4. **Who dispatches:** give the **Rx Dispatcher** role (rx_setup's RxPharm Admin, Owner and
   Branch Manager templates have it).
5. **Settings** also hold: the **Default City** for addresses typed at the till, the
   **Phone Country Code** for WhatsApp links (`233`: 024… becomes 23324…), and the
   [messages to customers](#8-messages-to-customers).

Reload the POS: the **Deliver** button shows on the left rail.

## 5. Setting up from the YAML file (rx_setup)

```yaml
delivery:
  at_till: true
  set_up_till: true            # run Set Up for the Till when something's missing
  city: Accra
  country_code: "233"
  cash_mode: Cash              # optional: where couriers' cash goes
  momo_mode: Mobile Money      # optional: and their MoMo
  zones:
    - { name: East Legon, fee: 25, fee_per_km: 3, areas: [American House, Shiashie] }
    - { name: Osu, fee: 20 }
  couriers:
    - { name: Kofi Mensah, kind: External rider, phone: "0241234567", user: kofi@example.com,
        pay_basis: Per delivery, pay_rate: 5, net_at_cashup: true, plate: M-23-GR 4411 }
    - { name: Bolt Delivery, kind: Third party, company_name: Bolt, phone: "0200000000" }
    - { name: Ama Boateng, kind: Employee, employee: HR-EMP-00012 }
  messages:
    out: "Hello {customer}, your order from {pharmacy} is on its way with {courier}.{amount_line}"
```

- Zones and couriers are added and updated, **never removed** (old deliveries point at them).
- A courier's `user` must exist already (rx_setup doesn't make couriers' logins): add it,
  then apply again.
- Without `delivery:`, the step only checks: no zones, couriers on the driver page without a
  login, a till not set up. Preview & Apply and the daily drift check show these.
- rx_setup's POS step keeps Pay on Delivery on the tills while deliveries are on.

## 6. Couriers

| Field | |
|---|---|
| **Kind** | Employee, External rider, Third party, Subcontractor |
| **Runs Recorded By** | **Driver page** (they tick stops off on their phone) or **Handover note** (the run is sent by WhatsApp; staff record what happened). Empty: riders and employees use the page, third parties and subcontractors the note. |
| **User** | Their login for the driver page. A **Website User** is enough: they get the *Rx Courier* role (no desk) and land on `/rx-driver` when they log in. |
| **Employee** | For kind Employee. |
| **Supplier** | Who their pay is owed to. Empty: made at their first cash-up, allowed to be invoiced without a Purchase Order. |
| **Vehicle, Plate, Vehicle Type** | ERPNext's trips need a Vehicle: one is made for the courier (their own bike or car) when empty. |
| **ERPNext Driver** | Kept in step with the courier (name, phone, user; *Suspended* when disabled). |
| **Pay Basis, Rate** | Per delivery, Per trip, Per km (the trip's estimated distance), Share of fee (%). Empty: not paid per run. |
| **Keep Pay Out of Collections** | The courier keeps their pay from the cash they collected (not for employees). |

Give a courier the driver page link: Delivery Trip → **Driver Page Link** copies it.

## 7. Money and the books

**At the till.** A sale paid by **Pay on Delivery** debits the *Pay on Delivery Clearing*
account instead of the till's cash. The invoice is paid; the money is with the courier.

**Delivered.** The courier records what they collected: cash, MoMo, or not paid.

**Cash-up** (Rx Courier Cash-up, submitted):

| | Debit | Credit |
|---|---|---|
| Cash handed in | the cash account | |
| MoMo received | the MoMo account | |
| Courier's pay kept out of collections | the courier's Supplier (settles their Purchase Invoice) | |
| Short | Courier Shortfalls | |
| Over | | Courier Shortfalls |
| Each Pay on Delivery sale | | Pay on Delivery Clearing (in full) |
| Pay on Delivery not paid at the door | the customer (on their invoice: now owed) | |
| Collected on an invoice beyond Pay on Delivery | | the customer (on that invoice) |
| Collected on a Sales Order | | the customer (an advance on the order) |

An **On account** delivery (a Sales Order tracked only; the default for unbilled orders, see
**Deliveries from Sales Orders** in Rx Delivery Settings) collects nothing and posts nothing:
it only counts towards the courier's pay. Bill it with the usual Delivery Note and Sales Invoice.

The courier's pay is a separate **Purchase Invoice** from their Supplier (item
`COURIER-PAY`, account *Courier Expenses* under Indirect Expenses). Employees aren't paid per
run. *Courier Expenses* and *Courier Shortfalls* are made the first time they're needed.

Cancelling a cash-up cancels its Journal Entry and Purchase Invoice and frees the deliveries
for another cash-up.

**Returned.** A delivery that came back is marked Returned with a draft **return** of the
sale (Sales Invoice or Delivery Note) to check and submit: the stock goes back to the
warehouse. A Sales Order moved no stock: nothing to reverse.

## 8. Messages to customers

WhatsApp links for now: staff (or the courier) open them and press send. The wording is in
**Rx Delivery Settings → Messages to Customers**:

| Message | Sent from |
|---|---|
| **Out for Delivery** | Delivery Trip → **Tell Customers**; Rx Delivery → Contact |
| **On My Way** | The driver page's *On my way* |
| **Delivered**, **Not Delivered** | Rx Delivery → Contact (by status) |

Fill-ins: `{customer}` (first name), `{pharmacy}`, `{courier}`, `{courier_phone}`,
`{amount}`, `{amount_line}` ("Please have GH₵ 36.00 ready (cash or MoMo)." when there's money
to collect, else nothing), `{reason}`, `{name}`; in Out for Delivery only, `{code}` and
`{code_line}` (the delivery code; added at the end when codes are on and the wording has
neither). A broken template falls back to the standard
wording. Each message opened is noted in the delivery's timeline.

An SMS provider can later send the same wording automatically (`rx_delivery.messages`).

**Items on the driver page** (on by default): untick **Show Items on the Driver Page** in Rx
Delivery Settings when the package's label number is enough; the courier then sees the number,
not the contents. A delivery's **Items on Driver Page** (Show / Hide) overrides it either way.

**Delivery code** (off by default): tick **Ask for a Delivery Code** in Rx Delivery Settings.
Each open delivery gets a 4-digit code, sent only in the Out for Delivery message (never in
the courier's On my way or the handover note, and not on the driver page). The courier enters
it to record Delivered; 5 wrong tries a day lock them out of that delivery. Staff may record
without it (noted in the timeline; **Code Confirmed** off).

## 9. Who can do what

| Role | |
|---|---|
| **Rx Dispatcher** | Everything in Rx Delivery: deliveries, trips (create, submit, cancel), couriers, zones, settings, cash-ups. Reads sales documents; makes addresses and contacts. |
| **Sales User, Stock User** | Make and edit deliveries (e.g. Create → Delivery), read zones and couriers. |
| **Rx Care Pharmacist, Controlled Drugs Officer, System Manager** | **Check & Sign** controlled-drug deliveries. |
| **Accounts User / Manager** | Cash-ups. |
| **Rx Courier** (no desk) | The driver page: only their own runs. |
| **POS cashiers** | The till's Deliver button (the delivery is made with the sale). |

## 10. What it adds to ERPNext

- DocTypes: **Rx Delivery**, **Rx Courier**, **Rx Delivery Zone**, **Rx Delivery
  Settings**, **Rx Courier Cash-up** (+ lines).
- Fields: **Delivery Stop → Rx Delivery**; **Sales Invoice → Delivery Details** (hidden: the
  till's details, travelling with the sale).
- Page **rx-dispatch** (the dispatch board); web page **/rx-driver** (couriers).
- Reports: **Deliveries**, **Courier Performance**.
- Roles: **Rx Dispatcher**, **Rx Courier**.
- On Set Up: item `DELIVERY-FEE`, mode **Pay on Delivery**, account *Pay on Delivery
  Clearing*; at the first cash-up: item `COURIER-PAY`, accounts *Courier Expenses* and
  *Courier Shortfalls*.
- Hooks: Sales Invoice on submit (the till's delivery); Delivery Trip events (statuses);
  Rx Home tile *Deliveries*; the POS script.

## 11. Troubleshooting

| What you see | Why / what to do |
|---|---|
| No **Deliver** button at the till | Delivery switched off (Features), *Deliver Button at the Till* off, or the POS not reloaded / assets not built (`bench build --app rx_delivery`). |
| The zone list at the till is empty | Zones are for another company: clear the zone's **Company**. |
| *No Delivery Fee item yet* at the till | Run **Set Up for the Till**. |
| A sale from the till has no delivery | It's logged: Error Log, *Rx Delivery: couldn't make the delivery for …*. The sale stands; make the delivery with **Create → Delivery** on the invoice. |
| *A pharmacist must check…* when submitting a trip | A controlled-drug delivery isn't signed: **Check & Sign** on the board or the delivery. |
| A courier logs in and lands on the desk | They're a System User, or rxpharm is older than 0.2.7. Make them a Website User. |
| *Your account isn't linked to a courier* on the driver page | Put their user on their **Rx Courier**. |
| Cash-up: *Purchase Order is needed* | The courier's Supplier was made elsewhere: the cash-up allows it to be invoiced without an order; if it still fails, tick *Allow Purchase Invoice Creation Without Purchase Order* on the Supplier. |
| Cash-up: *No Pay on Delivery account for…* | Run **Set Up for the Till** (it makes the company's clearing account). |
| Courier: *Too many wrong codes* | Record it from the desk (**Record → Delivered**), with or without the code. |
| WhatsApp opens the wrong number | Check **Phone Country Code** in the settings, and the delivery's phone. |
