import onScan from "onscan.js";

erpnext.PointOfSale.ItemSelector = class {
	// eslint-disable-next-line no-unused-vars
	constructor({ frm, wrapper, events, pos_profile, settings }) {
		this.wrapper = wrapper;
		this.events = events;
		this.pos_profile = pos_profile;
		this.hide_images = settings.hide_images;
		this.item_display_class = this.hide_images ? "hide-item-image" : "show-item-image";
		this.auto_add_item = settings.auto_add_item_to_cart;

		this.item_ready_group = this.get_parent_item_group();
		this.inti_component();
	}

	inti_component() {
		this.prepare_dom();
		this.make_search_bar();
		this.load_items_data();
		//// Neoffice — item-group buttons above the item grid: load_item_groups_data() /
		//// bind_item_group_events() and the two containers added to the markup below, with the methods
		//// at the end of the class. Upstream only offers the Item Group Link filter in the search bar;
		//// at a touch till the cashier needs one tap per family, coloured (Item Group.pos_color, our
		//// Custom Field). See the marker on load_item_groups_data() for the merge caveats.
		this.load_item_groups_data();  //// added for pos item groups
		this.bind_events();
		this.bind_item_group_events();  //// added for pos item groups
		this.attach_shortcuts();
	}

	prepare_dom() {
		//// added <div class="parent-item-group-container"></div>
		//// added <div class="item-group-container"></div>
		this.wrapper.append(
			`<section class="items-selector">
				<div class="filter-section">
					<div class="label">${__("All Items")}</div>
					<div class="search-field"></div>
					<div class="item-group-field"></div>
				</div>
				<!-- //// Neoffice — the item-group buttons (parent groups, then groups), see has_items in point_of_sale.py -->
				<div class="parent-item-group-container"></div>
				<div class="item-group-container"></div>
				<div class="items-container"></div>
			</section>`
		);

		this.$component = this.wrapper.find(".items-selector");
		this.$items_container = this.$component.find(".items-container");
		this.$item_group_container = this.$component.find(".item-group-container"); //// added for pos item groups
		this.$parent_item_group_container = this.$component.find(".parent-item-group-container"); //// added for pos item groups

		this.$items_container.addClass(this.item_display_class);
	}

	async get_parent_item_group() {
		const r = await frappe.call({
			method: "erpnext.selling.page.point_of_sale.point_of_sale.get_parent_item_group",
			type: "GET",
			args: {
				pos_profile: this.pos_profile,
			},
		});
		if (r.message) this.item_group = this.parent_item_group = r.message;
	}

	async load_items_data() {
		await this.item_ready_group;

		// drop memoized search results so stock qty reflects the latest ledger
		this.search_index = {};
		this.cache_epoch = (this.cache_epoch || 0) + 1;

		this.start_item_loading_animation();

		if (!this.price_list) {
			const res = await frappe.db.get_value("POS Profile", this.pos_profile, "selling_price_list");
			this.price_list = res.message.selling_price_list;
		}

		this.get_items({})
			.then(({ message }) => {
				this.render_item_list(message.items);
			})
			.always(() => {
				this.stop_item_loading_animation();
			});
	}

	get_items({ start = 0, page_length = 40, search_term = "" }) {
		const doc = this.events.get_frm().doc;
		const price_list = (doc && doc.selling_price_list) || this.price_list;
		//// Neoffice — the current customer is passed to get_items (whose signature we widened, marked
		//// in point_of_sale.py) so the grid can show the promotional price that applies to THIS
		//// customer's group rather than the bare price list rate.
		const customer = (doc && doc.customer) || this.customer;
		let { item_group, pos_profile } = this;

		return frappe.call({
			method: "erpnext.selling.page.point_of_sale.point_of_sale.get_items",
			type: "GET",
			freeze: true,
			//// Neoffice — the customer is sent too, for its promotional prices (7ecd583775), see get_items.
			args: { start, page_length, price_list, item_group, pos_profile, customer, search_term },
		});
	}

	render_item_list(items) {
		this.$items_container.html("");

		if (!items?.length) {
			this.set_items_not_found_banner();
			return;
		}

		if (this.$items_container.hasClass("items-not-found")) {
			this.$items_container.removeClass("items-not-found");
			this.$items_container.addClass(this.item_display_class);
		}

		if (this.hide_images) {
			this.$items_container.append(this.render_item_list_column_header());
		}

		items?.forEach((item) => {
			const item_html = this.get_item_html(item);
			this.$items_container.append(item_html);
		});
	}

	set_items_not_found_banner() {
		this.$items_container.removeClass(this.item_display_class);
		this.$items_container.addClass("items-not-found");
		this.$items_container.html(__("Items not found."));
	}

	render_item_list_column_header() {
		return `<div class="list-column">
			<div class="column-name">${__("Name")}</div>
			<div class="column-price">${__("Price")}</div>
			<div class="column-uom">${__("UOM")}</div>
			<div class="column-qty-available">${__("Quantity Available")}</div>
		</div>`;
	}

	get_item_html(item) {
		const me = this;
		// eslint-disable-next-line no-unused-vars
		function sanitize_item_data(item) {
			return Object.fromEntries(
				Object.entries(item).map(([key, value]) => [
					key,
					typeof value === "string" ? frappe.utils.escape_html(value) : value,
				])
			);
		}
		const sanitize_item = sanitize_item_data(item);
		const {
			item_code,
			stock_uom,
			item_name,
			item_image,
			serial_no,
			batch_no,
			barcode,
			actual_qty,
			uom,
			price_list_rate,
		} = sanitize_item;
		const precision = flt(price_list_rate, 2) % 1 != 0 ? 2 : 0;
		let indicator_color;
		let qty_to_display = actual_qty;

		if (item.is_stock_item) {
			indicator_color = actual_qty > 10 ? "green" : actual_qty <= 0 ? "red" : "orange";

			if (Math.round(qty_to_display) > 999) {
				qty_to_display = Math.round(qty_to_display) / 1000;
				qty_to_display = qty_to_display.toFixed(1) + "K";
			}
		} else {
			indicator_color = "";
			qty_to_display = "";
		}

		function get_item_image_html() {
			if (me.hide_images) return "";
			if (item_image) {
				return `<div class="item-qty-pill">
							<span class="indicator-pill whitespace-nowrap ${indicator_color}">${qty_to_display}</span>
						</div>
						<div class="item-display">
							<img
								onerror="cur_pos.item_selector.handle_broken_image(this)"
								class="item-img" src="${item_image}"
								alt="${item_name}"
							>
						</div>`;
			} else {
				return `<div class="item-qty-pill">
							<span class="indicator-pill whitespace-nowrap ${indicator_color}">${qty_to_display}</span>
						</div>
						<div class="item-display abbr">${frappe.get_abbr(item_name)}</div>`;
			}
		}

		////
		//// Neoffice — added, with the div_attr block below (c319057093 / 371ca292fc, 2023-11-08;
		//// 1a6ccdb835 for the attributes): upstream renders one plain `item-rate`. Ours shows the list
		//// price struck through next to the promotional price when the item carries one (promo_price
		//// from get_items), and lists a variant's attributes under the tile.
		//// The unit and the attribute names and values are escaped, as upstream now escapes its own tile
		//// (merged with v15.123.0).
		//// Frappe 16: the unit arrives already escaped (sanitize_item_data above), so it is not escaped twice.
		function get_promo_price_html() {
			if(item.promo_price && item.promo_price > -1 && price_list_rate > 0) {
				const promo_precision = flt(item.promo_price, 2) % 1 != 0 ? 2 : 0;
				return `<div class="item-prices"><div class="item-rate has-promo">${frappe.utils.escape_html(format_currency(price_list_rate, item.currency, precision)) || 2}</div><div class="item-promo-rate">${frappe.utils.escape_html(format_currency(item.promo_price, item.currency, promo_precision))} / ${uom}</div>`;
			} else {
				return `<div class="item-prices"><div class="item-rate">${frappe.utils.escape_html(format_currency(price_list_rate, item.currency, precision)) || 0} / ${uom}</div>`;
			}
		}

		let div_attr = "";
		if(item.attributes) {
			div_attr = "";
			div_attr += "<div class='item-attribute'><div class='content-attribute'>";
			item.attributes.forEach(function(attribute) {
				div_attr += "<span><i>" + frappe.utils.escape_html(attribute.attribute) + "</i> : <strong>" + frappe.utils.escape_html(attribute.attribute_value) + "</strong></span><br>";
			});
			div_attr += "</div></div>";
		}
		////

		////replace data-batch-no="${escape(batch_no)}" data-uom="${escape(stock_uom)}" instead of data-batch-no="${escape(batch_no)}" data-uom="${escape(uom)}" ?
		////added <div class="wrap-item-attribute">${div_attr}</div>
		////replace ${get_promo_price_html()} instead of <div class="item-rate">${format_currency(price_list_rate, item.currency, precision) || 0} / ${uom}</div>
		return `<div class="item-wrapper"
				data-item-code="${item_code}" data-serial-no="${serial_no}"
				data-batch-no="${batch_no}" data-uom="${uom}"
				data-rate="${price_list_rate || 0}"
				data-stock-uom="${stock_uom}"
				title="${item_name}">
				<!-- //// Neoffice — the variant attributes (see div_attr) -->
				<div class="wrap-item-attribute">${div_attr}</div>
				${get_item_image_html()}

				<div class="item-detail">
					<div class="item-name">
						${!me.hide_images ? frappe.ellipsis(item_name, 18) : item_name}
					</div>
					<!-- //// Neoffice — the price with its promotion (see get_promo_price_html) -->
					${
						!me.hide_images
							? get_promo_price_html()
							: `
							<!-- //// Neoffice — Frappe 16: in upstream's list layout (images hidden) the price column shows the promotion too -->
							<div class="item-price">${
								item.promo_price && item.promo_price > -1 && price_list_rate > 0
									? `<s>${frappe.utils.escape_html(format_currency(price_list_rate, item.currency, precision))}</s> ${frappe.utils.escape_html(format_currency(item.promo_price, item.currency, flt(item.promo_price, 2) % 1 != 0 ? 2 : 0))}`
									: frappe.utils.escape_html(format_currency(price_list_rate, item.currency, precision)) || 0
							}</div>
							<div class="item-uom">${uom}</div>
							<div class="item-qty-available">${item.is_stock_item ? qty_to_display : __("Non stock item")}</div>
							`
					}
				</div>
			</div>`;
	}

	handle_broken_image($img) {
		const item_abbr = frappe.utils.escape_html($($img).attr("alt"));
		$($img).parent().replaceWith(`<div class="item-display abbr">${item_abbr}</div>`);
	}

	make_search_bar() {
		const me = this;
		this.$component.find(".search-field").html("");
		this.$component.find(".item-group-field").html("");

		this.search_field = frappe.ui.form.make_control({
			df: {
				label: __("Search"),
				fieldtype: "Data",
				placeholder: __("Search by item code, serial number or barcode"),
			},
			parent: this.$component.find(".search-field"),
			render_input: true,
		});
		this.item_group_field = frappe.ui.form.make_control({
			df: {
				label: __("Item Group"),
				fieldtype: "Link",
				options: "Item Group",
				placeholder: __("Select item group"),
				only_select: true,
				onchange: function () {
					me.item_group = this.value;
					!me.item_group && (me.item_group = me.parent_item_group);
					me.filter_items();
					me.set_item_selector_filter_label(this.value);
				},
				get_query: function () {
					return {
						query: "erpnext.selling.page.point_of_sale.point_of_sale.item_group_query",
						filters: {
							pos_profile: me.pos_profile,
						},
					};
				},
			},
			parent: this.$component.find(".item-group-field"),
			render_input: true,
		});
		this.search_field.toggle_label(false);
		this.item_group_field.toggle_label(false);

		$(this.item_group_field.awesomplete.ul).css("min-width", "unset");

		this.hide_open_link_btn();
		this.attach_clear_btn();
		//// Neoffice — added, no upstream equivalent (7cf81b4371, 2024-03-14 "update for future
		//// advanced search"): a magnifier button next to the search field opens a MultiSelectDialog on
		//// Item, with the supplier child columns (supplier / supplier_part_no), so the cashier can find
		//// an item by supplier reference and add several at once — the till search matches item code,
		//// name and barcode only.
		//// TO REVIEW: the dialog is wired up inside a 500 ms setTimeout and refreshed through jQuery
		//// events on Frappe's internal markup; it will break on any dialog rework upstream.
		//// Frappe 16: the desk no longer loads Font Awesome, the magnifier is Frappe's own search icon.
		let search_element = this.$component.find('.search-field').find('div')[0];
		$(search_element).append(`<span class="search-icon">${frappe.utils.icon("search", "sm")}</span>`);

		$(search_element).on('click', '.search-icon', function() {
			const self = me || this;
			const modalDialog = new frappe.ui.form.MultiSelectDialog({
				doctype: "Item",
				target: cur_frm,
				setters: {
					item_name: null,
					item_group: null,
					brand: null,
				},
				add_filters_group: 1,
				allow_child_item_selection: 1,
				child_fieldname: "supplier_items",
				child_columns: ["supplier", "supplier_part_no"],
				get_query: function() {
					return {
						filters: { }
					};
				},
				action(selections) {
					cur_dialog.hide();
					
					if (selections && selections.length) {
						for (const item_code of selections) {
							if (typeof me !== 'undefined' && me && me.events && typeof me.events.item_selected === 'function') {
								me.events.item_selected({
									field: 'qty',
									value: "+1",
									item: {
										item_code: item_code,
										batch_no: "",
										serial_no: "",
										uom: "",
										rate: ""
									}
								});
							}
						}
					}
				}
			});
			
			// Wait for the dialog to be fully initialized
			setTimeout(() => {
				// Main method to refresh results
				const refreshResults = function() {
					if (modalDialog.is_child_selection_enabled()) {
						modalDialog.show_child_results();
					} else {
						modalDialog.get_results();
					}
				};
				
				// Configure event listeners
				modalDialog.dialog.$wrapper.on('awesomplete-selectcomplete', function() {
					refreshResults();
				});
				
				// Handle value removal (when a field loses focus)
				modalDialog.dialog.$wrapper.on('blur', '[data-fieldtype="Link"]', function() {
					setTimeout(refreshResults, 100);
				});
				
				// Listen to Data field changes
				modalDialog.dialog.$wrapper.on('input', '[data-fieldtype="Data"]', function() {
					clearTimeout(this.inputTimeout);
					this.inputTimeout = setTimeout(refreshResults, 300);
				});
			}, 500);
		});
	}

	set_item_selector_filter_label(value) {
		const $filter_label = this.$component.find(".label");

		$filter_label.html(value ? frappe.utils.escape_html(__(value)) : __("All Items"));
	}

	hide_open_link_btn() {
		$(this.item_group_field.$wrapper.find(".btn-open")).css("display", "none");
	}

	//// Neoffice — added scan button (and the frappe.ui.Scanner handler below): opens the camera
	//// scanner on a tablet till that has no barcode gun. Upstream only listens to keyboard-wedge
	//// scanners through onscan.js. The .link-btn:last-child selector of the clear button had to
	//// change with it, since there are now two buttons in the field.
	attach_clear_btn() {
		this.search_field.$wrapper.find(".control-input").append(
			`<span class="link-btn" style="top: 0px; right: 25px; ">
				<a class="btn-open no-decoration" title="${__("Clear")}">
					${frappe.utils.icon("x", "sm")}
				</a>
			<!-- //// Neoffice — a camera scan button next to the clear button (c9f1137f61, 2025-03-21) -->
			</span>
			<span style="display: inline;position: absolute;right: 8px;top: 2px;" id="scanBarcode">
				<a class="btn-open no-decoration" title="${__("Scan")}">
					${frappe.utils.icon("scan", "sm")}
				</a>
			</span>`
		);
		//// Neoffice — the clear and scan buttons of the search field (c9f1137f61).
		//// Frappe 16: the clear button keeps upstream's selector (`:last-child` matched nothing, the scan span comes after it).

		this.item_group_field.$wrapper.find(".link-btn").append(
			`<a class="btn-clear" tabindex="-1" style="display: inline-block;" title="${__("Clear Link")}">
				${frappe.utils.icon("x", "xs")}
			</a>`
		);

		this.$clear_search_btn = this.search_field.$wrapper.find(".link-btn");
		//// Neoffice — the button that opens the camera
		this.$scan_barcode_btn = this.search_field.$wrapper.find("#scanBarcode");
		this.$clear_item_group_btn = this.item_group_field.$wrapper.find(".btn-clear");

		this.$clear_search_btn.on("click", "a", () => {
			this.set_search_value("");
			this.search_field.set_focus();
		});

		this.$clear_item_group_btn.on("click", () => {
			$(this.item_group_field.$input[0]).val("").trigger("input");
			this.item_group_field.set_focus();
		});
		//// Neoffice — scanning with the camera adds the item (c9f1137f61, 2025-03-21), see the button above.
	
		this.$scan_barcode_btn.on("click", () => {
			new frappe.ui.Scanner({
				dialog: true,
				multiple: false,
				on_scan: (data) => {
					if (data && data.result && data.result.text) {
						frappe.show_alert({
							message: __('Product scanned') + " <b>" + data.result.text + "</b> " + 
									__('in format') + " " + data.result.format.formatName,
							indicator: 'green'
						}, 5);
						
						this.set_search_value(data.result.text);
						this.filter_items({ search_term: data.result.text });
					}
				}
			});
		});
	}

	set_search_value(value) {
		$(this.search_field.$input[0]).val(value).trigger("input");
	}

	bind_events() {
		const me = this;
		window.onScan = onScan;

		onScan.decodeKeyEvent = function (oEvent) {
			var iCode = this._getNormalizedKeyNum(oEvent);
			switch (true) {
				case iCode >= 48 && iCode <= 90: // numbers and letters
				case iCode >= 106 && iCode <= 111: // operations on numeric keypad (+, -, etc.)
				case (iCode >= 160 && iCode <= 164) || iCode == 170: // ^ ! # $ *
				case iCode >= 186 && iCode <= 194: // (; = , - . / `)
				case iCode >= 219 && iCode <= 222: // ([ \ ] ')
				case iCode == 32: // spacebar
					if (oEvent.key !== undefined && oEvent.key !== "") {
						return oEvent.key;
					}

					var sDecoded = String.fromCharCode(iCode);
					switch (oEvent.shiftKey) {
						case false:
							sDecoded = sDecoded.toLowerCase();
							break;
						case true:
							sDecoded = sDecoded.toUpperCase();
							break;
					}
					return sDecoded;
				case iCode >= 96 && iCode <= 105: // numbers on numeric keypad
					return 0 + (iCode - 96);
			}
			return "";
		};

		onScan.attachTo(document, {
			onScan: (sScancode) => {
				if (this.search_field && this.$component.is(":visible")) {
					this.search_field.set_focus();
					this.set_search_value(sScancode);
					this.barcode_scanned = true;
				}
			},
		});

		this.$component.on("click", ".item-wrapper", function () {
			const $item = $(this);
			const item_code = $item.attr("data-item-code");
			let batch_no = $item.attr("data-batch-no");
			let serial_no = $item.attr("data-serial-no");
			let uom = $item.attr("data-uom");
			let rate = $item.attr("data-rate");
			let stock_uom = $item.attr("data-stock-uom");

			// escape(undefined) returns "undefined" then unescape returns "undefined"
			batch_no = ["undefined", "null"].includes(batch_no) ? undefined : batch_no;
			serial_no = serial_no === "undefined" ? undefined : serial_no;
			uom = uom === "undefined" ? undefined : uom;
			rate = rate === "undefined" ? undefined : rate;
			stock_uom = stock_uom === "undefined" ? undefined : stock_uom;

			me.events.item_selected({
				field: "qty",
				value: "+1",
				item: { item_code, batch_no, serial_no, uom, rate, stock_uom },
			});
		});

		this.search_field.$input.on("input", (e) => {
			clearTimeout(this.last_search);
			this.last_search = setTimeout(() => {
				const search_term = e.target.value;
				this.filter_items({ search_term });
			}, 300);

			this.$clear_search_btn.toggle(Boolean(this.search_field.$input.val()));
		});

		this.search_field.$input.on("focus", () => {
			this.$clear_search_btn.toggle(Boolean(this.search_field.$input.val()));
		});
	}

	attach_shortcuts() {
		const ctrl_label = frappe.utils.is_mac() ? "⌘" : "Ctrl";
		this.search_field.parent.attr("title", `${ctrl_label}+I`);
		frappe.ui.keys.add_shortcut({
			shortcut: "ctrl+i",
			action: () => this.search_field.set_focus(),
			condition: () => this.$component.is(":visible"),
			description: __("Focus on search input"),
			ignore_inputs: true,
			page: cur_page.page.page,
		});
		this.item_group_field.parent.attr("title", `${ctrl_label}+G`);
		frappe.ui.keys.add_shortcut({
			shortcut: "ctrl+g",
			action: () => this.item_group_field.set_focus(),
			condition: () => this.$component.is(":visible"),
			description: __("Focus on Item Group filter"),
			ignore_inputs: true,
			page: cur_page.page.page,
		});

		// for selecting the last filtered item on search
		frappe.ui.keys.on("enter", () => {
			const selector_is_visible = this.$component.is(":visible");
			if (!selector_is_visible || this.search_field.get_value() === "") {
				return;
			}

			//// Neoffice — added guard (c5d374aaed, 2025-12-06 "prevent Enter key from triggering item click
			//// when dialog is open"): with the "Set Item Price" dialog open (pos_controller.js), Enter was
			//// both confirming the price AND re-triggering this handler, adding the item twice.
			// Don't trigger item click if a dialog is open (e.g., price entry dialog)
			if (cur_dialog) {
				return;
			}

			if (this.items.length == 1) {
				this.$items_container.find(".item-wrapper").click();
				frappe.utils.play_sound("submit");
				this.set_search_value("");
			} else if (this.items.length == 0 && this.barcode_scanned) {
				// only show alert of barcode is scanned and enter is pressed
				frappe.show_alert({
					message: __("No items found. Scan barcode again."),
					indicator: "orange",
				});
				frappe.utils.play_sound("error");
				this.barcode_scanned = false;
				this.set_search_value("");
			}
		});
	}

	filter_items({ search_term = "" } = {}) {
		this.start_item_loading_animation();

		const selling_price_list = this.events.get_frm().doc.selling_price_list;
		//// Neoffice — added: upstream re-arms auto-add on every filter_items call, so clearing the
		//// search box could add the first item of the reloaded grid on its own. Origin commit gives no
		//// rationale (TO REVIEW).
		//// if search term is empty, disable auto add item
		if (search_term !== "") this.auto_add_item = true;

		if (search_term) {
			search_term = search_term.toLowerCase();

			// memoize
			this.search_index = this.search_index || {};
			this.search_index[selling_price_list] = this.search_index[selling_price_list] || {};
			if (this.search_index[selling_price_list][search_term]) {
				const items = this.search_index[selling_price_list][search_term];
				this.items = items;
				this.render_item_list(items);
				this.auto_add_item &&
					this.search_field.$input[0].value &&
					this.items.length == 1 &&
					this.add_filtered_item_to_cart();
				return;
			}
		}

		const epoch = this.cache_epoch;
		this.get_items({ search_term })
			.then(({ message }) => {
				// eslint-disable-next-line no-unused-vars
				const { items, serial_no, batch_no, barcode } = message;
				// skip caching if a reload happened while this search was in flight (stale stock qty)
				if (search_term && !barcode && epoch === this.cache_epoch) {
					this.search_index[selling_price_list] = this.search_index[selling_price_list] || {};
					this.search_index[selling_price_list][search_term] = items;
				}
				this.items = items;
				this.render_item_list(items);
				this.auto_add_item &&
					this.search_field.$input[0].value &&
					this.items.length == 1 &&
					this.add_filtered_item_to_cart();
			})
			.always(() => {
				this.stop_item_loading_animation();
			});
	}

	start_item_loading_animation() {
		this.$items_container.addClass("is-loading");
	}

	stop_item_loading_animation() {
		this.$items_container.removeClass("is-loading");
	}

	add_filtered_item_to_cart() {
		this.$items_container.find(".item-wrapper").click();
		this.set_search_value("");
	}

	toggle_component(show) {
		this.set_search_value("");
		this.$component.css("display", show ? "flex" : "none");
	}

	//// Neoffice — added block, no upstream equivalent: builds the item-group buttons (parents from
	//// the group tree, then the children of the current group), keeps only the groups that have
	//// sellable items (point_of_sale.has_items, our endpoint) and picks a readable text colour from
	//// the group's pos_color luminance. Runs to the end of the class.
	//// TO REVIEW before the upstream merge, two real defects:
	////   - (fixed 2026-09-03) the root group used to be matched by a hard-coded French literal;
	////     it is now resolved through the tree (parent_item_group is not set).
	////   - render_item_group_list / render_parent_item_group_list await one has_items() round-trip
	////     PER GROUP, in sequence, every time the bar is redrawn.
	//// added functions for pos item groups
	async load_item_groups_data() {
		let res = [];
		let res_all = [];
		let res_childs = [];
		let res_parent = [];
		let res_all_parents = [];
		if(!this.item_group) {
			//// Neoffice — the root Item Group's NAME is translated at setup (`_("All Item Groups")`), so
			//// the French literal used until 2026-09-03 only matched French-set-up sites and the group
			//// bar came up empty everywhere else. Resolve the root through the tree.
			const root_groups = await frappe.db.get_list("Item Group", {filters: {'parent_item_group': ['is', 'not set']}, fields: ["name"], limit: 1});
			const root_group = root_groups.length ? root_groups[0].name : "All Item Groups";
			res_childs = await frappe.db.get_list("Item Group", {filters: {'parent_item_group': root_group},  fields: ["name", "parent_item_group", "pos_color"]});
			let pos_profile_doc = await frappe.db.get_doc("POS Profile", this.pos_profile);
			if (pos_profile_doc && pos_profile_doc.item_groups) {
				let itemGroupNames = pos_profile_doc.item_groups.map(entry => entry.item_group);

				res_childs = res_childs.filter(itemGroupName => !itemGroupNames.includes(itemGroupName));
			}
		} else {
			let group_data = await frappe.db.get_value("Item Group", this.item_group, "group_tree")
			if(group_data.message.group_tree) {
				let split_group = group_data.message.group_tree.split(">");
				for (let group of split_group) {
					let parent = await frappe.db.get_list("Item Group", {
						filters: {'item_group_name': group},
						fields: ["name", "parent_item_group", "pos_color"]
					});
					res_all_parents = res_all_parents.concat(parent);
				}
			}
			res_childs = await frappe.db.get_list("Item Group", {filters: {'parent_item_group': this.item_group},  fields: ["name", "parent_item_group", "pos_color"]});
		}
		this.item_groups = res_all_parents;
		await this.render_parent_item_group_list(this.item_groups);
		this.item_groups = res_childs;
		await this.render_item_group_list(this.item_groups);
		document.querySelectorAll('.item-group-wrapper').forEach(element => {
			this.setTextColor(element);
		});
	}

	async render_item_group_list(item_groups) {
		const item_group_container = this.$component.find('.item-group-container');
		item_group_container.html('');

		for (let item_group of item_groups) {
			let r = await frappe.call({
				method: "erpnext.selling.page.point_of_sale.point_of_sale.has_items",
				args: { item_group: item_group.name, pos_profile: this.pos_profile },
			})

			if(r.message && r.message.count > 0) {
				const item_group_html = this.get_item_group_html(item_group);
				item_group_container.append(item_group_html);
			}
		}
	}

	async render_parent_item_group_list(item_groups) {
		const item_group_container = this.$component.find('.parent-item-group-container');
		item_group_container.html('');

		for (let item_group of item_groups) {
			let r = await frappe.call({
				method: "erpnext.selling.page.point_of_sale.point_of_sale.has_items",
				args: { item_group: item_group.name, pos_profile: this.pos_profile },
			})

			if(r.message && r.message.count > 0) {
				const item_group_html = this.get_item_group_html(item_group);
				item_group_container.append(item_group_html);
			}
		}
	}

	get_item_group_html(item_group) {
		let bgColor = item_group.pos_color ? `background-color: ${item_group.pos_color};` : '';
		return (
			`<div class="item-group-wrapper" data-item-group-name="${escape(item_group.name)}" style="${bgColor}">
            ${item_group.name}
        </div>`
		);
	}

	bind_item_group_events() {
		const me = this;
		this.$item_group_container.on("click", ".item-group-wrapper", function(){
			const $item_group = $(this);
			const item_group_name = unescape($item_group.attr('data-item-group-name'));
			me.filter_items_by_item_group(item_group_name, me);
		});
		this.$parent_item_group_container.on("click", ".item-group-wrapper", function(){
			const $item_group = $(this);
			const item_group_name = unescape($item_group.attr('data-item-group-name'));
			me.filter_items_by_item_group(item_group_name);
		});
	}

	filter_items_by_item_group(item_group_name) {
		this.item_group = item_group_name;
		!this.item_group && (this.item_group = this.parent_item_group);
		this.filter_items();
		this.load_item_groups_data();
	}

	getLuminance(r, g, b) {
		let a = [r, g, b].map(function (v) {
			v /= 255;
			return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
		});
		return 0.2126 * a[0] + 0.7152 * a[1] + 0.0722 * a[2];
	}

	setTextColor(element) {
		let bgColor = window.getComputedStyle(element).backgroundColor;
		let matches = bgColor.match(/^rgb\((\d+),\s*(\d+),\s*(\d+)\)$/);

		if (matches && matches.length >= 4) {
			let luminance = this.getLuminance(parseInt(matches[1]), parseInt(matches[2]), parseInt(matches[3]));
			if (luminance > 0.5) {
				element.style.color = 'black';
			} else {
				element.style.color = 'white';
			}
		}
	}
};
