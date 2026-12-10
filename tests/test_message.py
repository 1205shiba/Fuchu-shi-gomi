import os
import smtplib
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from waste_reminder.calendar import ITEM_DETAILS
from waste_reminder.cli import (
    main,
    make_delivery_key,
    parse_recipients,
    recipients_fingerprint,
    schedule_notice,
    send_gmail,
    target_date,
)
from waste_reminder.message import ITEM_BADGES, build_message, build_no_collection_message


class MessageTest(unittest.TestCase):
    def test_both_formats_and_clear_subject(self):
        subject, text, html = build_message(
            date(2027, 1, 11), ("容器包装プラスチック",), "tomorrow"
        )
        self.assertEqual(
            subject,
            "容器包装プラスチック｜明日 1/11(月) 朝8時まで｜本町A2",
        )
        self.assertIn("朝8時まで", text)
        self.assertIn("道路ぎわ", text)
        self.assertIn('name="viewport"', html)
        self.assertIn("朝8時までに", html)
        self.assertIn('<html lang="ja">', html)
        self.assertNotIn("<style", html)
        self.assertNotIn("<img", html)
        self.assertIn('aria-hidden="true"', html)
        self.assertIn("図形マーカーは本通知独自の表示", html)
        self.assertIn("CC BY 4.0", html)
        self.assertNotIn("<svg", html)
        self.assertNotIn("cid:", html)
        self.assertNotIn("src=", html)
        self.assertIn("min-width:58px", html)
        self.assertIn("white-space:nowrap", html)
        self.assertNotIn("すべての収集品目と出し方", html)

    def test_every_item_has_an_independent_text_badge(self):
        self.assertEqual(set(ITEM_BADGES), set(ITEM_DETAILS))
        for item, (label, background, foreground) in ITEM_BADGES.items():
            self.assertTrue(label)
            self.assertTrue(background.startswith("#"))
            self.assertTrue(foreground.startswith("#"))
            _, _, html = build_message(date(2026, 4, 7), (item,), "today")
            self.assertIn(f">{label}</td>", html)
            self.assertIn(f">{item}</h1>", html)
            self.assertIn('aria-hidden="true"', html)

    def test_multiple_items_are_all_visible_with_primary_first(self):
        items = (
            "燃やすごみ",
            "びん",
            "スプレー缶・ライター",
            "リチウムイオン電池",
        )
        subject, text, html = build_message(date(2026, 4, 7), items, "today")

        self.assertTrue(subject.startswith("燃やすごみ｜今日 4/7(火) 朝8時まで｜＋びん／"))
        for item in items:
            self.assertIn(item, subject)
            self.assertIn(item, text)
            self.assertIn(item, html)
        for badge in ("びん", "危険", "Li"):
            self.assertIn(f">{badge}</div>", html)
        self.assertTrue(subject.endswith("｜本町A2"))
        self.assertLess(html.index("<h1"), html.index("あわせて収集"))
        self.assertIn("全品目を朝8時までに", html)
        self.assertIn("まず確認する出し方", html)
        self.assertIn("すべての収集品目と出し方", html)

    def test_no_collection_preview_is_unambiguous(self):
        subject, text, html = build_no_collection_message(
            date(2026, 12, 6), "today"
        )
        self.assertEqual(subject, "収集なし｜今日 12/6(日)｜本町A2")
        self.assertIn("公式カレンダー上、この日の収集はありません", text)
        self.assertIn(">収集なし</h1>", html)
        self.assertIn("このpreviewからメールは送信されません", html)
        self.assertIn("日程データ出典", html)
        self.assertIn("は収集なしです", html)

    def test_delayed_tomorrow_no_collection_uses_today_label(self):
        with tempfile.TemporaryDirectory() as output, patch(
            "waste_reminder.cli.datetime"
        ) as mocked_datetime:
            mocked_datetime.now.return_value = datetime(
                2026, 12, 6, 23, 30, tzinfo=ZoneInfo("Asia/Tokyo")
            )
            result = main(
                [
                    "--notice",
                    "tomorrow",
                    "--service-date",
                    "2026-12-06",
                    "--output-dir",
                    output,
                ]
            )
            preview = Path(output, "message.txt").read_text(encoding="utf-8")
        self.assertEqual(result, 0)
        self.assertTrue(preview.startswith("件名: 収集なし｜今日 12/6(日)"))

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

    def test_schedule_notice_uses_narrow_jst_windows(self):
        self.assertEqual(
            schedule_notice(datetime(2026, 12, 9, 7, 10, tzinfo=ZoneInfo("Asia/Tokyo"))),
            "today",
        )
        self.assertEqual(
            schedule_notice(datetime(2026, 12, 9, 9, 59, tzinfo=ZoneInfo("Asia/Tokyo"))),
            "today",
        )
        # 以前の広い catch-up だと 15:34 も today になっていたが、いまは窓外
        self.assertIsNone(
            schedule_notice(datetime(2026, 12, 9, 15, 34, tzinfo=ZoneInfo("Asia/Tokyo")))
        )
        self.assertEqual(
            schedule_notice(datetime(2026, 12, 8, 20, 0, tzinfo=ZoneInfo("Asia/Tokyo"))),
            "tomorrow",
        )
        self.assertEqual(
            schedule_notice(datetime(2026, 12, 8, 22, 30, tzinfo=ZoneInfo("Asia/Tokyo"))),
            "tomorrow",
        )
        self.assertIsNone(
            schedule_notice(datetime(2026, 12, 9, 0, 30, tzinfo=ZoneInfo("Asia/Tokyo")))
        )
        # UTC 22:10 = JST 07:10 → morning window
        self.assertEqual(
            schedule_notice(datetime(2026, 12, 8, 22, 10, tzinfo=ZoneInfo("UTC"))),
            "today",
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

    def test_parse_recipients_accepts_halfwidth_and_fullwidth_commas(self):
        self.assertEqual(
            parse_recipients("first@example.com, second@example.com"),
            ["first@example.com", "second@example.com"],
        )
        self.assertEqual(
            parse_recipients("first@example.com，second@example.com、third@example.com"),
            ["first@example.com", "second@example.com", "third@example.com"],
        )

    def test_delivery_key_changes_when_recipients_change(self):
        one = make_delivery_key(
            date(2026, 12, 7), "today", ["a@example.com"]
        )
        two = make_delivery_key(
            date(2026, 12, 7),
            "today",
            ["a@example.com", "b@example.com"],
        )
        self.assertNotEqual(one, two)
        self.assertIn(recipients_fingerprint(["a@example.com", "b@example.com"]), two)
        self.assertNotIn("@", recipients_fingerprint(["a@example.com", "b@example.com"]))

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

