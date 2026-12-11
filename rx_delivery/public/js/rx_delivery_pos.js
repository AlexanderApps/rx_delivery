// Deliver at the till (rx_delivery.pos). A Deliver button on POS Next's left rail (beside the
// theme button on small screens) opens a short form: phone, address or directions, GhanaPost
// GPS, zone and fee. The fee goes on the cart as a line (the Delivery Fee item); the details go
// with the sale (Sales Invoice.rx_delivery_info), online or saved offline and synced later, and
// its Rx Delivery is made when the sale is submitted. If the customer pays the courier, the
// cashier takes payment as Pay on Delivery.
(() => {
	if (window.__rx_delivery_pos) return;
	window.__rx_delivery_pos = true;
	const t = (s, a) => (typeof __ === "function" ? __(s, a) : s.replace(/\{(\d+)\}/g, (_, i) => a?.[i] ?? ""));
	const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
	const cartStore = () => document.querySelector("#app")?.__vue_app__?.config.globalProperties.$pinia?._s.get("posCart");
	const M = "rx_delivery.pos.";

	async function call(method, args) {
		const r = await fetch(`/api/method/${M}${method}`, {
			method: "POST",
			headers: { "Content-Type": "application/json", "X-Frappe-CSRF-Token": window.csrf_token || "" },
			body: JSON.stringify(args || {}),
		});
		if (!r.ok) throw new Error(String(r.status));
		return (await r.json()).message;
	}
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

	// ---- on screen ------------------------------------------------------------------------------
	const ICON = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2"/><path d="M15 18H9"/><path d="M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.624l-3.48-4.35A1 1 0 0 0 17.52 8H14"/><circle cx="17" cy="18" r="2"/><circle cx="7" cy="18" r="2"/></svg>`;
	let side, head;
	function button(cls) {
		const b = document.createElement("button");
		b.type = "button";
		b.className = cls;
		b.addEventListener("click", (e) => {
			e.stopPropagation();
			openForm();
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
	function render() {
		if (!opts?.enabled) {
			side?.remove();
			head?.remove();
			return;
		}
		place();
		const on = !!pending;
		const tip = on ? t("Delivery: {0}", [[pending.zone, pending.fee ? money(pending.fee) : ""].filter(Boolean).join(" · ") || t("details set")]) : t("Deliver this sale");
		if (side) {
			side.classList.toggle("on", on);
			side.title = tip;
			side.innerHTML = `${ICON}${on ? '<span class="rx-dls-dot"></span>' : ""}<span class="rx-dls-tip">${esc(tip)}</span>`;
		}
		if (head) {
			head.classList.toggle("on", on);
			head.title = tip;
			head.innerHTML = ICON;
		}
	}

	// ---- the form ------------------------------------------------------------------------------
	let modal;
	async function openForm() {
		const cart = cartStore();
		if (!cart || !opts?.enabled) return;
		if (!opts.fee_item) toast(t("No Delivery Fee item yet: Rx Delivery Settings → Set Up for the Till."), true);
		const customer = customerName(cart.customer);
		let base = pending ? { ...pending } : {};
		if (!pending && customer && navigator.onLine) {
			try {
				const last = await call("last_for", { customer });
				base = { phone: last.phone, whatsapp: last.whatsapp, gps_code: last.gps_code, landmark: last.landmark, zone: last.zone, address: last.address, address_text: last.address_text };
				const z = opts.zones.find((z) => z.name === base.zone);
				if (z) base.fee = z.fee;
			} catch (e) {
				/* a blank form */
			}
		}
		closeForm();
		modal = document.createElement("div");
		modal.className = "rx-dl-modal";
		const zoneOpts = opts.zones.map((z) => `<option value="${esc(z.name)}" ${z.name === base.zone ? "selected" : ""}>${esc(z.name)}${z.fee ? ` · ${money(z.fee)}` : ""}</option>`).join("");
		modal.innerHTML = `<div class="rx-dl-card" role="dialog" aria-modal="true" aria-label="${esc(t("Deliver this sale"))}">
			<header><div><h3>${esc(t("Deliver this sale"))}</h3><p>${esc(customerLabel(cart.customer) || t("No customer chosen"))}</p></div>
				<button type="button" class="rx-dl-x" aria-label="${esc(t("Close"))}">×</button></header>
			<div class="rx-dl-body">
				<label class="rx-dl-f"><span>${esc(t("Phone"))} *</span><input name="phone" type="tel" value="${esc(base.phone || "")}" placeholder="024…"></label>
				<label class="rx-dl-f"><span>${esc(t("WhatsApp"))}</span><input name="whatsapp" type="tel" value="${esc(base.whatsapp && base.whatsapp !== base.phone ? base.whatsapp : "")}" placeholder="${esc(t("Same as phone"))}"></label>
				<label class="rx-dl-f wide"><span>${esc(t("Address or directions"))} *</span><textarea name="address_text" rows="2" placeholder="${esc(t("House, street, area"))}">${esc(base.address_text || "")}</textarea></label>
				<label class="rx-dl-f"><span>${esc(t("Landmark"))}</span><input name="landmark" value="${esc(base.landmark || "")}" placeholder="${esc(t("e.g. blue gate after the Total station"))}"></label>
				<label class="rx-dl-f"><span>${esc(t("GhanaPost GPS"))}</span><input name="gps_code" value="${esc(base.gps_code || "")}" placeholder="GA-183-8164"></label>
				<label class="rx-dl-f"><span>${esc(t("Zone"))}</span><select name="zone"><option value="">—</option>${zoneOpts}</select></label>
				<div class="rx-dl-f"><span>${esc(t("Fee"))}</span>
					<div class="rx-dl-fee"><input name="fee" type="number" min="0" step="0.5" value="${esc(base.fee ?? "")}">
					<span class="rx-dl-km" hidden><input name="km" type="number" min="0" step="0.5" placeholder="km"><small></small></span></div></div>
				<label class="rx-dl-f wide"><span>${esc(t("Notes for the courier"))}</span><input name="notes" value="${esc(base.notes || "")}"></label>
				${opts.pay_on_delivery ? `<p class="rx-dl-hint wide">${esc(t("If the customer pays the courier, take payment as {0}.", [opts.pay_on_delivery]))}</p>` : ""}
			</div>
			<footer>${pending ? `<button type="button" class="rx-dl-btn ghost" data-act="remove">${esc(t("Not a delivery"))}</button>` : "<span></span>"}
				<div><button type="button" class="rx-dl-btn" data-act="cancel">${esc(t("Cancel"))}</button>
				<button type="button" class="rx-dl-btn primary" data-act="save">${esc(t(pending ? "Update" : "Deliver"))}</button></div></footer>
		</div>`;
		document.body.appendChild(modal);
		const $ = (n) => modal.querySelector(`[name="${n}"]`);
		const zoneOf = () => opts.zones.find((z) => z.name === $("zone").value);
		const km = modal.querySelector(".rx-dl-km");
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
		modal.querySelector(".rx-dl-x").onclick = closeForm;
		modal.querySelector('[data-act="cancel"]').onclick = closeForm;
		modal.addEventListener("mousedown", (e) => e.target === modal && closeForm());
		modal.addEventListener("keydown", (e) => {
			e.stopPropagation(); // POS Next's shortcuts stay out of the form
			if (e.key === "Escape") closeForm();
		});
		modal.querySelector('[data-act="remove"]')?.addEventListener("click", () => {
			save(null);
			applyFee(cartStore());
			closeForm();
			toast(t("Not a delivery."));
		});
		modal.querySelector('[data-act="save"]').onclick = () => {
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
			closeForm();
			toast(p.fee ? t("Delivery added: fee {0}.", [money(p.fee)]) : t("Delivery added."));
		};
		setTimeout(() => $("phone").focus(), 30);
	}
	function closeForm() {
		modal?.remove();
		modal = null;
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
		const items = (cart.invoiceItems || []).filter((i) => i.item_code !== feeCode());
		if (items.length) had = true;
		else if (had) {
			had = false; // a finished (or emptied) sale: the next one isn't a delivery
			if (pending) {
				save(null);
				for (const l of feeLines(cart)) cart.removeItem?.(l.item_code, l.uom);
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
.rx-dl-f input, .rx-dl-f select, .rx-dl-f textarea { width: 100%; padding: .55rem .7rem; border: 1px solid #d1d5db; border-radius: .6rem; background: #fff; color: #111827;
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
@media (max-width: 560px) { .rx-dl-body { grid-template-columns: 1fr; } }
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
