"""府中市公式 A2 カレンダー（令和8年度）の実日付データ。"""

from __future__ import annotations

import hashlib
from datetime import date, timedelta

CALENDAR_URL = (
    "https://www.city.fuchu.tokyo.jp/kurashi/gomirisaikuru/"
    "bunbetu_calendar/gomicalendar/gomicalender.files/R8_A2.pdf"
)
VALID_FROM = date(2026, 4, 1)
VALID_TO = date(2027, 3, 31)
OFFICIAL_EVENT_DIGEST = "0a082af91241356caaec899e211052bf643ac4629e520f612e2f97d996c2c8f2"

ITEM_DETAILS = {
    "燃やすごみ": "緑色の指定有料袋。生ごみは水を切り、袋の口をしっかり縛る。",
    "燃やさないごみ": "オレンジ色の指定有料袋。電池を外し、刃物・割れ物は厚紙で包んで表示する。",
    "容器包装プラスチック": "ピンク色の指定有料袋へ。軽く洗い、汚れが落ちないものは燃やすごみへ。",
    "紙パック": "すすいで切り開き、乾かして、ひもで十字に縛る。",
    "古布・古着": "洗濯後、透明・半透明の45L以下の袋に入れて十字に縛り「古布」と表示。雨天時は出さない。",
    "段ボール": "種類別に、ひもで十字に縛る。汚れたものは燃やすごみへ。",
    "新聞": "新聞だけをまとめ、ひもで十字に縛る。",
    "雑誌・雑がみ": "雑誌はひもで十字に縛る。雑がみは紙袋に入れて十字縛りも可。",
    "びん": "ふたを外してすすぎ、かご等へ。割れたものや汚れが落ちないものは燃やさないごみへ。",
    "かん": "すすぎ、つぶさず、かご等へ。",
    "ペットボトル": "ふた・ラベルを外し、すすいでつぶし、かご等へ。",
    "有害ごみ": "かごまたは透明・半透明袋へ。電池の端子は絶縁する。",
    "スプレー缶・ライター": "中身を使い切り、穴を開けず、かごまたは透明・半透明袋へ。",
    "リチウムイオン電池": "端子を絶縁し、かごまたは透明・半透明袋へ。",
    "家庭廃食用油": "9時〜11時に各文化センターへ持参（拠点回収）。",
}


def _dates(start: date, end: date, weekdays: set[int]) -> list[date]:
    result: list[date] = []
    current = start
    while current <= end:
        if current.weekday() in weekdays:
            result.append(current)
        current += timedelta(days=1)
    return result


def build_events() -> dict[date, tuple[str, ...]]:
    """PDFを目視転記した周期と例外から、年度内の実日付イベントを返す。"""
    events: dict[date, list[str]] = {}

    def add(day: date, *items: str) -> None:
        events.setdefault(day, []).extend(items)

    for day in _dates(VALID_FROM, VALID_TO, {0}):
        add(day, "容器包装プラスチック")
    for day in _dates(VALID_FROM, VALID_TO, {1, 4}):
        if day != date(2027, 1, 1):
            add(day, "燃やすごみ")

    # 火曜の資源物は 2026-04-07 を起点とする公式4週周期。
    tuesday_cycle = (
        ("びん", "スプレー缶・ライター", "リチウムイオン電池"),
        ("かん",),
        ("びん", "有害ごみ", "リチウムイオン電池"),
        ("かん",),
    )
    for index, day in enumerate(_dates(date(2026, 4, 7), VALID_TO, {1})):
        add(day, *tuesday_cycle[index % 4])

    # 水曜は紙パック・古布が毎週。その他は 2026-04-01 起点の公式4週周期。
    wednesday_cycle = (
        ("雑誌・雑がみ",),
        ("段ボール", "新聞"),
        ("段ボール",),
        ("段ボール",),
    )
    for index, day in enumerate(_dates(VALID_FROM, VALID_TO, {2})):
        add(day, *wednesday_cycle[index % 4], "古布・古着", "紙パック")

    # 木曜。7〜9月はペットボトル3回/4週、それ以外は不燃と交互。
    for day in _dates(date(2026, 4, 2), date(2026, 6, 25), {3}):
        add(day, "燃やさないごみ" if ((day - date(2026, 4, 2)).days // 7) % 2 == 0 else "ペットボトル")
    summer_cycle = ("ペットボトル", "ペットボトル", "ペットボトル", "燃やさないごみ")
    for index, day in enumerate(_dates(date(2026, 7, 2), date(2026, 9, 24), {3})):
        add(day, summer_cycle[index % 4])
    for day in _dates(date(2026, 10, 1), VALID_TO, {3}):
        if day != date(2026, 12, 31):
            add(day, "燃やさないごみ" if ((day - date(2026, 10, 1)).days // 7) % 2 == 0 else "ペットボトル")

    oil_days = (
        "2026-04-26", "2026-05-24", "2026-06-28", "2026-07-26",
        "2026-08-23", "2026-09-27", "2026-10-25", "2026-11-22",
        "2026-12-20", "2027-01-24", "2027-02-28", "2027-03-28",
    )
    for value in oil_days:
        add(date.fromisoformat(value), "家庭廃食用油")

    return {day: tuple(items) for day, items in sorted(events.items())}


EVENTS = build_events()


def event_digest() -> str:
    snapshot = "\n".join(
        f"{day.isoformat()}|{'|'.join(items)}" for day, items in EVENTS.items()
    )
    return hashlib.sha256(snapshot.encode()).hexdigest()


def items_for(day: date) -> tuple[str, ...] | None:
    if not VALID_FROM <= day <= VALID_TO:
        return None
    return EVENTS.get(day, ())

