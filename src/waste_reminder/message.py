"""通知メールの件名、HTML、プレーンテキストを生成する。"""

from __future__ import annotations

from datetime import date
from html import escape

from .calendar import CALENDAR_URL, ITEM_DETAILS

WEEKDAYS = "月火水木金土日"


def build_message(service_date: date, items: tuple[str, ...], notice: str) -> tuple[str, str, str]:
    label = "明日" if notice == "tomorrow" else "今日"
    date_label = f"{service_date.month}月{service_date.day}日（{WEEKDAYS[service_date.weekday()]}）"
    item_label = "・".join(items)
    subject = f"【府中市本町 A2】{label}{date_label}のごみ：{item_label}"
    oil_only = items == ("家庭廃食用油",)
    deadline_text = (
        "【9時〜11時に各文化センターへ持参してください】"
        if oil_only
        else "【朝8時までに出してください】\n戸建て：敷地内の道路ぎわ\n集合住宅：敷地内の指定集積場所"
    )
    deadline_html = (
        '<strong style="font-size:22px;color:#b91c1c">9時〜11時</strong><br>'
        '<span style="font-size:14px">各文化センターへの持込み（拠点回収）です</span>'
        if oil_only
        else '<strong style="font-size:22px;color:#b91c1c">朝8時までに</strong><br>'
        '<span style="font-size:14px">戸建ては敷地内の道路ぎわ／集合住宅は指定集積場所</span>'
    )

    details_text = "\n".join(f"・{item}：{ITEM_DETAILS[item]}" for item in items)
    text = f"""府中市本町（A2地区）のごみ収集案内

{label} {date_label}
品目：{item_label}

{deadline_text}

出し方
{details_text}

雨天でも通常収集します（古布・古着は雨天時に出さないでください）。
公式カレンダー：{CALENDAR_URL}

この通知は府中市公式カレンダーの実日付に基づきます。
"""

    cards = "".join(
        f"""<tr><td style="padding:12px 0;border-bottom:1px solid #e5e7eb">
        <strong style="color:#166534">{escape(item)}</strong><br>
        <span style="color:#374151;font-size:14px;line-height:1.6">{escape(ITEM_DETAILS[item])}</span>
        </td></tr>"""
        for item in items
    )
    html = f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(subject)}</title></head>
<body style="margin:0;background:#f3f4f6;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans JP',sans-serif;color:#111827">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f3f4f6">
<tr><td align="center" style="padding:20px 10px">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:620px;background:#fff;border-radius:14px;overflow:hidden">
<tr><td style="padding:24px;background:#166534;color:#fff">
<div style="font-size:14px">府中市本町（A2地区）</div>
<h1 style="margin:6px 0 0;font-size:24px;line-height:1.4">{label} {date_label}</h1>
</td></tr>
<tr><td style="padding:22px">
<div style="padding:16px;border:2px solid #dc2626;border-radius:10px;background:#fef2f2;text-align:center">
{deadline_html}
</div>
<h2 style="margin:24px 0 4px;font-size:18px">収集品目</h2>
<div style="font-size:21px;font-weight:700;color:#166534;line-height:1.5">{escape(item_label)}</div>
<h2 style="margin:24px 0 0;font-size:18px">出し方</h2>
<table role="presentation" width="100%" cellspacing="0" cellpadding="0">{cards}</table>
<p style="margin:20px 0 0;padding:12px;background:#fffbeb;border-radius:8px;font-size:14px;line-height:1.6">
雨天でも通常収集します。<strong>古布・古着は雨天時に出さないでください。</strong></p>
<p style="margin:20px 0 0"><a href="{CALENDAR_URL}" style="color:#166534;font-weight:700">府中市公式A2カレンダーを確認</a></p>
</td></tr>
<tr><td style="padding:16px 22px;background:#f9fafb;color:#6b7280;font-size:12px;line-height:1.6">
府中市公式カレンダーの実日付に基づく非公式リマインダーです。祝日もカレンダー掲載どおり通知します。
</td></tr></table></td></tr></table></body></html>"""
    return subject, text, html

