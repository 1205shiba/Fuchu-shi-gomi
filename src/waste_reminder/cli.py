"""通知のプレビューと送信を行うコマンド。"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .calendar import VALID_FROM, VALID_TO, items_for
from .message import build_message

JST = ZoneInfo("Asia/Tokyo")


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


def send_resend(subject: str, text: str, html: str, idempotency_key: str) -> str:
    required = ("RESEND_API_KEY", "MAIL_FROM", "MAIL_TO")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError(f"必要な環境変数がありません: {', '.join(missing)}")
    recipients = [value.strip() for value in os.environ["MAIL_TO"].split(",") if value.strip()]
    payload = json.dumps(
        {
            "from": os.environ["MAIL_FROM"],
            "to": recipients,
            "subject": subject,
            "text": text,
            "html": html,
        },
        ensure_ascii=False,
    ).encode()
    request = urllib.request.Request(
        "https://api.resend.com/emails",
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {os.environ['RESEND_API_KEY']}",
            "Content-Type": "application/json",
            "Idempotency-Key": idempotency_key,
            "User-Agent": "fuchu-a2-waste-reminder/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"メールAPIエラー ({error.code})") from error
    return str(result["id"])


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="府中市本町（A2地区）ごみ通知")
    result.add_argument("--notice", choices=("today", "tomorrow"), required=True)
    result.add_argument("--service-date", help="対象日 (YYYY-MM-DD)。省略時はJST基準")
    result.add_argument("--send", action="store_true", help="Resend APIで実送信")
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
    if not items:
        output = Path(args.output_dir)
        output.mkdir(parents=True, exist_ok=True)
        message = f"{service_date.isoformat()}: 公式カレンダー上の収集はありません。"
        (output / "message.txt").write_text(message + "\n", encoding="utf-8")
        (output / "message.html").write_text(
            f"<!doctype html><html lang=\"ja\"><meta charset=\"utf-8\"><p>{message}</p></html>\n",
            encoding="utf-8",
        )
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

    today = datetime.now(JST).date()
    display_notice = "today" if service_date == today else args.notice
    subject, text, html = build_message(service_date, items, display_notice)
    key = f"fuchu-a2-{service_date.isoformat()}-{args.notice}-r8-v1"
    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    (output / "message.html").write_text(html, encoding="utf-8")
    (output / "message.txt").write_text(f"件名: {subject}\n\n{text}", encoding="utf-8")
    (output / "delivery.json").write_text(
        json.dumps(
            {
                "service_date": service_date.isoformat(),
                "notice": args.notice,
                "idempotency_key": key,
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

    message_id = send_resend(subject, text, html, key)
    (output / "delivery.json").write_text(
        json.dumps(
            {
                "service_date": service_date.isoformat(),
                "notice": args.notice,
                "idempotency_key": key,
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

