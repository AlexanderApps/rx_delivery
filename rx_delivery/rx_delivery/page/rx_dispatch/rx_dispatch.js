// The dispatch board: deliveries waiting for a courier, by zone; tick some, pick a courier,
// and a draft Delivery Trip is made with them as stops. The day's trips on the right.
frappe.pages["rx-dispatch"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Deliveries"), single_column: true });
	new RxDispatch(page, wrapper);
};

class RxDispatch {
	constructor(page, wrapper) {
		this.page = page;
		this.sel = new Set();
		this.data = null;
		page.set_primary_action(__("New Delivery"), () => frappe.new_doc("Rx Delivery"), "add");
		page.set_secondary_action(__("Refresh"), () => this.load());
		page.add_menu_item(__("Couriers"), () => frappe.set_route("List", "Rx Courier"));
		page.add_menu_item(__("Zones"), () => frappe.set_route("List", "Rx Delivery Zone"));
		page.add_menu_item(__("All Deliveries"), () => frappe.set_route("List", "Rx Delivery"));
		page.add_menu_item(__("Cash-ups"), () => frappe.set_route("List", "Rx Courier Cash-up"));
		page.add_menu_item(__("Deliveries Report"), () => frappe.set_route("query-report", "Deliveries"));
		page.add_menu_item(__("Courier Performance"), () => frappe.set_route("query-report", "Courier Performance"));
		this.$root = $(`<div class="rxd"></div>`).appendTo(page.main);
		this.load();
		$(wrapper).on("show", () => this.load());
	}

	async load() {
		if (this.loading) return this.loading; // opening the page fires load twice (page load and show)
		this.loading = this._load().finally(() => (this.loading = null));
		return this.loading;
	}

	async _load() {
		const spin = window.rx_loader?.busy ? window.rx_loader.busy(this.$root[0]) : null;
		try {
			const r = await frappe.call({ method: "rx_delivery.dispatch.board" });
			this.data = r.message;
			const have = new Set(this.data.waiting.map((d) => d.name));
			for (const n of [...this.sel]) if (!have.has(n)) this.sel.delete(n);
			this.render();
		} finally {
			spin?.done?.();
		}
	}

	money(v, cur) {
		return format_currency(v || 0, cur || frappe.defaults.get_default("currency"));
	}

	render() {
		const d = this.data;
		const byZone = new Map();
		for (const x of d.waiting) {
			const z = x.zone || "";
			if (!byZone.has(z)) byZone.set(z, []);
			byZone.get(z).push(x);
		}
		const zones = [...byZone.keys()].sort((a, b) => (a === "" ? -1 : b === "" ? 1 : a.localeCompare(b)));
		const fee = Object.fromEntries(d.zones.map((z) => [z.name, z.fee]));
		const courierOpts = d.couriers
			.map((c) => `<option value="${frappe.utils.escape_html(c.name)}">${frappe.utils.escape_html(c.name)} · ${__(c.kind)}</option>`)
			.join("");
		this.$root.html(`
			<div class="rxd-grid">
				<section class="rxd-main">
					<div class="rxd-bar">
						<div class="rxd-count"><b>${d.waiting.length}</b> ${__("waiting")}<span class="rxd-sel"></span></div>
						<select class="rxd-courier" ${d.couriers.length ? "" : "disabled"}>
							<option value="">${d.couriers.length ? __("Pick a courier…") : __("No couriers yet")}</option>${courierOpts}
						</select>
						<button class="btn btn-primary btn-sm rxd-make" disabled>${__("Create trip")}</button>
					</div>
					${
						d.waiting.length
							? zones.map((z) => this.zoneHtml(z, byZone.get(z), fee[z])).join("")
							: `<div class="rxd-empty">${__("Nothing waiting. New deliveries come from a sale (Create → Delivery) or New Delivery above.")}</div>`
					}
				</section>
				<aside class="rxd-side">
					${
						d.held?.length
							? `<h4>${__("To cash up")}</h4>${d.held
									.map(
										(h) => `<a class="rxd-trip" data-cashup="${frappe.utils.escape_html(h.courier)}" href="#"><div class="rxd-top"><b>${frappe.utils.escape_html(h.courier)}</b>
										<span class="rxd-chip ${h.amount ? "warn" : ""}">${this.money(h.amount)}</span></div><div class="rxd-muted">${__("{0} delivered since their last cash-up", [h.n])}</div></a>`
									)
									.join("")}`
							: ""
					}
					<h4>${__("Trips under way")}</h4>
					${d.trips.length ? d.trips.map((t) => this.tripHtml(t)).join("") : `<div class="rxd-empty small">${__("No trips under way.")}</div>`}
				</aside>
			</div>`);
		this.bind();
		this.sync();
	}

	zoneHtml(zone, rows, fee) {
		const name = zone || __("No zone");
		return `<div class="rxd-zone" data-zone="${frappe.utils.escape_html(zone)}">
			<header>
				<label><input type="checkbox" class="rxd-all"> <b>${frappe.utils.escape_html(name)}</b></label>
				<span class="rxd-muted">${rows.length}${zone && fee ? " · " + __("fee {0}", [this.money(fee)]) : ""}</span>
			</header>
			<div class="rxd-cards">${rows.map((r) => this.cardHtml(r)).join("")}</div>
		</div>`;
	}

	cardHtml(r) {
		const e = frappe.utils.escape_html;
		const chips = [];
		chips.push(`<span class="rxd-chip ${r.status === "Packed" ? "ok" : ""}">${__(r.status)}</span>`);
		if (r.controlled)
			chips.push(
				r.checked_by
					? `<span class="rxd-chip ok" title="${e(r.checked_by)}">${__("Controlled · checked")}</span>`
					: `<span class="rxd-chip bad">${__("Controlled · needs a pharmacist")}</span>`
			);
		if (r.cold_chain) chips.push(`<span class="rxd-chip cold">${__("Cold chain")}</span>`);
		chips.push(
			r.payment === "Collect on delivery"
				? `<span class="rxd-chip warn">${__("Collect {0}", [this.money(r.amount_to_collect, r.currency)])}</span>`
				: `<span class="rxd-chip">${__(r.payment === "On account" ? "On account" : "Prepaid")}</span>`
		);
		if (!r.address) chips.push(`<span class="rxd-chip bad">${__("No address")}</span>`);
		const where = [r.landmark, r.gps_code].filter(Boolean).join(" · ") || (r.address_display || "").replace(/<br>/g, ", ").replace(/<[^>]+>/g, "");
		const wa = window.rx_delivery_wa ? rx_delivery_wa(r.whatsapp || r.phone) : (r.whatsapp || r.phone || "").replace(/[^\d]/g, "");
		const acts = [];
		if (r.status === "Pending") acts.push(`<button class="btn btn-xs btn-default" data-act="packed">${__("Packed")}</button>`);
		if (r.controlled && !r.checked_by && this.data.pharmacist)
			acts.push(`<button class="btn btn-xs btn-default" data-act="check">${__("Check & sign")}</button>`);
		acts.push(`<button class="btn btn-xs btn-default" data-act="zone">${__("Zone")}</button>`);
		if (wa) acts.push(`<a class="btn btn-xs btn-default" target="_blank" rel="noopener" href="https://wa.me/${wa}">WhatsApp</a>`);
		return `<div class="rxd-card ${this.sel.has(r.name) ? "on" : ""}" data-name="${e(r.name)}">
			<input type="checkbox" class="rxd-pick" ${this.sel.has(r.name) ? "checked" : ""}>
			<div class="rxd-body">
				<a class="rxd-cust" href="/desk/rx-delivery/${encodeURIComponent(r.name)}" title="${e(r.customer_name || r.customer)}">${e(r.customer_name || r.customer)}</a>
				<div class="rxd-muted">${e(r.name)}${r.phone ? " · " + e(r.phone) : ""}${r.fee ? " · " + __("fee {0}", [this.money(r.fee, r.currency)]) : ""}</div>
				<div class="rxd-where">${e(where) || `<span class="rxd-muted">${__("No directions yet")}</span>`}</div>
				<div class="rxd-items">${e(r.items_summary || "")}</div>
				<div class="rxd-chips">${chips.join("")}</div>
				<div class="rxd-acts">${acts.join("")}</div>
			</div>
		</div>`;
	}

	tripHtml(t) {
		const pct = t.stops ? Math.round((100 * t.delivered) / t.stops) : 0;
		const tone = t.docstatus === 0 ? "" : t.status === "In Transit" ? "warn" : "ok";
		return `<a class="rxd-trip" href="/desk/delivery-trip/${encodeURIComponent(t.name)}">
			<div class="rxd-top"><b>${frappe.utils.escape_html(t.courier || t.driver_name || t.driver || "")}</b>
				<span class="rxd-chip ${tone}">${t.docstatus === 0 ? __("Draft") : __(t.status)}</span></div>
			<div class="rxd-muted">${frappe.utils.escape_html(t.name)} · ${frappe.datetime.str_to_user(t.departure_time)}</div>
			<div class="rxd-prog"><i style="width:${pct}%"></i></div>
			<div class="rxd-muted">${__("{0} of {1} delivered", [t.delivered, t.stops])}</div>
		</a>`;
	}

	bind() {
		const $r = this.$root;
		$r.find(".rxd-pick").on("change", (ev) => {
			const name = $(ev.target).closest(".rxd-card").data("name");
			ev.target.checked ? this.sel.add(name) : this.sel.delete(name);
			this.sync();
		});
		$r.find(".rxd-all").on("change", (ev) => {
			$(ev.target)
				.closest(".rxd-zone")
				.find(".rxd-card")
				.each((_, el) => (ev.target.checked ? this.sel.add(el.dataset.name) : this.sel.delete(el.dataset.name)));
			this.sync();
		});
		$r.find(".rxd-card").on("click", (ev) => {
			if ($(ev.target).closest("a,button,input").length) return;
			const el = ev.currentTarget;
			this.sel.has(el.dataset.name) ? this.sel.delete(el.dataset.name) : this.sel.add(el.dataset.name);
			this.sync();
		});
		$r.find("[data-act]").on("click", (ev) => this.act(ev.currentTarget.dataset.act, $(ev.currentTarget).closest(".rxd-card").data("name")));
		$r.find(".rxd-courier").on("change", () => this.sync());
		$r.find(".rxd-make").on("click", () => this.makeTrip());
		$r.find("[data-cashup]").on("click", (ev) => {
			ev.preventDefault();
			frappe.new_doc("Rx Courier Cash-up", { courier: ev.currentTarget.dataset.cashup });
		});
	}

	sync() {
		const $r = this.$root;
		$r.find(".rxd-card").each((_, el) => {
			const on = this.sel.has(el.dataset.name);
			el.classList.toggle("on", on);
			el.querySelector(".rxd-pick").checked = on;
		});
		$r.find(".rxd-zone").each((_, z) => {
			const names = [...z.querySelectorAll(".rxd-card")].map((c) => c.dataset.name);
			z.querySelector(".rxd-all").checked = names.length && names.every((n) => this.sel.has(n));
		});
		$r.find(".rxd-sel").text(this.sel.size ? " · " + __("{0} selected", [this.sel.size]) : "");
		$r.find(".rxd-make")
			.prop("disabled", !this.sel.size || !$r.find(".rxd-courier").val() || !this.data.can_trip)
			.text(this.sel.size ? __("Create trip ({0})", [this.sel.size]) : __("Create trip"));
	}

	async act(act, name) {
		if (act === "packed") await frappe.call("rx_delivery.rx_delivery.doctype.rx_delivery.rx_delivery.mark_packed", { name });
		else if (act === "check") {
			const ok = await new Promise((res) =>
				frappe.confirm(__("You checked the controlled drugs in {0} and sign for them?", [name]), () => res(true), () => res(false))
			);
			if (!ok) return;
			await frappe.call("rx_delivery.rx_delivery.doctype.rx_delivery.rx_delivery.mark_checked", { name });
		} else if (act === "zone") {
			const v = await new Promise((res) =>
				frappe.prompt(
					{ fieldname: "zone", fieldtype: "Link", options: "Rx Delivery Zone", label: __("Zone") },
					(x) => res(x),
					__("Move to zone")
				)
			);
			await frappe.call("rx_delivery.dispatch.set_zone", { names: [name], zone: v.zone || null });
		}
		this.load();
	}

	async makeTrip() {
		const courier = this.$root.find(".rxd-courier").val();
		const order = this.data.waiting.map((d) => d.name).filter((n) => this.sel.has(n));
		const r = await frappe.call({
			method: "rx_delivery.trips.make_trip",
			args: { deliveries: order, courier },
			freeze: true,
			freeze_message: __("Making the trip…"),
		});
		this.sel.clear();
		frappe.show_alert({ message: __("Trip {0} made: put the stops in order and submit it when it leaves.", [r.message]), indicator: "green" }, 7);
		frappe.set_route("Form", "Delivery Trip", r.message);
	}
}

frappe.dom.set_style(`
.rxd { padding: 1rem clamp(.75rem, 2.5vw, 2rem) 0; max-width: 1600px; margin: 0 auto; }
@media (max-width: 575px) { .rxd { padding: .75rem .5rem 0; } }
.rxd-grid { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 1.25rem; padding: .25rem 0 2rem; }
@media (max-width: 991px) { .rxd-grid { grid-template-columns: 1fr; } }
.rxd-bar { position: sticky; top: calc(var(--navbar-height, 48px) + 8px); z-index: 3; display: flex; align-items: center; gap: .6rem; flex-wrap: wrap;
	padding: .6rem .75rem; margin-bottom: 1rem; background: var(--card-bg); border: 1px solid var(--border-color); border-radius: .75rem; box-shadow: var(--shadow-sm); }
.rxd-count { flex: 1; min-width: 10rem; color: var(--text-color); }
.rxd-sel { color: var(--text-muted); }
.rxd-courier { height: 30px; padding: 0 .5rem; border: 1px solid var(--border-color); border-radius: .5rem; background: var(--control-bg); color: var(--text-color); max-width: 16rem; }
.rxd-zone { margin-bottom: 1.25rem; }
.rxd-zone > header { display: flex; align-items: center; justify-content: space-between; margin: 0 .25rem .5rem; }
.rxd-zone > header label { margin: 0; display: flex; gap: .45rem; align-items: center; cursor: pointer; }
.rxd-muted { color: var(--text-muted); font-size: .8rem; }
.rxd-cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: .75rem; align-items: start; }
.rxd-card { display: flex; gap: .6rem; padding: .75rem .8rem; background: var(--card-bg); border: 1px solid var(--border-color); border-radius: .75rem;
	cursor: pointer; transition: border-color .15s, box-shadow .15s, transform .15s; }
.rxd-card:hover { border-color: var(--gray-400); box-shadow: var(--shadow-sm); transform: translateY(-1px); }
.rxd-card.on { border-color: var(--primary); box-shadow: 0 0 0 2px color-mix(in srgb, var(--primary) 20%, transparent); }
.rxd-pick { margin-top: .2rem; }
.rxd-body { min-width: 0; flex: 1; display: flex; flex-direction: column; gap: .3rem; }
.rxd-top { display: flex; align-items: baseline; justify-content: space-between; gap: .5rem; }
.rxd-cust { display: block; font-weight: 600; font-size: .95rem; color: var(--text-color); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-top: -.1rem; }
.rxd-where { font-size: .85rem; color: var(--text-color); margin-top: .1rem; }
.rxd-items { font-size: .78rem; color: var(--text-muted); white-space: pre-line; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.rxd-chips { display: flex; flex-wrap: wrap; gap: .3rem; }
.rxd-chip { padding: .05rem .5rem; border-radius: 999px; font-size: .72rem; font-weight: 600; background: var(--subtle-fg); color: var(--text-muted); }
.rxd-chip.ok { background: var(--green-100); color: var(--green-700); }
.rxd-chip.warn { background: var(--yellow-100); color: var(--yellow-800, #92400e); }
.rxd-chip.bad { background: var(--red-100); color: var(--red-700); }
.rxd-chip.cold { background: var(--blue-100); color: var(--blue-700); }
.rxd-acts { display: flex; gap: .3rem; flex-wrap: wrap; opacity: .85; }
.rxd-card:hover .rxd-acts { opacity: 1; }
.rxd-side h4 { margin: .4rem .25rem .75rem; font-size: .95rem; }
.rxd-trip { display: block; padding: .7rem .8rem; margin-bottom: .6rem; background: var(--card-bg); border: 1px solid var(--border-color); border-radius: .75rem;
	color: var(--text-color); text-decoration: none !important; transition: border-color .15s, box-shadow .15s; }
.rxd-trip:hover { border-color: var(--gray-400); box-shadow: var(--shadow-sm); }
.rxd-prog { height: 6px; margin: .45rem 0 .25rem; border-radius: 999px; background: var(--subtle-fg); overflow: hidden; }
.rxd-prog i { display: block; height: 100%; background: var(--green-500, #22c55e); border-radius: 999px; }
.rxd-empty { padding: 2rem 1rem; text-align: center; color: var(--text-muted); background: var(--card-bg); border: 1px dashed var(--border-color); border-radius: .75rem; }
.rxd-empty.small { padding: 1rem; font-size: .85rem; }
`);
