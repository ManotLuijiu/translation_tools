# Copyright (c) 2025, Manot Luijiu and contributors
# For license information, please see license.txt

"""The workspace of Translation Tools and the shared Integrations workspace.

The manual smoke check of the workspace lives in ``harness/test/``. It is a
command, not a test, because Frappe v16 imports every ``test_*.py`` of an app
while it collects the test cases, and a script that connects to a site while it
is imported closes the connection of the test runner.
"""

import importlib
import sys
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase


class TestWorkspaceConsolidation(IntegrationTestCase):
    """The workspace of this app and the workspace it shares with the others."""

    def setUp(self):
        pass

    def the_fields_of_the_workspace(self):
        return [the_field.fieldname for the_field in frappe.get_meta("Workspace").fields]

    def the_workspace_supports_the_schema_of_frappe_v16(self):
        """The workspace of Frappe v16 has a standard field. It is missing on a site that was never migrated."""
        return "standard" in self.the_fields_of_the_workspace()

    def the_setup_of_the_links(self):
        """The setup of the links. It commits, so the commit is neutralised."""
        from translation_tools.api.workspace_manager import WorkspaceManager

        with patch.object(frappe.db, "commit"):
            return WorkspaceManager.setup_translation_tools_links()

    def test_the_workspace_manager_is_importable(self):
        from translation_tools.api.workspace_manager import WorkspaceManager

        self.assertTrue(WorkspaceManager)

    def test_the_integrations_workspace_exists(self):
        from translation_tools.api.workspace_manager import WorkspaceManager

        WorkspaceManager.ensure_integrations_workspace()

        self.assertTrue(frappe.db.exists("Workspace", "Integrations"))

    def test_the_links_of_this_app_are_set_up(self):
        the_labels = self.the_labels_of_the_workspace()

        self.assertIn(
            "Translation Tools",
            the_labels,
            f"The links of Translation Tools are not set up: {the_labels}",
        )

    def test_the_links_are_not_duplicated(self):
        the_labels = self.the_labels_of_the_workspace()

        self.assertEqual(
            the_labels.count("Translation Tools"),
            1,
            f"The links of Translation Tools are duplicated: {the_labels}",
        )

    def test_the_setup_adds_the_links_of_this_app(self):
        if not self.the_workspace_supports_the_schema_of_frappe_v16():
            self.skipTest(
                "The schema of the workspace of this site is older than Frappe v16."
            )

        the_result = self.the_setup_of_the_links()

        self.assertTrue(
            the_result.get("success"),
            f"The links of Translation Tools were not set up: {the_result}",
        )
        self.assertIn("Translation Tools", self.the_labels_of_the_workspace())

    def the_labels_of_the_workspace(self):
        the_workspace = frappe.get_doc("Workspace", "Integrations")
        return [link.label for link in (the_workspace.links or [])]


class TestDiscoveryHasNoSideEffect(IntegrationTestCase):
    """The import of a test module must not touch the site of the runner."""

    def the_test_modules(self):
        return [
            "translation_tools.tests.test_github_auto_sync",
            "translation_tools.tests.test_translation_schedule",
            "translation_tools.tests.test_workspace_consolidation",
        ]

    def test_the_site_stays_bound_while_the_test_modules_are_imported(self):
        the_site = frappe.local.site
        self.assertTrue(the_site, "The site of the runner is not bound")

        for the_module in self.the_test_modules():
            # The module is imported again on purpose: the import is what the
            # runner does while it collects the test cases.
            sys.modules.pop(the_module, None)
            importlib.import_module(the_module)

        self.assertEqual(frappe.local.site, the_site)
        self.assertTrue(frappe.db.sql("SELECT 1"), "The database is not reachable")

    def test_the_workspace_is_not_changed_while_the_test_modules_are_imported(self):
        the_before = frappe.db.get_value("Workspace", "Integrations", "modified")

        for the_module in self.the_test_modules():
            sys.modules.pop(the_module, None)
            importlib.import_module(the_module)

        the_after = frappe.db.get_value("Workspace", "Integrations", "modified")
        self.assertEqual(the_after, the_before, "The workspace was changed on import")
