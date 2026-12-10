"""通知のプレビューと送信を行うコマンド。"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import smtplib
import ssl
import sys
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path
from zoneinfo import ZoneInfo

from .calendar import VALID_FROM, VALID_TO, items_for
from .message import build_message, build_no_collection_message

JST = ZoneInfo("Asia/Tokyo")
DELIVERY_KEY_VERSION = "r8-v2"


def schedule_notice(now: datetime | None = None) -> str | None:
    """定時に近い JST 窓だけ NOTICE を返す。窓外は None（送信しない）。

    広い catch-up だと GitHub 遅延時に昼〜午後へ届き「時刻がおかしい」になるため、
    意図時刻の直後数時間に限定する。

    - 07:00–09:59 JST → 当日通知（朝）
    - 20:00–22:59 JST → 翌日通知（夜）
    """
    local_now = (now or datetime.now(JST)).astimezone(JST)
    hour = local_now.hour
    if 7 <= hour <= 9:
        return "today"
    if 20 <= hour <= 22:
        return "tomorrow"
    return None


def target_date(
    notice: str,
    specified: str | None,
    now: datetime | None = None,
    scheduled: bool = False,
) -> date:
    if specified:
        return date.fromisoformat(specified)
    local_now = (now or datetime.now(JST)).astimezone(JST)
    today = local_now.date()
    if scheduled:
        scheduled_hour = 20 if notice == "tomorrow" else 7
        occurrence_date = today if local_now.hour >= scheduled_hour else today - timedelta(days=1)
        return occurrence_date + timedelta(days=1 if notice == "tomorrow" else 0)
    return today + timedelta(days=1 if notice == "tomorrow" else 0)


def parse_recipients(raw: str | None) -> list[str]:
    """半角・全角カンマ区切りの宛先を正規化する。アドレス本文は返すがログには出さない。"""
    if not raw:
        return []
    normalized = raw.replace("，", ",").replace("、", ",")
    return [value.strip() for value in normalized.split(",") if value.strip()]


def recipients_fingerprint(recipients: list[str]) -> str:
    """宛先集合の短い指紋。アドレス本文は含めない。"""
    digest = hashlib.sha256(",".join(sorted(recipients)).encode("utf-8")).hexdigest()
    return digest[:12]


def make_delivery_key(service_date: date, notice: str, recipients: list[str] | None = None) -> str:
    fingerprint = recipients_fingerprint(recipients or [])
    return f"fuchu-a2-{service_date.isoformat()}-{notice}-{DELIVERY_KEY_VERSION}-{fingerprint}"


def send_gmail(subject: str, text: str, html: str, delivery_key: str) -> str:
    """Gmail SMTP (STARTTLS) でHTML＋テキストのメールを送る。"""
    required = ("GMAIL_USER", "GMAIL_PASSWORD", "GMAIL_TO")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError(f"必要な環境変数がありません: {', '.join(missing)}")
    user = os.environ["GMAIL_USER"].strip()
    password = os.environ["GMAIL_PASSWORD"].strip()
    recipients = parse_recipients(os.environ.get("GMAIL_TO"))
    if not user or "\n" in user or "\r" in user or "@" not in user:
        raise RuntimeError("GMAIL_USER の形式が不正です")
    if not recipients or any("\n" in value or "\r" in value or "@" not in value for value in recipients):
        raise RuntimeError("GMAIL_TO の形式が不正です")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = formataddr(("府中ごみ通知", user))
    message["To"] = ", ".join(recipients)
    message["Message-ID"] = f"<{delivery_key}@fuchu-a2-waste-reminder.local>"
    message["X-Delivery-Key"] = delivery_key
    message.set_content(text)
    message.add_alternative(html, subtype="html")

    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as server:
            server.ehlo()
            server.starttls(context=ssl.create_default_context())
            server.ehlo()
            server.login(user, password)
            server.send_message(message, from_addr=user, to_addrs=recipients)
    except (OSError, smtplib.SMTPException):
        # SMTP例外には宛先などが含まれる場合があるため、Secretsをログへ連鎖表示しない。
        raise RuntimeError("Gmail SMTP送信に失敗しました") from None
    return delivery_key


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="府中市本町（A2地区）ごみ通知")
    result.add_argument("--notice", choices=("today", "tomorrow"), required=True)
    result.add_argument("--service-date", help="対象日 (YYYY-MM-DD)。省略時はJST基準")
    result.add_argument("--send", action="store_true", help="Gmail SMTPで実送信")
    result.add_argument("--scheduled", action="store_true", help="cronの予定時刻から対象日を復元")
    result.add_argument("--output-dir", default="preview", help="プレビュー出力先")
    return result


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        service_date = target_date(args.notice, args.service_date, scheduled=args.scheduled)
    except ValueError:
        print("service-date は YYYY-MM-DD の実在日を指定してください。", file=sys.stderr)
        return 2

    items = items_for(service_date)
    if items is None:
        print(
            f"{service_date.isoformat()} は検証済み期間外です "
            f"({VALID_FROM.isoformat()}〜{VALID_TO.isoformat()})。推測せず停止します。",
            file=sys.stderr,
        )
        return 3
    today = datetime.now(JST).date()
    display_notice = "today" if service_date == today else args.notice
    if not items:
        output = Path(args.output_dir)
        output.mkdir(parents=True, exist_ok=True)
        subject, text, html = build_no_collection_message(service_date, display_notice)
        (output / "message.txt").write_text(f"件名: {subject}\n\n{text}", encoding="utf-8")
        (output / "message.html").write_text(html, encoding="utf-8")
        (output / "delivery.json").write_text(
            json.dumps({"service_date": service_date.isoformat(), "status": "no_collection"}, ensure_ascii=False)
            + "\n",
            encoding="utf-8",
        )
        print(f"{service_date.isoformat()}: 公式カレンダー上の収集なし。送信しません。")
        return 0

    if args.send:
        expected = target_date(args.notice, None, scheduled=args.scheduled)
        if service_date != expected:
            print(
                f"実送信の対象日がJST基準と一致しません "
                f"(指定={service_date.isoformat()}, 許可={expected.isoformat()})。"
                "古い通知・先の日付は送信しません。",
                file=sys.stderr,
            )
            return 4

    subject, text, html = build_message(service_date, items, display_notice)
    recipients = parse_recipients(os.environ.get("GMAIL_TO")) if args.send else []
    key = make_delivery_key(service_date, args.notice, recipients)
    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    (output / "message.html").write_text(html, encoding="utf-8")
    (output / "message.txt").write_text(f"件名: {subject}\n\n{text}", encoding="utf-8")
    (output / "delivery.json").write_text(
        json.dumps(
            {
                "service_date": service_date.isoformat(),
                "notice": args.notice,
                "delivery_key": key,
                "status": "preview",
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    if not args.send:
        print(f"[DRY-RUN] {subject}")
        print(f"プレビュー: {output / 'message.html'}")
        return 0

    message_id = send_gmail(subject, text, html, key)
    (output / "delivery.json").write_text(
        json.dumps(
            {
                "service_date": service_date.isoformat(),
                "notice": args.notice,
                "delivery_key": key,
                "status": "sent",
                "message_id": message_id,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"送信完了: service_date={service_date.isoformat()} message_id={message_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

