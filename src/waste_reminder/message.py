"""通知メールの件名、HTML、プレーンテキストを生成する。"""

from __future__ import annotations

from datetime import date
from html import escape

from .calendar import CALENDAR_URL, ITEM_DETAILS

WEEKDAYS = "月火水木金土日"
CALENDAR_PAGE_URL = (
    "https://www.city.fuchu.tokyo.jp/kurashi/gomirisaikuru/"
    "bunbetu_calendar/gomicalendar/gomicalender.html"
)
CC_BY_URL = "https://creativecommons.org/licenses/by/4.0/deed.ja"
ITEM_BADGES = {
    "燃やすごみ": ("燃", "#dcfce7", "#166534"),
    "燃やさないごみ": ("不燃", "#ffedd5", "#9a3412"),
    "容器包装プラスチック": ("プラ", "#fce7f3", "#9d174d"),
    "紙パック": ("紙", "#fef3c7", "#92400e"),
    "古布・古着": ("布", "#ede9fe", "#5b21b6"),
    "段ボール": ("段", "#fef3c7", "#92400e"),
    "新聞": ("新聞", "#e5e7eb", "#374151"),
    "雑誌・雑がみ": ("雑紙", "#e5e7eb", "#374151"),
    "びん": ("びん", "#dbeafe", "#1e40af"),
    "かん": ("かん", "#e0f2fe", "#075985"),
    "ペットボトル": ("PET", "#dbeafe", "#1e40af"),
    "有害ごみ": ("有害", "#fee2e2", "#991b1b"),
    "スプレー缶・ライター": ("危険", "#fee2e2", "#991b1b"),
    "リチウムイオン電池": ("Li", "#fee2e2", "#991b1b"),
    "家庭廃食用油": ("油", "#fef3c7", "#92400e"),
}


def build_message(service_date: date, items: tuple[str, ...], notice: str) -> tuple[str, str, str]:
    label = "明日" if notice == "tomorrow" else "今日"
    weekday = WEEKDAYS[service_date.weekday()]
    date_label = f"{service_date.month}月{service_date.day}日（{weekday}）"
    compact_date = f"{service_date.month}/{service_date.day}({weekday})"
    primary = items[0]
    secondary = items[1:]
    primary_badge, primary_badge_bg, primary_badge_color = ITEM_BADGES[primary]
    oil_only = items == ("家庭廃食用油",)
    deadline_short = "持込9〜11時" if oil_only else "朝8時まで"
    additional_subject = f"｜＋{'／'.join(secondary)}" if secondary else ""
    subject = f"{primary}｜{label} {compact_date} {deadline_short}{additional_subject}｜本町A2"
    normal_deadline = "全品目を朝8時までに" if secondary else "朝8時までに"
    deadline_text = (
        "【9時〜11時に各文化センターへ持参してください】"
        if oil_only
        else f"【{normal_deadline}出してください】\n戸建て：敷地内の道路ぎわ\n集合住宅：敷地内の指定集積場所"
    )
    deadline_html = (
        '<strong style="font-size:22px;color:#b91c1c">9時〜11時</strong><br>'
        '<span style="font-size:14px">各文化センターへの持込み（拠点回収）です</span>'
        if oil_only
        else f'<strong style="font-size:22px;color:#b91c1c">{normal_deadline}</strong><br>'
        '<span style="font-size:14px">戸建ては敷地内の道路ぎわ／集合住宅は指定集積場所</span>'
    )

    details_text = (
        "\n\nすべての収集品目と出し方\n"
        + "\n".join(
            f"{index}. {item}\n   {ITEM_DETAILS[item]}"
            for index, item in enumerate(items, start=1)
        )
        if secondary
        else ""
    )
    secondary_text = f"あわせて：{'／'.join(secondary)}" if secondary else ""
    text = f"""府中市本町（A2地区）ごみ収集

■ {primary}
{secondary_text}

{label}　{date_label}
{deadline_text}

まず確認する出し方
{primary}：{ITEM_DETAILS[primary]}
{details_text}

収集品目：{"／".join(items)}

雨天でも通常収集します（古布・古着は雨天時に出さないでください）。
公式カレンダー：{CALENDAR_URL}
日程・品目データ出典：府中市（CC BY 4.0：{CC_BY_URL}）

この通知は府中市公式カレンダーの実日付に基づきます。
"""

    secondary_html = (
        f"""<div style="margin-top:14px;padding:14px;border:1px solid #86efac;border-radius:10px;background:#f0fdf4">
        <div style="font-size:13px;font-weight:700;color:#14532d">あわせて収集</div>
        <div style="margin-top:4px;font-size:18px;font-weight:700;line-height:1.5;color:#14532d">{escape("／".join(secondary))}</div>
        </div>"""
        if secondary
        else ""
    )
    cards = "".join(
        f"""<tr><td style="padding:14px 0;border-bottom:1px solid #d1d5db">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0"><tr>
        <td width="48" valign="top" style="width:48px;padding:0">
        <div aria-hidden="true" style="width:44px;height:40px;border:2px solid {ITEM_BADGES[item][2]};border-radius:9px;background:{ITEM_BADGES[item][1]};text-align:center;font-size:14px;font-weight:800;line-height:40px;color:{ITEM_BADGES[item][2]}">{escape(ITEM_BADGES[item][0])}</div>
        </td>
        <td valign="top" style="padding-left:10px">
        <strong style="display:block;color:#14532d;font-size:17px;line-height:1.5">{index}. {escape(item)}</strong>
        <span style="display:block;margin-top:3px;color:#374151;font-size:15px;line-height:1.7">{escape(ITEM_DETAILS[item])}</span>
        </td></tr></table>
        </td></tr>"""
        for index, item in enumerate(items, start=1)
    )
    cards_section = (
        f"""<h2 style="margin:24px 0 0;font-size:19px;line-height:1.5;color:#111827">すべての収集品目と出し方</h2>
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0">{cards}</table>"""
        if secondary
        else ""
    )
    html = f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(subject)}</title></head>
<body style="margin:0;background:#f3f4f6;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans JP',sans-serif;color:#111827">
<div aria-hidden="true" style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent">
{escape(primary)}を{deadline_short}に。{label} {date_label}、府中市本町A2地区。
</div>
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f3f4f6">
<tr><td align="center" style="padding:16px 8px">
<table role="presentation" width="620" cellspacing="0" cellpadding="0" style="width:100%;max-width:620px;background:#ffffff;border:1px solid #d1d5db;border-radius:14px;overflow:hidden">
<tr><td style="padding:16px 20px;background:#14532d;color:#ffffff">
<div style="font-size:13px;font-weight:700;letter-spacing:.04em">府中市本町 A2地区</div>
<div style="margin-top:4px;font-size:20px;font-weight:700;line-height:1.4">{label}　{date_label}</div>
</td></tr>
<tr><td style="padding:18px">
<div role="group" aria-label="収集品目" style="padding:18px;border:2px solid #15803d;border-radius:12px;background:#f0fdf4">
<div style="font-size:13px;font-weight:700;color:#166534">最初に確認する収集品目</div>
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin-top:7px">
<tr>
<td aria-hidden="true" width="58" valign="middle" style="width:58px;min-width:58px;height:54px;border:2px solid {primary_badge_color};border-radius:12px;background:{primary_badge_bg};text-align:center;white-space:nowrap;font-size:17px;font-weight:800;line-height:54px;color:{primary_badge_color}">{escape(primary_badge)}</td>
<td valign="middle" style="padding-left:10px"><h1 style="margin:0;font-size:23px;line-height:1.35;color:#052e16;word-break:keep-all">{escape(primary)}</h1></td>
</tr></table>
</div>
<div style="margin-top:14px;padding:14px;border:2px solid #b91c1c;border-radius:10px;background:#fef2f2;text-align:center">
{deadline_html}
</div>
<div style="margin-top:14px;padding:14px;border-left:5px solid #15803d;background:#f9fafb">
<div style="font-size:13px;font-weight:700;color:#4b5563">まず確認する出し方</div>
<div style="margin-top:3px;font-size:17px;font-weight:700;line-height:1.5;color:#14532d">{escape(primary)}</div>
<div style="margin-top:4px;font-size:15px;line-height:1.7;color:#1f2937">{escape(ITEM_DETAILS[primary])}</div>
</div>
{secondary_html}
{cards_section}
<p style="margin:20px 0 0;padding:12px;background:#fffbeb;border-radius:8px;font-size:14px;line-height:1.6">
雨天でも通常収集します。<strong>古布・古着は雨天時に出さないでください。</strong></p>
<p style="margin:20px 0 0"><a href="{CALENDAR_URL}" style="color:#166534;font-weight:700">府中市公式A2カレンダーを確認</a></p>
</td></tr>
<tr><td style="padding:16px 22px;background:#f9fafb;color:#4b5563;font-size:13px;line-height:1.6">
府中市公式カレンダーの実日付に基づく非公式リマインダーです。祝日もカレンダー掲載どおり通知します。<br>
日程・品目データ出典：<a href="{CALENDAR_PAGE_URL}" style="color:#4b5563">府中市</a>
（<a href="{CC_BY_URL}" style="color:#4b5563">CC BY 4.0</a>）。図形マーカーは本通知独自の表示です。
</td></tr></table></td></tr></table></body></html>"""
    return subject, text, html


def build_no_collection_message(service_date: date, notice: str) -> tuple[str, str, str]:
    """収集なしのpreviewを、通常通知と見間違えない形式で生成する。"""
    label = "明日" if notice == "tomorrow" else "今日"
    weekday = WEEKDAYS[service_date.weekday()]
    date_label = f"{service_date.month}月{service_date.day}日（{weekday}）"
    compact_date = f"{service_date.month}/{service_date.day}({weekday})"
    subject = f"収集なし｜{label} {compact_date}｜本町A2"
    text = f"""府中市本町（A2地区）ごみ収集

■ 収集なし
{label}　{date_label}

公式カレンダー上、この日の収集はありません。
このpreviewからメールは送信されません。

公式カレンダー：{CALENDAR_URL}
日程データ出典：府中市（CC BY 4.0：{CC_BY_URL}）
"""
    html = f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(subject)}</title></head>
<body style="margin:0;background:#f3f4f6;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans JP',sans-serif;color:#111827">
<div aria-hidden="true" style="display:none;max-height:0;overflow:hidden;opacity:0;color:transparent">
{label} {date_label}は収集なしです。
</div>
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f3f4f6">
<tr><td align="center" style="padding:16px 8px">
<table role="presentation" width="620" cellspacing="0" cellpadding="0" style="width:100%;max-width:620px;background:#ffffff;border:1px solid #d1d5db;border-radius:14px;overflow:hidden">
<tr><td style="padding:16px 20px;background:#374151;color:#ffffff">
<div style="font-size:13px;font-weight:700">府中市本町 A2地区</div>
<div style="margin-top:4px;font-size:20px;font-weight:700">{label}　{date_label}</div>
</td></tr>
<tr><td style="padding:22px">
<h1 style="margin:0;padding:22px;border:2px solid #6b7280;border-radius:12px;background:#f9fafb;text-align:center;font-size:30px;line-height:1.4;color:#111827">収集なし</h1>
<p style="margin:18px 0 0;font-size:16px;line-height:1.7">公式カレンダー上、この日の収集はありません。このpreviewからメールは送信されません。</p>
<p style="margin:18px 0 0"><a href="{CALENDAR_URL}" style="color:#14532d;font-weight:700">府中市公式A2カレンダーを確認</a></p>
</td></tr>
<tr><td style="padding:16px 22px;background:#f9fafb;color:#4b5563;font-size:13px;line-height:1.6">
日程データ出典：<a href="{CALENDAR_PAGE_URL}" style="color:#4b5563">府中市</a>
（<a href="{CC_BY_URL}" style="color:#4b5563">CC BY 4.0</a>）。
</td></tr></table></td></tr></table></body></html>"""
    return subject, text, html

