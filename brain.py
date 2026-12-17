"""สมองที่ 2 ของเดแม็ก — เก็บโน้ตไว้ถาวร และค้นหาเรื่องที่เกี่ยวข้องตอนคุณถาม

ความรู้มาจาก 2 ที่:
  1. โน้ตที่จดผ่านการคุย ("จำไว้ว่า ...")  -> เก็บใน demak_notes.json
  2. ไฟล์ .txt / .md ที่คุณวางไว้ในโฟลเดอร์ notes  (เช่น สรุปบทเรียน)

การค้นหาใช้วิธีเทียบ "ชิ้นตัวอักษร 3 ตัว" (trigram) ซึ่งใช้กับภาษาไทยที่ไม่เว้นวรรคได้ดี
ไม่ต้องโหลดโมเดลเพิ่ม และเร็วพอบนเครื่องสเปกต่ำ
"""

import json
import math
import re
import threading
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

CHUNK = 600  # ตัดไฟล์ยาวเป็นชิ้นละประมาณกี่ตัวอักษร
MIN_SCORE = 0.08  # คะแนนขั้นต่ำที่ถือว่า "เกี่ยวข้อง"

# คำขึ้นต้นที่แปลว่า "ให้จดไว้"
SAVE_PREFIXES = ("จำไว้ว่า", "จำไว้นะว่า", "จดไว้ว่า", "จดว่า", "บันทึกว่า", "จำไว้", "จดไว้", "/จด", "/note")


def _grams(text: str) -> Counter:
    s = re.sub(r"\s+", " ", text.lower())
    words = re.findall(r"[a-z0-9]+", s)  # คำภาษาอังกฤษ/ตัวเลข นับทั้งคำ
    thai = re.sub(r"[^฀-๿]", "", s)  # ภาษาไทย ใช้ชิ้นละ 3 ตัวอักษร
    c = Counter()
    for w in words:  # คำอังกฤษ/ตัวเลขทั้งคำ (เช่น ATP, DNA, 4821) บอกเรื่องได้ชัดกว่า ให้น้ำหนักมากกว่า
        c[w] += 4
    c.update(thai[i : i + 3] for i in range(max(len(thai) - 2, 0)))
    if 0 < len(thai) < 3:
        c[thai] += 1
    return c


def _chunks(text: str) -> list[str]:
    """ตัดข้อความยาวเป็นชิ้น โดยพยายามตัดตามย่อหน้า"""
    parts, cur = [], ""
    for para in re.split(r"\n\s*\n", text):
        para = para.strip()
        if not para:
            continue
        # หัวข้อใหม่ (# ...) = เริ่มชิ้นใหม่ จะได้ไม่ปนเรื่องกัน
        if cur and (len(cur) + len(para) > CHUNK or para.startswith("#")):
            parts.append(cur)
            cur = ""
        cur = f"{cur}\n\n{para}" if cur else para
        while len(cur) > CHUNK * 2:  # ย่อหน้ายาวมาก ตัดกลางเลย
            parts.append(cur[:CHUNK])
            cur = cur[CHUNK:]
    if cur:
        parts.append(cur)
    return parts


def _pdf_chunks(path: Path) -> list[str]:
    """อ่านข้อความใน PDF ทีละหน้า แล้วตัดเป็นชิ้น (ใส่เลขหน้าไว้ด้วย จะได้รู้ว่ามาจากหน้าไหน)
    PDF ที่เป็นรูปสแกน (ไม่มีตัวหนังสือจริง) จะอ่านไม่ได้"""
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
    except Exception:
        return []
    parts = []
    for i, page in enumerate(reader.pages, 1):
        try:
            text = (page.extract_text() or "").strip()
        except Exception:
            continue
        if text:
            parts += [f"(หน้า {i}) {c}" for c in _chunks(text)]
    return parts


class Brain:
    def __init__(self, app_dir: Path):
        self.notes_file = app_dir / "demak_notes.json"
        self.folder = app_dir / "notes"
        self.folder.mkdir(exist_ok=True)
        self.lock = threading.Lock()
        self.notes: list[dict] = self._load()
        self._file_cache: dict[str, tuple[float, list[str]]] = {}

    # ---------- โน้ตที่จดผ่านการคุย ----------
    def _load(self) -> list[dict]:
        try:
            return json.loads(self.notes_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []

    def _save(self) -> None:
        tmp = self.notes_file.with_suffix(".tmp")  # เขียนให้เสร็จก่อนแล้วค่อยสลับ กันไฟล์พัง
        tmp.write_text(json.dumps(self.notes, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.notes_file)

    def add(self, text: str) -> dict:
        with self.lock:
            self.notes = self._load()  # เผื่ออีกโปรแกรม (แอป/ตัวเดิน) เพิ่งจดไป จะได้ไม่ทับกัน
            note = {
                "id": int(time.time() * 1000),
                "text": text.strip(),
                "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            }
            self.notes.append(note)
            self._save()
            return note

    def delete(self, note_id: int) -> bool:
        with self.lock:
            self.notes = self._load()
            before = len(self.notes)
            self.notes = [n for n in self.notes if n["id"] != note_id]
            self._save()
            return len(self.notes) < before

    @staticmethod
    def note_command(message: str) -> str | None:
        """ถ้าข้อความคือคำสั่งให้จด คืนเนื้อหาที่ต้องจด ไม่งั้นคืน None"""
        m = message.strip()
        for p in SAVE_PREFIXES:
            if m.startswith(p):
                body = m[len(p) :].strip(" :：,-")
                return body or None
        return None

    # ---------- ไฟล์ในโฟลเดอร์ notes ----------
    def files(self) -> list[Path]:
        return sorted(p for p in self.folder.rglob("*") if p.suffix.lower() in (".txt", ".md", ".pdf") and p.is_file())

    def _file_chunks(self, path: Path) -> list[str]:
        key, mtime = str(path), path.stat().st_mtime
        cached = self._file_cache.get(key)
        if cached and cached[0] == mtime:
            return cached[1]
        if path.suffix.lower() == ".pdf":
            chunks = _pdf_chunks(path)
        else:
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                text = path.read_text(encoding="cp874", errors="replace")  # ไฟล์ไทยแบบเก่า
            chunks = _chunks(text)
        self._file_cache[key] = (mtime, chunks)
        return chunks

    # ---------- ค้นหา ----------
    def search(self, query: str, k: int = 4) -> list[dict]:
        self.notes = self._load()  # ใช้โน้ตล่าสุดเสมอ
        docs = [{"source": f"โน้ต {n['date']}", "text": n["text"]} for n in self.notes]
        for f in self.files():
            name = f.relative_to(self.folder).as_posix()
            docs += [{"source": f"ไฟล์ {name}", "text": c} for c in self._file_chunks(f)]
        if not docs:
            return []

        grams = [_grams(d["text"]) for d in docs]
        df = Counter(g for gs in grams for g in gs)
        n = len(docs)
        idf = {g: math.log((n + 1) / (c + 0.5)) for g, c in df.items()}

        def vec(c: Counter) -> dict:
            return {g: (1 + math.log(v)) * idf.get(g, math.log(n + 1)) for g, v in c.items()}

        q = vec(_grams(query))
        qn = math.sqrt(sum(v * v for v in q.values())) or 1
        scored = []
        for d, g in zip(docs, grams):
            dv = vec(g)
            dn = math.sqrt(sum(v * v for v in dv.values())) or 1
            s = sum(w * dv.get(t, 0) for t, w in q.items()) / (qn * dn)
            if s >= MIN_SCORE:
                scored.append({**d, "score": round(s, 3)})
        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:k]

    def stats(self) -> dict:
        self.notes = self._load()
        return {"notes": len(self.notes), "files": [f.relative_to(self.folder).as_posix() for f in self.files()]}
