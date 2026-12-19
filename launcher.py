"""ตัวเปิดเดแม็ก (ตัวนี้เท่านั้นที่อยู่ใน Demak.exe จริง ๆ)

Demak.exe = Python + ไลบรารีทั้งหมด (ไม่ค่อยเปลี่ยน)
โค้ดของเดแม็ก (*.py, demak_web.html) อ่านจากไฟล์ข้างนอกทุกครั้งที่เปิด:
  1) โฟลเดอร์ app\\ ข้าง Demak.exe   (ทั้งตอนพัฒนาและชุดแจก)
  2) โฟลเดอร์เดียวกับ Demak.exe       (ต้นฉบับรุ่นเก่า)
แก้โค้ดแล้วแค่ปิด-เปิดแอปใหม่ ไม่ต้องสร้าง Demak.exe ใหม่
ต้องสร้างใหม่ (build_app.ps1) เฉพาะตอนเพิ่มไลบรารีใหม่ หรือเปลี่ยนไอคอน
ถ้าหาไฟล์โค้ดข้างนอกไม่เจอ จะใช้โค้ดสำรองที่แพ็กไว้ใน Demak.exe แทน
"""

import importlib.machinery
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
EXE_DIR = Path(sys.executable if FROZEN else __file__).resolve().parent
CODE_DIR = EXE_DIR / "app" if (EXE_DIR / "app" / "demak_app.py").is_file() else EXE_DIR


class CodeFinder:
    """ให้ import โมดูลของเดแม็กจากไฟล์ .py ข้างนอกก่อน (ไลบรารีอื่นยังมาจากใน Demak.exe ตามเดิม)"""

    @staticmethod
    def find_spec(name, path=None, target=None):
        if path is not None or "." in name or not (CODE_DIR / f"{name}.py").is_file():
            return None
        return importlib.machinery.PathFinder.find_spec(name, [str(CODE_DIR)])


def main() -> None:
    if FROZEN:
        sys.meta_path.insert(0, CodeFinder)
        if sys.stderr is None:  # แอปแบบหน้าต่าง ไม่มีที่ให้พิมพ์ error: เขียนลงไฟล์แทน ไว้ดูตอนมีปัญหา
            log = open(EXE_DIR / "demak_log.txt", "a", encoding="utf-8", buffering=1)
            sys.stdout = sys.stderr = log
    else:
        sys.path.insert(0, str(CODE_DIR))
    import demak_app

    demak_app.main()


if __name__ == "__main__":
    main()
