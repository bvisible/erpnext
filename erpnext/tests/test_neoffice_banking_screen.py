# //// Neoffice — added file (no upstream equivalent): what our changes to the bank screen (/banking) rest on.
import json
import re
import shutil
import subprocess
from pathlib import Path

import frappe
from babel.messages.pofile import read_po
from frappe.tests import IntegrationTestCase
from frappe.tests.roles import as_role
from frappe.utils import set_request, today

from erpnext.accounts.report.bank_reconciliation_statement.bank_reconciliation_statement import execute
from erpnext.www import banking

PAGE = Path(frappe.get_app_path("erpnext")).parent / "banking" / "index.html"

# the desk around a frame, as Frappe 16 leaves it once its menu is drawn: an entry holds its parent, which holds the entry
DESK = """
const entry = { label: "Bank" }; entry.nested_items = [{ parent: entry }];
const around = { boot: { user: { name: "camille" }, lang: "fr", docs: [{ name: "CHF" }], sysdefaults: { currency: "CHF" },
	module_sidebars: { accounts: entry } }, _messages: { Bank: "Banque" } };
let requests = 0;
class XMLHttpRequest { open() { requests += 1 } setRequestHeader() {} send() { this.status = 500 } }
const window = { parent: { frappe: around } };
const frappe = { boot: { take_desk_boot: 1, user: { name: PERSON }, lang: "fr" } };
"""


class TestNeofficeBankingScreen(IntegrationTestCase):
	def setUp(self):
		set_request(method="GET", path="/banking")

	def tearDown(self):
		frappe.form_dict.pop("embed", None)
		frappe.local.request = None

	def boot_of_the_page(self, **query):
		frappe.form_dict.update(query)
		return json.loads(json.loads(banking.get_context(frappe._dict()).boot))

	def test_a_frame_of_the_desk_receives_no_boot_of_its_own(self):
		with as_role("accountant") as accountant:
			boot = self.boot_of_the_page(embed="1")
		self.assertEqual(set(boot), {"take_desk_boot", "user", "lang"})
		self.assertEqual(boot["user"]["name"], accountant)

	def test_a_page_of_its_own_carries_the_boot_and_the_dictionary(self):
		with as_role("accountant") as accountant:
			boot = self.boot_of_the_page()
		self.assertNotIn("take_desk_boot", boot)
		self.assertEqual(boot["user"]["name"], accountant)
		self.assertIn("__messages", boot, "the page reads its French there, before anything is drawn")

	def test_the_page_speaks_the_language_of_the_person_and_not_the_one_of_the_website(self):
		"""The theme gives every address outside the desk the language of the company's website: a French accountant of a
		company with an English site read an English title, and a frame no longer knew the desk around it as its own."""
		with as_role("accountant") as accountant:
			frappe.db.set_value("User", accountant, "language", "fr")
			frappe.clear_document_cache("User", accountant)
			try:
				frappe.local.lang = "de"  # the website's
				self.assertEqual(banking.get_context(frappe._dict()).lang, "fr")
				frappe.local.lang = "de"
				self.assertEqual(self.boot_of_the_page(embed="1")["lang"], "fr")
				frappe.form_dict.update({"_lang": "de"})
				frappe.local.lang = "de"
				self.assertEqual(
					banking.get_context(frappe._dict()).lang, "de", "a language asked for in the address"
				)
			finally:
				frappe.form_dict.pop("_lang", None)
				frappe.local.lang = "en"

	def test_a_frame_takes_the_boot_of_the_desk_around_it(self):
		"""Frappe 16 leaves in the desk's boot a menu that holds itself: copied whole, it could not be copied at all, and each
		opening of the tab asked the server for the boot and its dictionary again."""
		if not PAGE.exists() or not shutil.which("node"):
			self.skipTest("the source of the screen, or node, is not on this server")
		page = PAGE.read_text()
		start = page.index("if (frappe.boot['take_desk_boot']) {")
		script = page[start : page.index("frappe.boot.layout_direction", start)]
		told = "console.log(JSON.stringify([requests, frappe.boot.lang, frappe.boot.sysdefaults, frappe.boot['__messages']]))"

		def framed(person):
			source = DESK.replace("PERSON", json.dumps(person)) + script + told
			done = subprocess.run(["node", "-e", source], capture_output=True, text=True, timeout=30)
			self.assertEqual(done.returncode, 0, done.stderr)
			return json.loads(done.stdout)

		self.assertEqual(framed("camille"), [0, "fr", {"currency": "CHF"}, {"Bank": "Banque"}])
		self.assertEqual(framed("somebody else")[0], 1, "the desk of another person is not taken")

	def test_the_bank_has_the_name_our_menu_gives_it(self):
		"""« Banking » reads « Coordonnées bancaires » in French, somebody's bank details in another application of the bench:
		the title of the page and the way back from the import of a file said so (24.12.2026)."""
		if not PAGE.exists():
			self.skipTest("the source of the screen is not on this server")
		sources = [PAGE, *sorted((PAGE.parent / "src").rglob("*.ts*"))]
		self.assertGreater(len(sources), 50, "the sources of the screen are read")
		said = [path.name for path in sources if re.search(r"""\b_\(\s*["']Banking["']""", path.read_text())]
		self.assertEqual(said, [])
		self.assertIn('<title>{{ _("Bank Reconciliation") }} |', PAGE.read_text())

	def test_the_words_the_bank_says_its_own_way_are_in_our_catalogue(self):
		"""On this screen « Bank Entry » is the button that books a journal entry, elsewhere a type of Journal Entry. Its French came
		from our former bank app, under the bare word: the list of types offered « Écriture de journal » twice (27.12.2026)."""
		source = PAGE.parent / "src" / "lib" / "translate.ts"
		if not source.exists():
			self.skipTest("the source of the screen is not on this server")
		words = re.search(r"const BANK_WORDS[^=]*= \{(.*)\}", source.read_text()).group(1)
		senses = dict(re.findall(r'"([^"]+)": "([^"]+)"', words))
		with open(frappe.get_app_path("erpnext", "locale", "fr.po"), "rb") as file:
			catalogue = read_po(file)
		french = {text: getattr(catalogue.get(text, sense), "string", None) for text, sense in senses.items()}
		self.assertEqual(french, {"Transfer": "Virement", "Bank Entry": "Écriture de journal"})
		self.assertNotEqual(catalogue.get("Bank Entry").string, catalogue.get("Journal Entry").string)

	def test_the_whole_boot_is_for_the_accounts_of_the_desk(self):
		with as_role("accountant") as accountant:
			self.assertEqual(json.loads(banking.get_whole_boot())["user"]["name"], accountant)
		with as_role("portal_customer"):
			self.assertRaises(frappe.PermissionError, banking.get_whole_boot)

	def test_an_accountant_reaches_the_statements_already_imported(self):
		"""System Manager alone upstream: the import page showed an error to every accountant."""
		with as_role("accountant"):
			for right in ("read", "write", "create"):
				self.assertTrue(frappe.has_permission("Bank Statement Import Log", right), right)
		with as_role("portal_customer"):
			self.assertFalse(frappe.has_permission("Bank Statement Import Log", "read"))

	def test_the_statement_ends_on_its_four_balances_in_this_order(self):
		"""BankReconciliationStatement.tsx reads them by their place, in every language."""
		account = frappe.db.get_value(
			"Account", {"account_type": "Bank", "is_group": 0}, ["name", "company"], as_dict=True
		)
		if not account:
			self.skipTest("no bank account on this site")
		frappe.local.lang = "fr"
		try:
			_columns, rows = execute(
				frappe._dict(account=account.name, company=account.company, report_date=today())
			)
			names = [
				frappe._(name)
				for name in (
					"Bank Statement balance as per General Ledger",
					"Outstanding Cheques and Deposits to clear",
					"Cheques and Deposits incorrectly cleared",
					"Calculated Bank Statement balance",
				)
			]
		finally:
			frappe.local.lang = "en"
		totals = [
			row["payment_entry"]
			for row in rows
			if row.get("payment_entry") and not row.get("payment_document")
		]
		self.assertEqual(totals, names)

	def test_the_page_holds_nothing_frappe_refuses_in_a_template(self):
		"""A dot followed by two underscores anywhere in the file, a comment included, answers HTTP 417 to everyone."""
		if not PAGE.exists():
			self.skipTest("the source of the screen is not on this server")
		self.assertNotRegex(PAGE.read_text(), re.escape(".") + "__")

	def test_the_page_names_our_icon_and_not_the_one_of_erpnext(self):
		"""The tab of the browser, and the home screen of a phone the bank is put on."""
		if not PAGE.exists():
			self.skipTest("the source of the screen is not on this server")
		head = PAGE.read_text().split("</head>")[0]
		self.assertNotIn("erpnext-favicon", head)
		if "neoffice_theme" not in frappe.get_installed_apps():
			self.skipTest("our icons come from the theme")
		written = frappe.render_template(
			re.search(r"{% set neo_home_screen_app.*?ignore missing %}", head, re.S).group(0), {}
		)
		self.assertIn('rel="apple-touch-icon"', written)
		self.assertIn('rel="manifest"', written)
