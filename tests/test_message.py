import os
import smtplib
import unittest
from datetime import date, datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

from waste_reminder.cli import main, send_gmail, target_date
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
            "waste_reminder.cli.send_gmail"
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
        with patch("waste_reminder.cli.send_gmail") as send:
            result = main(
                ["--notice", "today", "--service-date", "2026-04-06", "--send"]
            )
        self.assertEqual(result, 4)
        send.assert_not_called()

    def test_gmail_uses_starttls_and_multipart_alternative(self):
        environment = {
            "GMAIL_USER": "sender@gmail.com",
            "GMAIL_PASSWORD": "app-password",
            "GMAIL_TO": "first@example.com, second@example.com",
        }
        with patch.dict(os.environ, environment, clear=True), patch(
            "waste_reminder.cli.smtplib.SMTP"
        ) as smtp:
            server = smtp.return_value.__enter__.return_value
            result = send_gmail("件名", "テキスト本文", "<p>HTML本文</p>", "delivery-key")

        self.assertEqual(result, "delivery-key")
        smtp.assert_called_once_with("smtp.gmail.com", 587, timeout=30)
        server.starttls.assert_called_once()
        server.login.assert_called_once_with("sender@gmail.com", "app-password")
        message = server.send_message.call_args.args[0]
        self.assertTrue(message.is_multipart())
        self.assertEqual(
            {part.get_content_type() for part in message.iter_parts()},
            {"text/plain", "text/html"},
        )
        server.send_message.assert_called_once_with(
            message,
            from_addr="sender@gmail.com",
            to_addrs=["first@example.com", "second@example.com"],
        )

    def test_smtp_failure_does_not_expose_secret_values(self):
        environment = {
            "GMAIL_USER": "sender@gmail.com",
            "GMAIL_PASSWORD": "do-not-log-this",
            "GMAIL_TO": "private@example.com",
        }
        with patch.dict(os.environ, environment, clear=True), patch(
            "waste_reminder.cli.smtplib.SMTP"
        ) as smtp:
            server = smtp.return_value.__enter__.return_value
            server.login.side_effect = smtplib.SMTPAuthenticationError(
                535, b"do-not-log-this private@example.com"
            )
            with self.assertRaises(RuntimeError) as caught:
                send_gmail("件名", "本文", "<p>本文</p>", "delivery-key")

        self.assertEqual(str(caught.exception), "Gmail SMTP送信に失敗しました")
        self.assertIsNone(caught.exception.__cause__)


if __name__ == "__main__":
    unittest.main()

