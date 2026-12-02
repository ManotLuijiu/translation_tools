#!/usr/bin/env python3
"""Manual smoke check of the consolidated workspace management.

This is a command, not a test. Frappe v16 imports every ``test_*.py`` of an
app while it collects the test cases. A script that lives inside the package
and connects to a site while it is imported therefore closes the connection of
the test runner, and every other test of the app fails with "object is not
bound" before its first assertion runs. The script lives in ``harness/test/``
and does its work only when it is run.

Usage:
    python harness/test/test_workspace_consolidation.py --site test.local

The checks of an installed app are real. A failing check of an installed app
ends the command with a non zero exit code. The checks of an app that is not
installed on the site are reported as skipped.

The connection is only closed when this command opened it. A site that was
already bound by the caller keeps its connection.
"""

import argparse
import os
import sys


def the_arguments_of_the_command_line():
    the_parser = argparse.ArgumentParser(description=__doc__)
    the_parser.add_argument(
        "--site",
        help="the site to check. Defaults to the site of the environment.",
    )
    return the_parser.parse_args()


def the_site_of(the_arguments):
    if the_arguments.site:
        return the_arguments.site
    return os.environ.get("FRAPPE_SITE") or None


def the_checks_of_thai_business_suite(frappe):
    """The checks of Thai Business Suite. They belong to a site that has it."""
    the_failures = []

    try:
        from thai_business_suite.setup.workspace_manager import (
            ensure_workspace_integrity,
            setup_integrations_links,
        )
    except Exception as the_error:
        print(f"FAIL Thai Business Suite cannot be imported: {the_error}")
        return ["Thai Business Suite cannot be imported"]

    the_result = setup_integrations_links()
    if the_result.get("success"):
        print("ok  the links of Thai Business Suite are set up")
    else:
        print(f"FAIL the links of Thai Business Suite are not set up: {the_result}")
        the_failures.append("the links of Thai Business Suite are not set up")

    try:
        the_integrity = ensure_workspace_integrity()
        print(f"ok  the integrity of the workspace was checked ({len(the_integrity)} results)")
    except Exception as the_error:
        print(f"FAIL the integrity of the workspace cannot be checked: {the_error}")
        the_failures.append("the integrity of the workspace cannot be checked")

    return the_failures


def the_checks(frappe):
    """Run the checks. Returns the list of the failures."""
    the_failures = []

    print(f"Workspace smoke check of {frappe.local.site}")
    print("=" * 60)

    try:
        from translation_tools.api.workspace_manager import WorkspaceManager

        print("ok  the workspace manager is importable")
    except Exception as the_error:
        print(f"FAIL the workspace manager cannot be imported: {the_error}")
        the_failures.append("the workspace manager of this app cannot be imported")
        WorkspaceManager = None

    if frappe.db.exists("Workspace", "Integrations"):
        print("ok  the Integrations workspace exists")
    else:
        print("FAIL the Integrations workspace is missing")
        the_failures.append("the Integrations workspace is missing")

    if WorkspaceManager is not None:
        the_result = WorkspaceManager.setup_translation_tools_links()
        if the_result.get("success"):
            print("ok  the links of Translation Tools are set up")
        else:
            print(f"FAIL the links of Translation Tools are not set up: {the_result}")
            the_failures.append("the links of Translation Tools are not set up")

    if "thai_business_suite" in frappe.get_installed_apps():
        the_failures.extend(the_checks_of_thai_business_suite(frappe))
    else:
        print("skip Thai Business Suite is not installed on this site")

    print("=" * 60)
    if the_failures:
        print(f"FAILED with {len(the_failures)} failures:")
        for the_failure in the_failures:
            print(f"  - {the_failure}")
        return 1

    print("Every check of an installed app passed.")
    return 0


def the_site_of_the_context(frappe):
    """The site of the context, or None when no context is bound to it."""
    try:
        return frappe.local.site or None
    except AttributeError:
        return None


def main():
    the_arguments = the_arguments_of_the_command_line()
    the_site = the_site_of(the_arguments)

    import frappe

    the_connection_was_open = bool(the_site_of_the_context(frappe))
    if the_site:
        frappe.init(site=the_site)

    if not the_site_of_the_context(frappe):
        print("No site was given. Pass --site <site> or set FRAPPE_SITE.")
        return 2

    frappe.connect()
    try:
        return the_checks(frappe)
    finally:
        # The connection of the caller is left alone.
        if not the_connection_was_open:
            frappe.destroy()


if __name__ == "__main__":
    sys.exit(main())
