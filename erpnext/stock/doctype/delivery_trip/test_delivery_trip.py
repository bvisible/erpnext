# Copyright (c) 2017, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt


import frappe
from frappe.utils import add_days, flt, getdate, now_datetime, nowdate

import erpnext
from erpnext.setup.doctype.employee.test_employee import make_employee
from erpnext.stock.doctype.delivery_note.delivery_note import make_delivery_trip
from erpnext.stock.doctype.delivery_trip.delivery_trip import (
	get_contact_and_address,
	get_contact_display,
	get_default_contact,
	get_driver_email,
	notify_customers,
)
from erpnext.tests.utils import ERPNextTestSuite

# //// Neoffice — the fork's CI runs this file alone (`--module`, maintenance#2832): the records its tests stand on
# //// (`_Test Customer`, `_Test Item`, `_Test Warehouse - _TC`, `_Test Company`…) are built first. Not by `--doctype`:
# //// the links of the round lead to Payment Gateway, a doctype of an app that CI does not install.
test_dependencies = ["Customer", "Item", "Warehouse"]


class TestDeliveryTrip(ERPNextTestSuite):
	def setUp(self):
		super().setUp()
		driver = create_driver()
		create_vehicle()
		create_delivery_notification()
		address = create_address(driver)

		# //// Neoffice — the stops take this setUp's own contact, the one that has an email. Upstream's
		# create_test_contact_and_address empties the Contact table first; our fork keeps that delete off (it
		# wiped production data on a shared database), so contacts of _Test Customer committed by other classes
		# stay, the first one found has no email, and the dispatch mail had no one to go to (full suite of
		# 13.11, maintenance#2648).
		# //// Version-16: BootStrapTestData makes that contact now, and upstream no longer calls
		# //// create_test_contact_and_address nor empties tables in tearDown.
		self.delivery_trip = create_delivery_trip(
			driver, address, contact=get_contact_with_email("_Test Customer"), company="_Test Company"
		)

	def test_delivery_trip_notify_customers(self):
		# set default outgoing
		outgoing = frappe.get_doc(
			{
				"doctype": "Email Account",
				"company": "_Test Company",
				"enable_outgoing": 1,
				"default_outgoing": 1,
				"awaiting_password": 1,
				"auth_method": "Basic",
				"password": "test",
				"smtp_server": "localhost",
				"stmp_port": 25,
				"email_id": f"delivery-trip-{frappe.generate_hash(length=10)}@example.in",
			}
		)
		outgoing.save()

		self.delivery_trip.submit()
		notify_customers(delivery_trip=self.delivery_trip.name)
		self.delivery_trip.load_from_db()
		self.assertEqual(self.delivery_trip.email_notification_sent, 1)

	def test_unoptimized_route_list_without_locks(self):
		route_list = self.delivery_trip.form_route_list(optimize=False)

		# Return a single list of destinations, from home address and back
		self.assertEqual(len(route_list), 1)
		self.assertEqual(len(route_list[0]), 4)

	def test_unoptimized_route_list_with_locks(self):
		self.delivery_trip.delivery_stops[0].locked = 1
		self.delivery_trip.save()
		route_list = self.delivery_trip.form_route_list(optimize=False)

		# Return a single list of destinations, from home address and back,
		# since the stops don't need to optimized and simple time
		# estimation is enough
		self.assertEqual(len(route_list), 1)
		self.assertEqual(len(route_list[0]), 4)

	def test_optimized_route_list_without_locks(self):
		route_list = self.delivery_trip.form_route_list(optimize=True)

		# Return a single list of destinations, from home address and back,
		# since the route doesn't have any locks to be optimized against
		self.assertEqual(len(route_list), 1)
		self.assertEqual(len(route_list[0]), 4)

	def test_optimized_route_list_with_locks(self):
		self.delivery_trip.delivery_stops[0].locked = 1
		self.delivery_trip.save()
		route_list = self.delivery_trip.form_route_list(optimize=True)

		# Return multiple route lists, taking the home address as start and end
		self.assertEqual(len(route_list), 2)
		self.assertEqual(len(route_list[0]), 2)  # [home_address, locked_stop]
		self.assertEqual(len(route_list[1]), 3)  # [locked_stop, second_stop, home_address]

	def test_unfit_driver_cannot_submit(self):
		for status, expiry_date in (("Left", None), ("Suspended", None), ("Active", add_days(nowdate(), -1))):
			with self.subTest(status=status, expiry_date=expiry_date):
				frappe.db.set_value(
					"Driver", self.delivery_trip.driver, {"status": status, "expiry_date": expiry_date}
				)
				with self.assertRaises(frappe.ValidationError):
					self.delivery_trip.submit()
				self.delivery_trip.reload()

	def test_license_valid_on_departure_date_can_submit(self):
		frappe.db.set_value(
			"Driver", self.delivery_trip.driver, "expiry_date", getdate(self.delivery_trip.departure_time)
		)
		self.delivery_trip.submit()
		self.assertEqual(self.delivery_trip.docstatus, 1)

	def test_driver_email_respects_employee_access(self):
		user = f"driver-{frappe.generate_hash(length=10)}@example.com"
		employee = make_employee(user, company="_Test Company")
		frappe.db.set_value(
			"Employee",
			employee,
			{"personal_email": "private@example.com", "prefered_email": "private@example.com"},
		)
		driver = self.delivery_trip.driver
		frappe.db.set_value("Driver", driver, {"employee": employee, "user": user})

		reader = f"delivery-{frappe.generate_hash(length=10)}@example.com"
		frappe.get_doc(
			{"doctype": "User", "email": reader, "first_name": "Delivery", "send_welcome_email": 0}
		).insert().add_roles("Delivery User")
		with self.set_user(reader):
			self.assertFalse(frappe.has_permission("Employee", "read", doc=employee))
			self.assertEqual(get_driver_email(driver), {"email": user})

		frappe.db.set_value("Driver", driver, "user", None)
		with self.set_user(reader):
			self.assertEqual(get_driver_email(driver), {"email": None})

		frappe.db.set_value("Employee", employee, "prefered_email", None)
		self.assertEqual(get_driver_email(driver), {"email": user})  # company e-mail
		frappe.db.set_value(
			"Employee", employee, {"company_email": None, "prefered_email": "private@example.com"}
		)
		self.assertEqual(get_driver_email(driver), {"email": "private@example.com"})

	def test_delivery_trip_status_draft(self):
		self.assertEqual(self.delivery_trip.status, "Draft")

	def test_delivery_trip_status_scheduled(self):
		self.delivery_trip.submit()
		self.assertEqual(self.delivery_trip.status, "Scheduled")

	def test_delivery_trip_status_cancelled(self):
		self.delivery_trip.submit()
		self.delivery_trip.cancel()
		self.assertEqual(self.delivery_trip.status, "Cancelled")

	def test_delivery_trip_status_in_transit(self):
		self.delivery_trip.submit()
		self.delivery_trip.delivery_stops[0].visited = 1
		self.delivery_trip.save()
		self.assertEqual(self.delivery_trip.status, "In Transit")

	def test_delivery_trip_status_completed(self):
		self.delivery_trip.submit()

		for stop in self.delivery_trip.delivery_stops:
			stop.visited = 1

		self.delivery_trip.save()
		self.assertEqual(self.delivery_trip.status, "Completed")

	def map_delivery_note_onto_trip(self, existing_stop):
		from erpnext.stock.doctype.delivery_note.test_delivery_note import create_delivery_note

		delivery_note = create_delivery_note()
		trip = frappe.new_doc("Delivery Trip")
		trip.append("delivery_stops", existing_stop)

		return delivery_note, make_delivery_trip(delivery_note.name, trip)

	def test_mapping_drops_placeholder_stop(self):
		delivery_note, trip = self.map_delivery_note_onto_trip({})

		self.assertEqual(len(trip.delivery_stops), 1)
		self.assertEqual(trip.delivery_stops[0].delivery_note, delivery_note.name)

	def test_mapping_keeps_partially_filled_stop(self):
		_, trip = self.map_delivery_note_onto_trip({"customer": "_Test Customer"})

		self.assertEqual(len(trip.delivery_stops), 2)
		self.assertIsNone(trip.delivery_stops[0].delivery_note)

	def test_stop_without_address_throws_mandatory_error(self):
		self.delivery_trip.append("delivery_stops", {"customer": "_Test Customer"})

		self.assertRaises(frappe.MandatoryError, self.delivery_trip.save)

	def make_delivery_note_with_address(self, **kwargs):
		from erpnext.stock.doctype.delivery_note.test_delivery_note import create_delivery_note

		delivery_note = create_delivery_note(do_not_submit=True)
		delivery_note.shipping_address_name = get_contact_and_address(
			"_Test Customer"
		).shipping_address.parent
		delivery_note.update(kwargs)
		return delivery_note.submit()

	def make_trip_for(self, *delivery_notes, submit=False):
		trip = frappe.copy_doc(self.delivery_trip)
		trip.delivery_stops = []
		for name in delivery_notes:
			trip = make_delivery_trip(name, trip)
		trip.insert()
		if submit:
			trip.submit()
		return trip

	def test_delivery_note_stays_on_one_trip(self):
		delivery_note = self.make_delivery_note_with_address()
		trip = self.make_trip_for(delivery_note.name, submit=True)

		self.assertRaises(frappe.ValidationError, self.make_trip_for, delivery_note.name)

		frappe.db.set_value("Delivery Note", delivery_note.name, "delivery_trip", self.delivery_trip.name)
		trip.cancel()
		self.assertEqual(
			frappe.db.get_value("Delivery Note", delivery_note.name, "delivery_trip"), self.delivery_trip.name
		)

	def test_delivery_note_of_another_company_is_refused(self):
		delivery_note = self.make_delivery_note_with_address()
		trip = frappe.copy_doc(self.delivery_trip)
		trip.company = "_Test Company 1"
		trip.delivery_stops = []
		trip = make_delivery_trip(delivery_note.name, trip)

		self.assertRaises(frappe.ValidationError, trip.insert)
		self.assertIsNone(frappe.db.get_value("Delivery Note", delivery_note.name, "delivery_trip"))

	def test_removed_stop_releases_its_delivery_note(self):
		first, second = self.make_delivery_note_with_address(), self.make_delivery_note_with_address()
		trip = self.make_trip_for(first.name, second.name)

		trip.delivery_stops = [stop for stop in trip.delivery_stops if stop.delivery_note == first.name]
		trip.save()
		self.assertIsNone(frappe.db.get_value("Delivery Note", second.name, "delivery_trip"))

		trip.submit()
		trip.cancel()
		self.assertEqual(trip.docstatus, 2)

	def test_trip_keeps_the_delivery_note_transport_details(self):
		delivery_note = self.make_delivery_note_with_address(lr_no="LR-777", vehicle_no="MH12AB1234")
		trip = self.make_trip_for(delivery_note.name)

		values = frappe.db.get_value(
			"Delivery Note", delivery_note.name, ["lr_no", "vehicle_no", "driver"], as_dict=True
		)
		self.assertEqual(
			(values.lr_no, values.vehicle_no, values.driver), ("LR-777", "MH12AB1234", trip.driver)
		)

		trip.delete()
		values = frappe.db.get_value(
			"Delivery Note",
			delivery_note.name,
			["lr_no", "vehicle_no", "driver", "delivery_trip"],
			as_dict=True,
		)
		self.assertEqual(
			(values.lr_no, values.vehicle_no, values.driver, values.delivery_trip),
			("LR-777", "MH12AB1234", None, None),
		)

	def test_cancelled_delivery_note_does_not_block_its_draft_trip(self):
		delivery_note = self.make_delivery_note_with_address()
		trip = self.make_trip_for(delivery_note.name)
		delivery_note.reload()
		delivery_note.cancel()

		trip.delete()
		self.assertIsNone(frappe.db.get_value("Delivery Note", delivery_note.name, "delivery_trip"))
		self.assertRaises(frappe.ValidationError, make_delivery_trip, delivery_note.name)

	def make_delivery_user(self, role):
		email = f"delivery-trip-{frappe.scrub(role)}@example.com"
		if not frappe.db.exists("User", email):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": email,
					"first_name": role,
					"send_welcome_email": 0,
					"roles": [{"role": role}],
				}
			).insert(ignore_permissions=True)
		return email

	def test_delivery_roles_can_use_the_trip_form(self):
		contact = get_contact_and_address("_Test Customer")
		delivery_note = self.make_delivery_note_with_address()
		self.addCleanup(frappe.set_user, "Administrator")

		for role in ("Stock User", "Fulfillment User"):
			frappe.set_user(self.make_delivery_user(role))
			self.assertTrue(get_contact_display(contact.contact_person.parent))
			self.assertIn("email", get_driver_email(self.delivery_trip.driver))

		trip = frappe.copy_doc(self.delivery_trip)
		trip.delivery_stops = []
		trip.append(
			"delivery_stops",
			{
				"customer": "_Test Customer",
				"address": contact.shipping_address.parent,
				"delivery_note": delivery_note.name,
			},
		)
		trip.insert()
		self.assertEqual(frappe.db.get_value("Delivery Note", delivery_note.name, "delivery_trip"), trip.name)

	def test_contact_display_needs_delivery_trip_access(self):
		contact = get_contact_and_address("_Test Customer").contact_person.parent
		self.addCleanup(frappe.set_user, "Administrator")

		frappe.set_user(self.make_delivery_user("Projects User"))
		self.assertRaises(frappe.PermissionError, get_contact_display, contact)

		frappe.set_user(self.make_delivery_user("Delivery User"))
		self.assertIn("<b>", get_contact_display(contact))

	def test_dispatch_mail_needs_delivery_note_access(self):
		from unittest.mock import patch

		self.delivery_trip.delivery_stops[0].delivery_note = self.make_delivery_note_with_address().name
		self.delivery_trip.submit()
		self.addCleanup(frappe.set_user, "Administrator")

		with patch("frappe.sendmail") as sendmail:
			frappe.set_user(self.make_delivery_user("Fulfillment User"))
			self.assertRaises(frappe.PermissionError, notify_customers, self.delivery_trip.name)
			self.assertFalse(sendmail.called)

			frappe.set_user(self.make_delivery_user("Stock User"))
			notify_customers(self.delivery_trip.name)
			self.assertEqual(sendmail.call_count, 2)

	def test_dispatch_mail_needs_access_to_every_delivery_note(self):
		from unittest.mock import patch

		from frappe.core.doctype.user_permission.test_user_permission import create_user
		from frappe.permissions import add_user_permission

		allowed, blocked = (self.make_delivery_note_with_address() for _ in range(2))
		self.delivery_trip.delivery_stops[0].delivery_note = allowed.name
		self.delivery_trip.delivery_stops[1].delivery_note = blocked.name
		self.delivery_trip.submit()
		user = create_user("delivery-trip-one-note@example.com", "Stock User").name
		add_user_permission("Delivery Note", allowed.name, user, applicable_for="Delivery Note")
		self.addCleanup(frappe.set_user, "Administrator")

		with patch("frappe.sendmail") as sendmail:
			frappe.set_user(user)
			self.assertTrue(frappe.has_permission("Delivery Note", "read", doc=allowed.name))
			self.assertFalse(frappe.has_permission("Delivery Note", "read", doc=blocked.name))
			self.assertRaises(frappe.PermissionError, notify_customers, self.delivery_trip.name)
			self.assertFalse(sendmail.called)

	def process_route_with_locks(self, locks):
		from unittest.mock import patch

		def get_directions(route, optimize):
			legs = [
				{
					"end_location": {"lat": 1.0, "lng": 2.0},
					"distance": {"value": 1000},
					"duration": {"value": 600},
				}
				for _ in route[1:]
			]
			return {"legs": legs, "waypoint_order": list(range(len(route) - 2))}

		for stop, locked in zip(self.delivery_trip.delivery_stops, locks, strict=True):
			stop.locked = locked
		self.delivery_trip.uom_conversion_factor = 1
		with patch.object(type(self.delivery_trip), "get_directions", side_effect=get_directions):
			self.delivery_trip.process_route(optimize=True)
		return self.delivery_trip

	def test_route_with_locks_estimates_every_stop(self):
		trip = self.process_route_with_locks([0, 1])
		self.assertTrue(trip.delivery_stops[1].estimated_arrival)
		self.assertEqual(trip.delivery_stops[1].distance, 1000)

	def test_route_with_locks_adds_up_the_total_distance(self):
		self.assertEqual(self.process_route_with_locks([1, 0]).total_distance, 3000)

	def get_route_error(self, error):
		from unittest.mock import patch

		frappe.db.set_single_value("Google Settings", "api_key", "AIzaTestRouteKey")
		with patch("googlemaps.Client.directions", side_effect=error):
			with self.assertRaises(frappe.ValidationError) as context:
				self.delivery_trip.process_route(optimize=False)
		return str(context.exception)

	def test_route_transport_error_hides_the_google_maps_key(self):
		from unittest.mock import patch

		import googlemaps

		error = googlemaps.exceptions.TransportError(Exception("/directions/json?key=AIzaTestRouteKey"))
		with patch("frappe.log_error") as log_error:
			self.assertNotIn("AIzaTestRouteKey", self.get_route_error(error))
		log_error.assert_called_once()

	def test_route_api_error_shows_the_google_maps_status(self):
		import googlemaps

		error = googlemaps.exceptions.ApiError("NOT_FOUND", "Address not found")
		self.assertEqual(self.get_route_error(error), "NOT_FOUND (Address not found)")

	def test_dispatch_mail_renders_the_html_template(self):
		from unittest.mock import patch

		if not frappe.db.exists("Email Template", "_Test Dispatch HTML"):
			frappe.get_doc(
				{
					"doctype": "Email Template",
					"name": "_Test Dispatch HTML",
					"subject": "Trip {{ parent }}",
					"use_html": 1,
					"response_html": "<p>Stop for {{ customer }}</p>",
				}
			).insert()
		frappe.db.set_single_value("Delivery Settings", "dispatch_template", "_Test Dispatch HTML")
		self.delivery_trip.submit()

		with patch("frappe.sendmail") as sendmail:
			notify_customers(self.delivery_trip.name)

		self.assertEqual(sendmail.call_args.kwargs["subject"], f"Trip {self.delivery_trip.name}")
		self.assertIn("Stop for _Test Customer", sendmail.call_args.kwargs["message"])

	def test_dispatch_mail_only_for_submitted_trips_and_own_contacts(self):
		self.assertRaises(frappe.ValidationError, notify_customers, self.delivery_trip.name)

		other_contact = frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": "_Test Other Customer Contact",
				"email_ids": [{"email_id": "other-customer-contact@example.com", "is_primary": 1}],
				"links": [{"link_doctype": "Customer", "link_name": "_Test Customer 1"}],
			}
		).insert()
		self.delivery_trip.delivery_stops[0].contact = other_contact.name
		self.assertRaises(frappe.ValidationError, self.delivery_trip.save)

	# //// Neoffice — the rule « one delivery note, one round » (upstream v15.125) lets go only of a stop our logistics closed
	# //// (maintenance#2832): NEOFFICE_CLOSED_STOPS, read in `neo_status`, a column of the theme. A site of ERPNext alone (this
	# //// CI) gets the column once, before any test data, as the theme adds it (`neo_status_column`, at the end of this file).
	# //// Administrator lays the scenery (the note and its first round); the round is made again by the dispatcher, the role
	# //// our logistics asks for (`_is_dispatcher`: Delivery Manager).
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		neo_status_column()
		# //// and the stock the delivery notes of these tests take (#2832)
		neo_stock_for_the_notes()

	def neo_stop_of(self, trip, delivery_note, state):
		frappe.db.set_value(
			"Delivery Stop", {"parent": trip.name, "delivery_note": delivery_note.name}, "neo_status", state
		)

	# //// Neoffice — the dispatcher's account (maintenance#2832)
	def as_dispatcher(self):
		return self.set_user(self.make_delivery_user("Delivery Manager"))

	def test_neoffice_a_note_on_an_open_stop_stays_refused_on_another_trip(self):
		delivery_note = self.make_delivery_note_with_address()
		trip = self.make_trip_for(delivery_note.name, submit=True)
		self.neo_stop_of(trip, delivery_note, "Pending")

		# //// the second round is the dispatcher's act, not Administrator's (#2832)
		with self.as_dispatcher():
			self.assertRaisesRegex(
				frappe.ValidationError,
				"already on another Delivery Trip",
				self.make_trip_for,
				delivery_note.name,
			)

	def test_neoffice_a_failed_or_skipped_stop_lets_its_note_go(self):
		from erpnext.stock.doctype.delivery_trip.delivery_trip import (
			NEOFFICE_CLOSED_STOPS,
			get_delivery_notes_on_other_trips,
		)

		# //// Administrator lays the scenery: each note on a first round, its stop closed (#2832)
		closed = {}
		for state in NEOFFICE_CLOSED_STOPS:
			delivery_note = self.make_delivery_note_with_address()
			trip = self.make_trip_for(delivery_note.name, submit=True)
			self.neo_stop_of(trip, delivery_note, state)
			closed[state] = delivery_note

		# //// then the dispatcher makes the round again (#2832)
		with self.as_dispatcher():
			for state, delivery_note in closed.items():
				with self.subTest(state=state):
					self.assertEqual(list(get_delivery_notes_on_other_trips([delivery_note.name], None)), [])
					again = self.make_trip_for(delivery_note.name)
					self.assertEqual(
						[stop.delivery_note for stop in again.delivery_stops], [delivery_note.name]
					)

	def test_neoffice_without_the_theme_s_column_the_rule_is_upstream_s(self):
		from unittest import mock

		delivery_note = self.make_delivery_note_with_address()
		trip = self.make_trip_for(delivery_note.name, submit=True)
		self.neo_stop_of(trip, delivery_note, "Failed")
		has_column = frappe.db.has_column

		def without_the_theme(doctype, column):
			if (doctype, column) == ("Delivery Stop", "neo_status"):
				return False
			return has_column(doctype, column)

		# //// the dispatcher's act; the refusal is matched on its message, a permission error being one too (#2832)
		with mock.patch.object(frappe.db, "has_column", without_the_theme), self.as_dispatcher():
			self.assertRaisesRegex(
				frappe.ValidationError,
				"already on another Delivery Trip",
				self.make_trip_for,
				delivery_note.name,
			)


def create_address(driver):
	if not frappe.db.exists("Address", {"address_title": "_Test Address for Driver"}):
		address = frappe.get_doc(
			{
				"doctype": "Address",
				"address_title": "_Test Address for Driver",
				"address_type": "Office",
				"address_line1": "Station Road",
				"city": "_Test City",
				"state": "Test State",
				"country": "India",
				"links": [{"link_doctype": "Driver", "link_name": driver.name}],
			}
		).insert(ignore_permissions=True)

		frappe.db.set_value("Driver", driver.name, "address", address.name)

		return address

	return frappe.get_doc("Address", {"address_title": "_Test Address for Driver"})


def create_driver():
	if not frappe.db.exists("Driver", {"full_name": "Newton Scmander"}):
		driver = frappe.get_doc(
			{
				"doctype": "Driver",
				"full_name": "Newton Scmander",
				"status": "Active",
				"cell_number": "98343424242",
				"license_number": "B809",
			}
		).insert(ignore_permissions=True)

		return driver

	return frappe.get_doc("Driver", {"full_name": "Newton Scmander"})


def create_delivery_notification():
	if not frappe.db.exists("Email Template", "Delivery Notification"):
		dispatch_template = frappe.get_doc(
			{
				"doctype": "Email Template",
				"name": "Delivery Notification",
				"response": "Test Delivery Trip",
				"subject": "Test Subject",
				"owner": frappe.session.user,
			}
		)
		dispatch_template.insert()

	delivery_settings = frappe.get_single("Delivery Settings")
	delivery_settings.dispatch_template = "Delivery Notification"
	delivery_settings.save()


def create_vehicle():
	if not frappe.db.exists("Vehicle", "JB 007"):
		vehicle = frappe.get_doc(
			{
				"doctype": "Vehicle",
				"license_plate": "JB 007",
				"make": "Maruti",
				"model": "PCM",
				"last_odometer": 5000,
				"acquisition_date": nowdate(),
				"location": "Mumbai",
				"chassis_no": "1234ABCD",
				"uom": "Litre",
				"vehicle_value": flt(500000),
			}
		)
		vehicle.insert()


# //// Neoffice — added function (see TestDeliveryTrip.setUp): the customer's default address, and the contact
# create_test_contact_and_address just made, which carries an email.
# //// Version-16: the contact of that name is the one BootStrapTestData makes.
# //// It is taken by its link to the customer: frappe's own test records hold a contact of the same name (« For » for « for »,
# //// the same to the database) without any customer, and a trip refuses such a contact.
def get_contact_with_email(customer):
	contact = get_contact_and_address(customer)
	names = frappe.get_all(
		"Contact",
		filters=[
			["Contact", "email_id", "is", "set"],
			["Dynamic Link", "link_doctype", "=", "Customer"],
			["Dynamic Link", "link_name", "=", customer],
		],
		order_by="`tabContact`.creation desc",
		limit=1,
		pluck="name",
	) or [
		frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": f"_Test Contact with email for {customer}",
				"email_ids": [{"email_id": "test_contact_customer@example.com", "is_primary": 1}],
				"links": [{"link_doctype": "Customer", "link_name": customer}],
			}
		)
		.insert(ignore_permissions=True)  # //// Neoffice — see above
		.name
	]
	contact.contact_person = frappe._dict(parent=names[0])
	return contact


def create_delivery_trip(driver, address, contact=None, company=None):
	if not contact:
		contact = get_contact_and_address("_Test Customer")

	delivery_trip = frappe.get_doc(
		{
			"doctype": "Delivery Trip",
			"company": company or erpnext.get_default_company(),
			"departure_time": add_days(now_datetime(), 5),
			"driver": driver.name,
			"driver_address": address.name,
			"vehicle": "JB 007",
			"delivery_stops": [
				{
					"customer": "_Test Customer",
					"address": contact.shipping_address.parent,
					"contact": contact.contact_person.parent,
				},
				{
					"customer": "_Test Customer",
					"address": contact.shipping_address.parent,
					"contact": contact.contact_person.parent,
				},
			],
		}
	).insert(ignore_permissions=True)

	return delivery_trip


# //// Neoffice — added function (no upstream equivalent): the theme's column of a stop's outcome on a site of ERPNext alone,
# //// for the tests of the rule above (maintenance#2832).
def neo_status_column():
	"""`neo_status` of a Delivery Stop (neoffice_theme/logistics/stops.py), as the theme adds it: a Custom Field. A site with the
	theme has it already; the change of the table commits, so it is made before any test data."""
	if frappe.db.has_column("Delivery Stop", "neo_status"):
		return
	from frappe.custom.doctype.custom_field.custom_field import create_custom_field

	create_custom_field(
		"Delivery Stop",
		{"fieldname": "neo_status", "label": "Status", "fieldtype": "Data", "insert_after": "visited"},
	)
	frappe.db.commit()


# //// Neoffice — stock for the delivery notes these tests submit (maintenance#2832).
def neo_stock_for_the_notes():
	"""Stock of `_Test Item` in `_Test Warehouse - _TC`. A full run of the suite has it from the Stock Entry test records; the
	fork's CI runs this file alone and has none, so a note would be refused on negative stock."""
	from erpnext.stock.doctype.stock_entry.stock_entry_utils import make_stock_entry

	make_stock_entry(item_code="_Test Item", target="_Test Warehouse - _TC", qty=100, basic_rate=100)
	frappe.db.commit()
