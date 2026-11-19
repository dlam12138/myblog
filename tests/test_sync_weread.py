import importlib.util
import json
import tempfile
import unittest
from contextlib import redirect_stderr
from datetime import datetime, timedelta
from io import BytesIO, StringIO
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("sync_weread", Path(__file__).parents[1] / "scripts/sync_weread.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)
NOW = datetime(2026, 11, 6, 12, tzinfo=sync.SHANGHAI)


class WeReadExportTests(unittest.TestCase):
    def test_upgrade_notice_does_not_interrupt_a_successful_response(self):
        notice = {"message": "private upgrade metadata"}
        for payload in (
            {"upgrade_info": notice, "data": {"totalReadTime": 3600}},
            {"data": {"upgrade_info": notice, "totalReadTime": 3600}},
            {"upgrade_info": notice, "totalReadTime": 3600},
        ):
            with self.subTest(payload=payload), redirect_stderr(StringIO()) as stderr, patch.object(
                    sync, "urlopen", return_value=BytesIO(json.dumps(payload).encode())) as urlopen:
                result = sync.request_stats("fake-key", "weekly")
                self.assertEqual(result["totalReadTime"], 3600)
                urlopen.assert_called_once()
                self.assertIn("WeRead Skill update available", stderr.getvalue())
                self.assertNotIn("private upgrade metadata", stderr.getvalue())

    def test_upgrade_notice_does_not_override_a_real_api_error(self):
        for payload in (
            {"upgrade_info": {"available": True}, "errcode": 123, "data": {"totalReadTime": 3600}},
            {"data": {"upgrade_info": {"available": True}, "errcode": 123, "totalReadTime": 3600}},
        ):
            with self.subTest(payload=payload), patch.object(
                    sync, "urlopen", return_value=BytesIO(json.dumps(payload).encode())):
                with self.assertRaisesRegex(ValueError, "WeRead rejected the request"):
                    sync.request_stats("fake-key", "weekly")

    def data(self):
        return {"totalReadTime": 7200, "readDays": 2, "dayAverageReadTime": 1200,
                "readTimes": {str(int(NOW.timestamp())): 60}, "vid": "private-user",
                "api_key": "private-key", "notes": ["private-note"],
                "readLongest": [{"book": {"title": "书名", "author": "作者", "vid": "private"}, "readTime": 3600}]}

    def test_authoritative_seconds_and_daily_average(self):
        result = sync.normalize(self.data(), "monthly", NOW)
        self.assertEqual(result["total_seconds"], 7200)
        self.assertEqual(result["daily_average_seconds"], 1200)
        self.assertEqual(sum(x["seconds"] for x in result["trend"]), 60)

    def test_private_fields_are_not_exported(self):
        result = json.dumps(sync.normalize(self.data(), "monthly", NOW))
        self.assertNotIn("private", result)
        self.assertNotIn("api_key", result)

    def test_missing_optional_metric_is_not_zero(self):
        result = sync.normalize({"totalReadTime": 0}, "overall", NOW)
        self.assertIsNone(result["reading_days"])
        self.assertIsNone(result["daily_average_seconds"])

    def test_wrong_year_is_rejected(self):
        data = self.data()
        data["readTimes"] = {str(int(NOW.replace(year=2025).timestamp())): 10}
        with self.assertRaises(ValueError):
            sync.normalize(data, "annually", NOW)

    def test_invalid_durations_are_rejected(self):
        for bad in (None, -1, "7200", True, float("nan")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                sync.normalize({"totalReadTime": bad}, "overall", NOW)

    def test_partial_failure_preserves_existing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "weread.json"
            path.write_text('{"old":"keep me"}', encoding="utf-8")
            def fetch(key, mode):
                if mode == "annually":
                    raise ValueError("unavailable")
                return self.data()
            with self.assertRaises(ValueError):
                sync.synchronize(path, "not-a-real-key", fetch=fetch, now=NOW)
            self.assertEqual(path.read_text(), '{"old":"keep me"}')

    def test_unchanged_snapshot_does_not_create_another_deployment(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "weread.json"
            fetch = lambda key, mode: self.data()
            self.assertTrue(sync.synchronize(path, "not-a-real-key", fetch=fetch, now=NOW))
            before = path.read_bytes()
            self.assertFalse(sync.synchronize(path, "not-a-real-key", fetch=fetch, now=NOW.replace(hour=13)))
            self.assertEqual(path.read_bytes(), before)

    def test_calendar_uses_daily_values_and_does_not_count_future_days(self):
        stamp = str(int(NOW.replace(hour=0).timestamp()))
        result = sync.calendar_data("fake", {"totalReadTime": 3600, "dailyReadTimes": {stamp: 3600}}, NOW)
        values = {item["date"]: item["seconds"] for item in result["days"]}
        self.assertEqual(values["2026-11-06"], 3600)
        self.assertEqual(values["2026-11-05"], 0)
        self.assertIsNone(values["2026-11-07"])
        self.assertEqual(len(values), 365)

    def test_calendar_rejects_incomplete_daily_data(self):
        with self.assertRaises(ValueError):
            sync.calendar_data("fake", {"totalReadTime": 7200, "dailyReadTimes": {
                str(int(NOW.replace(hour=0).timestamp())): 3600}}, NOW)

    def test_calendar_falls_back_to_monthly_daily_buckets(self):
        calls = []
        def fetch(key, api, **params):
            calls.append(params)
            return {"totalReadTime": 60, "readTimes": {str(params["baseTime"]): 60}}
        result = sync.calendar_data("fake", {"totalReadTime": 660}, NOW, fetch)
        self.assertEqual(len(calls), 11)
        self.assertEqual(sum(item["seconds"] or 0 for item in result["days"]), 660)

    def test_calendar_ignores_future_zero_padding_in_full_year(self):
        start = NOW.replace(month=1, day=1, hour=0)
        buckets = {str(int((start + timedelta(days=i)).timestamp())): 0 for i in range(365)}
        buckets[str(int(NOW.replace(hour=0).timestamp()))] = 3600
        result = sync.calendar_data("fake", {"totalReadTime": 3600, "dailyReadTimes": buckets}, NOW)
        self.assertEqual(len(result["days"]), 365)
        self.assertEqual(sum(item["seconds"] or 0 for item in result["days"]), 3600)
        self.assertTrue(all(item["seconds"] is None for item in result["days"] if item["date"] > "2026-11-06"))

    def test_calendar_rejects_future_nonzero_time_and_out_of_year_padding(self):
        for day, seconds in [(NOW + timedelta(days=1), 60), (NOW.replace(year=2027), 0)]:
            with self.subTest(day=day):
                with self.assertRaises(sync.CalendarDataError):
                    sync.calendar_data("fake", {"totalReadTime": seconds, "dailyReadTimes": {
                        str(int(day.replace(hour=0).timestamp())): seconds}}, NOW)

    def test_calendar_monthly_fallback_ignores_future_zero_padding(self):
        def fetch(key, api, **params):
            buckets = {str(params["baseTime"]): 60}
            if datetime.fromtimestamp(params["baseTime"], sync.SHANGHAI).month == NOW.month:
                buckets[str(int((NOW + timedelta(days=1)).replace(hour=0).timestamp()))] = 0
            return {"totalReadTime": 60, "readTimes": buckets}
        result = sync.calendar_data("fake", {"totalReadTime": 660}, NOW, fetch)
        self.assertEqual(sum(item["seconds"] or 0 for item in result["days"]), 660)

    def test_invalid_future_calendar_preserves_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "weread.json"
            before = b'{"old":"keep me"}'
            path.write_bytes(before)
            def fetch(key, mode):
                return {**self.data(), "dailyReadTimes": {
                    str(int((NOW + timedelta(days=1)).replace(hour=0).timestamp())): 7200}}
            with self.assertRaises(sync.CalendarDataError):
                sync.synchronize(path, "fake", fetch=fetch, now=NOW, fetch_api=lambda *args, **kwargs: {})
            self.assertEqual(path.read_bytes(), before)

    def test_notebook_pagination_and_correct_highlight_thought_counts(self):
        calls = []
        def fetch(key, api, **params):
            calls.append((api, params))
            if api == "/user/notebooks":
                first = "lastSort" not in params
                return {"hasMore": 1 if first else 0, "books": [{
                    "bookId": "1" if first else "2", "book": {"title": "书名"},
                    "noteCount": 2, "reviewCount": 1, "bookmarkCount": 5, "sort": 20 if first else 10}]}
            if api == "/book/bookmarklist":
                return {"updated": [{"markText": "原文", "type": 1, "createTime": int(NOW.timestamp())},
                                    {"markText": "书签不能当作划线", "type": 0}], "chapters": []}
            return {"hasMore": 0, "reviews": [{"review": {"content": "个人想法", "abstract": "相关原文"}}]}
        result = sync.notebook_data("fake", fetch, showcase_books=1)
        self.assertEqual(result["total_highlights"], 4)
        self.assertEqual(result["total_thoughts"], 2)
        self.assertEqual(result["total_bookmarks"], 10)
        self.assertEqual(len(result["entries"]), 2)
        self.assertEqual(result["showcase_book_ids"], ["1"])
        self.assertEqual(calls[1][1], {"count": 100, "lastSort": 20})
        self.assertEqual(result["entries"][0]["date"], "2026-11-06")

    def test_repeated_notebook_cursor_is_rejected(self):
        def fetch(key, api, **params):
            return {"hasMore": 1, "books": [{"bookId": "1", "sort": 20}]}
        with self.assertRaises(ValueError):
            sync.notebook_data("fake", fetch)

    def test_cover_links_only_allow_public_tencent_image_hosts(self):
        good = 'https://cdn.weread.qq.com/cover/book.jpg'
        self.assertEqual(sync.cover_url(good), good)
        for bad in ('http://cdn.weread.qq.com/a.jpg', 'https://127.0.0.1/key',
                    'https://untrusted.example/cover.jpg', 'https://user:invalid@cdn.weread.qq.com/a.jpg',
                    'https://cdn.weread.qq.com.untrusted.example/a.jpg'):
            with self.subTest(bad=bad):
                self.assertEqual(sync.cover_url(bad), '')


if __name__ == "__main__":
    unittest.main()
