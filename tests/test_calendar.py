import unittest
from datetime import date

from waste_reminder.calendar import (
    EVENTS,
    OFFICIAL_EVENT_DIGEST,
    VALID_FROM,
    VALID_TO,
    event_digest,
    items_for,
)


class CalendarTest(unittest.TestCase):
    def test_calendar_boundaries_and_no_guessing(self):
        self.assertIsNone(items_for(date(2026, 3, 31)))
        self.assertIsNone(items_for(date(2027, 4, 1)))
        self.assertEqual(min(EVENTS), VALID_FROM)
        self.assertEqual(max(EVENTS), VALID_TO)
        self.assertEqual(len(EVENTS), 271)
        self.assertEqual(event_digest(), OFFICIAL_EVENT_DIGEST)

    def test_holiday_events_are_not_removed(self):
        self.assertEqual(items_for(date(2027, 1, 11)), ("容器包装プラスチック",))
        self.assertEqual(items_for(date(2027, 2, 11)), ("ペットボトル",))

    def test_year_end_new_year_exceptions(self):
        self.assertIn("段ボール", items_for(date(2026, 12, 30)))
        self.assertEqual(items_for(date(2026, 12, 31)), ())
        self.assertEqual(items_for(date(2027, 1, 1)), ())
        self.assertEqual(items_for(date(2027, 1, 3)), ())
        self.assertEqual(items_for(date(2027, 1, 4)), ("容器包装プラスチック",))

    def test_multi_item_dates_match_official_calendar(self):
        self.assertEqual(
            items_for(date(2026, 4, 7)),
            ("燃やすごみ", "びん", "スプレー缶・ライター", "リチウムイオン電池"),
        )
        self.assertEqual(
            items_for(date(2026, 4, 8)),
            ("段ボール", "新聞", "古布・古着", "紙パック"),
        )
        self.assertEqual(items_for(date(2026, 7, 23)), ("燃やさないごみ",))
        self.assertEqual(items_for(date(2026, 12, 20)), ("家庭廃食用油",))


if __name__ == "__main__":
    unittest.main()

