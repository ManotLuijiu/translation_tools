# Copyright (c) 2025, Manot Luijiu and contributors
# For license information, please see license.txt

"""The settings of the GitHub sync.

The suite needs the site of the runner, so it uses the integration test case
of Frappe v16. The clock is frozen, so the expected moments are exact.
"""

import frappe
from frappe.tests import IntegrationTestCase, freeze_time
from frappe.utils import add_to_date, get_datetime, now_datetime

THE_MOMENT = "2026-01-15 10:30:00"


class TestGitHubSyncSettings(IntegrationTestCase):
    """The validation and the moments of the GitHub sync."""

    def the_settings(self, **the_values):
        the_settings = frappe.get_single("GitHub Sync Settings")
        the_settings.update(
            {
                "enabled": 1,
                "repository_url": "https://github.com/test/repo.git",
                "branch": "version-16",
                "target_language": "th",
                "sync_frequency": "daily",
                "auto_sync_enabled": 1,
                **the_values,
            }
        )
        return the_settings

    def test_the_settings_are_refused_without_a_repository(self):
        the_settings = frappe.get_doc(
            {
                "doctype": "GitHub Sync Settings",
                "enabled": 1,
            }
        )

        with self.assertRaises(frappe.exceptions.ValidationError):
            the_settings.validate()

    def test_the_settings_are_refused_without_a_custom_cron_expression(self):
        the_settings = self.the_settings(sync_frequency="custom", custom_cron_expression=None)

        with self.assertRaises(frappe.exceptions.ValidationError):
            the_settings.validate()

    def test_a_broken_custom_cron_expression_is_refused(self):
        the_settings = self.the_settings(
            sync_frequency="custom",
            custom_cron_expression="every second day",
        )

        with self.assertRaises(frappe.exceptions.ValidationError):
            the_settings.validate()

    def test_a_valid_custom_cron_expression_is_accepted(self):
        the_settings = self.the_settings(
            sync_frequency="custom",
            custom_cron_expression="0 2 * * *",
        )

        the_settings.validate()

    def test_the_next_sync_of_a_daily_sync_is_the_next_day(self):
        with freeze_time(THE_MOMENT):
            the_settings = self.the_settings(sync_frequency="daily")
            the_settings.save()
            the_settings.schedule_next_sync()

        self.assertEqual(
            get_datetime(the_settings.next_sync_datetime),
            add_to_date(get_datetime(THE_MOMENT), days=1),
        )

    def test_the_next_sync_of_a_weekly_sync_is_the_next_week(self):
        with freeze_time(THE_MOMENT):
            the_settings = self.the_settings(sync_frequency="weekly")
            the_settings.save()
            the_settings.schedule_next_sync()

        self.assertEqual(
            get_datetime(the_settings.next_sync_datetime),
            add_to_date(get_datetime(THE_MOMENT), weeks=1),
        )

    def test_the_next_sync_of_an_hourly_sync_is_the_next_hour(self):
        with freeze_time(THE_MOMENT):
            the_settings = self.the_settings(sync_frequency="hourly")
            the_settings.save()
            the_settings.schedule_next_sync()

        self.assertEqual(
            get_datetime(the_settings.next_sync_datetime),
            add_to_date(get_datetime(THE_MOMENT), hours=1),
        )

    def test_a_disabled_sync_has_no_next_sync(self):
        the_settings = self.the_settings(enabled=0, auto_sync_enabled=0)
        the_settings.next_sync_datetime = None

        the_settings.schedule_next_sync()

        self.assertIsNone(the_settings.next_sync_datetime)

    def test_the_sync_is_due_without_a_next_sync(self):
        the_settings = self.the_settings()
        the_settings.next_sync_datetime = None

        self.assertTrue(the_settings.is_sync_due())

    def test_the_sync_is_not_due_before_the_next_sync(self):
        the_settings = self.the_settings()
        the_settings.next_sync_datetime = add_to_date(now_datetime(), hours=1)

        self.assertFalse(the_settings.is_sync_due())

    def test_the_sync_is_due_after_the_next_sync(self):
        the_settings = self.the_settings()
        the_settings.next_sync_datetime = add_to_date(now_datetime(), hours=-1)

        self.assertTrue(the_settings.is_sync_due())
