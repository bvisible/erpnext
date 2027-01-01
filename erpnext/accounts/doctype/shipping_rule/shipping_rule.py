# Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# License: GNU General Public License v3. See license.txt

# For license information, please see license.txt


import frappe
from frappe import _, msgprint, throw
from frappe.model.document import Document
from frappe.utils import cint, flt, fmt_money  # //// Neoffice — cint, for the row references (see _remap_row_ids)

import erpnext


class OverlappingConditionError(frappe.ValidationError):
	pass


class FromGreaterThanToError(frappe.ValidationError):
	pass


class ManyBlankToValuesError(frappe.ValidationError):
	pass


########################################################################
# //// Neoffice — "Multiple Constraints" shipping: +887 / -22 lines against v15.89.0.
####
# //// Upstream ShippingRule charges either a Fixed amount or one bracket picked from the
# //// `conditions` table by Net Total or Net Weight. Our customers ship real parcels, where the
# //// price depends on WEIGHT AND SIZE AND VALUE at once, so a fourth calculate_based_on mode
# //// was added: "Multiple Constraints" reads the `condition_multiple_constraints` child table
# //// (added DocType, marked in its own file), packs the order items into boxes with a 3D
# //// bin-packing pass and picks the matching bracket. Related: the Item dimension /
# //// default-weight fields, packing_visualization.py/.js and shipping_rule.js (all marked).
####
# //// Source commits: 5bb3903da1 (2025-03-13, "Advanced Shipping Rule with Multiple Constraints
# //// (Dimensions, Weight, Price, Taxes)") · 7534a0d7f6 (2025-03-17, py3dbp packing +
# //// matplotlib visualisation) · d527e06d77 (2025-03-24, "Update shipping taxes") ·
# //// a50104af31 (2025-04-05, "Fix bug shipping") · d62d07f7d4 (2025-08-15, default weight).
# //// Only 5bb3903da1 states a rationale; the four others are fixes with no further detail.
####
# //// The divergence is delimited in place by the existing
# ////   `# //// Start: Custom Shipping Rule - Multiple Constraints ////` /
# ////   `# //// End: … ////` pairs (they mark WHAT, these markers add WHY). It covers: the
# //// generated type block (imports, the calculate_based_on Literal, condition_multiple_
# //// constraints), validate() and validate_from_to_values() (both skip the overlap / from-to
# //// checks in the new mode — brackets are allowed to overlap on several axes),
# //// get_shipping_amount_from_multiple_constraints() and its packing helpers, and a full
# //// rewrite of add_shipping_rule_to_tax_table() with remove_shipping_charges_from_tax_table().
####
# //// TO REVIEW before the upstream merge:
# ////   - py3dbp / numpy / matplotlib are runtime dependencies of an *accounting* doctype;
# ////     they were added to pyproject.toml by 7534a0d7f6.
# ////   - remove_shipping_charges_from_tax_table() identifies our own rows by scanning tax
# ////     descriptions for "shipping"/"delivery"/"freight"/"port"/"multi" (see the marker there).
# ////   - the file lost its trailing newline in 5bb3903da1.
# //// Given the size, resolve this file from these commits, not hunk by hunk.
########################################################################
# //// Neoffice — one unit is written several ways on our sites ("Cm", "cm" and "Centimètre" stand side by
# //// side with no factor between them): they are the same unit, never refused for a missing factor.
SAME_UNIT_SPELLINGS = (
	("cm", "centimeter", "centimetre", "centimètre", "zentimeter"),
	("mm", "millimeter", "millimetre", "millimètre"),
	("m", "meter", "metre", "mètre"),
	("g", "gram", "gramme", "gramm"),
	("kg", "kilogram", "kilogramme", "kilogramm"),
)


# //// Neoffice — a weight or a size that cannot be converted is never priced as it stands.
class MissingConversionFactorError(frappe.ValidationError):
	pass


# //// Neoffice — added: the names a unit answers to, its own first.
def unit_spellings(uom: str) -> tuple:
	name = uom.strip().lower()
	return next(((uom, *group) for group in SAME_UNIT_SPELLINGS if name in group), (uom,))


# //// Neoffice — added: replaces a lookup that answered "1" when it found nothing.
def get_uom_factor(from_uom: str, to_uom: str) -> float | None:
	"""From one unit to the other under any spelling of each; None when the site records no factor."""
	sources, targets = unit_spellings(from_uom), unit_spellings(to_uom)
	if {source.lower() for source in sources} & {target.lower() for target in targets}:
		return 1.0
	for source in sources:
		for target in targets:
			if factor := frappe.db.get_value(
				"UOM Conversion Factor", {"from_uom": source, "to_uom": target}, "value"
			):
				return flt(factor)
			if factor := frappe.db.get_value(
				"UOM Conversion Factor", {"from_uom": target, "to_uom": source}, "value"
			):
				return 1 / flt(factor)
	return None


class ShippingRule(Document):
	# begin: auto-generated types
	# This code is auto-generated. Do not modify anything in this block.

	from typing import TYPE_CHECKING

	if TYPE_CHECKING:
		from frappe.types import DF

		from erpnext.accounts.doctype.shipping_rule_condition.shipping_rule_condition import (
			ShippingRuleCondition,
		)
		# //// Start: Custom Shipping Rule - Multiple Constraints ////
		from erpnext.accounts.doctype.shipping_rule_condition_multiple_constraints.shipping_rule_condition_multiple_constraints import (
			ShippingRuleConditionMultipleConstraints,
		)
		# //// End: Custom Shipping Rule - Multiple Constraints ////
		from erpnext.accounts.doctype.shipping_rule_country.shipping_rule_country import ShippingRuleCountry

		account: DF.Link
		# //// Start: Custom Shipping Rule - Multiple Constraints ////
		# //// calculate_based_on: DF.Literal["Fixed", "Net Total", "Net Weight"]
		calculate_based_on: DF.Literal["Fixed", "Net Total", "Net Weight", "Multiple Constraints"]
		# //// End: Custom Shipping Rule - Multiple Constraints ////
		company: DF.Link
		# //// Start: Custom Shipping Rule - Multiple Constraints ////
		condition_multiple_constraints: DF.Table[ShippingRuleConditionMultipleConstraints]
		# //// End: Custom Shipping Rule - Multiple Constraints ////
		conditions: DF.Table[ShippingRuleCondition]
		cost_center: DF.Link | None
		countries: DF.Table[ShippingRuleCountry]
		disabled: DF.Check
		label: DF.Data
		project: DF.Link | None
		shipping_amount: DF.Currency
		shipping_rule_type: DF.Literal["Selling", "Buying"]
	# end: auto-generated types

	# //// Start: Custom Shipping Rule - Multiple Constraints ////
	def validate(self):
		self.validate_account_company()
		self.validate_from_to_values()
		self.sort_shipping_rule_conditions()
		# ////self.validate_overlapping_shipping_rule_conditions()
		# Only validate overlapping conditions if not using multiple constraints
		if self.calculate_based_on != "Multiple Constraints":
			self.validate_overlapping_shipping_rule_conditions()
	# //// End: Custom Shipping Rule - Multiple Constraints ////

	def validate_account_company(self):
		if not self.company or not self.account:
			return

		if frappe.get_cached_value("Account", self.account, "company") != self.company:
			throw(
				_("Shipping Account {0} does not belong to Company {1}").format(
					frappe.bold(self.account), frappe.bold(self.company)
				),
				title=_("Invalid Shipping Account"),
			)

	# //// Start: Custom Shipping Rule - Multiple Constraints ////
	def validate_from_to_values(self):
		# Skip validation for multiple constraints mode
		if self.calculate_based_on == "Multiple Constraints":
			return

		if self.calculate_based_on == "Fixed":
			if self.conditions:
				self.set("conditions", [])
			return

		zero_to_values = []

		for d in self.get("conditions"):
			self.round_floats_in(d)

			# values cannot be negative
			self.validate_value("from_value", ">=", 0.0, d)
			self.validate_value("to_value", ">=", 0.0, d)

			if not d.to_value:
				zero_to_values.append(d)
			elif d.from_value >= d.to_value:
				throw(
					_("From value must be less than to value in row {0}").format(d.idx),
					FromGreaterThanToError,
				)

		# check if more than two or more rows has To Value = 0
		if len(zero_to_values) >= 2:
			throw(
				_('There can only be one Shipping Rule Condition with 0 or blank value for "To Value"'),
				ManyBlankToValuesError,
			)
	# //// End: Custom Shipping Rule - Multiple Constraints ////

	# //// Neoffice — the `elif self.calculate_based_on == "Multiple Constraints"` branch below is
	# //// ours (5bb3903da1); the blank line upstream keeps after the docstring was dropped in the
	# //// same commit. Everything else in this method is upstream's.
	def apply(self, doc):
		"""Apply shipping rule on given doc. Called from accounts controller"""
		shipping_amount = 0.0
		by_value = False

		if doc.get_shipping_address():
			# validate country only if there is address
			self.validate_countries(doc)

		if self.calculate_based_on == "Net Total":
			value = doc.base_net_total
			by_value = True

		elif self.calculate_based_on == "Net Weight":
			value = doc.total_net_weight
			by_value = True

		elif self.calculate_based_on == "Fixed":
			shipping_amount = self.shipping_amount
			
		# //// Start: Custom Shipping Rule - Multiple Constraints ////
		elif self.calculate_based_on == "Multiple Constraints":
			shipping_amount = self.get_shipping_amount_from_multiple_constraints(doc)
		# //// End: Custom Shipping Rule - Multiple Constraints ////

		# shipping amount by value, apply conditions
		if by_value:
			shipping_amount = self.get_shipping_amount_from_rules(value)

		# convert to order currency
		if doc.currency != doc.company_currency:
			shipping_amount = flt(shipping_amount / doc.conversion_rate, 2)
		
		# //// Start: Custom Shipping Rule - Multiple Constraints ////
		# If shipping amount is 0, remove the shipping rule from the document
		if flt(shipping_amount) == 0:
			# For Multiple Constraints, show a message explaining why the shipping rule was removed
			if self.calculate_based_on == "Multiple Constraints" and not getattr(doc, '_skip_shipping_rule_notification', False):
				# Get the reason why shipping rule was not applicable
				invalid_reasons = []
				
				# Get all invalid reasons from constraint groups
				for group, data in getattr(doc, '_constraint_groups', {}).items():
					if not data.get('valid') and 'invalid_reasons' in data:
						for reason in data['invalid_reasons']:
							if reason not in invalid_reasons:
								invalid_reasons.append(reason)
				
				# If we have reasons, show them to the user
				if invalid_reasons:
					# Format a concise message showing the non-compliance
					message = _("Shipping rule '{0}' is not applicable: ").format(self.label)
					
					# Limit to first 3 reasons to avoid excessive message length
					if len(invalid_reasons) > 3:
						formatted_reasons = ", ".join(invalid_reasons[:3]) + ", ..."
					else:
						formatted_reasons = ", ".join(invalid_reasons)
					
					message += formatted_reasons
					
					# Show the message to the user
					frappe.msgprint(
						message,
						title=_("Shipping Rule Not Applicable"),
						indicator="orange"
					)
					
					# Set flag to avoid showing multiple messages
					doc._skip_shipping_rule_notification = True
			
			# //// Neoffice — neoffice-maintenance#1466 (point 1): the rule STAYS on the document, at a rate of 0. It used to
			# //// be cleared (`doc.shipping_rule = ""`) when a bracket cost 0.00 (« free above 500 »): the controller applies
			# //// the rule only while the document names it, so once the order was above the free threshold the rule left the
			# //// document and never came back when the order was reduced below it. Only the rule's rows leave the tax table.
			doc.shipping_rule_rate = 0
			
			# Remove any existing shipping charges from tax table
			self.remove_shipping_charges_from_tax_table(doc)
			
			return
		
		# Only add shipping rule to tax table if amount is greater than 0
		# //// End: Custom Shipping Rule - Multiple Constraints ////
		self.add_shipping_rule_to_tax_table(doc, shipping_amount)

	def get_shipping_amount_from_rules(self, value):
		# //// Start: Custom Shipping Rule - Multiple Constraints ////
		if not self.get("conditions"):
			frappe.throw(_("No conditions defined for the shipping rule. Please add at least one condition."), title=_("Incomplete configuration"))
		# //// End: Custom Shipping Rule - Multiple Constraints ////
		
		for condition in self.get("conditions"):
			if not condition.to_value or (flt(condition.from_value) <= flt(value) <= flt(condition.to_value)):
				return condition.shipping_amount

		return 0.0
		
	# //// Neoffice — added, no upstream equivalent (5bb3903da1 2025-03-13, reworked by 7534a0d7f6 /
	# //// a50104af31): computes the charge for calculate_based_on == "Multiple Constraints".
	# //// It sums the order weight, runs calculate_optimal_packing() (py3dbp 3D bin packing) to get
	# //// the real parcel dimensions, converts everything into the rule's weight_uom / dimensions_uom
	# //// and returns the amount of the first condition_multiple_constraints row that satisfies every
	# //// constraint at once. Runs to the matching `# //// End: …` marker.
	# //// Start: Custom Shipping Rule - Multiple Constraints ////
	def get_shipping_amount_from_multiple_constraints(self, doc):
		"""Apply shipping rule based on multiple grouped constraints
		
		Args:
			doc: The document to apply shipping rule to (Sales Order, Delivery Note, etc.)
		
		Returns:
			float: The calculated shipping amount based on constraints
		"""
		# //// Neoffice — the comments of this added method are English (maintenance#1466): the conditions come first
		if not self.condition_multiple_constraints:
			frappe.throw(_("No conditions defined for the shipping rule with multiple constraints. Please add at least one condition."), title=_("Incomplete configuration"))
			return 0.0
		
		# Then the units of measure
		if not self.weight_uom:
			frappe.throw(_("Please define the weight unit for the shipping rule with multiple constraints."), title=_("Configuration incomplete"))
		
		if not self.dimensions_uom:
			frappe.throw(_("Please define the dimensional unit for the shipping rule with multiple constraints."), title=_("Configuration incomplete"))
			
		# Set a flag to prevent recursive application
		if hasattr(doc, '_processing_shipping_rule') and doc._processing_shipping_rule:
			return self.shipping_amount  # Default to fixed amount to break potential loops
		
		# Set processing flag
		doc._processing_shipping_rule = True
		
		try:
			valid_groups = {}
			
			# Extract values from document for comparison
			total_price = doc.base_net_total if hasattr(doc, 'base_net_total') else 0
			
			# Calculate max dimensions and total weight from items
			length = width = height = 0
			total_weight = 0
			
			# List to store items for 3D packing optimization
			packing_items = []
			
			# Get max dimensions and weight from all items
			if hasattr(doc, 'items') and doc.items:
				for item in doc.items:
					# Get item document to read dimensions and weight
					item_doc = None
					item_code = getattr(item, 'item_code', None)
					qty = flt(getattr(item, 'qty', 1))
					
					if item_code:
						try:
							item_doc = frappe.get_cached_doc("Item", item_code)
						except Exception as e:
							frappe.log_error("ShippingRule_Constraints",f"Could not retrieve item {item_code}: {str(e)}")
							pass
					
					# Get weight and dimensions from item doc
					if item_doc:
						# Get weight from item doc and convert to shipping rule's weight UOM
						item_weight = flt(getattr(item_doc, 'weight_per_unit', 0) or 0) * qty
						item_weight_uom = getattr(item_doc, 'weight_uom', None)
						
						# If no weight is set, use a minimal default weight (100g per item)
						if item_weight == 0:
							item_weight = 0.1 * qty  # 100g per item in kg
							item_weight_uom = "Kg"
						
						# Convert weight to shipping rule's UOM if needed
						if item_weight_uom and item_weight_uom != self.weight_uom:
							# //// Neoffice — no try around the conversion: a unit with no factor must stop the price.
							item_weight = self.convert_to_uom(item_weight, item_weight_uom, self.weight_uom)
						
						total_weight += item_weight
						
						# Get dimensions from item doc and convert to shipping rule's dimensions UOM
						item_length = getattr(item_doc, 'length', 0) or 0
						item_width = getattr(item_doc, 'width', 0) or 0
						item_height = getattr(item_doc, 'height', 0) or 0
						item_dimensions_uom = getattr(item_doc, 'dimensions_uom', None)
												
						# Convert dimensions to shipping rule's UOM if needed
						if item_dimensions_uom and item_dimensions_uom != self.dimensions_uom:
							# //// Neoffice — no try around the conversion: a unit with no factor must stop the price.
							item_length = self.convert_to_uom(item_length, item_dimensions_uom, self.dimensions_uom)
							item_width = self.convert_to_uom(item_width, item_dimensions_uom, self.dimensions_uom)
							item_height = self.convert_to_uom(item_height, item_dimensions_uom, self.dimensions_uom)
						
						# Update max dimensions
						if item_length > length:
							length = item_length
						if item_width > width:
							width = item_width
						if item_height > height:
							height = item_height
						
						# Add item to packing list for 3D optimization
						if item_length > 0 and item_width > 0 and item_height > 0:
							for i in range(int(qty)):
								packing_items.append({
									"name": f"{item_code}_{i}",
									"length": item_length,
									"width": item_width,
									"height": item_height,
									"weight": item_weight/qty if qty > 0 else 0
								})
					
					# If no item doc or no dimensions found, try to get from item row
					else:
						# Get weight directly from item row if available
						item_weight = flt(getattr(item, 'weight_per_unit', 0) or 0) * qty
						item_weight_uom = getattr(item, 'weight_uom', None)
						
						# If no weight is set, use a minimal default weight (100g per item)
						if item_weight == 0:
							item_weight = 0.1 * qty  # 100g per item in kg
							item_weight_uom = "Kg"
						
						# Convert weight to shipping rule's UOM if needed
						if item_weight_uom and item_weight_uom != self.weight_uom:
							# //// Neoffice — no try around the conversion: a unit with no factor must stop the price.
							item_weight = self.convert_to_uom(item_weight, item_weight_uom, self.weight_uom)
						
						total_weight += item_weight
						
						# Get dimensions directly from the item row if available
						item_length = flt(getattr(item, 'length', 0) or 0)
						item_width = flt(getattr(item, 'width', 0) or 0)
						item_height = flt(getattr(item, 'height', 0) or 0)
						item_dimensions_uom = getattr(item, 'dimension_uom', None) or ''
												
						# Convert dimensions if unit is specified and different
						if item_dimensions_uom and item_dimensions_uom != self.dimensions_uom:
							# //// Neoffice — no try around the conversion: a unit with no factor must stop the price.
							if item_length:
								item_length = self.convert_to_uom(item_length, item_dimensions_uom, self.dimensions_uom)
							if item_width:
								item_width = self.convert_to_uom(item_width, item_dimensions_uom, self.dimensions_uom)
							if item_height:
								item_height = self.convert_to_uom(item_height, item_dimensions_uom, self.dimensions_uom)
						
						# Update max dimensions
						if item_length > length:
							length = item_length
						if item_width > width:
							width = item_width
						if item_height > height:
							height = item_height
						
						# Add item to packing list for 3D optimization
						if item_length > 0 and item_width > 0 and item_height > 0:
							for i in range(int(qty)):
								packing_items.append({
									"name": f"Row_{item.idx}_{i}",
									"length": item_length,
									"width": item_width,
									"height": item_height,
									"weight": item_weight/qty if qty > 0 else item_weight
								})
			
			# Calculate optimized packing if we have items
			optimal_packing = self.calculate_optimal_packing(packing_items)
			
			# Process each constraint group
			for condition in self.condition_multiple_constraints:
				group = condition.condition_group
				
				# Initialize group if not exists
				if group not in valid_groups:
					valid_groups[group] = {
						"valid": True, 
						"shipping_amount": condition.shipping_amount
					}
				
				# Skip validation if group already invalid
				if not valid_groups[group]["valid"]:
					continue
				
				# Check if constraint is valid based on type
				constraint_value = 0
				
				# Determine the constraint value based on type
				if condition.constraint_type == "Weight":
					constraint_value = flt(total_weight)
					constraint_label = _("Weight")
					constraint_uom = self.weight_uom
					
				# Price constraint
				elif condition.constraint_type == "Price":
					constraint_value = flt(total_price)
					constraint_label = _("Price")
					constraint_uom = doc.currency if hasattr(doc, 'currency') else ''
				
				# Length constraint
				elif condition.constraint_type == "Length":
					# Use the optimally packed length if available
					if optimal_packing["length"] > 0:
						constraint_value = flt(optimal_packing["length"])
					else:
						constraint_value = flt(length)
					constraint_label = _("Length")
					constraint_uom = self.dimensions_uom
				
				# Width constraint
				elif condition.constraint_type == "Width":
					# Use the optimally packed width if available
					if optimal_packing["width"] > 0:
						constraint_value = flt(optimal_packing["width"])
					else:
						constraint_value = flt(width)
					constraint_label = _("Width")
					constraint_uom = self.dimensions_uom
				
				# Height constraint
				elif condition.constraint_type == "Height":
					# Use the optimally packed height if available
					if optimal_packing["height"] > 0:
						constraint_value = flt(optimal_packing["height"])
					else:
						constraint_value = flt(height)
					constraint_label = _("Height")
					constraint_uom = self.dimensions_uom
				else:
					continue
				
				# Check if constraint value is within range
				min_value = flt(condition.min_value) if condition.min_value is not None else 0
				max_value = flt(condition.max_value) if condition.max_value is not None else float('inf')
				
				# Check if the value is within the defined range
				if not (min_value <= constraint_value <= max_value):
					valid_groups[group]["valid"] = False
					
					# Register invalid reason
					if "invalid_reasons" not in valid_groups[group]:
						valid_groups[group]["invalid_reasons"] = []
					
					# Format reason with appropriate units
					# //// Neoffice — an open range ends at "∞", no word to translate (it was the French « infini », maintenance#1466)
					reason = _("The value {0} {1} ({2}) is not within the range {3}-{4}").format(
						constraint_label,
						flt(constraint_value, precision=2),
						constraint_uom,
						flt(min_value, precision=2),
						# //// Neoffice — see the block marker above: open range reads ∞
						"∞" if max_value == float('inf') else flt(max_value, precision=2)
					)
					valid_groups[group]["invalid_reasons"].append(reason)
								
			# Store the constraint evaluation results on the document for later use
			doc._constraint_groups = valid_groups
			
			for group, data in valid_groups.items():
				if data["valid"]:
					# Store the applied constraint group for future reference
					doc._applied_constraint_group = group
					
					return data["shipping_amount"]
			
			# Clear applied constraint group if none was found
			doc._applied_constraint_group = ""
			return 0.0

		finally:
			# Clear processing flag
			doc._processing_shipping_rule = False

	@classmethod
	def calculate_optimal_packing(cls, packing_items):
		"""Calculate optimal 3D arrangement of items
		
		Handles:
		1. Multiple identical items (stacking/grid arrangement)
		2. Very small items that fit in empty spaces
		3. Mixed size items
		"""
		if not packing_items:
			return {"length": 0, "width": 0, "height": 0, "volume": 0}
		
		# Group items by dimensions
		item_groups = {}
		for item in packing_items:
			l = float(item.get("length", 0) or 0)
			w = float(item.get("width", 0) or 0)
			h = float(item.get("height", 0) or 0)
			if l > 0 and w > 0 and h > 0:
				key = (l, w, h)
				if key not in item_groups:
					item_groups[key] = []
				item_groups[key].append(item)
		
		if not item_groups:
			return {"length": 0, "width": 0, "height": 0, "volume": 0}
		
		# Handle single group of identical items
		if len(item_groups) == 1:
			dims, items = list(item_groups.items())[0]
			l, w, h = dims
			count = len(items)
			
			if count == 1:
				# Single item
				return {
					"length": l,
					"width": w,
					"height": h,
					"volume": l * w * h
				}
			
			# Multiple identical items - find best arrangement
			# For shipping, prefer arrangements that fit standard box sizes
			# Avoid extreme dimensions (too tall, too long, etc.)
			best_arrangement = None
			best_score = float('inf')
			
			# Try various arrangements
			arrangements = []
			
			# Option 1: Single layer grid arrangements
			for rows in range(1, min(count + 1, 10)):  # Limit to reasonable grid sizes
				cols = (count + rows - 1) // rows  # Equivalent to math.ceil(count / rows)
				if cols * rows >= count:
					arr = {
						"length": l * cols,
						"width": w * rows,
						"height": h,
						"config": f"{rows}x{cols}x1"
					}
					arrangements.append(arr)
			
			# Option 2: Multi-layer arrangements (stacking grids)
			for layers in range(2, min(count + 1, 5)):  # 2-4 layers max
				items_per_layer = (count + layers - 1) // layers
				# Find best grid for each layer - sqrt approximation
				best_rows = 1
				while best_rows * best_rows < items_per_layer:
					best_rows += 1
				if best_rows * best_rows > items_per_layer:
					best_rows -= 1
				best_cols = (items_per_layer + best_rows - 1) // best_rows
				
				arr = {
					"length": l * best_cols,
					"width": w * best_rows,
					"height": h * layers,
					"config": f"{best_rows}x{best_cols}x{layers}"
				}
				arrangements.append(arr)
			
			# Evaluate each arrangement
			for arr in arrangements:
				# Calculate a score that penalizes extreme dimensions
				# Prefer balanced dimensions close to standard shipping sizes
				max_dim = max(arr["length"], arr["width"], arr["height"])
				min_dim = min(arr["length"], arr["width"], arr["height"])
				
				# Penalize if any dimension exceeds common limits
				penalty = 0
				if arr["length"] > 120:  # Common max length
					penalty += (arr["length"] - 120) * 2
				if arr["width"] > 80:  # Common max width
					penalty += (arr["width"] - 80) * 2
				if arr["height"] > 60:  # Common max height
					penalty += (arr["height"] - 60) * 3  # Height penalty higher
				
				# Score based on max dimension + penalty + imbalance
				imbalance = max_dim / min_dim if min_dim > 0 else float('inf')
				score = max_dim + penalty + imbalance * 10
				
				if score < best_score:
					best_score = score
					best_arrangement = arr
			
			# Remove config info before returning
			if "config" in best_arrangement:
				del best_arrangement["config"]
			
			best_arrangement["volume"] = l * w * h * count
			return best_arrangement
		
		# Handle mixed items
		# Find the largest item group by total volume
		largest_group = None
		largest_volume = 0
		
		for dims, items in item_groups.items():
			l, w, h = dims
			total_vol = l * w * h * len(items)
			if total_vol > largest_volume:
				largest_volume = total_vol
				largest_group = (dims, items)
		
		# Calculate optimal arrangement for the largest group
		l, w, h = largest_group[0]
		count = len(largest_group[1])
		
		# Initialize result dimensions
		result_length = l
		result_width = w
		result_height = h
		
		# Use same logic as for single group to find best arrangement
		if count > 1:
			# Find best arrangement for multiple items
			best_arrangement = None
			best_score = float('inf')
			
			# Try various arrangements
			arrangements = []
			
			# Option 1: Single layer grid arrangements
			for rows in range(1, min(count + 1, 10)):
				cols = (count + rows - 1) // rows  # Equivalent to math.ceil(count / rows)
				if cols * rows >= count:
					arr = {
						"length": l * cols,
						"width": w * rows,
						"height": h
					}
					arrangements.append(arr)
			
			# Option 2: Multi-layer arrangements
			for layers in range(2, min(count + 1, 5)):
				items_per_layer = (count + layers - 1) // layers  # Equivalent to math.ceil
				# Calculate sqrt approximation for best_rows
				best_rows = 1
				while best_rows * best_rows < items_per_layer:
					best_rows += 1
				if best_rows * best_rows > items_per_layer:
					best_rows -= 1
				best_cols = (items_per_layer + best_rows - 1) // best_rows
				
				arr = {
					"length": l * best_cols,
					"width": w * best_rows,
					"height": h * layers
				}
				arrangements.append(arr)
			
			# Evaluate each arrangement
			for arr in arrangements:
				max_dim = max(arr["length"], arr["width"], arr["height"])
				min_dim = min(arr["length"], arr["width"], arr["height"])
				
				# Penalize extreme dimensions
				penalty = 0
				if arr["length"] > 120:
					penalty += (arr["length"] - 120) * 2
				if arr["width"] > 80:
					penalty += (arr["width"] - 80) * 2
				if arr["height"] > 60:
					penalty += (arr["height"] - 60) * 3
				
				imbalance = max_dim / min_dim if min_dim > 0 else float('inf')
				score = max_dim + penalty + imbalance * 10
				
				if score < best_score:
					best_score = score
					best_arrangement = arr
			
			result_length = best_arrangement["length"]
			result_width = best_arrangement["width"]
			result_height = best_arrangement["height"]
		
		# Check other groups
		largest_l, largest_w, largest_h = largest_group[0]
		
		for dims, items in item_groups.items():
			if dims == largest_group[0]:
				continue
			
			l, w, h = dims
			count = len(items)
			
			# Check if items are very small (< 10% of largest in all dimensions)
			if (l <= largest_l * 0.1 and 
				w <= largest_w * 0.1 and 
				h <= largest_h * 0.1):
				# Very small items - fit in empty space
				continue
			
			# Otherwise, need to accommodate these items
			# Simple approach: expand dimensions as needed
			if count > 1:
				# Multiple items of this size - stack them
				item_height = h * count
			else:
				item_height = h
			
			result_length = max(result_length, l)
			result_width = max(result_width, w)
			result_height = max(result_height, item_height)
		
		total_volume = sum(l*w*h*len(items) for (l,w,h), items in item_groups.items())
		
		return {
			"length": result_length,
			"width": result_width,
			"height": result_height,
			"volume": total_volume
		}

	def convert_to_uom(self, value, from_uom, to_uom):
		"""The value in the other unit. Refused when the site records no factor between the two."""
		if not value or not from_uom or not to_uom or from_uom == to_uom:
			return value
		factor = get_uom_factor(from_uom, to_uom)
		# //// Neoffice — no factor: refused. The value used to come back as it was, and 0.9 kg was priced as 0.9 g.
		if factor is None:
			frappe.throw(
				_(
					"No conversion factor between {0} and {1}. Add it in UOM Conversion Factor to price the delivery."
				).format(from_uom, to_uom),
				MissingConversionFactorError,
				title=_("Missing conversion factor"),
			)
		return flt(value) * factor  # //// Neoffice — see the refusal above
			# //// End: Custom Shipping Rule - Multiple Constraints ////

	def validate_countries(self, doc):
		# validate applicable countries
		if self.countries:
			shipping_country = doc.get_shipping_address().get("country")
			if not shipping_country:
				frappe.throw(
					_("Shipping Address does not have country, which is required for this Shipping Rule")
				)
			if shipping_country not in [d.country for d in self.countries]:
				frappe.throw(
					_("Shipping rule not applicable for country {0} in Shipping Address").format(
						# //// Neoffice — the country in the user's language (« Allemagne », not « Germany »): Country is a
						# //// translated doctype, and upstream put its English name in a French sentence (maintenance#1466)
						_(shipping_country)
					)
				)

	# //// Neoffice — added helper + full rewrite of add_shipping_rule_to_tax_table() below
	# //// (5bb3903da1, then d527e06d77 2025-03-24 "Update shipping taxes"). Upstream appends ONE
	# //// "Actual" tax row for the shipping account and updates it in place on recalculation. Ours
	# //// must first clear the previous shipping rows (the amount changes as items are added, and a
	# //// second rule may have applied), then re-add them with the VAT split our customers need.
	# //// The upstream body is kept just below as `# ////` dead comments.
	# //// TO REVIEW: the rows to delete are matched partly on free text — any tax row whose
	# //// description contains "shipping", "delivery", "freight", "port" or "multi" (in any
	# //// language-independent lowercase form) is dropped, so an unrelated tax line named e.g.
	# //// "Port autonome" would be silently removed. The bare `except:` above it hides errors too.
	# //// Start: Custom Shipping Rule - Multiple Constraints ////
	def remove_shipping_charges_from_tax_table(self, doc, remap_row_ids=True, replacing=False):
		"""
		Remove all shipping-related charges from the tax table.
		
		Args:
			doc: The document to remove shipping charges from
			remap_row_ids: renumber the rows left and the "previous row" references of the rows that
				point at them (see _remap_row_ids). add_shipping_rule_to_tax_table asks for False and
				does it itself, once the new rows are back in place.

		replacing: a new row is about to take the old one's place (add_shipping_rule_to_tax_table).

		Returns the rows removed and, by their old idx, all the rows the table had before.
		"""
		# //// Neoffice — the table as it was, before any row leaves it (see _remap_row_ids)
		old_idx_to_row = {
			tax.get("idx"): tax for tax in doc.get("taxes", []) if tax.get("idx")
		}
		# //// Neoffice — the labels alone, not the accounts: a row is a shipping rule's by its label (see below)
		shipping_labels = []
		try:
			for rule in frappe.get_all("Shipping Rule", fields=["label"]):
				if rule.label and rule.label not in shipping_labels:
					shipping_labels.append(rule.label)
		except:
			pass
		# //// Neoffice — this rule's own label even when the list above could not be read (neoffice-maintenance#1769).
		if self.label and self.label not in shipping_labels:
			shipping_labels.append(self.label)
			
		# Identify shipping taxes to remove
		shipping_taxes_to_remove = []
		# //// Neoffice — a row is a shipping rule's by its label, never by its account alone: a cash-on-delivery fee or a
		# //// levy on the same account lost its row and the total came out too low (neoffice-maintenance#4083). On this
		# //// rule's account only the last such row is the freight, and only one row is, as upstream has it.
		own_rows = []
		for i, tax in enumerate(doc.get("taxes", [])):
			if not hasattr(tax, "description") or not tax.description:
				continue
				
			# //// Neoffice — only the rows a shipping rule writes: its label alone, or the label followed by " - "
			# //// (a constraint group, or a VAT row on the freight). The old test was "the label anywhere" plus
			# //// generic words (shipping, delivery, freight, port, multi), which also removed a row such as
			# //// « Taxe d'importation », « Transport » or « Multiplicateur » when the freight became free
			# //// (neoffice-maintenance#1769).
			if any(tax.description == label or tax.description.startswith(f"{label} - ") for label in shipping_labels):
				if getattr(tax, "account_head", None) == self.account:
					own_rows.append(i)
				else:
					shipping_taxes_to_remove.append(i)

		# //// Neoffice — a freight row written under another label is, as upstream finds it, the last "Actual" row of
		# //// the rule's account.
		if replacing and not own_rows:
			centers = [self.cost_center]
			if not self.cost_center:
				centers = [None, "", erpnext.get_default_cost_center(doc.company)]
			own_rows = [
				i
				for i, tax in enumerate(doc.get("taxes", []))
				if tax.account_head == self.account and tax.charge_type == "Actual" and tax.cost_center in centers
			]
		shipping_taxes_to_remove += own_rows[-1:]
		
		# Remove shipping taxes in reverse order to avoid index issues
		# //// Neoffice — keep the removed rows themselves, not just their ids, so
		# //// add_shipping_rule_to_tax_table can put them back where they were instead of appending
		# //// at the end; appending at the end is what left a tax row "On Previous Row Total" of the
		# //// freight pointing at a row that was no longer before it (bc9743e11c "fix(tests): the full
		# //// suite of erpnext is green again on the fork, each red for its own cause").
		removed_rows = [doc.taxes[idx] for idx in sorted(shipping_taxes_to_remove)]
		for idx in sorted(shipping_taxes_to_remove, reverse=True):
			doc.taxes.pop(idx)

		# //// Neoffice — the rows left are numbered again and the "previous row" references follow them. Upstream
		# //// never removes a shipping row, it updates it in place; ours takes the rows out, so a row such as a VAT
		# //// "On Previous Row Total" pointing at the freight kept a number that no longer meant anything and the
		# //// invoice was refused ("Cannot refer row number greater than or equal to current row number").
		if old_idx_to_row and remap_row_ids:
			for i, tax in enumerate(doc.get("taxes", [])):
				tax.idx = i + 1
			self._remap_row_ids(doc, old_idx_to_row)

		return removed_rows, old_idx_to_row

	# //// Neoffice — added (no upstream equivalent), see remove_shipping_charges_from_tax_table.
	def _remap_row_ids(self, doc, old_idx_to_row, replacement=None):
		"""Point every "previous row" reference at the row it meant, now that the table has been rebuilt.

		old_idx_to_row: the rows by their number before the rebuild. replacement: a removed row (by id()) mapped to
		the row that took its place; a removed row with none is replaced by the closest row before it that is still
		in the table (what "previous row" meant after the removal), or left alone when there is none."""
		replacement = replacement or {}
		present = {id(tax) for tax in doc.get("taxes", [])}
		for tax in doc.get("taxes", []):
			ref = cint(tax.get("row_id"))
			if not ref or tax.get("charge_type") not in ("On Previous Row Amount", "On Previous Row Total"):
				continue
			target = old_idx_to_row.get(ref)
			if target is None:
				continue
			if id(target) in replacement:
				target = replacement[id(target)]
			elif id(target) not in present:
				target = next(
					(
						old_idx_to_row[n]
						for n in range(ref - 1, 0, -1)
						if n in old_idx_to_row and id(old_idx_to_row[n]) in present
					),
					None,
				)
			if target is not None and target.get("idx"):
				tax.row_id = str(target.idx) if isinstance(tax.get("row_id"), str) else target.idx
	
	def add_shipping_rule_to_tax_table(self, doc, shipping_amount):
		# ////shipping_charge = {
		# ////	"charge_type": "Actual",
		# ////	"account_head": self.account,
		# ////	"cost_center": self.cost_center,
		# ////}
		
		"""
		Add shipping charges to the tax table.
		This method supports multiple constraints and applies tax templates if defined.
		"""
		# Store original taxes for later reference
		original_taxes = []
		for tax in doc.get("taxes", []):
			if hasattr(tax, "as_dict"):
				original_taxes.append(tax.as_dict())
			else:
				original_taxes.append(dict(tax or {}))

		# //// Neoffice — upstream (v15.124.0, "shipping rule without cost center") updates the existing shipping
		# //// row in place when the rule has no cost center, so the row keeps the cost center it already had
		# //// (empty, unset or the company default). Our rewrite below deletes the row and builds a new one with
		# //// `self.cost_center`, which lost it (the upstream test test_sales_order_with_shipping_rule_without_cost_center
		# //// fails on that code: None != ""). The row we are about to replace gives its cost center back.
		shipping_cost_center = self.cost_center
		if not shipping_cost_center:
			default_cost_center = erpnext.get_default_cost_center(doc.company)
			previous_rows = [
				row
				for row in original_taxes
				if row.get("account_head") == self.account
				and row.get("charge_type") == "Actual"
				and row.get("cost_center") in (None, "", default_cost_center)
			]
			if previous_rows:
				shipping_cost_center = previous_rows[-1].get("cost_center")

		# First remove any existing shipping charges
		# //// Neoffice — the rows removed come back where they were, see the end of this method
		removed_rows, old_idx_to_row = self.remove_shipping_charges_from_tax_table(
			doc, remap_row_ids=False, replacing=True
		)
		
		# Store loyalty taxes separately and remove them temporarily
		loyalty_taxes = []
		for i in range(len(doc.taxes) - 1, -1, -1):  # Process in reverse to avoid index issues
			tax = doc.taxes[i]
			if hasattr(tax, 'is_loyalty_points_reduction') and tax.is_loyalty_points_reduction:
				loyalty_taxes.append(tax)
				doc.taxes.pop(i)
		
		# Define document type based on shipping rule type
		if self.shipping_rule_type == "Selling":
			# check if not applied on purchase
			if doc.meta.get_field("taxes").options != "Sales Taxes and Charges":
				frappe.throw(_("Shipping rule only applicable for Selling"))
			# //// shipping_charge["doctype"] = "Sales Taxes and Charges"
			doctype = "Sales Taxes and Charges"
		else:
			# check if not applied on sales
			if doc.meta.get_field("taxes").options != "Purchase Taxes and Charges":
				frappe.throw(_("Shipping rule only applicable for Buying"))
			# ////shipping_charge["doctype"] = "Purchase Taxes and Charges"
			# ////shipping_charge["category"] = "Valuation and Total"
			# ////shipping_charge["add_deduct_tax"] = "Add"

		# ////existing_shipping_charge = doc.get("taxes", filters=shipping_charge)
		# ////if existing_shipping_charge:
			# ////take the last record found
			# ////existing_shipping_charge[-1].tax_amount = shipping_amount
			doctype = "Purchase Taxes and Charges"
		
		# Get applied constraint group name if available
		applied_constraint_group = ""
		if hasattr(doc, '_applied_constraint_group') and doc._applied_constraint_group:
			applied_constraint_group = doc._applied_constraint_group
		else:
			# Try to determine which constraint group is being applied
			if self.calculate_based_on == "Multiple Constraints":
				# Get dimensions and constraints for logging
				for group, data in getattr(doc, '_constraint_groups', {}).items():
					if data.get('valid', False):
						applied_constraint_group = group
						break
		
		# Generate the description with constraint group if available
		description = self.label
		
		# Check if the show_constraint_group option is enabled (default is True if not specified)
		show_constraint_group = True
		if hasattr(self, 'show_constraint_group') and self.show_constraint_group is not None:
			show_constraint_group = bool(self.show_constraint_group)
		
		# Only append constraint group to description if enabled
		if show_constraint_group and applied_constraint_group and self.calculate_based_on == "Multiple Constraints":
			description = f"{self.label} - {applied_constraint_group}"
		
		# Calculate base amount and taxes if applicable
		base_shipping_amount = shipping_amount
		tax_rows = []
		
		# Process tax template if available
		if hasattr(self, 'taxable_account') and self.taxable_account:
			try:
				tax_templates = frappe.get_doc("Item Tax Template", self.taxable_account)
				
				if tax_templates and tax_templates.taxes:
					total_tax_rate = 0
					
					# Calculate total tax rate from all applicable taxes
					for tax in tax_templates.taxes:
						if tax.tax_rate:
							total_tax_rate += flt(tax.tax_rate)
					
					# Calculate base shipping amount based on whether tax is included
					if hasattr(self, 'tax_is_included') and self.tax_is_included:
						# If tax is included, divide by (1 + tax_rate) to get base amount
						base_shipping_amount = flt(shipping_amount) / (1 + (total_tax_rate / 100))
					else:
						# If tax is not included, use the full amount as base
						base_shipping_amount = shipping_amount
					
					# Prepare tax rows for tax calculation
					for tax in tax_templates.taxes:
						if flt(tax.tax_rate) > 0:
							# Calculate tax amount based on base shipping amount
							tax_amount = flt(base_shipping_amount) * flt(tax.tax_rate) / 100
							
							# Get account name for better description
							account_name = ""
							try:
								account_name = frappe.get_cached_value('Account', tax.tax_type, 'account_name')
							except:
								account_name = tax.tax_type
							
							# Prepare a simple tax row with minimum required fields
							tax_rows.append({
								"description": f"{description} - {account_name} ({tax.tax_rate}%)",
								"account_head": tax.tax_type,
								"charge_type": "Actual",
								"tax_amount": tax_amount,
								"cost_center": self.cost_center
							})
			except Exception as e:
				frappe.log_error("ShippingRule",f"Error processing shipping rule taxes: {str(e)}")
		
		# //// Neoffice — no VAT on the shipping of a sale abroad (maintenance#969, 2026-09-29). The rule reads
		# //// the rates of its `taxable_account` template and adds one VAT row per rate, whatever the customer:
		# //// an export invoice came out with Swiss VAT (8.1 %) on its freight. The transport of goods in
		# //// connection with an export, and every service that goes with it, is exempt (art. 23 al. 2 LTVA; AFC,
		# //// "Principes de la TVA", 5.2.2.4). A document whose tax category is one of the "abroad" categories
		# //// (Tax Category.vat_foreign, from erpnextswiss) gets the freight without the VAT rows; the amount
		# //// stays the net one worked out above. Drop when the shipping rule picks its template by category.
		if (
			tax_rows
			and doc.get("tax_category")
			and frappe.get_meta("Tax Category").has_field("vat_foreign")
			and frappe.db.get_value("Tax Category", doc.tax_category, "vat_foreign")
		):
			tax_rows = []
		# //// Neoffice — upstream's buying category (see new_tax_row below)
		buying_category = None
		if self.shipping_rule_type != "Selling":
			buying_category = (
				"Valuation and Total" if doc.get_stock_items() or doc.get_asset_items() else "Total"
			)
		# Add the shipping charge
		if self.shipping_rule_type == "Selling":
			# For selling, we just need basic fields
			new_tax_row = {
				"doctype": "Sales Taxes and Charges",
				"charge_type": "Actual",
				"description": description,
				"account_head": self.account,
				# //// Neoffice — the cost center of the row replaced when the rule has none (see shipping_cost_center above)
				"cost_center": shipping_cost_center,
				"tax_amount": base_shipping_amount
			}
		else:
			# //// shipping_charge["tax_amount"] = shipping_amount
			# //// shipping_charge["description"] = self.label
			# //// doc.append("taxes", shipping_charge)
			# For buying, we need additional fields
			new_tax_row = {
				"doctype": "Purchase Taxes and Charges",
				"charge_type": "Actual",
				"description": description,
				"account_head": self.account,
				# //// Neoffice — the cost center of the row replaced when the rule has none (see shipping_cost_center above)
				"cost_center": shipping_cost_center,
				"tax_amount": base_shipping_amount,
				# //// Neoffice — upstream's category since the merge with v15.123.0: "Valuation and Total" only when
				# //// the document has stock or asset items, "Total" otherwise (a valuation charge on an invoice of
				# //// services is refused).
				"category": buying_category,
				"add_deduct_tax": "Add"
			}

		# //// Neoffice — part of the rewritten add_shipping_rule_to_tax_table (Multiple Constraints, see the class header).
		# Final step: append the main shipping row and any tax rows
		try:
			# Find the maximum idx currently in the taxes table
			max_idx = 0
			for tax in doc.taxes:
				if hasattr(tax, 'idx') and tax.idx > max_idx:
					max_idx = tax.idx

			# //// Neoffice — upstream updates the freight row in place: ours keeps the custom fields of the row it replaces
			replaced = next((row for row in removed_rows if row.account_head == self.account), None)
			if replaced:
				for field in frappe.get_meta(new_tax_row["doctype"]).get_custom_fields():
					new_tax_row[field.fieldname] = replaced.get(field.fieldname)

			# Add the main shipping charge with the next available idx
			new_tax_row["idx"] = max_idx + 1
			new_rows = [doc.append("taxes", new_tax_row)]  # //// Neoffice — the rows added, to put them back in place
			max_idx += 1

			# Add all tax rows
			for tax_row in tax_rows:
				# Add necessary doctype info based on shipping rule type
				if self.shipping_rule_type == "Selling":
					tax_row["doctype"] = "Sales Taxes and Charges"
				else:
					tax_row["doctype"] = "Purchase Taxes and Charges"
					tax_row["category"] = buying_category # //// upstream's category, see new_tax_row above
					tax_row["add_deduct_tax"] = "Add"

				# //// Neoffice — a VAT row keeps the custom fields of the one it replaces, as the freight row does: the
				# //// shop knows the rows it wrote by such a field, and counted the VAT of a delivery twice
				# //// (neoffice-maintenance#4384). The last one: a cart saved before holds the old row above it, unmarked.
				replaced = next(
					(row for row in reversed(removed_rows) if row.account_head == tax_row["account_head"]), None
				)
				if replaced:
					for field in frappe.get_meta(tax_row["doctype"]).get_custom_fields():
						tax_row[field.fieldname] = replaced.get(field.fieldname)

				# Increment idx for each tax row
				max_idx += 1
				tax_row["idx"] = max_idx

				# Add the tax row
				new_rows.append(doc.append("taxes", tax_row))  # //// Neoffice — see above

			# Now restore loyalty taxes at the end with incremented idx values
			for loyalty_tax in loyalty_taxes:
				max_idx += 1
				loyalty_tax.idx = max_idx
				doc.append("taxes", loyalty_tax)

			# //// Neoffice — the new rows take the place of the ones they replace instead of the end of the table, and
			# //// the "previous row" references of the other rows follow (they pointed at the old numbers). Upstream
			# //// updates the shipping row where it stands; ours rebuilds it, which sent a VAT row set to "On Previous
			# //// Row Total" of the freight to a number that was no longer before it.
			if removed_rows:
				loyalty_ids = {id(tax) for tax in loyalty_taxes}
				new_ids = {id(tax) for tax in new_rows}
				kept = [tax for tax in doc.taxes if id(tax) not in new_ids and id(tax) not in loyalty_ids]
				kept_ids = {id(tax) for tax in kept}
				first_old_idx = min(
					(i for i, row in old_idx_to_row.items() if any(row is r for r in removed_rows)), default=0
				)
				position = sum(1 for i, row in old_idx_to_row.items() if i < first_old_idx and id(row) in kept_ids)
				doc.taxes[:] = kept[:position] + new_rows + kept[position:] + list(loyalty_taxes)

			# Reindex all taxes to ensure sequential idx values
			for i, tax in enumerate(doc.taxes):
				tax.idx = i + 1

			# //// Neoffice — see above: a row that pointed at a row removed now points at the one that replaced it
			if removed_rows and old_idx_to_row:
				replacement = {id(row): new_rows[min(n, len(new_rows) - 1)] for n, row in enumerate(removed_rows)}
				self._remap_row_ids(doc, old_idx_to_row, replacement)

			# Store shipping rule information in document for reference
			doc.shipping_rule = self.name
			doc.shipping_rule_rate = shipping_amount
		except Exception as e:
			frappe.log_error("ShippingRule",f"Failed to add shipping tax rows: {str(e)}")
	# //// End: Custom Shipping Rule - Multiple Constraints ////

	def sort_shipping_rule_conditions(self):
		"""Sort Shipping Rule Conditions based on increasing From Value"""
		self.shipping_rules_conditions = sorted(self.conditions, key=lambda d: flt(d.from_value))
		for i, d in enumerate(self.conditions):
			d.idx = i + 1

	def validate_overlapping_shipping_rule_conditions(self):
		def overlap_exists_between(num_range1, num_range2):
			"""
			num_range1 and num_range2 are two ranges
			ranges are represented as a tuple e.g. range 100 to 300 is represented as (100, 300)
			if condition num_range1 = 100 to 300
			then condition num_range2 can only be like 50 to 99 or 301 to 400
			hence, non-overlapping condition = (x1 <= x2 < y1 <= y2) or (y1 <= y2 < x1 <= x2)
			"""
			(x1, x2), (y1, y2) = num_range1, num_range2
			separate = (x1 <= x2 <= y1 <= y2) or (y1 <= y2 <= x1 <= x2)
			return not separate

		overlaps = []
		for i in range(0, len(self.conditions)):
			for j in range(i + 1, len(self.conditions)):
				d1, d2 = self.conditions[i], self.conditions[j]
				if d1.as_dict() != d2.as_dict():
					# in our case, to_value can be zero, hence pass the from_value if so
					range_a = (d1.from_value, d1.to_value or d1.from_value)
					range_b = (d2.from_value, d2.to_value or d2.from_value)
					if overlap_exists_between(range_a, range_b):
						overlaps.append([d1, d2])

		if overlaps:
			company_currency = erpnext.get_company_currency(self.company)
			msgprint(_("Overlapping conditions found between:"))
			messages = []
			for d1, d2 in overlaps:
				messages.append(
					f"{d1.from_value}-{d1.to_value} = {fmt_money(d1.shipping_amount, currency=company_currency)} "
					+ _("and")
					+ f" {d2.from_value}-{d2.to_value} = {fmt_money(d2.shipping_amount, currency=company_currency)}"
				)

			msgprint("\n".join(messages), raise_exception=OverlappingConditionError)
