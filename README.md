# Rx Delivery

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

Statuses follow the trip: Pending → Packed → Out for delivery (trip submitted) → Delivered
(stop ticked Visited); a cancelled trip puts what wasn't delivered back on the board.

Switched on and off with rx_setup (Rx Setup Settings → Features → Delivery).
