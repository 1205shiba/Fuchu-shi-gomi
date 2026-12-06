import os
import unittest
from datetime import date, datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

from waste_reminder.cli import main, target_date
from waste_reminder.message import build_message


class MessageTest(unittest.TestCase):
    def test_both_formats_and_clear_subject(self):
        subject, text, html = build_message(
            date(2027, 1, 11), ("容器包装プラスチック",), "tomorrow"
        )
        self.assertIn("明日1月11日（月）", subject)
        self.assertIn("朝8時まで", text)
        self.assertIn("道路ぎわ", text)
        self.assertIn('name="viewport"', html)
        self.assertIn("朝8時までに", html)

    def test_oil_dropoff_does_not_say_curbside_by_eight(self):
        _, text, html = build_message(
            date(2026, 12, 20), ("家庭廃食用油",), "today"
        )
        self.assertIn("9時〜11時", text)
        self.assertIn("各文化センター", html)
        self.assertNotIn("朝8時", text)
        self.assertNotIn("道路ぎわ", html)

    def test_target_date_uses_tokyo_time(self):
        now = datetime(2026, 4, 5, 23, 30, tzinfo=ZoneInfo("UTC"))
        self.assertEqual(target_date("today", None, now), date(2026, 4, 6))
        self.assertEqual(target_date("tomorrow", None, now), date(2026, 4, 7))

    def test_delayed_evening_schedule_keeps_intended_service_date(self):
        delayed = datetime(2026, 4, 7, 0, 30, tzinfo=ZoneInfo("Asia/Tokyo"))
        self.assertEqual(
            target_date("tomorrow", None, delayed, scheduled=True),
            date(2026, 4, 7),
        )

    def test_out_of_range_fails_closed(self):
        self.assertEqual(
            main(["--notice", "today", "--service-date", "2027-04-01"]),
            3,
        )

    def test_dry_run_never_requires_or_uses_secrets(self):
        with patch.dict(os.environ, {}, clear=True), patch(
            "waste_reminder.cli.send_resend"
        ) as send:
            result = main(
                [
                    "--notice",
                    "today",
                    "--service-date",
                    "2026-04-06",
                    "--output-dir",
                    "/tmp/fuchu-test-preview",
                ]
            )
        self.assertEqual(result, 0)
        send.assert_not_called()

    def test_send_refuses_stale_or_future_service_date(self):
        with patch("waste_reminder.cli.send_resend") as send:
            result = main(
                ["--notice", "today", "--service-date", "2026-04-06", "--send"]
            )
        self.assertEqual(result, 4)
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()

