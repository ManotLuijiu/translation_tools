# Copyright (c) 2025, Manot Luijiu and contributors
# For license information, please see license.txt

"""The schedule of the translations.

The site of the runner must be bound while these tests run, so the suite uses
the integration test case of Frappe v16. The clock is frozen, so the expected
values are exact instead of approximate.
"""

import frappe
from frappe.tests import IntegrationTestCase, freeze_time
from frappe.utils import get_datetime

# A Thursday. The week of this day makes the weekly expectation exact.
THE_MOMENT = "2026-01-15 10:30:00"


class TestTranslationSchedule(IntegrationTestCase):
    """The schedule of the translations and the moments it runs at."""

    def the_schedule(self, **the_values):
        the_schedule = frappe.get_doc(
            {
                "doctype": "Translation Schedule",
                # The name of a schedule is unique, so every test uses its own.
                "schedule_name": f"Test {self._testMethodName}",
                "command_type": "generate_pot",
                "app_name": "translation_tools",
                "locale": "th",
                "schedule_type": "Daily",
                "time": "02:00:00",
                "enabled": 1,
                **the_values,
            }
        )
        the_schedule.insert()
        return the_schedule

    def test_the_daily_schedule_runs_on_the_next_day(self):
        with freeze_time(THE_MOMENT):
            the_schedule = self.the_schedule(schedule_type="Daily", time="02:00:00")

        self.assertEqual(the_schedule.status, "Active")
        self.assertEqual(
            get_datetime(the_schedule.next_run),
            get_datetime("2026-01-16 02:00:00"),
        )

    def test_the_daily_schedule_of_a_later_moment_runs_on_the_same_day(self):
        with freeze_time(THE_MOMENT):
            the_schedule = self.the_schedule(schedule_type="Daily", time="23:45:00")

        self.assertEqual(
            get_datetime(the_schedule.next_run),
            get_datetime("2026-01-15 23:45:00"),
        )

    def test_a_daily_schedule_without_a_time_is_refused(self):
        with self.assertRaises(frappe.exceptions.ValidationError) as the_failure:
            self.the_schedule(schedule_type="Daily", time=None)

        self.assertIn("Time is required for Daily schedule type", str(the_failure.exception))

    def test_the_weekly_schedule_runs_on_the_next_monday(self):
        with freeze_time(THE_MOMENT):
            the_schedule = self.the_schedule(
                schedule_type="Weekly",
                weekday="Monday",
                time="03:00:00",
            )

        the_next_run = get_datetime(the_schedule.next_run)
        self.assertEqual(the_next_run.weekday(), 0)
        self.assertEqual(the_next_run, get_datetime("2026-01-19 03:00:00"))

    def test_a_weekly_schedule_without_a_weekday_is_refused(self):
        with self.assertRaises(frappe.exceptions.ValidationError):
            self.the_schedule(schedule_type="Weekly", weekday=None, time="03:00:00")

    def test_the_cron_schedule_runs_at_the_next_cron_moment(self):
        with freeze_time(THE_MOMENT):
            the_schedule = self.the_schedule(
                schedule_type="Cron",
                cron_expression="0 2 * * *",
                time=None,
            )

        self.assertEqual(
            get_datetime(the_schedule.next_run),
            get_datetime("2026-01-16 02:00:00"),
        )

    def test_a_cron_schedule_with_a_broken_expression_is_refused(self):
        with self.assertRaises(frappe.exceptions.ValidationError) as the_failure:
            self.the_schedule(
                schedule_type="Cron",
                cron_expression="every second day",
                time=None,
            )

        self.assertIn("cron", str(the_failure.exception).lower())

    def test_a_cron_schedule_without_an_expression_is_refused(self):
        with self.assertRaises(frappe.exceptions.ValidationError):
            self.the_schedule(schedule_type="Cron", cron_expression=None, time=None)

    def test_the_one_time_schedule_runs_once_and_never_again(self):
        with freeze_time(THE_MOMENT):
            the_schedule = self.the_schedule(schedule_type="Once", time="23:45:00")

            the_next_run = get_datetime(the_schedule.next_run)
            self.assertEqual(the_next_run, get_datetime("2026-01-15 23:45:00"))

            # At the moment of the schedule the schedule is due.
            self.assertTrue(the_schedule.should_run_now(the_next_run))

            # Once it has run, it does not run again.
            the_schedule.last_run = the_next_run
            the_schedule.save()
            self.assertFalse(the_schedule.should_run_now(the_next_run))

    def test_a_disabled_schedule_has_no_next_run(self):
        with freeze_time(THE_MOMENT):
            the_schedule = self.the_schedule(enabled=0)

        self.assertIsNone(the_schedule.next_run)

    def test_a_schedule_that_is_not_active_does_not_run(self):
        with freeze_time(THE_MOMENT):
            the_schedule = self.the_schedule()
            the_schedule.status = "Paused"

            self.assertFalse(the_schedule.should_run_now(get_datetime(THE_MOMENT)))

    def test_a_schedule_that_ran_recently_does_not_run_again(self):
        with freeze_time(THE_MOMENT):
            the_schedule = self.the_schedule()
            the_schedule.last_run = THE_MOMENT

            self.assertFalse(the_schedule.should_run_now(get_datetime(THE_MOMENT)))

    def test_the_command_of_the_schedule_is_built(self):
        the_schedule = self.the_schedule(command_type="update_po")
        self.assertEqual(
            the_schedule.build_command(),
            "update-po-files --app translation_tools --locale th",
        )

        the_schedule.command_type = "generate_pot"
        self.assertEqual(
            the_schedule.build_command(),
            "generate-pot-file --app translation_tools",
        )

    def test_the_dashboard_of_the_schedules_is_available(self):
        from translation_tools.api.schedule_management import (
            get_schedule_dashboard,
            get_translation_apps,
        )

        the_dashboard = get_schedule_dashboard()
        self.assertIn("schedules", the_dashboard)
        self.assertIn("stats", the_dashboard)
        self.assertIsInstance(the_dashboard["schedules"], list)

        the_apps = get_translation_apps()
        self.assertIsInstance(the_apps, list)
        self.assertIn("translation_tools", the_apps)
