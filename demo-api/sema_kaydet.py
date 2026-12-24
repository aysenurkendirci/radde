"""Demo API'nin OpenAPI şemasını motor testleri için kaydeder: tests/veri/demo-api-openapi.json

Kullanım (repo kökünden): python demo-api/sema_kaydet.py
Uçlar değişince çalıştırılır; demo-api/tests/test_mod.py kayıtlı şemanın güncel olduğunu denetler.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
HEDEF = KOK / "tests" / "veri" / "demo-api-openapi.json"


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from app.main import app

    metin = json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n"
    HEDEF.write_text(metin, encoding="utf-8", newline="\n")
    print(f"Kaydedildi: {HEDEF.relative_to(KOK)}")


if __name__ == "__main__":
    main()
