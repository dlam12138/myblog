import contextlib
from io import BytesIO, StringIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, call, patch
from urllib.error import HTTPError, URLError
import xml.etree.ElementTree as ET

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import sync_douban as sync


def movie(number="1", **fields):
    return {"id": f"douban:movie:{number}", "source": "douban", "type": "movie",
            "title": "电影", "url": f"https://movie.douban.com/subject/{number}/", **fields}


def feed(items):
    root = ET.Element("rss")
    channel = ET.SubElement(root, "channel")
    for values in items:
        item = ET.SubElement(channel, "item")
        for key, value in values.items():
            ET.SubElement(item, key).text = value
    return ET.tostring(root, encoding="utf-8")


class DoubanSyncTests(unittest.TestCase):
    def test_transient_download_failure_retries_and_recovers(self):
        failures = [TimeoutError("read timed out"), URLError("connection timed out"),
                    ConnectionResetError("connection reset"),
                    HTTPError("https://www.douban.com/", 503, "Service Unavailable", {}, None)]
        for failure in failures:
            with self.subTest(failure=failure), \
                    patch.object(sync, "urlopen", side_effect=[failure, BytesIO(b"response")]) as urlopen, \
                    patch.object(sync.time, "sleep") as sleep:
                self.assertEqual(sync.fetch("https://www.douban.com/"), b"response")
                self.assertEqual(urlopen.call_count, 2)
                sleep.assert_called_once_with(2)

    def test_read_timeout_retries_the_response_and_closes_the_failed_connection(self):
        failed_response = MagicMock()
        failed_response.__enter__.return_value.read.side_effect = TimeoutError("read timed out")
        with patch.object(sync, "urlopen", side_effect=[failed_response, BytesIO(b"complete response")]), \
                patch.object(sync.time, "sleep"):
            self.assertEqual(sync.fetch("https://www.douban.com/"), b"complete response")
        failed_response.__exit__.assert_called_once()

    def test_download_retries_are_bounded_and_can_be_disabled_for_cover_fallbacks(self):
        for attempts in (1, 3):
            with self.subTest(attempts=attempts), \
                    patch.object(sync, "urlopen", side_effect=URLError("offline")) as urlopen, \
                    patch.object(sync.time, "sleep") as sleep:
                with self.assertRaises(URLError):
                    sync.fetch("https://www.douban.com/", attempts=attempts)
                self.assertEqual(urlopen.call_count, attempts)
                self.assertEqual(sleep.call_args_list, [] if attempts == 1 else [call(2), call(4)])

    def test_access_restrictions_and_rate_limits_are_not_retried(self):
        for status in (403, 404, 429):
            with self.subTest(status=status), \
                    patch.object(sync, "urlopen", side_effect=HTTPError(
                        "https://www.douban.com/", status, "Unavailable", {}, None)) as urlopen, \
                    patch.object(sync.time, "sleep") as sleep:
                with self.assertRaises(HTTPError):
                    sync.fetch("https://www.douban.com/")
                urlopen.assert_called_once()
                sleep.assert_not_called()

    def test_oversized_download_is_not_retried(self):
        with patch.object(sync, "urlopen", return_value=BytesIO(b"oversized")) as urlopen, \
                patch.object(sync.time, "sleep") as sleep:
            with self.assertRaisesRegex(ValueError, "download limit"):
                sync.fetch("https://www.douban.com/", limit=3)
            urlopen.assert_called_once()
            sleep.assert_not_called()

    def test_rss_statuses_personal_rating_comment_and_local_day(self):
        data = feed([
            {"title": "看过看不见的客人", "link": "https://movie.douban.com/subject/1/",
             "pubDate": "Sun, 25 Oct 2026 23:22:50 GMT",
             "description": '<p>推荐: 推荐</p><p>备注: 一段 &amp; 短评</p><img src="https://img3.doubanio.com/a.jpg">'},
            {"title": "读过一本书", "link": "https://book.douban.com/subject/2/"},
            {"title": "想看一部电影", "link": "https://movie.douban.com/subject/3/"},
            {"title": "在读另一部书", "link": "https://book.douban.com/subject/4/"},
            {"title": "未知状态", "link": "https://movie.douban.com/subject/5/"},
        ])
        records, removed = sync.parse_feed(data)
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0]["title"], "看不见的客人")
        self.assertEqual(records[0]["date"], "2026-10-26")
        self.assertEqual(records[0]["rating"], 4)
        self.assertEqual(records[0]["comment"], "一段 & 短评")
        self.assertEqual(records[1]["type"], "book")
        self.assertEqual(removed, {"douban:movie:3", "douban:book:4"})

    def test_verification_and_incomplete_collection_are_not_empty_archives(self):
        for html in (b'<h1>Sign in</h1>', b'<span class="subject-num">1-15 / 150</span>'):
            with self.assertRaises(ValueError):
                sync.parse_collection(html, "movie")
        with self.assertRaises(ValueError):
            sync.parse_feed(b'<html><body>Verification required</body></html>')

    def test_collection_extracts_user_rating_and_preserves_chinese_title(self):
        html = '''<span class="subject-num">1-1 / 1</span><div class="grid-view"><div class="item">
          <div class="pic"><img src="https://img3.doubanio.com/a.jpg"></div>
          <li class="title"><a href="https://movie.douban.com/subject/1/"><em>电影 / Film</em></a></li>
          <span class="rating5-t"></span><span class="date">2026-10-25</span>
          <span class="comment">个人短评</span></div></div>'''.encode("utf-8")
        records, total = sync.parse_collection(html, "movie")
        self.assertEqual(total, 1)
        self.assertEqual(records[0]["title"], "电影")
        self.assertEqual(records[0]["rating"], 5)
        self.assertEqual(records[0]["comment"], "个人短评")

    def test_incremental_feed_does_not_erase_older_history_or_manual_entries(self):
        manual = {"type": "book", "title": "手动记录"}
        records = sync.merge_records([movie("1"), movie("2"), manual], [movie("1", rating=3)], set(), {})
        self.assertEqual(len(records), 3)
        self.assertIn(manual, records)
        self.assertEqual(sum(record.get("id") == "douban:movie:1" for record in records), 1)

    def test_hidden_item_does_not_shift_pagination_or_delete_history(self):
        def page(start, end, numbers):
            items = ''.join(f'<div class="item"><div class="title"><a href="https://movie.douban.com/subject/{n}/"><em>Film {n}</em></a></div></div>' for n in numbers)
            return f'<span class="subject-num">{start}-{end} / 5</span><div class="grid-view">{items}</div>'.encode()
        pages = [page(1, 3, [1, 3]), page(4, 5, [4, 5])]
        with patch.object(sync, "fetch", side_effect=pages) as fetch, patch.object(sync.time, "sleep"):
            records, complete, total = sync.load_collection("123", "movie", 0, True)
        self.assertIn("start=3&", fetch.call_args_list[1].args[0])
        self.assertEqual(len(records), 4)
        self.assertEqual(total, 5)
        self.assertFalse(complete)
        self.assertEqual(len(sync.merge_records([movie("2")], records, set(), {})), 5)

    def test_only_complete_snapshot_can_remove_missing_history(self):
        records = sync.merge_records([movie("1"), movie("2")], [movie("1")], set(),
                                     {"movie": {"douban:movie:1"}})
        self.assertEqual([record["id"] for record in records], ["douban:movie:1"])

    def test_changed_status_and_cleared_rating_are_respected(self):
        old = movie("1", rating=5, comment="旧短评", cover_url="url", cover="/local.jpg")
        records = sync.merge_records([old, movie("2")], [movie("1", cover_url="url")], {"douban:movie:2"}, {})
        self.assertEqual(len(records), 1)
        self.assertNotIn("rating", records[0])
        self.assertNotIn("comment", records[0])
        self.assertEqual(records[0]["cover"], "/local.jpg")

    def test_total_network_failure_leaves_archive_byte_for_byte_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "records.yaml"
            path.write_text(yaml.safe_dump({"douban_user_id": "123", "entries": [movie()]}), encoding="utf-8")
            original = path.read_bytes()
            with patch.object(sync, "urlopen", side_effect=URLError("offline")) as urlopen, \
                    patch.object(sync.time, "sleep"), patch.object(sync, "cache_covers") as cache_covers:
                with self.assertRaises(RuntimeError):
                    sync.synchronize(path, False, 0)
                self.assertEqual(urlopen.call_count, 9)  # Three attempts for each public source.
                cache_covers.assert_not_called()
            self.assertEqual(path.read_bytes(), original)

    def test_cover_cache_uses_medium_image_and_reuses_it(self):
        record = movie(cover_url="https://img9.doubanio.com/view/photo/s_ratio_poster/public/p123.jpg")
        image = b"\xff\xd8\xff\xe0image"
        with tempfile.TemporaryDirectory() as directory, patch.object(sync, "ROOT", Path(directory)), \
                patch.object(sync, "fetch", return_value=image) as fetch, patch.object(sync.time, "sleep"):
            self.assertEqual(sync.cache_covers([record], 10), 1)
            self.assertIn("img3.doubanio.com/view/photo/m_ratio_poster/", fetch.call_args.args[0])
            self.assertEqual((Path(directory) / 'static' / record['cover'].lstrip('/')).read_bytes(), image)
            self.assertEqual(sync.cache_covers([record], 10), 0)
            self.assertEqual(fetch.call_count, 1)
            merged = sync.merge_records([record], [movie(cover_url=record['cover_url'])], set(), {})
            self.assertEqual(merged[0]['cover_version'], 2)

    def test_cover_challenge_is_not_saved_and_fallback_can_recover(self):
        record = movie(cover_url="https://img9.doubanio.com/view/photo/s_ratio_poster/public/p123.jpg")
        with tempfile.TemporaryDirectory() as directory, patch.object(sync, "ROOT", Path(directory)), \
                patch.object(sync, "fetch", side_effect=[b'<script>challenge</script>', b'\xff\xd8\xffimage']), \
                patch.object(sync.time, "sleep"):
            self.assertEqual(sync.cache_covers([record], 10), 1)
            self.assertEqual((Path(directory) / 'static' / record['cover'].lstrip('/')).read_bytes(), b'\xff\xd8\xffimage')
        old = movie(cover_url=record['cover_url'], cover='/images/records/saved.jpg')
        with tempfile.TemporaryDirectory() as directory, patch.object(sync, "ROOT", Path(directory)), \
                patch.object(sync, "fetch", return_value=b'<html>not an image</html>'), patch.object(sync.time, "sleep"):
            self.assertEqual(sync.cache_covers([old], 10), 0)
            self.assertEqual(old['cover'], '/images/records/saved.jpg')
            self.assertNotIn('cover_version', old)

    def test_no_change_does_not_rewrite_timestamp_or_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "records.yaml"
            data = {"douban_user_id": "123", "profile_url": "https://www.douban.com/people/123/",
                    "feed_url": "https://www.douban.com/feed/people/123/interests", "entries": [movie()],
                    "sync": {"history_complete": {"movie": True, "book": True}, "collection_totals": {"movie": 1, "book": 0}, "updated_at": "unchanged"}}
            path.write_text(yaml.safe_dump(data), encoding="utf-8")
            original = path.read_bytes()
            with patch.object(sync, "fetch", return_value=feed([])), \
                    patch.object(sync, "load_collection", side_effect=[([movie()], True, 1), ([], True, 0)]), \
                    patch.object(sync, "cache_covers", return_value=0):
                self.assertFalse(sync.synchronize(path, False, 0))
            self.assertEqual(path.read_bytes(), original)

    def test_all_sources_access_restricted_raises_access_restricted_error_and_preserves_archive(self):
        for statuses in ((403, 403, 403), (429, 403, 403)):
            with self.subTest(statuses=statuses), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "records.yaml"
                path.write_text(yaml.safe_dump({"douban_user_id": "123", "entries": [movie()]}), encoding="utf-8")
                original = path.read_bytes()
                errors = [HTTPError("https://www.douban.com/", code, "Forbidden", {}, None) for code in statuses]
                with patch.object(sync, "urlopen", side_effect=errors) as urlopen, \
                        patch.object(sync.time, "sleep") as sleep, patch.object(sync, "cache_covers") as cache_covers:
                    with self.assertRaises(sync.AccessRestrictedError) as cm:
                        sync.synchronize(path, False, 0)
                    self.assertIsInstance(cm.exception, RuntimeError)
                    self.assertEqual(urlopen.call_count, 3)
                    sleep.assert_not_called()
                    cache_covers.assert_not_called()
                self.assertEqual(path.read_bytes(), original)

    def test_mixed_access_restricted_and_network_error_raises_plain_runtime_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "records.yaml"
            path.write_text(yaml.safe_dump({"douban_user_id": "123", "entries": [movie()]}), encoding="utf-8")
            side_effects = [
                URLError("offline"),
                URLError("offline"),
                URLError("offline"),
                HTTPError("https://movie.douban.com/", 403, "Forbidden", {}, None),
                HTTPError("https://book.douban.com/", 403, "Forbidden", {}, None),
            ]
            with patch.object(sync, "urlopen", side_effect=side_effects) as urlopen, \
                    patch.object(sync.time, "sleep"), patch.object(sync, "cache_covers") as cache_covers:
                with self.assertRaises(RuntimeError) as cm:
                    sync.synchronize(path, False, 0)
                self.assertIs(type(cm.exception), RuntimeError)
                self.assertEqual(urlopen.call_count, 5)
                cache_covers.assert_not_called()

    def test_cli_allow_access_restricted_behavior(self):
        with patch.object(sync, "synchronize", side_effect=sync.AccessRestrictedError("blocked")):
            stderr = StringIO()
            with contextlib.redirect_stderr(stderr):
                self.assertEqual(sync.main([]), 1)
            self.assertIn("blocked", stderr.getvalue())

            stdout = StringIO()
            with patch.dict(sync.os.environ, {"GITHUB_ACTIONS": "true"}, clear=False), \
                    contextlib.redirect_stdout(stdout):
                self.assertEqual(sync.main(["--allow-access-restricted"]), 0)
            self.assertEqual(
                stdout.getvalue().strip(),
                "::warning title=Douban sync skipped (HTTP 403/429)::blocked",
            )

            env_without_actions = dict(sync.os.environ)
            env_without_actions.pop("GITHUB_ACTIONS", None)
            stderr = StringIO()
            with patch.dict(sync.os.environ, env_without_actions, clear=True), \
                    contextlib.redirect_stderr(stderr):
                self.assertEqual(sync.main(["--allow-access-restricted"]), 0)
            self.assertIn("Warning: blocked", stderr.getvalue())

        with patch.object(sync, "synchronize", side_effect=RuntimeError("No source was readable")):
            stderr = StringIO()
            with contextlib.redirect_stderr(stderr):
                self.assertEqual(sync.main(["--allow-access-restricted"]), 1)
            self.assertIn("No source was readable", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
