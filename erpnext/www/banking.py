import json
import os  # //// Neoffice — the date of the menu file (add_menu_version)
import re
from urllib.parse import urlencode

import frappe
import frappe.sessions
from frappe import _
from frappe.utils.jinja_globals import is_rtl
from frappe.utils.user import is_website_user

no_cache = 1

SCRIPT_TAG_PATTERN = re.compile(r"\<script[^<]*\</script\>")
CLOSING_SCRIPT_TAG_PATTERN = re.compile(r"</script\>")


def get_context(context):
	validate_desk_user()
	# //// Neoffice — the theme gives an address outside the desk the language of the company's website (one Frappe can hold
	# //// several sites). This page belongs to the person: her language, unless the address asks for another. A frame that says
	# //// another language than the desk around it does not take the desk's boot and asks the server for 8 MB of its own.
	if not frappe.form_dict.get("_lang"):
		frappe.local.lang = frappe.translate.get_user_lang()
	csrf_token = frappe.sessions.get_csrf_token()

	context = frappe._dict()
	# //// Neoffice — framed in a tab of the desk (« embed=1 »), the page takes the desk's boot (get_framed_boot)
	context.boot = get_framed_boot() if frappe.utils.cint(frappe.form_dict.get("embed")) else get_boot()
	context.csrf_token = csrf_token
	context.build_version = frappe.utils.get_build_version()
	context.app_name = (
		frappe.get_website_settings("app_name") or frappe.get_system_settings("app_name") or "ERPNext"
	)

	context.layout_direction = "rtl" if is_rtl() else "ltr"
	context.lang = frappe.local.lang

	return context


def validate_desk_user():
	if frappe.session.user == "Guest":
		frappe.response["status_code"] = 403
		frappe.msgprint(_("Log in to access this page."))
		frappe.redirect(f"/login?{urlencode({'redirect-to': frappe.request.path})}")

	elif is_website_user():
		frappe.throw(_("You are not permitted to access this page."), frappe.PermissionError)


# nosemgrep: frappe-semgrep-rules.rules.security.guest-whitelisted-method -- developer mode only
@frappe.whitelist(methods=["POST"], allow_guest=True)
def get_context_for_dev():
	if not frappe.conf.developer_mode:
		frappe.throw(_("This method is only meant for developer mode"))
	validate_desk_user()
	return {
		"boot": json.loads(get_boot()),
		"layout_direction": "rtl" if is_rtl() else "ltr",
	}


# //// Neoffice — added function (no upstream equivalent)
def get_framed_boot():
	"""The boot of a page framed in a tab of a space of the desk: who it is for, nothing else.

	The desk around the frame holds the same boot and the same dictionary for the same person. Building them again (some
	200 queries) and sending the dictionary (8 MB) took about a second at each opening of a tab: the page takes them from
	the desk (banking/index.html), and asks get_whole_boot when there is no desk of that person around it.
	"""
	return as_script_string(
		{"take_desk_boot": 1, "user": {"name": frappe.session.user}, "lang": frappe.local.lang}
	)


# //// Neoffice — added function (see get_framed_boot)
@frappe.whitelist(methods=["GET"])
def get_whole_boot():
	"""The boot of the page, for a frame that found no desk to take it from. The accounts of the desk only."""
	if is_website_user():
		frappe.throw(_("You are not permitted to access this page."), frappe.PermissionError)
	return json.loads(get_boot())


# //// Neoffice — added function
def add_menu_version(boot):
	"""The version of the menu file of Neoffice, for its address: the browser keeps the file until it changes."""
	try:
		menu = frappe.get_app_path("neoffice_theme", "public", "js", "lib", "neocockpit.global.js")
		boot["cockpit_bundle_version"] = str(int(os.path.getmtime(menu)))
	except (ImportError, OSError):
		pass  # no theme on this site: no menu either, the screen says so in its console


def get_boot():
	try:
		boot = frappe.sessions.get()
	except Exception as e:
		raise frappe.SessionBootFailed from e

	add_menu_version(boot)  # //// Neoffice
	return as_script_string(boot)


# //// Neoffice — upstream's end of get_boot, taken out so that the framed boot is written the same way
def as_script_string(boot):
	boot_json = frappe.as_json(boot, indent=None, separators=(",", ":"))
	boot_json = SCRIPT_TAG_PATTERN.sub("", boot_json)

	boot_json = CLOSING_SCRIPT_TAG_PATTERN.sub("", boot_json)
	boot_json = json.dumps(boot_json)

	return boot_json
