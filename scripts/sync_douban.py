"""Archive public Douban collections and RSS without requiring login cookies."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup
import yaml

ROOT = Path(__file__).resolve().parents[1]
SHANGHAI = timezone(timedelta(hours=8))
SUBJECT = re.compile(r"^https://(movie|book)\.douban\.com/subject/(\d+)/?(?:\?.*)?$")
RATINGS = {"很差": 1, "较差": 2, "还行": 3, "推荐": 4, "力荐": 5}
ACCESS_RESTRICTED_CODES = {403, 429}


class AccessRestrictedError(RuntimeError):
    """All Douban public sources returned HTTP 403/429 access restrictions."""


def fetch(url: str, *, referer: str = "", limit: int = 4_000_000, attempts: int = 3) -> bytes:
    if attempts < 1:
        raise ValueError("Download attempts must be positive")
    headers = {"User-Agent": "Mozilla/5.0", "Accept": "*/*"}
    if referer:
        headers["Referer"] = referer
    for attempt in range(1, attempts + 1):
        try:
            with urlopen(Request(url, headers=headers), timeout=20) as response:
                data = response.read(limit + 1)
            if len(data) > limit:
                raise ValueError("Response exceeded download limit")
            return data
        except (HTTPError, URLError, TimeoutError, ConnectionError) as exc:
            if isinstance(exc, HTTPError):
                exc.close()
                if exc.code not in {408, 500, 502, 503, 504}:
                    raise  # Access restrictions and rate limits wait for the next scheduled run.
            if attempt == attempts:
                raise
            delay = 2 ** attempt
            print(f"Temporary download failure for {url}: {exc}; retrying in {delay}s "
                  f"(attempt {attempt + 1}/{attempts})", file=sys.stderr)
            time.sleep(delay)


def identity(url: str) -> tuple[str, str, str] | None:
    match = SUBJECT.fullmatch(url.strip())
    if not match:
        return None
    kind, subject_id = match.groups()
    return f"douban:{kind}:{subject_id}", kind, f"https://{kind}.douban.com/subject/{subject_id}/"


def parse_feed(data: bytes) -> tuple[list[dict], set[str]]:
    root = ET.fromstring(data)
    channel = root.find("channel")
    if root.tag != "rss" or channel is None:
        raise ValueError("Expected Douban RSS; received a different document")
    records, removed = [], set()
    for item in channel.findall("item"):
        subject = identity(item.findtext("link", ""))
        if not subject:
            continue
        record_id, kind, url = subject
        title = item.findtext("title", "").strip()
        done_prefix = "看过" if kind == "movie" else "读过"
        if title.startswith(("想看", "想读", "在看", "在读")):
            removed.add(record_id)
            continue
        if not title.startswith(done_prefix):
            continue  # Never label an unknown status as completed.
        record = {"id": record_id, "source": "douban", "type": kind,
                  "title": title[len(done_prefix):].strip(), "url": url}
        if not record["title"]:
            continue
        if item.findtext("pubDate"):
            date = parsedate_to_datetime(item.findtext("pubDate"))
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
            record["date"] = date.astimezone(SHANGHAI).date().isoformat()
        description = BeautifulSoup(item.findtext("description", ""), "html.parser")
        image = description.find("img")
        if image and image.get("src"):
            record["cover_url"] = image["src"]
        for paragraph in description.find_all("p"):
            text = paragraph.get_text(" ", strip=True)
            match = re.match(r"推荐\s*[:：]\s*(.+)", text)
            if match and match[1].strip() in RATINGS:
                record["rating"] = RATINGS[match[1].strip()]
            elif re.match(r"备注\s*[:：]", text):
                record["comment"] = re.sub(r"^备注\s*[:：]\s*", "", text)
        records.append(record)
    return records, removed


def parse_collection(data: bytes, kind: str) -> tuple[list[dict], int]:
    soup = BeautifulSoup(data, "html.parser", from_encoding="utf-8")
    count = soup.select_one(".subject-num")
    match = re.search(r"/\s*(\d+)", count.get_text(" ", strip=True)) if count else None
    if not match:
        raise ValueError("Collection count missing; possible login or verification page")
    total = int(match[1])
    records = []
    for item in soup.select(".grid-view .item"):
        link = item.select_one(".title a")
        if not link:
            raise ValueError("Collection item has no title link")
        subject = identity(link.get("href", ""))
        if not subject or subject[1] != kind:
            raise ValueError("Collection contains an unexpected subject URL")
        record_id, _, url = subject
        title = link.select_one("em") or link
        record = {"id": record_id, "source": "douban", "type": kind,
                  "title": title.get_text(" ", strip=True).split(" / ")[0], "url": url}
        date = item.select_one(".date")
        if date and re.fullmatch(r"\d{4}-\d{2}-\d{2}", date.get_text(strip=True)):
            record["date"] = date.get_text(strip=True)
        rating = item.select_one('[class*="rating"][class$="-t"]')
        if rating:
            for name in rating.get("class", []):
                if match := re.fullmatch(r"rating([1-5])-t", name):
                    record["rating"] = int(match[1])
        comment = item.select_one(".comment")
        if comment:
            record["comment"] = comment.get_text("\n", strip=True)
        image = item.select_one(".pic img")
        if image and image.get("src"):
            record["cover_url"] = image["src"]
        records.append(record)
    if total and not records:
        raise ValueError("Nonempty collection has no readable items; retaining archive")
    return records, total


def load_collection(user_id: str, kind: str, old_count: int, full: bool) -> tuple[list[dict], bool, int]:
    base = f"https://{kind}.douban.com/people/{user_id}/collect"
    data = fetch(base)
    records, total = parse_collection(data, kind)
    # A changed count also requests a complete snapshot, including deletions.
    full = full or total != old_count
    if not full:
        return records, len(records) == total, total
    expected = total
    offset = 0
    while True:
        # Public pages can hide an item. Advance by the declared slot range,
        # never by the number of readable records.
        soup = BeautifulSoup(data, "html.parser", from_encoding="utf-8")
        count = soup.select_one(".subject-num")
        slots = re.search(r"(\d+)\s*-\s*(\d+)\s*/", count.get_text(" ", strip=True))
        if not slots or int(slots[2]) >= expected:
            break
        next_offset = int(slots[2])
        if next_offset <= offset or next_offset > 10000:
            raise ValueError("Invalid collection pagination; retaining archive")
        offset = next_offset
        time.sleep(1.5)  # Read public pagination slowly, without cookies.
        data = fetch(f"{base}?start={offset}&sort=time&type=all&filter=all&mode=grid")
        more, current_total = parse_collection(data, kind)
        if current_total != expected or not more:
            raise ValueError("Collection changed during pagination; retaining archive")
        previous_ids = {record["id"] for record in records}
        if any(record["id"] in previous_ids for record in more):
            raise ValueError("Repeated collection page; retaining archive")
        records.extend(more)
        if len(records) > 10000:
            raise ValueError("Collection exceeded pagination limit")
    if len(records) != expected:
        print(f"{kind}: {len(records)} readable records / {expected} listed; preserving older history", file=sys.stderr)
    return records, len(records) == expected, total


def merge_records(existing: list[dict], updates: list[dict], removed: set[str],
                  complete: dict[str, set[str]]) -> list[dict]:
    archive = {}
    manual = []
    for record in existing:
        if record.get("source") != "douban":
            manual.append(record)
            continue
        key = record["id"]
        kind = record["type"]
        if key not in removed and (kind not in complete or key in complete[kind]):
            archive[key] = dict(record)
    for update in updates:
        key = update["id"]
        kind = update["type"]
        if key in removed or (kind in complete and key not in complete[kind]):
            continue
        old = archive.get(key, {})
        # Each observed record is a new snapshot: cleared ratings/comments stay cleared.
        merged = dict(update)
        if old.get("cover") and old.get("cover_url") == merged.get("cover_url"):
            merged["cover"] = old["cover"]
            if old.get("cover_version"):
                merged["cover_version"] = old["cover_version"]
        archive[key] = merged
    return sorted([*manual, *archive.values()],
                  key=lambda record: (str(record.get("date", "")), record.get("id", ""), record["title"]),
                  reverse=True)


def cache_covers(records: list[dict], maximum: int) -> int:
    target = ROOT / "static/images/records"
    target.mkdir(parents=True, exist_ok=True)
    pending = []
    for record in records:
        if record.get("source") != "douban" or not record.get("cover_url"):
            continue
        if record.get("cover_version") == 2 and record.get("cover") and (ROOT / "static" / record["cover"].lstrip("/")).is_file():
            continue
        if re.fullmatch(r"img\d*\.doubanio\.com", urlparse(record["cover_url"]).hostname or ""):
            pending.append(record)

    def download(record):
        try:
            time.sleep(0.25)
            parsed = urlparse(record["cover_url"])
            public_url = parsed._replace(scheme="https", netloc="img3.doubanio.com").geturl()
            medium = public_url.replace('/s_ratio_poster/', '/m_ratio_poster/').replace('/subject/s/', '/subject/m/')
            candidates = list(dict.fromkeys([medium, public_url, record["cover_url"]]))
            extension = None
            for candidate in candidates:
                try:
                    data = fetch(candidate, referer=f'https://{record["type"]}.douban.com/',
                                 limit=2_000_000, attempts=1)
                except (HTTPError, URLError, TimeoutError, OSError):
                    continue
                if data.startswith(b"\xff\xd8\xff"):
                    extension = ".jpg"
                elif data.startswith(b"\x89PNG\r\n\x1a\n"):
                    extension = ".png"
                elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
                    extension = ".webp"
                elif data[:6] in (b"GIF87a", b"GIF89a"):
                    extension = ".gif"
                if extension:
                    break
            if not extension:
                raise ValueError("Cover response is not an image")
            filename = record["id"].replace(":", "-") + extension
            path = target / filename
            if not path.exists() or path.read_bytes() != data:
                path.write_bytes(data)
            record["cover"] = "/images/records/" + filename
            record["cover_version"] = 2
            return True
        except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
            print(f'Cover unavailable for {record["id"]}: {exc}', file=sys.stderr)
            return False

    with ThreadPoolExecutor(max_workers=3) as pool:
        return sum(pool.map(download, pending[:maximum]))


def synchronize(path: Path, full: bool, max_covers: int) -> bool:
    before = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    user_id = str(before.get("douban_user_id", ""))
    if not re.fullmatch(r"\d+", user_id):
        raise ValueError("Configure douban_user_id in data/records.yaml first")
    existing = before.get("entries", [])
    feed_url = f"https://www.douban.com/feed/people/{user_id}/interests"
    updates, removed, complete, succeeded = [], set(), {}, False
    errors: list[Exception] = []
    try:
        records, removed = parse_feed(fetch(feed_url))
        updates.extend(records)
        succeeded = True
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, ET.ParseError) as exc:
        errors.append(exc)
        print(f"RSS unavailable; keeping saved records: {exc}", file=sys.stderr)
    sync = dict(before.get("sync", {}))
    history = dict(sync.get("history_complete", {}))
    totals = dict(sync.get("collection_totals", {}))
    for kind in ("movie", "book"):
        old_count = sum(record.get("source") == "douban" and record.get("type") == kind for record in existing)
        try:
            records, all_pages, total = load_collection(user_id, kind, totals.get(kind, old_count), full)
            totals[kind] = total
            history.setdefault(kind, False)
            updates.extend(records)
            removed.difference_update(record["id"] for record in records)
            if all_pages:
                complete[kind] = {record["id"] for record in records}
                history[kind] = True
            succeeded = True
        except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
            errors.append(exc)
            history.setdefault(kind, False)
            print(f"{kind} collection unavailable; keeping saved history: {exc}", file=sys.stderr)
    if not succeeded:
        if errors and all(isinstance(exc, HTTPError) and exc.code in ACCESS_RESTRICTED_CODES for exc in errors):
            raise AccessRestrictedError(
                "All Douban public sources returned HTTP 403/429; archive has not been changed"
            )
        raise RuntimeError("No source was readable; archive has not been changed")
    entries = merge_records(existing, updates, removed, complete)
    downloaded = cache_covers(entries, max_covers)
    result = dict(before)
    result.update(profile_url=f"https://www.douban.com/people/{user_id}/", feed_url=feed_url, entries=entries)
    sync["history_complete"] = history
    sync["collection_totals"] = totals
    result["sync"] = sync
    # A check without content changes must not create a commit or Pages build.
    if result == before:
        print(f"No changes: {len(entries)} archived records")
        return False
    sync["updated_at"] = datetime.now(SHANGHAI).isoformat(timespec="seconds")
    temporary = path.with_suffix(".yaml.tmp")
    temporary.write_text(yaml.safe_dump(result, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")
    temporary.replace(path)
    counts = {kind: sum(record["type"] == kind for record in entries) for kind in ("movie", "book")}
    print(json.dumps({"records": counts, "downloaded_covers": downloaded, "history_complete": history}, ensure_ascii=True))
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full-history", action="store_true", help="Read every accessible collection page")
    parser.add_argument("--max-covers", type=int, default=50)
    parser.add_argument(
        "--allow-access-restricted",
        action="store_true",
        help="Skip with exit code 0 when all public sources return HTTP 403/429",
    )
    arguments = parser.parse_args(argv)
    try:
        synchronize(ROOT / "data/records.yaml", arguments.full_history, arguments.max_covers)
    except AccessRestrictedError as exc:
        if arguments.allow_access_restricted:
            if os.environ.get("GITHUB_ACTIONS") == "true":
                print(f"::warning title=Douban sync skipped (HTTP 403/429)::{exc}")
            else:
                print(f"Warning: {exc}", file=sys.stderr)
            return 0
        print(f"Douban sync failed: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Douban sync failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
