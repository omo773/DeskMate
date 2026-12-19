"""ให้เดแม็กค้นอินเทอร์เน็ตได้ฟรี (ไม่ต้องสมัคร ไม่ต้องมี API key)

1. ค้นผ่านแพ็กเกจ ddgs  ลองหลายเว็บค้นหา เพราะบางตัวอาจไม่ตอบในบางครั้ง
2. เปิดอ่านเนื้อหาหน้าเว็บอันดับต้น ๆ มาให้โมเดลสรุป
"""

import re
import time
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.parse import urlparse

import httpx
from ddgs import DDGS

BACKENDS = ["yahoo", "google", "duckduckgo", "bing", "brave"]
AD_HINTS = ("aclick", "/go/v1/", "googleadservices", "doubleclick", "/y.js?")
PAGE_CHARS = 1100  # อ่านแต่ละหน้าไม่เกินกี่ตัวอักษร (โมเดลเล็กอ่านยาวมากไม่ไหว)
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Demak/1.0"}


def _good(r: dict) -> bool:
    url = r.get("href", "")
    return url.startswith("http") and not any(h in url for h in AD_HINTS)


def search(query: str, k: int = 5) -> list[dict]:
    """คืนรายการ {title, url, snippet} ถ้าค้นไม่ได้เลยคืน []"""
    # เว็บค้นหาฟรีตอบบ้างไม่ตอบบ้าง เลยลองหลายตัว หลายแบบ และลองซ้ำอีกรอบถ้ายังไม่ได้
    attempts = [(b, r) for b in BACKENDS for r in ("th-th", "wt-wt")] + [("auto", "th-th")]
    for i, (backend, region) in enumerate(attempts * 2):
        if i == len(attempts):
            time.sleep(1.5)
        try:
            raw = DDGS(timeout=8).text(query, region=region, max_results=k + 3, backend=backend)
        except Exception:
            continue
        seen, out = set(), []
        for r in raw:
            if _good(r) and r["href"] not in seen:
                seen.add(r["href"])
                out.append({"title": r.get("title", "").strip(), "url": r["href"], "snippet": r.get("body", "").strip()})
        if len(out) >= 2:
            return out[:k]
    return []


class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "nav", "footer", "header", "aside", "form", "svg"}

    def __init__(self):
        super().__init__()
        self.depth, self.parts = 0, []

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.depth += 1

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.depth:
            self.depth -= 1

    def handle_data(self, data):
        if not self.depth and data.strip():
            self.parts.append(data.strip())


def fetch_text(url: str) -> str:
    """เปิดหน้าเว็บแล้วดึงเฉพาะข้อความ ถ้าเปิดไม่ได้คืนข้อความว่าง"""
    try:
        r = httpx.get(url, headers=HEADERS, timeout=6, follow_redirects=True)
        if "html" not in r.headers.get("content-type", ""):
            return ""
        p = _Text()
        p.feed(r.text)
        # เก็บเฉพาะบรรทัดที่ยาวพอจะเป็นเนื้อหา ตัดเมนูสั้น ๆ ทิ้ง
        lines = [t for t in p.parts if len(t) > 25]
        return re.sub(r"\s+", " ", " ".join(lines))[:PAGE_CHARS]
    except Exception:
        return ""


def research(query: str, k: int = 5, read: int = 3) -> list[dict]:
    """ค้น + อ่าน read หน้าแรกพร้อมกัน  คืนผลที่มี 'content' (หรือใช้ snippet ถ้าอ่านหน้าไม่ได้)"""
    results = search(query, k)
    with ThreadPoolExecutor(max_workers=read or 1) as pool:
        pages = list(pool.map(fetch_text, [r["url"] for r in results[:read]]))
    for r, page in zip(results, pages + [""] * len(results)):
        r["content"] = page or r["snippet"]
        r["site"] = urlparse(r["url"]).netloc.removeprefix("www.")
    return results
