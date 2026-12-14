// Deliver at the till (rx_delivery.pos). A Deliver button on POS Next's left rail (beside the
// theme button on small screens) opens a short form: phone, address or directions, GhanaPost
// GPS, zone and fee. The fee goes on the cart as a line (the Delivery Fee item); the details go
// with the sale (Sales Invoice.rx_delivery_info), online or saved offline and synced later, and
// its Rx Delivery is made when the sale is submitted. If the customer pays the courier, the
// cashier takes payment as Pay on Delivery.
// The same button's second tab, Deliveries from this till, lists the till's deliveries for a day
// (today by default): waiting, on the road with whom, delivered, not delivered, and what's to
// collect. The button's badge counts today's still to go out or on the road.
(() => {
	if (window.__rx_delivery_pos) return;
	window.__rx_delivery_pos = true;
	const t = (s, a) => (typeof __ === "function" ? __(s, a) : s.replace(/\{(\d+)\}/g, (_, i) => a?.[i] ?? ""));
	const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
	const cartStore = () => document.querySelector("#app")?.__vue_app__?.config.globalProperties.$pinia?._s.get("posCart");
	const M = "rx_delivery.pos.";

	async function api(method, args) {
		const r = await fetch(`/api/method/${method}`, {
			method: "POST",
			headers: { "Content-Type": "application/json", "X-Frappe-CSRF-Token": window.csrf_token || "" },
			body: JSON.stringify(args || {}),
		});
		const j = await r.json().catch(() => ({}));
		if (!r.ok) {
			// the server's own message (e.g. "Give these deliveries an address first")
			let msg = "";
			try {
				msg = JSON.parse(JSON.parse(j._server_messages || "[]").slice(-1)[0] || "{}").message || "";
			} catch (e) {
				/* none */
			}
			throw new Error(String(msg || j.exception || r.status).replace(/<[^>]+>/g, ""));
		}
		return j.message;
	}
	const call = (method, args) => api(M + method, args);
	const store = {
		get(k) {
			try {
				return JSON.parse(localStorage.getItem(k) || "null");
			} catch (e) {
				return null;
			}
		},
		set(k, v) {
			try {
				v == null ? localStorage.removeItem(k) : localStorage.setItem(k, JSON.stringify(v));
			} catch (e) {
				/* private mode */
			}
		},
	};
	let toastEl;
	function toast(text, warn) {
		toastEl?.remove();
		toastEl = document.createElement("div");
		toastEl.className = "rx-dl-toast" + (warn ? " warn" : "");
		toastEl.textContent = text;
		document.body.appendChild(toastEl);
		setTimeout(() => toastEl?.remove(), 4200);
	}
	const money = (v) => (Math.round((+v || 0) * 100) / 100).toFixed(2);

	// ---- state ---------------------------------------------------------------------------------
	let till = null;
	let opts = null; // till_options
	let pending = null; // this cart's delivery details
	let had = false;
	const optKey = () => `rx_delivery_opts|${till}`;
	const pendKey = () => `rx_delivery_pending|${till}`;
	const feeCode = () => opts?.fee_item?.item_code;
	const customerName = (c) => (c && typeof c === "object" ? c.name : c) || null;
	const customerLabel = (c) => (c && typeof c === "object" ? c.customer_name || c.name : c) || "";

	async function loadOptions() {
		opts = store.get(optKey());
		try {
			if (navigator.onLine) {
				opts = await call("till_options", { pos_profile: till });
				store.set(optKey(), opts);
			}
		} catch (e) {
			/* the saved copy */
		}
		window.rx_pos_unpriced = new Set([...(window.rx_pos_unpriced || []), ...(feeCode() ? [feeCode()] : [])]); // the price switcher leaves it alone
	}

	function save(p) {
		pending = p;
		store.set(pendKey(), p);
		render();
	}

	// ---- the fee line ---------------------------------------------------------------------------
	function feeLines(cart) {
		return (cart.invoiceItems || []).filter((i) => i.item_code === feeCode());
	}
	function applyFee(cart) {
		const code = feeCode();
		if (!code) return;
		for (const l of feeLines(cart)) cart.removeItem?.(l.item_code, l.uom);
		const fee = +pending?.fee || 0;
		if (!pending || fee <= 0) return;
		const it = opts.fee_item;
		cart.addItem(
			{ item_code: code, item_name: it.item_name, rate: fee, price_list_rate: fee, uom: it.stock_uom, stock_uom: it.stock_uom, conversion_factor: 1, is_stock_item: 0 },
			1
		);
	}

	// ---- sending the details with the sale ------------------------------------------------------
	function info() {
		const cart = cartStore();
		if (!pending || !cart || !(cart.invoiceItems || []).some((i) => i.item_code !== feeCode())) return null;
		return JSON.stringify({ ...pending, v: 1 });
	}
	const origFetch = window.fetch;
	window.fetch = function (input, init) {
		try {
			const url = typeof input === "string" ? input : input?.url || "";
			if (url.includes("pos_next.api.invoices.update_invoice") && typeof init?.body === "string") {
				const i = info();
				if (i) {
					const body = JSON.parse(init.body);
					const raw = typeof body.data === "string" ? JSON.parse(body.data) : body.data;
					if (raw && typeof raw === "object" && !raw.offline_id && (raw.doctype || "Sales Invoice") === "Sales Invoice") {
						raw.rx_delivery_info = i;
						body.data = typeof body.data === "string" ? JSON.stringify(raw) : raw;
						init = { ...init, body: JSON.stringify(body) };
					}
				}
			}
		} catch (e) {
			/* not ours to change */
		}
		return origFetch.call(this, input, init);
	};
	// offline: POS Next keeps the sale through its worker until it syncs
	const origPost = Worker.prototype.postMessage;
	Worker.prototype.postMessage = function (msg, ...rest) {
		try {
			if (msg?.type === "SAVE_INVOICE" && msg.payload?.invoiceData) {
				const i = info();
				if (i) msg = { ...msg, payload: { ...msg.payload, invoiceData: { ...msg.payload.invoiceData, rx_delivery_info: i } } };
			}
		} catch (e) {
			/* leave it */
		}
		return origPost.call(this, msg, ...rest);
	};

	// ---- Pay on Delivery takes the whole amount when picked --------------------------------------
	// In POS Next's Complete Payment, tapping a payment method only selects it; a long press adds
	// what's left to pay. Tapping Pay on Delivery while it holds nothing yet does that long press
	// (POS Next's own quickAddPayment): the remaining amount goes on it, ready to complete. With an
	// amount on it already, a tap is a tap (the keypad edits it as usual); paid part by cash or
	// MoMo first, Pay on Delivery takes the rest.
	const LONG_PRESS = 560; // POS Next's is 500 ms
	let pressing = null; // the button being long-pressed for the cashier
	function podButton(target) {
		const mode = opts?.pay_on_delivery;
		const btn = target?.closest?.("button");
		if (!mode || !btn || btn === pressing) return null;
		const label = [...btn.querySelectorAll("span")].find((x) => x.textContent.trim() === t(mode) || x.textContent.trim() === mode);
		return label ? { btn, label } : null;
	}
	const holdsAmount = (btn, label) => /\d/.test(btn.textContent.replace(label.textContent, "")); // the amount shown beside the name
	function press(type, btn) {
		btn.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, pointerId: 77, pointerType: "mouse", isPrimary: true, button: 0 }));
	}
	document.addEventListener("pointerup", (e) => {
		if (!e.isTrusted) return;
		const hit = podButton(e.target);
		if (!hit || hit.btn.disabled || holdsAmount(hit.btn, hit.label)) return;
		setTimeout(() => {
			// after POS Next's own tap (it selects the method)
			pressing = hit.btn;
			press("pointerdown", hit.btn);
			setTimeout(() => {
				press("pointerup", hit.btn); // the long press has fired: this only resets it
				pressing = null;
			}, LONG_PRESS);
		}, 0);
	});
	// moving the mouse away would cancel POS Next's long press: not while it's ours
	for (const type of ["pointerleave", "pointercancel"])
		document.addEventListener(
			type,
			(e) => {
				if (pressing && e.target === pressing) e.stopImmediatePropagation();
			},
			true
		);

	// ---- on screen: one button, one panel with two tabs (Deliver this sale, Deliveries) ----------
	const ICON = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2"/><path d="M15 18H9"/><path d="M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.624l-3.48-4.35A1 1 0 0 0 17.52 8H14"/><circle cx="17" cy="18" r="2"/><circle cx="7" cy="18" r="2"/></svg>`;
	let side, head;
	function button(cls) {
		const b = document.createElement("button");
		b.type = "button";
		b.className = cls;
		b.addEventListener("click", (e) => {
			e.stopPropagation();
			openPanel();
		});
		return b;
	}
	function place() {
		const inv = document.querySelector('button[title="Invoice Management"], button[title="' + t("Invoice Management") + '"]');
		if (inv && !side?.isConnected) {
			side = side || button("rx-dls");
			const bar = inv.parentElement;
			(bar.querySelector(".rx-pls") || bar.querySelector(".rxp-side") || inv).after(side);
		}
		const theme = document.querySelector(".rx-theme");
		if (theme && !head?.isConnected) {
			head = head || button("rx-theme-btn rx-dlh");
			theme.parentNode.insertBefore(head, theme);
		}
	}
	const badge = (n) => (n ? `<span class="rx-dll-n">${n > 99 ? "99+" : n}</span>` : "");
	function render() {
		if (!opts?.enabled) {
			side?.remove();
			head?.remove();
			return;
		}
		place();
		const on = !!pending;
		const n = openCount;
		const tip = [
			on ? t("This sale: {0}", [[pending.zone, pending.fee ? money(pending.fee) : ""].filter(Boolean).join(" · ") || t("delivery set")]) : t("Deliver this sale"),
			n ? t("{0} to go out or on the road", [n]) : "",
		]
			.filter(Boolean)
			.join(" · ");
		if (side) {
			side.classList.toggle("on", on);
			side.title = tip;
			side.innerHTML = `${ICON}${on ? '<span class="rx-dls-dot"></span>' : ""}${badge(n)}<span class="rx-dls-tip">${esc(tip)}</span>`;
		}
		if (head) {
			head.classList.toggle("on", on);
			head.title = tip;
			head.innerHTML = `${ICON}${badge(n)}`;
		}
	}

	// ---- the panel -----------------------------------------------------------------------------
	let openCount = 0, countAt = 0, modal = null, listTimer = null;
	async function refreshCount(force) {
		if (!till || !opts?.enabled || !navigator.onLine) return;
		if (!force && Date.now() - countAt < 120000) return;
		countAt = Date.now();
		try {
			const r = await call("till_deliveries", { pos_profile: till });
			openCount = r.counts.waiting + r.counts.out;
			render();
		} catch (e) {
			/* the badge waits for the next try */
		}
	}
	const saleItems = (cart) => (cart?.invoiceItems || []).some((i) => i.item_code !== feeCode());

	// tab: "form" or "list"; by default the form while there's a sale on the till, else the list
	async function openPanel(tab) {
		const cart = cartStore();
		if (!cart || !opts?.enabled) return;
		tab = tab || (pending || saleItems(cart) ? "form" : "list");
		closePanel();
		modal = document.createElement("div");
		modal.className = "rx-dl-modal";
		modal.innerHTML = `<div class="rx-dl-card rx-dlx" tabindex="-1" role="dialog" aria-modal="true" aria-label="${esc(t("Deliveries"))}">
			<header class="rx-dlx-head"><nav class="rx-dlx-tabs" role="tablist">
				<button type="button" role="tab" data-tab="form">${ICON}<span>${esc(t("Deliver this sale"))}</span>${pending ? '<i class="rx-dlx-dot"></i>' : ""}</button>
				<button type="button" role="tab" data-tab="list"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect width="8" height="4" x="8" y="2" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="M12 11h4"/><path d="M12 16h4"/><path d="M8 11h.01"/><path d="M8 16h.01"/></svg><span>${esc(t("Deliveries from this till"))}</span><b class="rx-dlx-n">${openCount || ""}</b></button>
			</nav><button type="button" class="rx-dl-x" aria-label="${esc(t("Close"))}">×</button></header>
			<div class="rx-dlx-pane" data-pane="form"></div>
			<div class="rx-dlx-pane" data-pane="list" hidden></div></div>`;
		document.body.appendChild(modal);
		modal.querySelector(".rx-dl-x").onclick = closePanel;
		modal.addEventListener("mousedown", (e) => e.target === modal && closePanel());
		modal.addEventListener("keydown", (e) => {
			e.stopPropagation(); // POS Next's shortcuts stay out of the panel
			if (e.key === "Escape") closePanel();
		});
		const built = {};
		const show = async (which) => {
			for (const b of modal.querySelectorAll("[data-tab]")) b.setAttribute("aria-selected", String(b.dataset.tab === which));
			for (const p of modal.querySelectorAll("[data-pane]")) p.hidden = p.dataset.pane !== which;
			if (!built[which]) {
				built[which] = true;
				const pane = modal.querySelector(`[data-pane="${which}"]`);
				await (which === "form" ? formPane(pane, cart) : listPane(pane));
			}
		};
		for (const b of modal.querySelectorAll("[data-tab]")) b.onclick = () => show(b.dataset.tab);
		modal.querySelector(".rx-dlx").focus(); // Escape closes it from the start (the form then focuses the phone)
		await show(tab);
	}
	function closePanel() {
		clearInterval(listTimer);
		listTimer = null;
		modal?.remove();
		modal = null;
	}

	// ---- tab: Deliver this sale -----------------------------------------------------------------
	async function formPane(pane, cart) {
		if (!opts.fee_item) toast(t("No Delivery Fee item yet: Rx Delivery Settings → Set Up for the Till."), true);
		const customer = customerName(cart.customer);
		let base = pending ? { ...pending } : {};
		if (!pending && customer && navigator.onLine) {
			pane.innerHTML = `<p class="rx-dll-empty">${esc(t("Loading…"))}</p>`;
			try {
				const last = await call("last_for", { customer });
				base = { phone: last.phone, whatsapp: last.whatsapp, gps_code: last.gps_code, landmark: last.landmark, zone: last.zone, address: last.address, address_text: last.address_text };
				const z = opts.zones.find((z) => z.name === base.zone);
				if (z) base.fee = z.fee;
			} catch (e) {
				/* a blank form */
			}
		}
		const zoneOpts = opts.zones.map((z) => `<option value="${esc(z.name)}" ${z.name === base.zone ? "selected" : ""}>${esc(z.name)}${z.fee ? ` · ${money(z.fee)}` : ""}</option>`).join("");
		pane.innerHTML = `<p class="rx-dlx-sub">${esc(customerLabel(cart.customer) || t("No customer chosen"))}${saleItems(cart) ? "" : ` · <b>${esc(t("The cart is empty: add the items first."))}</b>`}</p>
			<div class="rx-dl-body">
				<label class="rx-dl-f"><span>${esc(t("Phone"))} *</span><input name="phone" type="tel" value="${esc(base.phone || "")}" placeholder="024…"></label>
				<label class="rx-dl-f"><span>${esc(t("WhatsApp"))}</span><input name="whatsapp" type="tel" value="${esc(base.whatsapp && base.whatsapp !== base.phone ? base.whatsapp : "")}" placeholder="${esc(t("Same as phone"))}"></label>
				<label class="rx-dl-f"><span>${esc(t("Zone"))}</span><select name="zone"><option value="">—</option>${zoneOpts}</select></label>
				<label class="rx-dl-f wide"><span>${esc(t("Address or directions"))} *</span><textarea name="address_text" rows="2" placeholder="${esc(t("House, street, area"))}">${esc(base.address_text || "")}</textarea></label>
				<label class="rx-dl-f"><span>${esc(t("Landmark"))}</span><input name="landmark" value="${esc(base.landmark || "")}" placeholder="${esc(t("e.g. blue gate after the Total station"))}"></label>
				<label class="rx-dl-f"><span>${esc(t("GhanaPost GPS"))}</span><input name="gps_code" value="${esc(base.gps_code || "")}" placeholder="GA-183-8164"></label>
				<div class="rx-dl-f"><span>${esc(t("Fee"))}</span>
					<div class="rx-dl-fee"><input name="fee" type="number" min="0" step="0.5" value="${esc(base.fee ?? "")}">
					<span class="rx-dl-km" hidden><input name="km" type="number" min="0" step="0.5" placeholder="km"><small></small></span></div></div>
				<label class="rx-dl-f wide"><span>${esc(t("Notes for the courier"))}</span><input name="notes" value="${esc(base.notes || "")}"></label>
				${opts.pay_on_delivery ? `<p class="rx-dl-hint wide">${esc(t("If the customer pays the courier, take payment as {0}.", [opts.pay_on_delivery]))}</p>` : ""}
			</div>
			<footer>${pending ? `<button type="button" class="rx-dl-btn ghost" data-act="remove">${esc(t("Not a delivery"))}</button>` : "<span></span>"}
				<div><button type="button" class="rx-dl-btn" data-act="cancel">${esc(t("Cancel"))}</button>
				<button type="button" class="rx-dl-btn primary" data-act="save">${esc(t(pending ? "Update" : "Deliver"))}</button></div></footer>`;
		const $ = (n) => pane.querySelector(`[name="${n}"]`);
		const zoneOf = () => opts.zones.find((z) => z.name === $("zone").value);
		const km = pane.querySelector(".rx-dl-km");
		const showKm = () => {
			const z = zoneOf();
			km.hidden = !(z && z.fee_per_km);
			km.querySelector("small").textContent = z?.fee_per_km ? t("km × {0}", [money(z.fee_per_km)]) : "";
		};
		$("zone").onchange = () => {
			const z = zoneOf();
			if (z) $("fee").value = z.fee || 0;
			$("km").value = "";
			showKm();
		};
		$("km").oninput = () => {
			const z = zoneOf();
			if (z?.fee_per_km && +$("km").value > 0) $("fee").value = money(+$("km").value * z.fee_per_km);
		};
		showKm();
		pane.querySelector('[data-act="cancel"]').onclick = closePanel;
		pane.querySelector('[data-act="remove"]')?.addEventListener("click", () => {
			save(null);
			applyFee(cartStore());
			closePanel();
			toast(t("Not a delivery."));
		});
		pane.querySelector('[data-act="save"]').onclick = () => {
			const v = (n) => $(n).value.trim();
			if (!v("phone")) return $("phone").focus(), toast(t("A phone number for the courier."), true);
			if (!v("address_text") && !base.address) return $("address_text").focus(), toast(t("Where to? An address or directions."), true);
			const p = {
				phone: v("phone"),
				whatsapp: v("whatsapp") || v("phone"),
				address_text: v("address_text"),
				address: v("address_text") === (base.address_text || "") ? base.address || null : null,
				landmark: v("landmark"),
				gps_code: v("gps_code").toUpperCase(),
				zone: v("zone") || null,
				fee: Math.max(0, +v("fee") || 0),
				notes: v("notes"),
				customer: customerName(cartStore()?.customer),
			};
			save(p);
			applyFee(cartStore());
			closePanel();
			toast(p.fee ? t("Delivery added: fee {0}.", [money(p.fee)]) : t("Delivery added."));
		};
		setTimeout(() => $("phone")?.focus(), 30);
	}

	// ---- tab: Deliveries from this till ---------------------------------------------------------
	const STATUS = {
		Pending: ["waiting", "Waiting"],
		Packed: ["waiting", "Packed"],
		"Out for delivery": ["out", "On the road"],
		Delivered: ["delivered", "Delivered"],
		Failed: ["not_done", "Not delivered"],
		Returned: ["not_done", "Returned"],
	};
	const FILTERS = [
		["all", "All"],
		["waiting", "Waiting"],
		["out", "On the road"],
		["delivered", "Delivered"],
		["not_done", "Not delivered"],
	];
	const hhmm = (d) => (d ? String(d).slice(11, 16) : "");
	const today = () => {
		const d = new Date();
		return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
	};
	function rowHtml(r, pick) {
		const [kind, label] = STATUS[r.status] || ["", r.status];
		const collect = r.payment === "Collect on delivery" && +r.amount_to_collect;
		let when = "";
		if (r.status === "Out for delivery") when = t("Out {0} with {1}", [hhmm(r.out_at), r.courier_name || t("the courier")]);
		else if (r.status === "Delivered") when = t("Delivered {0}{1}", [hhmm(r.delivered_at), r.received_by ? " · " + t("to {0}", [r.received_by]) : ""]);
		else if (r.status === "Failed") when = t("Not delivered {0}: {1}", [hhmm(r.failed_at), t(r.failure_reason || "")]);
		else if (r.status === "Returned") when = t("Came back to the pharmacy");
		else when = [t("Sold {0}", [hhmm(r.creation)]), r.courier_name && t("for {0}", [r.courier_name])].filter(Boolean).join(" · ");
		const amount = collect
			? r.status === "Delivered" && r.collected_method
				? r.collected_method === "Not collected"
					? `<b class="bad">${esc(t("Not paid"))}</b>`
					: `${esc(t(r.collected_method))} ${money(r.collected_amount)}`
				: `<b>${esc(t("Collect {0}", [money(r.amount_to_collect)]))}</b>`
			: esc(r.payment === "On account" ? t("On account") : t("Paid"));
		const waiting = (STATUS[r.status] || [])[0] === "waiting";
		const box = pick
			? waiting
				? `<input type="checkbox" class="rx-dll-pick" data-pick="${esc(r.name)}" ${r.blocked ? `disabled title="${esc(r.blocked)}"` : ""} ${pick.has(r.name) ? "checked" : ""} aria-label="${esc(t("Send out {0}", [r.name]))}">`
				: '<span class="rx-dll-pick"></span>'
			: "";
		return `<li class="rx-dll-row${pick ? " picks" : ""}"><span class="rx-dll-st">${box}<span class="rx-dll-pill ${kind}">${esc(t(label))}</span></span>
			<div class="rx-dll-who"><b>${esc(r.customer_name || "")}</b><small>${esc([r.name, r.source, r.zone].filter(Boolean).join(" · "))}</small></div>
			<div class="rx-dll-when">${esc(when)}${waiting && r.blocked ? `<small class="warn">${esc(r.blocked)}</small>` : ""}</div><div class="rx-dll-amt">${amount}</div></li>`;
	}
	// WhatsApp from a click that first asks the server: the window opens at once (popup blockers
	// allow only that), then goes to WhatsApp, or closes and the text is copied without a number
	async function whatsapp(fetchMessage) {
		const w = window.open("about:blank", "_blank");
		try {
			const m = await fetchMessage();
			if (m.phone && w) {
				w.opener = null;
				w.location.href = `https://wa.me/${m.phone}?text=${encodeURIComponent(m.text)}`;
			} else {
				w?.close();
				await navigator.clipboard?.writeText(m.text);
				toast(t("No WhatsApp number for the courier: the message is copied."), true);
			}
		} catch (e) {
			w?.close();
			toast(e.message || t("Couldn't do that."), true);
		}
	}
	async function listPane(pane) {
		let day = today(), filter = "all", data = null, result = null;
		const pick = new Set();
		pane.innerHTML = `<div class="rx-dll-bar"><nav class="rx-dll-chips"></nav>
			<div class="rx-dll-tools"><input type="date" class="rx-dll-day" value="${day}" max="${day}" aria-label="${esc(t("Day"))}">
			<button type="button" class="rx-dl-btn" data-act="refresh">${esc(t("Refresh"))}</button></div></div>
			<div class="rx-dll-list"></div><div class="rx-dll-act" hidden></div>`;
		const $ = (q) => pane.querySelector(q);
		const pickable = () => (data?.rows || []).filter((r) => (STATUS[r.status] || [])[0] === "waiting" && !r.blocked);
		const lastCourier = () => store.get("rx_delivery_last_courier");

		// the bar at the bottom: pick waiting deliveries, a courier, Send out; then what to send them
		const bar = () => {
			const el = $(".rx-dll-act");
			const d = data?.dispatch;
			if (result) {
				el.hidden = false;
				el.innerHTML = `<span class="rx-dll-done">✓ ${esc(t("{0} out with {1} ({2} stop(s))", [result.trip, result.courier, result.stops]))}
					${result.login && result.records === "Driver page" ? `<small>${esc(t("It's on their driver page."))}</small>` : ""}</span>
					<div class="rx-dll-btns"><button type="button" class="rx-dl-btn primary" data-act="link">${esc(t("WhatsApp run link"))}</button>
					<button type="button" class="rx-dl-btn" data-act="note">${esc(t("WhatsApp run note"))}</button>
					<a class="rx-dl-btn" href="/desk/delivery-trip/${encodeURIComponent(result.trip)}" target="_blank" rel="noopener">${esc(t("Open trip"))}</a>
					<button type="button" class="rx-dl-x" data-act="done" aria-label="${esc(t("Close"))}">×</button></div>`;
				$('[data-act="link"]').onclick = () => whatsapp(() => api("rx_delivery.run_link.make", { trip: result.trip }));
				$('[data-act="note"]').onclick = () => whatsapp(() => api("rx_delivery.driver.handover", { trip: result.trip }));
				$('[data-act="done"]').onclick = () => {
					result = null;
					bar();
				};
				return;
			}
			const n = pickable().length;
			if (!d || !n) return (el.hidden = true);
			el.hidden = false;
			if (!pick.size) {
				el.innerHTML = `<span>${esc(t("Tick the waiting deliveries to send out together."))}</span>
					<button type="button" class="rx-dl-btn" data-act="all">${esc(t("Select all waiting ({0})", [n]))}</button>`;
				$('[data-act="all"]').onclick = () => {
					for (const r of pickable()) pick.add(r.name);
					draw();
				};
				return;
			}
			const opts_ = d.couriers.map((c) => `<option value="${esc(c.name)}" ${c.name === lastCourier() ? "selected" : ""}>${esc(c.courier_name)}</option>`).join("");
			el.innerHTML = `<span><b>${esc(t("{0} selected", [pick.size]))}</b> <button type="button" class="rx-dll-link" data-act="clear">${esc(t("Clear"))}</button></span>
				<div class="rx-dll-btns"><select class="rx-dll-courier" aria-label="${esc(t("Courier"))}"><option value="">${esc(t("Courier…"))}</option>${opts_}</select>
				<button type="button" class="rx-dl-btn primary" data-act="send">${esc(t("Send out"))}</button></div>`;
			$('[data-act="clear"]').onclick = () => {
				pick.clear();
				draw();
			};
			$('[data-act="send"]').onclick = async (e) => {
				const courier = $(".rx-dll-courier").value;
				if (!courier) return $(".rx-dll-courier").focus(), toast(t("Pick the courier."), true);
				// in the order they were sold, oldest first
				const names = data.rows.filter((r) => pick.has(r.name)).reverse().map((r) => r.name);
				e.target.disabled = true;
				e.target.textContent = t("Sending…");
				try {
					result = await call("send_out", { deliveries: names, courier });
					store.set("rx_delivery_last_courier", courier);
					pick.clear();
					await load();
				} catch (err) {
					toast(err.message, true);
					bar();
				}
			};
		};
		const draw = () => {
			if (!data) return;
			$(".rx-dll-chips").innerHTML = FILTERS.map(([k, l]) => `<button type="button" data-f="${k}" class="${k === filter ? "on" : ""}">${esc(t(l))} <span>${data.counts[k]}</span></button>`).join("");
			for (const b of pane.querySelectorAll("[data-f]"))
				b.onclick = () => {
					filter = b.dataset.f;
					draw();
				};
			const rows = data.rows.filter((r) => filter === "all" || (STATUS[r.status] || [])[0] === filter);
			const picks = data.dispatch && pickable().length ? pick : null;
			$(".rx-dll-list").innerHTML = rows.length
				? `<ul>${rows.map((r) => rowHtml(r, picks)).join("")}</ul>`
				: `<p class="rx-dll-empty">${esc(data.rows.length ? t("None here.") : t("No deliveries from this till on this day."))}</p>`;
			for (const c of pane.querySelectorAll("[data-pick]"))
				c.onchange = () => {
					c.checked ? pick.add(c.dataset.pick) : pick.delete(c.dataset.pick);
					bar();
				};
			bar();
		};
		const load = async () => {
			if (!pane.isConnected) return;
			if (!navigator.onLine) {
				$(".rx-dll-list").innerHTML = `<p class="rx-dll-empty">${esc(t("Offline: deliveries show when the till is back online."))}</p>`;
				$(".rx-dll-act").hidden = true;
				return;
			}
			$(".rx-dll-list").classList.add("busy");
			try {
				data = await call("till_deliveries", { pos_profile: till, date: day });
				const ok = new Set(pickable().map((r) => r.name));
				for (const n of [...pick]) if (!ok.has(n)) pick.delete(n); // gone out meanwhile
				if (day === today()) {
					openCount = data.counts.waiting + data.counts.out;
					countAt = Date.now();
					render();
					const n = modal?.querySelector(".rx-dlx-n");
					if (n) n.textContent = openCount || "";
				}
				draw();
			} catch (e) {
				$(".rx-dll-list").innerHTML = `<p class="rx-dll-empty">${esc(t("Couldn't load the deliveries. Try again."))}</p>`;
			} finally {
				$(".rx-dll-list")?.classList.remove("busy");
			}
		};
		$('[data-act="refresh"]').onclick = load;
		$(".rx-dll-day").onchange = (e) => {
			day = e.target.value || today();
			pick.clear();
			result = null;
			load();
		};
		listTimer = setInterval(() => day === today() && !pick.size && load(), 60000); // live while open (not while picking)
		await load();
	}

	// ---- watching the cart ----------------------------------------------------------------------
	async function tick() {
		const cart = cartStore();
		const profile = cart?.posProfile;
		if (!profile) return;
		if (profile !== till) {
			till = profile;
			pending = store.get(pendKey());
			await loadOptions();
		}
		refreshCount();
		const items = (cart.invoiceItems || []).filter((i) => i.item_code !== feeCode());
		if (items.length) had = true;
		else if (had) {
			had = false; // a finished (or emptied) sale: the next one isn't a delivery
			if (pending) {
				save(null);
				for (const l of feeLines(cart)) cart.removeItem?.(l.item_code, l.uom);
				setTimeout(() => refreshCount(true), 4000); // the sale that was just delivered-to counts
			}
		}
		render();
	}
	addEventListener("online", () => till && loadOptions().then(render));
	let ticking = false;
	setInterval(() => {
		if (ticking) return;
		ticking = true;
		tick()
			.catch(() => {})
			.finally(() => (ticking = false));
	}, 700);

	const style = document.createElement("style");
	style.textContent = `
.rx-dls { position: relative; width: 3rem; height: 3rem; border-radius: .5rem; display: flex; align-items: center; justify-content: center;
	color: #4b5563; background: transparent; border: 0; cursor: pointer; transition: background .15s, color .15s; }
.rx-dls svg, .rx-dlh svg { width: 1.35rem; height: 1.35rem; }
.rx-dls:hover { background: #f3f4f6; color: #111827; }
.rx-dls.on, .rx-dlh.on { color: #2563eb; }
.rx-dls.on { background: #eff6ff; }
.rx-dls-dot { position: absolute; top: .55rem; right: .55rem; width: .5rem; height: .5rem; border-radius: 999px; background: #2563eb; box-shadow: 0 0 0 2px #fff; }
.rx-dls-tip { position: absolute; left: 100%; margin-left: .5rem; padding: .25rem .5rem; background: #111827; color: #fff; font-size: .75rem; border-radius: .25rem;
	white-space: nowrap; opacity: 0; pointer-events: none; transition: opacity .15s; z-index: 50; }
.rx-dls:hover .rx-dls-tip { opacity: 1; }
@media (min-width: 1024px) { .rx-dlh { display: none !important; } }
.rx-dlh { position: relative; }
.rx-dll-n { position: absolute; top: .2rem; right: .15rem; min-width: 1.1rem; height: 1.1rem; padding: 0 .25rem; border-radius: 999px; background: #ea580c; color: #fff;
	font-size: .65rem; font-weight: 700; line-height: 1.1rem; text-align: center; box-shadow: 0 0 0 2px #fff; }
.rx-dlx:focus { outline: 0; }
.rx-dl-card.rx-dlx { width: min(980px, 100%); height: min(700px, calc(100vh - 2rem)); }
.rx-dlx .rx-dlx-head { display: flex; align-items: center; justify-content: space-between; gap: .5rem; padding: .5rem 1rem 0 1.25rem; border-bottom: 1px solid #f3f4f6; }
.rx-dlx-tabs { display: flex; gap: .25rem; min-width: 0; overflow-x: auto; }
.rx-dlx-tabs button { position: relative; display: flex; align-items: center; gap: .5rem; padding: .6rem .9rem .75rem; border: 0; border-bottom: 2px solid transparent; background: transparent;
	color: #6b7280; font-size: .92rem; font-weight: 600; white-space: nowrap; cursor: pointer; }
.rx-dlx-tabs button svg { width: 1.1rem; height: 1.1rem; flex: none; }
.rx-dlx-tabs button:hover { color: #111827; }
.rx-dlx-tabs button[aria-selected="true"] { color: #2563eb; border-bottom-color: #2563eb; }
.rx-dlx-dot { width: .45rem; height: .45rem; border-radius: 999px; background: #2563eb; }
.rx-dlx-n:not(:empty) { min-width: 1.25rem; padding: 0 .35rem; border-radius: 999px; background: #ea580c; color: #fff; font-size: .7rem; line-height: 1.25rem; text-align: center; }
.rx-dlx-pane { flex: 1; min-height: 0; display: flex; flex-direction: column; }
.rx-dlx-pane[hidden] { display: none; }
.rx-dlx-sub { margin: 0; padding: .85rem 1.25rem 0; font-size: .85rem; color: #6b7280; }
.rx-dlx-sub b { color: #b45309; font-weight: 600; }
.rx-dlx .rx-dl-body { flex: 1; grid-template-columns: repeat(3, minmax(0, 1fr)); align-content: start; padding-top: .85rem; }
.rx-dlx footer { margin-top: auto; }
.rx-dll-bar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .5rem; padding: .75rem 1.25rem; border-bottom: 1px solid #f3f4f6; }
.rx-dll-tools { display: flex; align-items: center; gap: .5rem; }
.rx-dll-day { padding: .45rem .6rem; border: 1px solid #d1d5db; border-radius: .6rem; background: #fff; color: #111827; font-size: .85rem; }
.rx-dll-chips { display: flex; flex-wrap: wrap; gap: .4rem; }
.rx-dll-chips button { padding: .35rem .75rem; border: 1px solid #e5e7eb; border-radius: 999px; background: #fff; color: #374151; font-size: .8rem; font-weight: 600; cursor: pointer; }
.rx-dll-chips button span { margin-left: .2rem; color: #6b7280; font-weight: 500; }
.rx-dll-chips button.on { background: #2563eb; border-color: #2563eb; color: #fff; }
.rx-dll-chips button.on span { color: #dbeafe; }
.rx-dll-list { flex: 1; overflow: auto; padding: .25rem 1.25rem 1rem; transition: opacity .15s; }
.rx-dll-list.busy { opacity: .55; }
.rx-dll-list ul { list-style: none; margin: 0; padding: 0; }
.rx-dll-row { display: grid; grid-template-columns: 7rem minmax(0, 1.7fr) minmax(0, 1.2fr) 6.5rem; gap: .75rem; align-items: center; padding: .7rem 0; border-bottom: 1px solid #f3f4f6; font-size: .85rem; color: #111827; }
.rx-dll-row:last-child { border-bottom: 0; }
.rx-dll-who b { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rx-dll-who small { display: block; color: #6b7280; font-size: .75rem; overflow-wrap: anywhere; }
.rx-dll-when { color: #374151; }
.rx-dll-amt { text-align: right; white-space: nowrap; }
.rx-dll-amt .bad { color: #b91c1c; }
.rx-dll-pill { justify-self: start; padding: .2rem .6rem; border-radius: 999px; font-size: .72rem; font-weight: 700; white-space: nowrap; background: #f3f4f6; color: #4b5563; }
.rx-dll-pill.waiting { background: #fff7ed; color: #c2410c; }
.rx-dll-pill.out { background: #eff6ff; color: #1d4ed8; }
.rx-dll-pill.delivered { background: #f0fdf4; color: #15803d; }
.rx-dll-pill.not_done { background: #fef2f2; color: #b91c1c; }
.rx-dll-row.picks { grid-template-columns: 8.75rem minmax(0, 1.7fr) minmax(0, 1.2fr) 6.5rem; }
.rx-dll-st { display: flex; align-items: center; gap: .6rem; }
.rx-dll-pick { flex: none; width: 1.1rem; height: 1.1rem; margin: 0; accent-color: #2563eb; cursor: pointer; }
.rx-dll-pick:disabled { cursor: not-allowed; opacity: .4; }
.rx-dll-when small.warn { display: block; color: #b45309; font-size: .75rem; }
.rx-dll-act { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: .6rem; padding: .7rem 1.25rem; border-top: 1px solid #e5e7eb; background: #f9fafb; font-size: .88rem; color: #374151; }
.rx-dll-act[hidden] { display: none; }
.rx-dll-btns { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem; }
.rx-dll-btns a.rx-dl-btn { text-decoration: none; }
.rx-dll-courier { min-width: 12rem; padding: .5rem .6rem; border: 1px solid #d1d5db; border-radius: .6rem; background: #fff; color: #111827; font-size: .88rem; }
.rx-dll-link { border: 0; background: none; padding: 0 0 0 .35rem; color: #2563eb; font-weight: 600; cursor: pointer; }
.rx-dll-done { color: #15803d; font-weight: 600; }
.rx-dll-done small { display: block; color: #6b7280; font-weight: 400; }
.rx-dll-empty { margin: 2.5rem 0; text-align: center; color: #6b7280; font-size: .9rem; }
@media (max-width: 640px) {
	.rx-dll-row, .rx-dll-row.picks { grid-template-columns: minmax(0, 1fr) auto; }
	.rx-dll-st { grid-column: 1 / -1; }
	.rx-dll-when { grid-column: 1 / -1; font-size: .8rem; color: #6b7280; }
	.rx-dll-amt { grid-row: 2; grid-column: 2; }
}
html.rx-dark .rx-dll-n { box-shadow: 0 0 0 2px #18181b; }
html.rx-dark .rx-dll-act { background: #1f1f23; border-color: #27272a; color: #d4d4d8; }
html.rx-dark .rx-dll-courier { background: #27272a; border-color: #3f3f46; color: #f4f4f5; }
html.rx-dark .rx-dll-done { color: #4ade80; }
html.rx-dark .rx-dll-day, html.rx-dark .rx-dll-chips button { background: #27272a; border-color: #3f3f46; color: #f4f4f5; }
html.rx-dark .rx-dll-chips button.on { background: #2563eb; border-color: #2563eb; }
html.rx-dark .rx-dll-bar, html.rx-dark .rx-dlx-head, html.rx-dark .rx-dll-row { border-color: #27272a; }
html.rx-dark .rx-dlx-tabs button { color: #a1a1aa; }
html.rx-dark .rx-dlx-tabs button:hover { color: #fff; }
html.rx-dark .rx-dlx-tabs button[aria-selected="true"] { color: #93c5fd; border-bottom-color: #60a5fa; }
html.rx-dark .rx-dll-row, html.rx-dark .rx-dll-when { color: #e4e4e7; }
html.rx-dark .rx-dll-pill { background: #27272a; color: #d4d4d8; }
html.rx-dark .rx-dll-pill.waiting { background: #2a1d05; color: #fbbf24; }
html.rx-dark .rx-dll-pill.out { background: #172554; color: #93c5fd; }
html.rx-dark .rx-dll-pill.delivered { background: #052e16; color: #4ade80; }
html.rx-dark .rx-dll-pill.not_done { background: #2a0a0a; color: #fca5a5; }
.rx-dl-modal { position: fixed; inset: 0; z-index: 9600; display: flex; align-items: center; justify-content: center; padding: 1rem; background: rgba(17,24,39,.45); backdrop-filter: blur(2px); }
.rx-dl-card { width: min(640px, 100%); max-height: calc(100vh - 2rem); display: flex; flex-direction: column; background: #fff; border-radius: 1rem; box-shadow: 0 24px 60px rgba(0,0,0,.25); overflow: hidden; }
.rx-dl-card header { display: flex; justify-content: space-between; align-items: flex-start; padding: 1rem 1.25rem .5rem; }
.rx-dl-card h3 { margin: 0; font-size: 1.1rem; font-weight: 700; color: #111827; }
.rx-dl-card header p { margin: .15rem 0 0; font-size: .85rem; color: #6b7280; }
.rx-dl-x { width: 2rem; height: 2rem; border: 0; border-radius: .5rem; background: transparent; font-size: 1.4rem; line-height: 1; color: #6b7280; cursor: pointer; }
.rx-dl-x:hover { background: #f3f4f6; color: #111827; }
.rx-dl-body { display: grid; grid-template-columns: 1fr 1fr; gap: .75rem 1rem; padding: .5rem 1.25rem 1rem; overflow: auto; }
.rx-dl-f { display: flex; flex-direction: column; gap: .3rem; margin: 0; font-size: .78rem; font-weight: 600; color: #374151; }
.rx-dl-f.wide, .rx-dl-hint.wide { grid-column: 1 / -1; }
.rx-dl-f input, .rx-dl-f select, .rx-dl-f textarea { box-sizing: border-box; width: 100%; padding: .55rem .7rem; border: 1px solid #d1d5db; border-radius: .6rem; background: #fff; color: #111827;
	font-size: .9rem; font-weight: 400; transition: border-color .15s, box-shadow .15s; }
.rx-dl-f input:focus, .rx-dl-f select:focus, .rx-dl-f textarea:focus { outline: 0; border-color: #2563eb; box-shadow: 0 0 0 3px rgba(37,99,235,.15); }
.rx-dl-fee { display: flex; gap: .5rem; align-items: center; }
.rx-dl-km { display: flex; align-items: center; gap: .35rem; }
.rx-dl-km[hidden] { display: none; }
.rx-dl-km input { width: 5.5rem; }
.rx-dl-km small { white-space: nowrap; color: #6b7280; font-weight: 400; }
.rx-dl-hint { margin: 0; padding: .55rem .75rem; border-radius: .6rem; background: #eff6ff; color: #1e40af; font-size: .8rem; }
.rx-dl-card footer { display: flex; justify-content: space-between; align-items: center; gap: .5rem; padding: .75rem 1.25rem; border-top: 1px solid #f3f4f6; }
.rx-dl-card footer > div { display: flex; gap: .5rem; }
.rx-dl-btn { padding: .55rem 1rem; border: 1px solid #d1d5db; border-radius: .6rem; background: #fff; color: #111827; font-size: .88rem; font-weight: 600; cursor: pointer; transition: background .15s, border-color .15s; }
.rx-dl-btn:hover { background: #f9fafb; border-color: #9ca3af; }
.rx-dl-btn.primary { background: #2563eb; border-color: #2563eb; color: #fff; }
.rx-dl-btn.primary:hover { background: #1d4ed8; }
.rx-dl-btn.ghost { border-color: transparent; color: #b91c1c; }
.rx-dl-btn.ghost:hover { background: #fef2f2; }
@media (max-width: 760px) { .rx-dlx .rx-dl-body { grid-template-columns: 1fr 1fr; } .rx-dlx-tabs button span { font-size: .85rem; } }
@media (max-width: 560px) { .rx-dl-body, .rx-dlx .rx-dl-body { grid-template-columns: 1fr; } }
.rx-dl-toast { position: fixed; bottom: 1.5rem; left: 50%; transform: translateX(-50%); z-index: 10001; padding: .6rem 1rem; border-radius: .5rem; background: #111827; color: #fff; font-size: .85rem; box-shadow: 0 4px 14px rgba(0,0,0,.2); }
.rx-dl-toast.warn { background: #b45309; }
html.rx-dark .rx-dls { color: #d1d5db; }
html.rx-dark .rx-dls:hover { background: #27272a; color: #fff; }
html.rx-dark .rx-dls.on { background: #172554; color: #93c5fd; }
html.rx-dark .rx-dlh.on { color: #93c5fd; }
html.rx-dark .rx-dls-dot { box-shadow: 0 0 0 2px #18181b; background: #60a5fa; }
html.rx-dark .rx-dl-card { background: #18181b; }
html.rx-dark .rx-dl-card h3 { color: #f4f4f5; }
html.rx-dark .rx-dl-f { color: #d4d4d8; }
html.rx-dark .rx-dl-f input, html.rx-dark .rx-dl-f select, html.rx-dark .rx-dl-f textarea { background: #27272a; border-color: #3f3f46; color: #f4f4f5; }
html.rx-dark .rx-dl-hint { background: #172554; color: #bfdbfe; }
html.rx-dark .rx-dl-card footer { border-color: #27272a; }
html.rx-dark .rx-dl-btn { background: #27272a; border-color: #3f3f46; color: #f4f4f5; }
html.rx-dark .rx-dl-btn.primary { background: #2563eb; border-color: #2563eb; }
html.rx-dark .rx-dl-btn.ghost { background: transparent; border-color: transparent; color: #fca5a5; }
html.rx-dark .rx-dl-x:hover { background: #27272a; color: #fff; }`;
	document.head.appendChild(style);
})();
