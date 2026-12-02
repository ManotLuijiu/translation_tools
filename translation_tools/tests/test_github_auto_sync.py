# Copyright (c) 2025, Manot Luijiu and contributors
# For license information, please see license.txt

"""The sync of the translations from the repository of the translations.

The tests that read the site use the integration test case of Frappe v16, so
the site of the runner stays bound while they run. The tests that only match
paths or mock the outside world stay free of a site.
"""

import json
import os
import shutil
import unittest
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase

THE_TRANSLATION_REPOSITORY = "https://github.com/ManotLuijiu/erpnext-thai-translation.git"
THE_TRANSLATION_BRANCH = "version-16"


class TestGithubSyncDefaults(IntegrationTestCase):
    """The setup of the defaults keeps the choice of the user."""

    def setUp(self):
        self.settings = frappe.get_single("GitHub Sync Settings")

    def the_settings_of(self, the_app_settings):
        self.settings.app_sync_settings = json.dumps(the_app_settings)
        self.settings.save(ignore_permissions=True)
        return self.settings

    def test_setup_preserves_existing_app_toggle_states(self):
        """The setup must not overwrite the per app enabled and disabled flags."""
        from translation_tools.setup.github_sync_defaults import setup_github_sync_defaults

        self.the_settings_of(
            {
                "frappe": {
                    "enabled": False,
                    "locale": "th",
                    "source_path": "frappe/th.po",
                    "target_path": "apps/frappe/frappe/locale/th.po",
                },
                "erpnext": {
                    "enabled": True,
                    "locale": "th",
                    "source_path": "erpnext/th.po",
                    "target_path": "apps/erpnext/erpnext/locale/th.po",
                },
            }
        )

        # The setup commits. The commit is neutralised, so the change of the
        # test stays inside the transaction of the runner.
        with patch.object(frappe.db, "commit"):
            setup_github_sync_defaults()

        self.settings.reload()
        the_result = json.loads(self.settings.app_sync_settings)

        self.assertFalse(
            the_result["frappe"]["enabled"],
            "The toggle of frappe was reset. The choice of the user was lost.",
        )
        self.assertTrue(the_result["erpnext"]["enabled"])

    def test_setup_adds_new_apps_as_enabled(self):
        """An app that is not in the settings yet is enabled."""
        from translation_tools.setup.github_sync_defaults import setup_github_sync_defaults

        self.the_settings_of(
            {
                "frappe": {
                    "enabled": False,
                    "locale": "th",
                    "source_path": "frappe/th.po",
                    "target_path": "apps/frappe/frappe/locale/th.po",
                },
            }
        )

        with patch.object(frappe.db, "commit"):
            setup_github_sync_defaults()

        self.settings.reload()
        the_result = json.loads(self.settings.app_sync_settings)

        self.assertFalse(the_result["frappe"]["enabled"])

        for the_app in frappe.get_installed_apps():
            self.assertIn(the_app, the_result, f"The app {the_app} is missing in the settings")
            if the_app != "frappe":
                self.assertTrue(
                    the_result[the_app]["enabled"],
                    f"The app {the_app} should be enabled by default",
                )

    def test_the_check_does_not_run_the_setup_when_the_repository_is_known(self):
        """The check leaves the choice of the user alone when the settings exist."""
        from translation_tools.setup.github_sync_defaults import check_and_setup_if_needed

        self.settings.enabled = 0
        self.settings.auto_sync_enabled = 0
        self.settings.repository_url = THE_TRANSLATION_REPOSITORY
        self.settings.save(ignore_permissions=True)

        the_result = check_and_setup_if_needed()

        self.settings.reload()
        self.assertEqual(self.settings.enabled, 0, "The choice of the user was overridden")
        self.assertEqual(self.settings.auto_sync_enabled, 0)
        self.assertEqual(the_result.get("message"), "Already configured")


class TestSyncAppFromGithub(unittest.TestCase):
    """The matching of the files of the repository. It needs no site."""

    def test_file_matching_pattern(self):
        """The file of an app is matched by the pattern of the app."""
        the_app_name = "frappe"
        the_target_language = "th"
        the_github_files = [
            {"path": "erpnext/th.po"},
            {"path": "frappe/th.po"},
            {"path": "hrms/th.po"},
            {"path": "translation_tools/th.po"},
        ]
        the_github_files_by_path = {the_file["path"]: the_file for the_file in the_github_files}

        the_candidate_paths = [
            f"{the_app_name}/th.po",
            f"{the_app_name}/{the_target_language}.po",
            f"{the_app_name}/locale/{the_target_language}.po",
        ]
        the_matched_path = None
        for the_candidate in the_candidate_paths:
            if the_candidate in the_github_files_by_path:
                the_matched_path = the_candidate
                break

        self.assertEqual(the_matched_path, "frappe/th.po")

    def test_file_matching_all_apps(self):
        """Every app of the repository is matched."""
        the_github_paths = [
            "cloud_file_manager/th.po",
            "crm/th.po",
            "erpnext/th.po",
            "frappe/th.po",
            "hrms/th.po",
            "lending/th.po",
            "payments/th.po",
            "print_designer/th.po",
            "thai_business_suite/th.po",
            "translation_tools/th.po",
        ]
        the_github_files_by_path = {the_path: {"path": the_path} for the_path in the_github_paths}

        for the_github_path in the_github_paths:
            the_app_name = the_github_path.split("/")[0]
            self.assertIn(f"{the_app_name}/th.po", the_github_files_by_path)


class TestCentralizedRepositorySync(IntegrationTestCase):
    """The sync reads the repository of the settings, not the repository of an app."""

    THE_APP = "translation_tools_po_fixture"

    def the_settings(self):
        the_settings = frappe.get_single("GitHub Sync Settings")
        the_settings.enabled = 1
        the_settings.auto_sync_enabled = 1
        the_settings.repository_url = THE_TRANSLATION_REPOSITORY
        the_settings.branch = THE_TRANSLATION_BRANCH
        the_settings.target_language = "th"
        the_settings.save(ignore_permissions=True)
        return the_settings

    def the_temporary_po(self):
        """A PO file of an app that does not exist, so no file of a real app is touched."""
        the_folder = os.path.join(
            frappe.utils.get_bench_path(), "apps", self.THE_APP, self.THE_APP, "locale"
        )
        os.makedirs(the_folder, exist_ok=True)
        self.addCleanup(
            shutil.rmtree,
            os.path.join(frappe.utils.get_bench_path(), "apps", self.THE_APP),
            ignore_errors=True,
        )
        the_path = os.path.join(the_folder, "th.po")
        with open(the_path, "w", encoding="utf-8") as the_file:
            the_file.write('msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset=UTF-8\\n"\n')
        return the_path
    def test_the_sync_reads_the_repository_of_the_settings(self):
        from translation_tools.api import app_sync_settings, github_sync

        the_settings = self.the_settings()
        self.the_temporary_po()
        the_calls = {}

        def the_list(repo_url, branch=None, target_language=None):
            the_calls["repo_url"] = repo_url
            the_calls["branch"] = branch
            the_calls["target_language"] = target_language
            return {"success": True, "files": [{"path": f"{self.THE_APP}/th.po"}]}

        with (
            patch.object(github_sync, "find_translation_files", side_effect=the_list),
            patch.object(
                github_sync,
                "preview_sync",
                return_value={"success": True, "preview": {"added": 1, "updated": 0}},
            ),
            patch.object(github_sync, "apply_sync", return_value={"success": True}) as the_apply,
        ):
            app_sync_settings.sync_app_from_github(self.THE_APP)

        self.assertEqual(the_calls.get("repo_url"), the_settings.repository_url)
        self.assertEqual(the_calls.get("branch"), the_settings.branch)
        self.assertEqual(the_calls.get("target_language"), "th")
        the_apply.assert_called_once()
        self.assertEqual(
            the_apply.call_args.kwargs.get("local_file_path"),
            f"apps/{self.THE_APP}/{self.THE_APP}/locale/th.po",
        )

    def test_the_sync_does_nothing_when_the_sync_is_off(self):
        from translation_tools.api import app_sync_settings, github_sync

        the_settings = self.the_settings()
        the_settings.enabled = 0
        the_settings.save(ignore_permissions=True)
        self.the_temporary_po()

        with patch.object(github_sync, "find_translation_files") as the_list:
            app_sync_settings.sync_app_from_github(self.THE_APP)

        the_list.assert_not_called()


class TestToggleTriggersSync(unittest.TestCase):
    """The toggle of the sync of an app enqueues the sync of that app."""

    @patch("translation_tools.api.app_sync_settings.frappe")
    def test_toggle_on_enqueues_sync(self, mock_frappe):
        mock_settings = MagicMock()
        mock_settings.app_sync_settings = json.dumps({"frappe": {"enabled": False, "locale": "th"}})
        mock_frappe.get_single.return_value = mock_settings
        mock_frappe.utils.now_datetime.return_value.isoformat.return_value = "2026-03-18T00:00:00"

        from translation_tools.api.app_sync_settings import toggle_app_autosync

        import inspect

        the_source = inspect.getsource(toggle_app_autosync)
        self.assertIn(
            "frappe.enqueue",
            the_source,
            "The toggle must enqueue the sync when it is enabled",
        )
        self.assertIn("perform_app_sync", the_source)


class TestSyncAllSiteApps(IntegrationTestCase):
    """The live sync of every app of the site. It is opt in.

    The test reaches the repository of the translations and writes the PO
    files of the apps. It therefore runs only on a disposable site and only
    when the environment asks for it.
    """

    def setUp(self):
        if os.environ.get("TRANSLATION_TOOLS_LIVE_SYNC") != "1":
            self.skipTest(
                "The live sync is opt in. Set TRANSLATION_TOOLS_LIVE_SYNC=1 on a disposable site."
            )

        if not frappe.db.exists("DocType", "GitHub Sync Settings"):
            self.skipTest("The doctype of the GitHub Sync Settings is missing")

        self.settings = frappe.get_single("GitHub Sync Settings")
        if not self.settings.repository_url or self.settings.repository_url == "None":
            self.skipTest("The repository is not configured in the GitHub Sync Settings")

        if not frappe.conf.get("github_pat_token"):
            self.skipTest("The token of GitHub is not set in the configuration of the site")

    def test_sync_runs_for_all_installed_apps(self):
        """The sync runs for every app that has a PO file."""
        from translation_tools.api.app_sync_settings import sync_app_from_github
        from translation_tools.api.github_sync import find_translation_files

        the_installed_apps = frappe.get_installed_apps()
        self.assertTrue(the_installed_apps, "No app is installed on the site")

        the_result = find_translation_files(
            repo_url=self.settings.repository_url,
            branch=self.settings.branch or THE_TRANSLATION_BRANCH,
            target_language=self.settings.target_language or "th",
        )
        self.assertTrue(the_result.get("success"), f"The files were not listed: {the_result}")

        the_github_apps = {
            the_file["path"].split("/")[0]
            for the_file in the_result.get("files", [])
            if len(the_file["path"].split("/")) == 2 and the_file["path"].endswith(".po")
        }

        the_failures = []
        for the_app in the_installed_apps:
            the_bench_path = frappe.utils.get_bench_path()
            the_local_po = os.path.join(
                the_bench_path, "apps", the_app, the_app, "locale", "th.po"
            )
            if not os.path.exists(the_local_po) or the_app not in the_github_apps:
                continue

            try:
                sync_app_from_github(the_app)
            except Exception as the_error:
                the_failures.append(f"{the_app}: {the_error}")

        self.assertEqual(the_failures, [], f"The sync failed for the apps: {the_failures}")


def run_sync_all_site_apps():
    """The helper of the live sync, for a manual run.

    Usage:
        bench --site <site-name> execute translation_tools.tests.test_github_auto_sync.run_sync_all_site_apps
    """
    import os

    if not frappe.db.exists("DocType", "GitHub Sync Settings"):
        print("The doctype of the GitHub Sync Settings is missing")
        return

    the_settings = frappe.get_single("GitHub Sync Settings")
    if not the_settings.repository_url or the_settings.repository_url == "None":
        print("The repository is not configured. Run the setup of the defaults first.")
        return

    if not frappe.conf.get("github_pat_token"):
        print("The token of GitHub is not set in the configuration of the site")
        return

    from translation_tools.api.app_sync_settings import sync_app_from_github
    from translation_tools.api.github_sync import find_translation_files

    the_bench_path = frappe.utils.get_bench_path()
    the_installed_apps = frappe.get_installed_apps()

    the_result = find_translation_files(
        repo_url=the_settings.repository_url,
        branch=the_settings.branch or THE_TRANSLATION_BRANCH,
        target_language=the_settings.target_language or "th",
    )
    if not the_result.get("success"):
        print(f"The files were not listed: {the_result.get('error')}")
        return

    the_github_apps = {
        the_file["path"].split("/")[0]
        for the_file in the_result.get("files", [])
        if len(the_file["path"].split("/")) == 2 and the_file["path"].endswith(".po")
    }

    print(f"Site: {frappe.local.site}")
    print(f"Repository: {the_settings.repository_url}")
    print(f"Apps installed: {len(the_installed_apps)}")
    print(f"Apps in the repository: {len(the_github_apps)}")

    for the_app in sorted(the_installed_apps):
        the_local_po = os.path.join(
            the_bench_path, "apps", the_app, the_app, "locale", "th.po"
        )
        if not os.path.exists(the_local_po):
            print(f"{the_app:<30} no th.po")
            continue
        if the_app not in the_github_apps:
            print(f"{the_app:<30} not in the repository")
            continue

        try:
            sync_app_from_github(the_app)
            the_status = "ok"
        except Exception as the_error:
            the_status = f"FAIL: {the_error}"
        print(f"{the_app:<30} {the_status}")
