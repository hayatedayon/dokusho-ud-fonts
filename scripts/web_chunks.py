"""紹介ページ用の、字を分けた WOFF2 (塊) と、それを読む CSS を作る。

Hayate Reader・Hayate Library・Hayate Kumihan と、このリポジトリの紹介ページは、この CSS (`_site/web/dokusho-ud-web.css`) を
読むだけで読書 UD の字体を使える。塊は、リリースの WOFF2 から作る。作り方は配っている字体と同じで、
組版の機能 (GSUB・GPOS) も、ヒントも、name 表も外さない。

書体 (明朝の標準・明朝の太字・ゴシックの標準・ゴシックの太字) ごとに、塊を次のように分ける。
明朝の太字を使うのは、このリポジトリの紹介ページの題だけで、ほかのページは読まない (使わない書体の塊は、ブラウザが読まない)。
  - page: 紹介ページ (日英) に出る字と、ASCII・空白 (U+0020・U+00A0・U+3000)。どのページも、まずこれだけを読む
  - 残りの字を、頻度の表を使わずに、コードの順で 11 個: latin-symbols、kana-fullwidth、kanji-1〜8、kanji-ext
範囲 (unicode-range) は塊どうしで重ならず、全部を合わせるとフォントの cmap と同じになる。
ページの字は、書体ごとには分けず、4 つの書体の page に同じ字を入れる (書体の分け方を、各リポジトリの
作り方と合わせる必要がなくなる)。塊の名前には内容のハッシュを入れる。CSS の名前は固定。

    python3 scripts/web_chunks.py --woff2-dir woff2 --pages-dir landing-pages --out _site/web
    python3 scripts/web_chunks.py --woff2-dir woff2 --pages-dir tests/fixtures/web-pages --check

--pages-dir には、<リポジトリ>/index.html・<リポジトリ>/en/index.html・<リポジトリ>/assets/style.css を置く
(pages.yml が、各リポジトリの main から取る)。このリポジトリの紹介ページ (dokusho-ud-fonts) は style.css を持たず、
HTML 2 つだけを置く (pages.yml が、作った _site/ から写す)。足りないファイルがあれば止まる。
--check は、2 回作って同じハッシュになること、塊の字を合わせるとフォントの cmap と同じになること、塊の字の輪郭・送りが
元と同じこと、予算に収まることを確かめる (何も書き出さない)。作るときも、cmap と予算は確かめる。
"""

import argparse
import bisect
import concurrent.futures
import gzip
import hashlib
import io
import re
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
APP_REPOS = ["hayate-reader", "hayate-library", "hayate-kumihan"]
OWN_REPO = "dokusho-ud-fonts"
REPOS = APP_REPOS + [OWN_REPO]
PAGE_FILES = ["index.html", "en/index.html", "assets/style.css"]
OWN_PAGE_FILES = ["index.html", "en/index.html"]  # このリポジトリの紹介ページは、CSS を HTML の中に持つ
CSS_NAME = "dokusho-ud-web.css"

# 書体の名前 → (リリースの WOFF2、font-family、font-weight)
FACES = {
    "mincho-400": ("DokushoUDMincho-Regular.woff2", "Dokusho UD Mincho", 400),
    "mincho-700": ("DokushoUDMincho-Bold.woff2", "Dokusho UD Mincho", 700),
    "gothic-400": ("DokushoUDGothic-Regular.woff2", "Dokusho UD Gothic", 400),
    "gothic-700": ("DokushoUDGothic-Bold.woff2", "Dokusho UD Gothic", 700),
}

# いつもページの塊に入れる字: ASCII と、空白 (U+0020・U+00A0・U+3000)。空白を入れ忘れると、空白 1 字のために粗い塊が読まれる
ALWAYS = set(range(0x20, 0x7F)) | {0xA0, 0x3000}

# 明朝の太字は、このリポジトリの紹介ページの題だけが使う。アプリの紹介ページが読むのは、残りの 3 つの書体
APP_FACES = ("mincho-400", "gothic-400", "gothic-700")

# 予算 (バイト)。ページの塊の合計 + CSS の gzip。ヒントも機能も外さない前提で、測った数に余裕を足した。
# アプリの紹介ページは 3 つの書体 (測った数は約 677 KB。このリポジトリの紹介ページの字を ページの塊に足したので、足す前の約 630 KB より増えた)、
# このリポジトリの紹介ページは明朝の太字も読むので 4 つの書体
BUDGET_FIRST_LOAD = 720_000
BUDGET_FIRST_LOAD_OWN = 1_100_000
BUDGET_CSS_GZIP = 8_000
BUDGET_COARSE_CHUNK = 550_000

CJK_RANGES = [(0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0xF900, 0xFAFF), (0x20000, 0x323AF), (0x2F800, 0x2FA1F)]
MAIN_KANJI = (0x4E00, 0x9FFF)
KANJI_PARTS = 8


def is_cjk(cp: int) -> bool:
    return any(a <= cp <= b for a, b in CJK_RANGES)


# ---- ページの字

def css_unescape(text: str) -> str:
    text = re.sub(r"\\([0-9a-fA-F]{1,6})[ \t\n]?", lambda m: chr(int(m.group(1), 16)), text)
    return re.sub(r"\\(.)", r"\1", text)


def css_contents(css: str) -> set[str]:
    """CSS の content: に書かれた字 (::before などで出る)"""
    chars: set[str] = set()
    for match in re.finditer(r"""content\s*:\s*("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')""", css, re.S):
        chars.update(css_unescape(match.group(1)[1:-1]))
    return chars


class PageText(HTMLParser):
    """HTML に出る字を全部集める。非表示の要素も、<script> の中の和文 (JS で足す文) も含める (集めすぎは、塊が少し増えるだけ)"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.chars: set[str] = set()
        self.section: str | None = None

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"):
            self.section = tag
        for name, value in attrs:
            if name in ("placeholder", "value") and value:
                self.chars.update(value)
            elif name == "style" and value:
                self.chars.update(css_contents(value))

    def handle_endtag(self, tag):
        if tag in ("style", "script"):
            self.section = None

    def handle_data(self, data):
        if self.section == "style":
            self.chars.update(css_contents(data))
        elif self.section == "script":
            self.chars.update(c for c in data if ord(c) > 0x7F)
        else:
            self.chars.update(data)


def page_codepoints(pages_dir: Path, repos: list[str]) -> set[int]:
    """各リポジトリの紹介ページ (日英) と style.css の字。1 つでも無い・空なら止まる (古い字のまま公開しない)"""
    chars: set[str] = set()
    for repo in repos:
        for name in OWN_PAGE_FILES if repo == OWN_REPO else PAGE_FILES:
            path = pages_dir / repo / name
            if not path.is_file() or path.stat().st_size < 200:
                raise SystemExit(f"{path}: the page is missing or too small to be a real page")
            text = path.read_text(encoding="utf-8")
            if name.endswith(".html"):
                if "<html" not in text[:2000].lower():
                    raise SystemExit(f"{path}: this is not an HTML page")
                parser = PageText()
                parser.feed(text)
                chars.update(parser.chars)
            else:
                chars.update(css_contents(text))
    return {ord(c) for c in chars if not c.isspace() or ord(c) in ALWAYS} - {0xFEFF}


# ---- 塊の字の分け方

def coarse_groups(cmap: set[int], weights: dict[int, int]) -> list[tuple[str, set[int]]]:
    """フォントの cmap 全体を、ページの字と関係なく、決まった境で 11 個に分ける (ページの字が変わっても、境は動かない)。
    漢字は、字形の点の数 (weights) の合計がほぼ同じになるように、コードの順に 8 つに切る (字数で切ると、点の多い字が集まる後ろの塊が大きくなる)"""
    latin = {c for c in cmap if c <= 0x2FFF}
    kana = {c for c in cmap if c > 0x2FFF and not is_cjk(c)}
    main = sorted(c for c in cmap if MAIN_KANJI[0] <= c <= MAIN_KANJI[1])
    ext = {c for c in cmap if is_cjk(c) and not MAIN_KANJI[0] <= c <= MAIN_KANJI[1]}
    groups = [("latin-symbols", latin), ("kana-fullwidth", kana)]
    total = sum(weights[c] for c in main)
    parts: list[list[int]] = [[] for _ in range(KANJI_PARTS)]
    running = 0
    for cp in main:
        index = min(KANJI_PARTS - 1, running * KANJI_PARTS // total)
        parts[index].append(cp)
        running += weights[cp]
    for i, part in enumerate(parts):
        groups.append((f"kanji-{i + 1}", set(part)))
    groups.append(("kanji-ext", ext))
    return groups


def plan(cmap: set[int], page: set[int], weights: dict[int, int]) -> list[tuple[str, set[int]]]:
    """(塊の名前, 字の集合) の一覧。先頭が page。全部を合わせると cmap に等しく、重ならない"""
    page_set = (page | ALWAYS) & cmap
    chunks = [("page", page_set)]
    for name, group in coarse_groups(cmap, weights):
        rest = group - page_set
        if rest:
            chunks.append((name, rest))
    return chunks


# ---- 作る

def options() -> subset.Options:
    """配っている字体と同じ作り方 (landing_page.make_subset と同じ): 組版の機能も、ヒントも、name 表も外さない"""
    opts = subset.Options()
    opts.layout_features = ["*"]
    opts.name_IDs = ["*"]
    opts.name_languages = ["*"]
    opts.name_legacy = True
    opts.notdef_outline = True
    opts.glyph_names = False
    opts.hinting = True
    opts.flavor = "woff2"
    opts.drop_tables += ["meta"]
    return opts


def make_chunk(source: Path, cps: list[int]) -> bytes:
    font = TTFont(source, recalcTimestamp=False)
    subsetter = subset.Subsetter(options())
    subsetter.populate(unicodes=cps)
    subsetter.subset(font)
    font.flavor = "woff2"
    buf = io.BytesIO()
    font.save(buf)
    return buf.getvalue()


def _job(args: tuple[str, str, str, list[int]]) -> tuple[str, str, str, bytes]:
    face, chunk, source, cps = args
    return face, chunk, source, make_chunk(Path(source), cps)


def ranges_text(cps: set[int], cmap_sorted: list[int]) -> str:
    """unicode-range。フォントに無い字だけが間にあるときは、1 つの範囲につなぐ (CSS が短くなる)。フォントにあるほかの塊の字は跨がない"""
    out: list[tuple[int, int]] = []
    start = prev = None
    for cp in sorted(cps):
        if start is None:
            start = prev = cp
            continue
        nxt = cmap_sorted[bisect.bisect_right(cmap_sorted, prev)]  # prev の次にフォントにある字
        if nxt == cp:
            prev = cp
        else:
            out.append((start, prev))
            start = prev = cp
    if start is not None:
        out.append((start, prev))
    return ",".join(f"U+{a:04X}" if a == b else f"U+{a:04X}-{b:04X}" for a, b in out)


def build(woff2_dir: Path, page: set[int], workers: int | None = None) -> dict:
    """{"css": CSS の文字列, "files": {ファイル名: バイト列}, "meta": 検査のための情報} を返す"""
    sources = {}
    cmaps = {}
    weights = {}
    for face, (filename, _, _) in FACES.items():
        path = woff2_dir / filename
        if not path.is_file():
            raise SystemExit(f"{path}: the release font is missing")
        sources[face] = path
        font = TTFont(path, recalcTimestamp=False)
        cmap = font.getBestCmap()
        cmaps[face] = set(cmap)
        glyf = font["glyf"]
        weights[face] = {cp: len(glyf[name].getCoordinates(glyf)[0]) + 1 if glyf[name].numberOfContours else 1 for cp, name in cmap.items()}
    # ページの字は、4 つの書体のどれにも同じに入れる (フォントに無い字は、その書体では無視)
    plans = {face: plan(cmaps[face], page, weights[face]) for face in FACES}
    jobs = [(face, name, str(sources[face]), sorted(cps)) for face, chunks in plans.items() for name, cps in chunks]
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(_job, jobs))
    data = {(face, chunk): blob for face, chunk, _, blob in results}
    files: dict[str, bytes] = {}
    rules: list[str] = []
    meta = {"chunks": [], "uncovered_page": sorted(page - set().union(*cmaps.values()))}
    for face, chunks in plans.items():
        _, family, weight = FACES[face]
        cmap_sorted = sorted(cmaps[face])
        for name, cps in chunks:
            blob = data[(face, name)]
            filename = f"{face}.{name}.{hashlib.sha256(blob).hexdigest()[:8]}.woff2"
            files[filename] = blob
            rules.append(f'@font-face{{font-family:"{family}";font-weight:{weight};font-style:normal;font-display:swap;'
                         f'src:url("f/{filename}") format("woff2");unicode-range:{ranges_text(cps, cmap_sorted)}}}')
            meta["chunks"].append({"face": face, "chunk": name, "file": filename, "size": len(blob), "cps": sorted(cps)})
    header = ("/* 読書 UD の紹介ページ用の字体。Release の woff2 を、字ごとに分けたもの (組版の機能もヒントも残している)。\n"
              "   配布用のフォントではないので、ダウンロードは Release から。塊の名前は内容のハッシュで変わる。*/\n")
    return {"css": header + "\n".join(rules) + "\n", "files": files, "meta": meta, "cmaps": cmaps, "sources": sources}


# ---- 検査

def check_cmap(result: dict) -> None:
    """(a) 塊の字の合計がフォントの cmap と同じ。塊は重ならない。CSS の範囲も、cmap の字をちょうど 1 つの塊だけが持つ"""
    for face in FACES:
        cmap = result["cmaps"][face]
        seen: set[int] = set()
        for chunk in (c for c in result["meta"]["chunks"] if c["face"] == face):
            cps = set(chunk["cps"])
            if seen & cps:
                raise SystemExit(f"{face}/{chunk['chunk']}: the chunk shares {len(seen & cps)} characters with another chunk")
            seen |= cps
            font = TTFont(io.BytesIO(result["files"][chunk["file"]]))
            actual = set(font.getBestCmap())
            if actual != cps:
                raise SystemExit(f"{chunk['file']}: its cmap differs from the planned characters ({len(actual ^ cps)} differences)")
        if seen != cmap:
            raise SystemExit(f"{face}: the chunks cover {len(seen)} characters, the font has {len(cmap)}")
    # CSS を読み戻して、cmap の字ごとに、範囲に入れる面がちょうど 1 つ (書体ごと)
    covered: dict[tuple[str, int], int] = {}
    chunk_sets = {c["file"]: set(c["cps"]) for c in result["meta"]["chunks"]}
    for rule in result["css"].splitlines():
        match = re.search(r'font-family:"([^"]+)";font-weight:(\d+).*src:url\("f/([^"]+)"\).*unicode-range:(.+)\}$', rule)
        if not match:
            continue
        family, weight, filename, rng = match.groups()
        face = next(f for f, (_, fam, w) in FACES.items() if fam == family and w == int(weight))
        for part in rng.split(","):
            lo, _, hi = part[2:].partition("-")
            for cp in result["cmaps"][face] & set(range(int(lo, 16), int(hi or lo, 16) + 1)):
                covered[(face, cp)] = covered.get((face, cp), 0) + 1
                chunk = next(c for c in result["meta"]["chunks"] if c["file"] == filename)
                if cp not in chunk_sets[filename]:
                    raise SystemExit(f"{filename}: the unicode-range includes U+{cp:04X}, which is in another chunk")
    for face, cmap in result["cmaps"].items():
        bad = [cp for cp in cmap if covered.get((face, cp)) != 1]
        if bad:
            raise SystemExit(f"{face}: {len(bad)} characters are not covered exactly once by the unicode-range (first U+{bad[0]:04X})")


def glyph_signature(font: TTFont, name: str) -> tuple:
    glyf = font["glyf"]
    glyph = glyf[name]
    if glyph.numberOfContours == 0:
        coords, ends, flags = [], [], []
        program = b""
    else:
        coords, ends, flags = glyph.getCoordinates(glyf)
        coords, flags = list(coords), list(flags)
        program = b"" if not hasattr(glyph, "program") or glyph.isComposite() and not glyph.program else glyph.program.getBytecode()
    hmtx = font["hmtx"][name]
    vmtx = font["vmtx"][name] if "vmtx" in font else None
    return coords, list(ends), flags, program, hmtx, vmtx


def check_outlines(result: dict) -> None:
    """(b) 塊の字の輪郭・ヒントの命令・送りが、元のフォントと同じ"""
    for face in FACES:
        source = TTFont(result["sources"][face], recalcTimestamp=False)
        source_cmap = source.getBestCmap()
        for chunk in (c for c in result["meta"]["chunks"] if c["face"] == face):
            font = TTFont(io.BytesIO(result["files"][chunk["file"]]))
            cmap = font.getBestCmap()
            for cp in chunk["cps"]:
                if glyph_signature(font, cmap[cp]) != glyph_signature(source, source_cmap[cp]):
                    raise SystemExit(f"{chunk['file']}: U+{cp:04X} differs from the release font (outline, hinting or metrics)")
            for table in ("fpgm", "prep", "cvt ", "gasp", "GSUB", "GPOS"):
                if (table in font) != (table in source):
                    raise SystemExit(f"{chunk['file']}: the table {table!r} is {'missing' if table in source else 'extra'}")
            # 機能を外していない (配っている字体と同じ作り方): 塊に残る機能は、元の機能のうち、その塊の字に関わるもの
            for table in ("GSUB", "GPOS"):
                if table in source:
                    ours = {r.FeatureTag for r in font[table].table.FeatureList.FeatureRecord}
                    theirs = {r.FeatureTag for r in source[table].table.FeatureList.FeatureRecord}
                    if not ours <= theirs:
                        raise SystemExit(f"{chunk['file']}: {table} has features that the release font does not have: {sorted(ours - theirs)}")


def check_shaping(result: dict) -> None:
    """ページの塊が、元のフォントと同じに組めること (HarfBuzz。libharfbuzz が無ければ飛ばす)"""
    try:
        from harfbuzz_shape import Shaper  # noqa: F401
        from landing_page import VERTICAL_TEXTS, verify_shaping
    except SystemExit:
        print("shaping check skipped: libharfbuzz is not available")
        return
    with tempfile.TemporaryDirectory() as tmp:
        for face, source in result["sources"].items():
            chunk = next(c for c in result["meta"]["chunks"] if c["face"] == face and c["chunk"] == "page")
            plain = Path(tmp) / f"{face}.source.ttf"
            font = TTFont(source, recalcTimestamp=False)
            font.flavor = None
            font.save(plain)
            page_file = Path(tmp) / f"{face}.page.woff2"
            page_file.write_bytes(result["files"][chunk["file"]])
            verify_shaping(plain, page_file, {chr(cp) for cp in chunk["cps"]}, VERTICAL_TEXTS)
    print("the page chunks shape like the release fonts (HarfBuzz)")


def check_budget(result: dict) -> list[str]:
    """(d) 予算"""
    chunks = result["meta"]["chunks"]
    css_gzip = len(gzip.compress(result["css"].encode(), 9, mtime=0))
    lines = []
    for label, faces, budget in (("app pages", APP_FACES, BUDGET_FIRST_LOAD), ("own page", tuple(FACES), BUDGET_FIRST_LOAD_OWN)):
        first = sum(c["size"] for c in chunks if c["chunk"] == "page" and c["face"] in faces)
        lines.append(f"first load ({label}): {first} B of page chunks + {css_gzip} B of CSS (gzip) = {first + css_gzip} B (budget {budget})")
        if first + css_gzip > budget:
            raise SystemExit("; ".join(lines) + ": over the budget")
    if css_gzip > BUDGET_CSS_GZIP:
        raise SystemExit(f"CSS is {css_gzip} B gzipped, over the budget of {BUDGET_CSS_GZIP}")
    biggest = max((c for c in chunks if c["chunk"] != "page"), key=lambda c: c["size"])
    lines.append(f"biggest coarse chunk: {biggest['file']} {biggest['size']} B (budget {BUDGET_COARSE_CHUNK})")
    if biggest["size"] > BUDGET_COARSE_CHUNK:
        raise SystemExit("; ".join(lines) + ": over the budget")
    return lines


def write(result: dict, out: Path) -> None:
    folder = out / "f"
    folder.mkdir(parents=True, exist_ok=True)
    for name, blob in result["files"].items():
        (folder / name).write_bytes(blob)
    (out / CSS_NAME).write_text(result["css"], encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--woff2-dir", type=Path, required=True, help="リリースの woff2 4 つのフォルダ")
    parser.add_argument("--pages-dir", type=Path, required=True, help="各リポジトリの紹介ページを置いたフォルダ")
    parser.add_argument("--out", type=Path, help="書き出し先 (_site/web)")
    parser.add_argument("--repos", nargs="+", default=REPOS)
    parser.add_argument("--check", action="store_true", help="何も書き出さず、2 回作って全部の検査をする")
    args = parser.parse_args()
    if args.check == bool(args.out):
        parser.error("give exactly one of --check and --out")

    page = page_codepoints(args.pages_dir, args.repos)
    print(f"page characters: {len(page)}")
    first = build(args.woff2_dir, page)
    check_cmap(first)
    for line in check_budget(first):
        print(line)
    if args.check:
        second = build(args.woff2_dir, page)
        if first["css"] != second["css"] or first["files"].keys() != second["files"].keys() or any(
                first["files"][name] != second["files"][name] for name in first["files"]):
            raise SystemExit("two builds from the same input differ")
        print(f"two builds are identical ({len(first['files'])} chunks)")
        check_outlines(first)
        print("outlines, hinting and metrics of every chunk match the release fonts")
        check_shaping(first)
    else:
        write(first, args.out)
        print(f"wrote {len(first['files'])} chunks and {CSS_NAME} to {args.out}")
    if first["meta"]["uncovered_page"]:
        print(f"note: {len(first['meta']['uncovered_page'])} page characters are not in any font (shown in a fallback font)")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.exit(main())
