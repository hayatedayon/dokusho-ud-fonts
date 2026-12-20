#!/usr/bin/env python3
"""紹介ページのシリーズの欄が、landing_shared/ の写しのとおりかを確かめる。標準ライブラリだけで動く。

    python3 scripts/landing_check.py            # 写しと一覧の検査だけ (ページを作らなくても動く)
    python3 scripts/landing_check.py --site     # さらに、作った _site/ のページに写しから組んだ欄が入っているかも調べる

1. landing_shared/ の写しが、SOURCE の記録どおりで、手で変えられていないこと (sync.py verify)
2. 一覧そのものの検査。文字の色のコントラスト比は、ページ自身の CSS (landing_page.py の STYLE) の地の色で測る
3. --site を付けたとき、_site/ の行き来・カード・CSS・印が、今の一覧から組んだものと同じであること
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = Path(__file__).resolve().parent / "landing_shared"
sys.path.insert(0, str(SHARED))

import series  # noqa: E402
import sync  # noqa: E402

PAGE_SOURCE = Path(__file__).resolve().parent / "landing_page.py"
SITE = ROOT / "_site"
KEY = "fonts"
KEYS = ("card", "bg", "band")


def surfaces(source: str) -> dict:
    """ページの CSS の、明・暗それぞれの地の色 (--card・--bg・--band)。明るい画面は :root、暗い画面は :root[data-theme=dark] の定義"""
    def last(selector: str) -> dict:
        blocks = [m for m in re.findall(re.escape(selector) + r"\{([^}]*)\}", source) if "--card:" in m]
        if not blocks:
            raise SystemExit(f"{PAGE_SOURCE}: {selector} に地の色の定義が無い")
        return {k: re.search(rf"--{k}:(#[0-9a-fA-F]{{6}})", blocks[-1]).group(1) for k in KEYS}
    return {"light": last(":root"), "dark": last(":root[data-theme=dark]")}


def main() -> int:
    problems = []
    if sync.verify(SHARED) != 0:
        problems.append("landing_shared/ の写しが SOURCE の記録と違う")
    problems += series.problems_in_data(surfaces(PAGE_SOURCE.read_text(encoding="utf-8")))
    if "--site" in sys.argv[1:]:
        problems += series.problems_in_site(SITE, KEY, "landing/")
    for p in problems:
        print(f"NG {p}")
    print(f"{'NG' if problems else 'OK'}: シリーズの欄の検査、問題 {len(problems)} 件")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
