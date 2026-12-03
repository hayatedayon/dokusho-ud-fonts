"""GitHub Pages のトップになる、フォントの紹介のページを作る。日本語は index.html、英語は en/index.html。

pages_site.py が _site/ に fonts/ と sources/ の TTF を置いたあとに呼ぶ。ページで使う字だけを
WOFF2 のサブセットにして _site/landing/ に置く (フォント全体は読み込まない)。外部の資源は使わない。
版の番号は spec.py の VERSION、使い方の CSS は README.md と README.en.md から取る。

    python3 scripts/landing_page.py   # 先に pages_site.py で _site/ を作っておく

ページは言語ごとに 1 つの URL に分け、出力の段階で片方の言語だけにする (LANG と BASE をページごとに切り替えて組む)。
フォントのサブセットはページごとに作る (英語のページは字が少なく、読み込みが小さくなる)。
"""

import hashlib
import shutil
import html
import re
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont

import spec

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "_site"
PAGES = "https://hayatedayon.github.io/dokusho-ud-fonts/"
REPOSITORY = "https://github.com/hayatedayon/dokusho-ud-fonts"
RELEASES = f"{REPOSITORY}/releases/latest"
READER = "https://hayatedayon.github.io/hayate-reader/"
LIBRARY = "https://hayatedayon.github.io/hayate-library/"
SBOM_JA = f"{REPOSITORY}/blob/main/README.md#sbom-と証明"
SBOM_EN = f"{REPOSITORY}/blob/main/README.en.md#sbom-and-attestations"

TITLE = {"ja": "読書 UD", "en": "Dokusho UD"}
DESCRIPTION = {"ja": "本を読むためのフォントです。縦書きでも横書きでも、印刷された日本語の本と同じ組み方になります。",
               "en": "Fonts for reading books. Text is set the way printed Japanese books are, both horizontally and vertically."}

# パブリックドメイン (夏目漱石は 1916 年没)。『草枕』の冒頭。60 字なので、1 行 10 字で 6 行にぴったり収まる
KUSAMAKURA = ("山路を登りながら、こう考えた。智に働けば角が立つ。情に棹させば流される。"
              "意地を通せば窮屈だ。とかくに人の世は住みにくい。")
KUSAMAKURA_FULL = KUSAMAKURA + "住みにくさが高じると、安い所へ引き越したくなる。どこへ越しても住みにくいと悟った時、詩が生れて、画が出来る。"
CHARS_PER_LINE = 10
# 縦組で見せる文。ビルドのときに、サブセットが元のフォントと同じに組めることを確かめる
VERTICAL_TEXTS = [KUSAMAKURA, "彼は“本当”だと言った。"]


def ph(text: str) -> str:
    """文節の区切り "|" を、折り返さない <span class="ph"> の境にする (日本語の短い文が語の途中で切れないように)。
    <span> の間に空白は入れないので、コピーや読み上げに記号も空白も出ない。"|" が無い文はそのまま"""
    if "|" not in text:
        return text
    return "".join(f'<span class="ph">{x}</span>' for x in text.split("|") if x)


LANG = "ja"   # 今組んでいるページの言語 (build() が切り替える)
BASE = ""     # このページから見たサイトの根 (日本語は "" 、英語は en/ の下なので "../")


def L(ja: str, en: str) -> str:
    """今のページの言語の文言"""
    return ja if LANG == "ja" else en


def bi(tag: str, ja: str, en: str, cls: str = "", extra: str = "") -> str:
    """今のページの言語の要素 (日本語は文節の区切り ph を入れる)"""
    c = f' class="{cls}"' if cls else ""
    if LANG == "ja":
        inner = "<span>" + ph(ja) + "</span>" if tag == "h2" else ph(ja)
    else:
        inner = en
    return f'<{tag}{c}{extra}>{inner}</{tag}>'


def sample(label_ja: str, label_en: str, body: str, kind: str, style: str = "") -> str:
    """見本の 1 行 (左にラベル)。kind が ud なら元の BIZ UD で組み、読み上げからは外す"""
    hidden = ' aria-hidden="true"' if kind in ("ud", "udp") else ""
    st = f' style="{style}"' if style else ""
    return (f'<div class="row"{hidden}>{bi("span", label_ja, label_en, "lab")}'
            f'<div class="smp {kind}" lang="ja"{st}>{body}</div></div>')


def tate_sample(label_ja: str, label_en: str, body: str, kind: str) -> str:
    """縦組の見本。1 列に収まる高さの版面に置く"""
    hidden = ' aria-hidden="true"' if kind in ("ud", "udp") else ""
    return (f'<div class="pg"{hidden}><div class="frame"><div class="smp {kind} tate" lang="ja">{body}</div></div>'
            f'{bi("span", label_ja, label_en, "lab")}</div>')


def features() -> list[dict]:
    """README の「読書と組版のための調整」から選んだ 6 項目と、実際のフォントで組んだ見本"""
    mixed = "画面に“Hello”と書いた。It’s a book. Alice’s Adventures in Wonderland を読む。"
    quote = "彼は“本当”だと言った。"
    punct = "「『春』。」と彼は言った。（それは二月のこと。）"
    kern = "AVATAR　Wave　Tokyo　T.　P,"
    frac = "1/2　3/4　10/25"
    ruby = "<ruby>山路<rt>やまみち</rt></ruby>を<ruby>登<rt>のぼ</rt></ruby>りながら"
    ud_ja, ours_ja, udp_ja = "元の BIZ UD", "読書 UD", "BIZ UDP"
    ud_en, ours_en, udp_en = "Original BIZ UD", "Dokusho UD", "BIZ UDP"
    return [
        {"ja": "和文と|欧文の|混植",
         "en": "Japanese and Latin together",
         "p_ja": "仮名・漢字・約物は全角のマス目に並び（ベタ組）、欧字は字ごとの幅で組みます。和文の中の英語も、語の途中が空きません。"
                 "欧文の中の記号は BIZ UDP の字にして、<code>It’s</code> や <code>“Hello”</code> の前後が全角ぶん空かないようにしています。"
                 "BIZ UDP は、欧字は読書 UD と同じで、仮名・漢字・約物も字ごとの幅になるため、全角のマス目から外れます。",
         "p_en": "Kana, kanji and punctuation sit on a full-width grid (solid setting), and Latin letters have their own widths, "
                 "so English words inside Japanese text are not split by gaps. Symbols in Latin text take BIZ UDP's glyphs, "
                 "so <code>It’s</code> and <code>“Hello”</code> have no full-width gaps around them. "
                 "BIZ UDP has the same Latin letters as Dokusho UD, but its kana, kanji and punctuation also take their own widths, so they leave the full-width grid.",
         "demo": sample(ud_ja, ud_en, mixed, "ud") + sample(udp_ja, udp_en, mixed, "udp") + sample(ours_ja, ours_en, mixed, "ours")},
        {"ja": "縦組の|引用符",
         "en": "Quotation marks in vertical text",
         "p_ja": "縦組では、引用符を縦組の括弧類である 〝 〟 の形で組みます。文字は変わらないので、コピーや検索に影響しません。",
         "p_en": "In vertical text, quotation marks take the forms of the vertical quotes 〝 〟. "
                 "The text itself does not change, so copying and searching are not affected.",
         "demo": '<div class="pair">' + tate_sample(ud_ja, ud_en, quote, "ud")
                 + tate_sample(ours_ja, ours_en, quote, "ours") + "</div>"},
        {"ja": "続いた|約物の|詰め",
         "en": "Trimming consecutive punctuation",
         "p_ja": "続いた括弧や句読点の間を、本と同じように詰められます（<code>halt</code>・<code>vhal</code>・<code>chws</code>・<code>vchw</code>）。"
                 "見出し向けの詰め組（<code>palt</code>・<code>vpal</code>）もあります。",
         "p_en": "Consecutive brackets and punctuation can be trimmed as in printed books (<code>halt</code>, <code>vhal</code>, "
                 "<code>chws</code>, <code>vchw</code>), and headings can use proportional setting (<code>palt</code>, <code>vpal</code>).",
         "demo": sample(ud_ja, ud_en, punct, "ud", "text-spacing-trim:space-all")
                 + sample(ours_ja + "（chws）", ours_en + " (chws)", punct, "ours",
                          'text-spacing-trim:space-all;font-feature-settings:&quot;chws&quot; 1')},
        {"ja": "欧字の|カーニング",
         "en": "Latin kerning",
         "p_ja": "欧字の頻出ペアを控えめに詰めるカーニングが、既定で有効です。<code>T.</code>・<code>P,</code> のような、欧字と句読点の間も詰めます。"
                 "BIZ UD にも BIZ UDP にもカーニングはなく、字の形と幅は BIZ UDP と同じなので、下の BIZ UDP との差がカーニングです。",
         "p_en": "Latin kerning for frequent pairs is on by default. It also tightens letters before punctuation, as in <code>T.</code> and <code>P,</code>. "
                 "Neither BIZ UD nor BIZ UDP has kerning, and the letter shapes and widths are the same as BIZ UDP's, so the difference from BIZ UDP below is the kerning.",
         "demo": sample(udp_ja, udp_en, kern, "udp", "font-size:1.35em") + sample(ours_ja, ours_en, kern, "ours", "font-size:1.35em")},
        {"ja": "分数・上付き・|下付き・|等幅の数字",
         "en": "Fractions, scripts and tabular figures",
         "p_ja": "分数、上付き、下付き、等幅の数字、縦中横に使える半角の英数字（<code>hwid</code>）を組めます。"
                 "下は <code>frac</code> を指定した分数と、上付き・下付きの字です。",
         "p_en": "Fractions, superscripts, subscripts, tabular figures and half-width alphanumerics for tate-chu-yoko (<code>hwid</code>) "
                 "are available. Below are fractions with <code>frac</code>, and superscripts and subscripts.",
         "demo": sample(ud_ja + "（frac）", ud_en + " (frac)", frac, "ud", 'font-size:1.6em;font-feature-settings:&quot;frac&quot; 1')
                 + sample(ours_ja + "（frac）", ours_en + " (frac)", frac, "ours", 'font-size:1.6em;font-feature-settings:&quot;frac&quot; 1')
                 + sample(ours_ja, ours_en, "H₂O　10⁻³　x²　m³", "ours", "font-size:1.6em")},
        {"ja": "選べる|字形",
         "en": "Selectable glyph forms",
         "p_ja": "和文引用符（<code>ss01</code>）、欧文記号（<code>ss02</code>）、ルビ仮名の試作（<code>ss03</code>）を、必要なときだけ選べます。"
                 "<code>ss03</code> は実寸で比較するための試作です。",
         "p_en": "Japanese quotation marks (<code>ss01</code>), Latin symbols (<code>ss02</code>) and a ruby kana trial (<code>ss03</code>) "
                 "can be selected when needed. <code>ss03</code> is a trial for comparing at actual sizes.",
         "demo": sample("通常", "Default", ruby, "ours", "font-size:1.9em") + sample("<code>ss03</code>（試作）", "<code>ss03</code> (trial)", ruby, "ours",
                                                                                "font-size:1.9em;font-feature-settings:&quot;ss03&quot; 1")},
    ]


TRY_TEXT = "山路を登りながら、こう考えた。It’s a “book”.\nAVATAR Wave Tokyo T. P, 0123456789"
STYLE_SAMPLE = "山路を登りながら、こう考えた。It’s a book."

def full_fonts() -> dict[str, tuple[str, int]]:
    """試し書きだけが読み込む、完全な WOFF2。読書 UD と元の BIZ UD の明朝・ゴシックの標準 (名前は内容のハッシュ付き)。
    ページの最初の読み込みには入らない (試し書きのボタンを押したときに JavaScript が取る)"""
    folder = SITE / "landing"
    folder.mkdir(parents=True, exist_ok=True)
    jobs = {
        "ours-mincho": SITE / "fonts" / spec.output_name(spec.FAMILIES[0], "Regular"),
        "ours-gothic": SITE / "fonts" / spec.output_name(spec.FAMILIES[1], "Regular"),
        "ud-mincho": SITE / "sources" / f"{spec.FAMILIES[0]['ud']}-Regular.ttf",
        "ud-gothic": SITE / "sources" / f"{spec.FAMILIES[1]['ud']}-Regular.ttf",
        "udp-mincho": SITE / "sources" / f"{spec.FAMILIES[0]['udp']}-Regular.ttf",
        "udp-gothic": SITE / "sources" / f"{spec.FAMILIES[1]['udp']}-Regular.ttf",
    }
    out = {}
    for key, source in jobs.items():
        font = TTFont(source, recalcTimestamp=False)
        font.flavor = "woff2"
        tmp = folder / f"full-{key}.woff2"
        font.save(tmp)
        digest = hashlib.sha256(tmp.read_bytes()).hexdigest()[:8]
        final = folder / f"full-{key}.{digest}.woff2"
        tmp.replace(final)
        out[key] = (final.name, final.stat().st_size)
    return out


def styles_section() -> str:
    """書体の一覧: 明朝 Regular・Bold、ゴシック Regular・Bold を、それぞれの書体で組む"""
    tiles = "".join(
        f'<div class="fam"><div class="cap2"><span>{bi("span", ja, en)}</span><span>48px</span></div>'
        f'<div class="fam-s {cls}" lang="ja">{STYLE_SAMPLE}</div></div>'
        for cls, ja, en in (("fm", "読書 UD明朝 Regular", "Dokusho UD Mincho Regular"), ("fmb tm", "読書 UD明朝 Bold", "Dokusho UD Mincho Bold"),
                            ("fg", "読書 UDゴシック Regular", "Dokusho UD Gothic Regular"), ("fgb gb", "読書 UDゴシック Bold", "Dokusho UD Gothic Bold")))
    return f'''
<section id="styles">
{bi("h2", "書体の一覧", "The styles", extra=' data-sub="Styles"')}
{bi("p", "明朝とゴシックの Regular と Bold を、|それぞれの書体で|組みました。", "Mincho and Gothic, in Regular and Bold, each set in its own style.", "intro")}
<div class="fams">{tiles}</div>
</section>
'''


EXAMPLES = [
    ("kusa", "『草枕』", "Kusamakura", KUSAMAKURA),
    ("mix", "和欧混植", "Japanese and Latin", "画面に“Hello”と書いた。It’s a book. Alice’s Adventures in Wonderland を読む。"),
    ("num", "数字と分数", "Figures and fractions", "1/2　3/4　10/25　H₂O　10⁻³　x²　0123456789"),
    ("lat", "欧文", "Latin", "AVATAR Wave Tokyo T. P, Alice’s Adventures in Wonderland"),
]


def try_section(full: dict[str, tuple[str, int]]) -> str:
    ex_buttons = "".join(f'<button type="button" data-ex="{k}">{bi("span", ja, en)}</button>' for k, ja, en, _ in EXAMPLES)
    ex_templates = "".join(f'<template data-extext="{k}">{text}</template>' for k, _, _, text in EXAMPLES)
    targets = "".join(f'<button type="button" data-trytarget="{v}" aria-pressed="{"true" if v == "ud" else "false"}">'
                      f'{L(ja, en)}</button>'
                      for v, ja, en in (("ud", "元の BIZ UD", "Original BIZ UD"), ("udp", "BIZ UDP", "BIZ UDP")))
    attrs = " ".join(f'data-{k}="{BASE}landing/{name}"' for k, (name, _) in full.items())
    faces = "".join(f'<button type="button" data-tryface="{v}" aria-pressed="{"true" if v == "mincho" else "false"}">'
                    f'{L(ja, en)}</button>'
                    for v, ja, en in (("mincho", "明朝", "Mincho"), ("gothic", "ゴシック", "Gothic")))
    msg = {"loading": bi("span", "読み込み中…", "Loading…"),
           "done": bi("span", "読み込みました。", "Loaded."),
           "fail": bi("span", "読み込めませんでした。", "Could not load the fonts.")}
    texts = "".join(f'<template data-msg="{k}">{v}</template>' for k, v in msg.items())
    return f"""
<section id="try">
{bi("h2", "試し書き", "Try your own text", extra=' data-sub="Try it"')}
{bi("p", "好きな文を打ち、|境目を動かして、|読書 UD と BIZ UD を|見比べられます。", "Type any text and move the boundary to compare Dokusho UD with BIZ UD.", "intro")}
<p class="nojs note">{L("試し書きには JavaScript が必要です。", "Trying your own text needs JavaScript.")}</p>
<div class="try js-only" data-face="mincho" {attrs} data-target="ud">
<label class="lab" for="try-text">{bi("span", "試す文", "Text to try")}</label>
<p id="try-scope" class="note">{bi("span", "このページに収録した文字を試せます。", "You can try the characters included on this page.")}
{bi("span", "収録していない文字は別のフォントで表示されます。", "Other characters appear in a different font.")}</p>
<button id="try-load" class="btn" type="button">{bi("span", "完全なフォントを読み込む|（約 4〜6 MB）", 'Load the complete fonts <span class="ph">(about 4–6 MB)</span>')}</button>
<p id="try-status" class="note" role="status" aria-live="polite"></p>
<textarea id="try-text" rows="3" lang="ja" aria-describedby="try-scope">{TRY_TEXT}</textarea>
<div class="ex" role="group" aria-label="{L('例文', 'Examples')}">{ex_buttons}</div>{ex_templates}
<div class="try-ctl">
<label class="lab" for="try-size">{bi("span", "大きさ", "Size")}</label><input id="try-size" type="range" min="12" max="96" value="32"><output id="try-size-out" for="try-size">32px</output>
<label class="chk"><input id="try-vert" type="checkbox"> {bi("span", "縦書き", "Vertical")}</label>
<div class="grp" role="group" aria-label="{L('書体', 'Typeface')}">{faces}</div>
<span class="lab">{bi("span", "比べる相手", "Compare with")}</span><div class="grp" role="group" aria-label="{L('比べる相手', 'Compare with')}">{targets}</div>
</div>
{texts}
<p class="note hint">{bi("span", "境目は、ドラッグするか、スライダーを矢印キーで動かします。", "Drag the boundary, or move the slider with the arrow keys.")}</p>
<div class="cmp" id="cmp">
<div class="cmp-box" id="cmp-box">
<div class="cmp-scroll"><div class="cmp-content">
<div class="cmp-layer cmp-ud ud udp" id="try-ud" lang="ja" aria-hidden="true">{TRY_TEXT}</div>
<div class="cmp-layer cmp-ours" id="try-ours" lang="ja" aria-hidden="true">{TRY_TEXT}</div>
</div></div>
<span class="cmp-tag cmp-tag-l">{bi("span", "読書 UD", "Dokusho UD")}</span><span class="cmp-tag cmp-tag-r"><span class="tg-ud">{bi("span", "元の BIZ UD", "Original BIZ UD")}</span><span class="tg-udp">BIZ UDP</span></span>
<span class="cmp-line" aria-hidden="true"><span class="cmp-knob"></span></span>
</div>
<input id="cmp-pos" class="cmp-pos" type="range" min="0" max="100" value="50" aria-label="{L('境目の位置', 'Boundary position')}">
</div>
<p class="note">{bi("span", "欧字の詰めを比べるときは、BIZ UDP を選びます。", "To compare Latin spacing, choose BIZ UDP.")}</p>
<div class="try-cols nojs-cols">
<div><span class="lab">{bi("span", "読書 UD", "Dokusho UD")}</span><div class="try-out fb-ours" lang="ja">{TRY_TEXT}</div></div>
<div><span class="lab">{bi("span", "元の BIZ UD", "Original BIZ UD")}</span><div class="try-out fb-ud ud" lang="ja" aria-hidden="true">{TRY_TEXT}</div></div>
</div>
</div>
</section>

{styles_section()}

"""


def usage_css(readme: str, heading: str) -> str:
    """README の「使い方」の最初の CSS のコードブロック"""
    start = readme.index(heading)
    match = re.search(r"```css\n(.*?)```", readme[start:], flags=re.S)
    if not match:
        raise SystemExit(f"{heading}: the CSS example was not found")
    return match.group(1).rstrip("\n")


STYLE = """
:root{--bg:#f6f1e7;--ink:#1c1a17;--muted:#5a5348;--rule:#cfc6b2;--strong:#1c1a17;--band:#ece5d6;--card:#fbf8f1;--accent:#3a352d;--btn-bg:#3a352d;--btn-ink:#f6f1e7;--code:#ebe4d3;--input-edge:#827660;--gridimg:GRIDLIGHT;
--ours:"Dokusho UD Mincho",serif;--ud:"BIZ UD Mincho",serif;--udp:"BIZ UDP Mincho",serif;--head:"Dokusho UD Gothic",sans-serif;color-scheme:light}
:root[data-face=gothic]{--ours:"Dokusho UD Gothic",sans-serif;--ud:"BIZ UD Gothic",sans-serif;--udp:"BIZ UDP Gothic",sans-serif}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#181613;--ink:#ece6d8;--muted:#b3ab9b;--rule:#3c382f;--strong:#ece6d8;--band:#211f1a;--card:#26231e;--accent:#d9d1bf;
--btn-bg:#d9d1bf;--btn-ink:#181613;--code:#24211c;--input-edge:#8f8472;--gridimg:GRIDDARK;color-scheme:dark}}
:root[data-theme=dark]{--bg:#181613;--ink:#ece6d8;--muted:#b3ab9b;--rule:#3c382f;--strong:#ece6d8;--band:#211f1a;--card:#26231e;--accent:#d9d1bf;--btn-bg:#d9d1bf;--btn-ink:#181613;
--code:#24211c;--input-edge:#8f8472;--gridimg:GRIDDARK;color-scheme:dark}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--ours);font-size:1rem;line-height:1.95;overflow-wrap:anywhere;line-break:strict}
a{color:var(--accent);text-underline-offset:.25em;text-decoration-thickness:1px}
a:focus-visible,button:focus-visible{outline:3px solid var(--accent);outline-offset:3px}
code,pre{font-family:ui-monospace,"SFMono-Regular",Menlo,Consolas,monospace;font-size:.86em;line-height:1.6}
code{background:var(--code);padding:.05em .35em;white-space:nowrap}
h1,h2,h3,.btn,.lab,.bar,.mark,.note{font-family:var(--head)}
h1,h2,h3{text-wrap:balance}
.wrap{max-width:70rem;margin:0 auto;padding-inline:max(16px,env(safe-area-inset-left,0px)) max(16px,env(safe-area-inset-right,0px))}
.skip{position:absolute;left:-999px;top:0;background:var(--bg);padding:.5rem 1rem;z-index:3}
.skip:focus{left:0}
.top{display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:.5rem 2rem;padding-top:1.25rem}
.mark{font-weight:700;font-size:.95rem;letter-spacing:.04em}
.series ul{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:0 .25rem}
.series a{display:inline-flex;align-items:center;min-height:2.75rem;padding:.4rem .8rem;color:var(--muted);text-decoration:none;font-family:var(--head);font-size:.92rem;line-height:1.4;border-bottom:3px solid transparent}
.series a:hover{color:var(--ink)}
.series a[aria-current]{color:var(--ink);font-weight:700;border-bottom-color:var(--accent)}
.bar{display:flex;flex-wrap:wrap;gap:.25rem 1.75rem;font-size:.85rem;line-height:1.4}
.bar .needjs{display:none}
.js .bar .needjs{display:flex}
.grp{display:flex;gap:.25rem}
.grp a,.grp button{font:inherit;color:var(--muted);background:none;border:0;border-bottom:2px solid transparent;padding:.55rem .6rem;min-height:2.5rem;cursor:pointer;text-decoration:none;display:inline-flex;align-items:center}
.grp [aria-pressed=true],.grp [aria-current=true]{color:var(--ink);border-bottom-color:var(--accent)}
.langhint{background:var(--band);border-bottom:1px solid var(--rule);font-family:var(--head);font-size:.92rem;line-height:1.6}
.langhint[hidden]{display:none}
.langhint .wrap{display:flex;align-items:center;justify-content:space-between;gap:.5rem 1rem}
.langhint p{margin:0;padding:.55rem 0}
.langhint a{font-weight:700;white-space:nowrap}
.langhint button{font:inherit;font-size:1.25rem;line-height:1;color:var(--muted);background:none;border:0;cursor:pointer;min-width:2.75rem;min-height:2.75rem;flex:none}
.langhint button:hover{color:var(--ink)}
.hero{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:3rem 5rem;align-items:start;padding:5rem 0 6rem}
h1{margin:0 0 2rem;font-size:clamp(1.9rem,4vw,3rem);line-height:1.35;font-weight:700;letter-spacing:.01em}
html[lang=en] h1{font-size:clamp(1.7rem,3.2vw,2.4rem)}
h1 span{display:inline-block}
h1 .tm{font-family:"Dokusho UD Mincho",serif;font-weight:700;letter-spacing:.02em}
.lead{font-size:clamp(1.2rem,2vw,1.5rem);line-height:1.8;margin:0 0 1rem}
.sub{color:var(--muted);margin:0 0 2.5rem;font-size:.95rem;line-height:1.95;max-width:36em}
.actions{display:flex;flex-wrap:wrap;gap:1rem 2rem;align-items:center}
.btn{display:inline-flex;flex-direction:column;background:var(--btn-bg);color:var(--btn-ink);text-decoration:none;padding:.9rem 1.6rem;font-weight:700;font-size:1.1rem;line-height:1.5}
.btn small{font-weight:400;font-size:.78rem}
.btn:hover{filter:brightness(1.1)}
figure{margin:0}
.tate-fig{width:12em;max-width:100%;justify-self:end;font-size:26px}
.tate-body{writing-mode:vertical-rl;font-feature-settings:"vert" 1;line-height:2;height:10em;width:12em;
background-image:var(--gridimg);
background-size:2em 1em;background-position:right top;box-shadow:inset 0 -1px 0 var(--rule)}
.tate-body p{margin:0}
figcaption{color:var(--muted);font-size:.85rem;margin-top:1.25rem;line-height:1.8;width:min(30rem,100%)}
section{padding:0 0 6rem}
h2{font-size:clamp(1.4rem,2.6vw,1.9rem);font-weight:700;margin:0 0 1rem;line-height:1.5}
.intro{color:var(--muted);margin:0 0 3.5rem;max-width:38em;font-size:.95rem}
.list{display:flex;flex-direction:column;gap:4rem;list-style:none;margin:0;padding:0}
.card{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:1.25rem 4rem;align-items:start}
h3{font-size:1.15rem;margin:0 0 .75rem;line-height:1.6;font-weight:700}
.card p{margin:0;font-size:.95rem;line-height:1.95;max-width:38em}
.demo{min-width:0}
.row{display:grid;grid-template-columns:7.5rem minmax(0,1fr);gap:0 1rem;align-items:baseline;padding:.55rem 0}
.lab{font-size:.8rem;color:var(--muted);line-height:1.7}
.smp{font-size:1.15rem;line-height:1.9;min-width:0}
.smp.ud{font-family:var(--ud)}
.smp.udp{font-family:var(--udp)}
.smp.ours{font-family:var(--ours)}
.smp rt{font-size:.5em}
.pair{display:flex;flex-wrap:wrap;gap:2.5rem}
.pg{display:flex;flex-direction:column;gap:.75rem;align-items:flex-start}
.pg .frame{border:1px solid var(--rule);padding:.9rem .6rem}
.smp.tate{writing-mode:vertical-rl;font-feature-settings:"vert" 1;height:12em;width:1.9em;font-size:1.5rem;line-height:1.9;margin:0}
.usage{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:1.25rem 4rem;align-items:start}
.usage p{margin:0;color:var(--muted);font-size:.95rem}
pre{margin:0;background:var(--code);padding:1.1rem 1.25rem;overflow-x:auto;max-width:100%;white-space:pre}
pre code{background:none;padding:0;white-space:pre;font-size:.82rem}
.links{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(15rem,1fr));gap:1.25rem 3rem}
.links a{display:block;color:var(--ink);text-decoration:none;line-height:1.8;font-family:var(--head);font-weight:700}
.links a:hover{color:var(--accent);text-decoration:underline}
.links small{display:block;color:var(--muted);font-size:.78rem;line-height:1.7;font-weight:400;font-family:var(--ours)}
footer{padding:0 0 4rem;color:var(--muted);font-size:.85rem;line-height:1.9;max-width:44em}
footer p{margin:0 0 .4rem}
.codes{position:relative;min-width:0}
.copy{display:block;margin:.5rem 0 0 auto;font:inherit;font-family:var(--head);font-size:.8rem;background:var(--bg);color:var(--ink);border:1px solid var(--rule);padding:.35rem .8rem;min-height:2.5rem;cursor:pointer}
.copy:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
.js-only{display:none}
.js .js-only{display:block}
html.js .nojs{display:none!important}
.try label.lab{display:block;margin:0 0 .25rem}
.try textarea{width:100%;font:inherit;font-size:1.05rem;line-height:1.8;color:var(--ink);background:var(--code);border:1px solid var(--input-edge);padding:.75rem 1rem;resize:vertical}
#try-scope{margin:.25rem 0 .5rem}
#try-status{margin:.25rem 0 .75rem}
#try-status:empty{margin:.75rem 0 0}
.try textarea:focus-visible,.try input:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.try-ctl{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem 1.5rem;margin:1rem 0}
.try-ctl .lab{display:inline;margin:0}
.try-ctl input[type=range]{width:min(16rem,60vw);accent-color:var(--accent)}
.try-ctl output{font-family:var(--head);font-size:.85rem;min-width:3.5em}
.chk{font-family:var(--head);font-size:.85rem;display:inline-flex;align-items:center;gap:.4rem;min-height:2.5rem}
.try .btn{border:0;cursor:pointer}
.try .btn[disabled]{opacity:.55;cursor:wait}
.try-cols{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1.5rem 2.5rem;margin-top:1rem}
.try-out{font-size:var(--try-size,32px);line-height:1.8;white-space:pre-wrap;border-top:1px solid var(--rule);padding-top:.5rem;overflow-wrap:anywhere;min-height:2.2em}
.fb-ours{font-family:"Dokusho UD Mincho",serif}
.fb-ud{font-family:"BIZ UD Mincho",serif}
.js .nojs-cols{display:none}
.cmp{display:none;margin-top:1rem}
.js .cmp{display:block}
.cmp-box{position:relative;border:1px solid var(--rule);background:var(--bg);touch-action:pan-y;cursor:ew-resize;overflow:hidden;--pos:50%}
.cmp-content{display:grid;grid-template-columns:minmax(0,1fr);direction:ltr}
.cmp-layer{grid-area:1/1;overflow:hidden;font-size:var(--try-size,32px);line-height:1.8;white-space:pre;padding:2.6rem 1rem 1rem;min-height:5em}
.cmp-ours{font-family:"Try Dokusho UD Mincho","Dokusho UD Mincho",serif;background:var(--bg);clip-path:inset(0 calc(100% - var(--clip,var(--pos))) 0 0)}
.cmp-ud{font-family:"Try BIZ UD Mincho","BIZ UD Mincho",serif}
.cmp[data-target=udp] .cmp-ud{font-family:"Try BIZ UDP Mincho","BIZ UDP Mincho",serif}
.cmp[data-face=gothic] .cmp-ours{font-family:"Try Dokusho UD Gothic","Dokusho UD Gothic",sans-serif}
.cmp[data-face=gothic] .cmp-ud{font-family:"Try BIZ UD Gothic","BIZ UD Gothic",sans-serif}
.cmp[data-face=gothic][data-target=udp] .cmp-ud{font-family:"Try BIZ UDP Gothic","BIZ UDP Gothic",sans-serif}
.cmp .tg-udp{display:none}
.cmp[data-target=udp] .tg-udp{display:inline}
.cmp[data-target=udp] .tg-ud{display:none}
.cmp[data-vert]{width:fit-content;max-width:100%;min-width:min(20rem,100%)}
.cmp-scroll{overflow-x:auto}
.cmp[data-vert] .cmp-scroll{direction:rtl}
.cmp[data-vert] .cmp-content{min-width:var(--vert-width,0px)}
.cmp[data-vert] .cmp-box[data-overflow]{touch-action:pan-x pan-y}
.cmp[data-vert] .cmp-box[data-overflow] .cmp-knob{pointer-events:auto;touch-action:none}
.cmp[data-vert] .cmp-layer{writing-mode:vertical-rl;font-feature-settings:"vert" 1;padding:2.6rem 1rem 1rem;min-height:0;height:min(24em,70vh)}
.cmp-tag{position:absolute;top:.5rem;font-family:var(--head);font-size:.8rem;line-height:1.5;color:var(--bg);background:var(--ink);padding:.1rem .6rem;pointer-events:none;max-width:48%}
.cmp-tag-l{left:.5rem}
.cmp-tag-r{right:.5rem}
.cmp-line{position:absolute;top:0;bottom:0;left:var(--pos);width:0;border-left:2px solid var(--accent);pointer-events:none}
.cmp-knob{position:absolute;top:50%;left:-12px;width:22px;height:22px;margin-top:-11px;border-radius:50%;background:var(--accent);border:2px solid var(--bg)}
.cmp-knob::before{content:"";position:absolute;inset:-11px}
.cmp-pos{display:block;width:100%;margin:.5rem 0 0;accent-color:var(--accent);min-height:2.75rem}
.cmp-pos:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.hint{margin:.25rem 0 0}
.smp.m{font-family:"Dokusho UD Mincho",serif}
.smp.g{font-family:"Dokusho UD Gothic",sans-serif}
@media (min-width:24rem){.tate-fig{font-size:28px}}
@media (min-width:28rem){.tate-fig{font-size:32px}}
@media (min-width:36rem){.tate-fig{font-size:36px}}
@media (min-width:52rem){.tate-fig{font-size:28px}}
@media (min-width:64rem){.tate-fig{font-size:32px}}
@media (min-width:70rem){.tate-fig{font-size:36px}}
@media (min-width:76rem){.tate-fig{font-size:40px}}
@media (max-width:52rem){
.hero{grid-template-columns:minmax(0,1fr);padding:2.5rem 0 4rem;gap:3rem}
.tate-fig{justify-self:start}
.row{grid-template-columns:minmax(0,1fr);gap:0}
.card,.usage{grid-template-columns:minmax(0,1fr)}
.list{gap:3rem}
section{padding-bottom:4rem}
.pair{gap:1.5rem}
.try-cols{grid-template-columns:minmax(0,1fr)}
}

main{counter-reset:sec}
section>h2{counter-increment:sec;border-top:3px solid var(--strong);padding-top:.9rem;margin-bottom:1.5rem;display:flex;flex-wrap:wrap;align-items:baseline;gap:.15rem 1.1rem}
section>h2::before{content:counter(sec,decimal-leading-zero);font-family:var(--head);font-size:.95rem;font-weight:400;color:var(--muted);letter-spacing:.08em}
html[lang=ja] section>h2[data-sub]::after{content:attr(data-sub);margin-left:auto;font-family:var(--head);font-size:.72rem;font-weight:400;letter-spacing:.14em;text-transform:uppercase;color:var(--muted)}
.card{border-top:1px solid var(--rule);padding-top:1.5rem}
.series ul{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:0 .25rem}
.series a{display:inline-flex;align-items:center;min-height:2.75rem;padding:.4rem .8rem;color:var(--muted);text-decoration:none;font-family:var(--head);font-size:.92rem;line-height:1.4;border-bottom:3px solid transparent}
.series a:hover{color:var(--ink)}
.series a[aria-current]{color:var(--ink);font-weight:700;border-bottom-color:var(--accent)}
.ph{display:inline-block}
.sicon{width:22px;height:22px;margin-right:.5rem;flex:none}
.sglyph{width:22px;height:22px;margin-right:.5rem;border-radius:5px;flex:none;display:inline-grid;place-items:center;background:var(--ink);color:var(--bg);font-family:var(--head);font-weight:400;font-size:.8rem;line-height:1}
.sxs{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1.25rem}
.sx{display:flex;align-items:center;gap:1rem;border:1px solid var(--rule);background:var(--card);padding:1.1rem 1.25rem;text-decoration:none;color:var(--ink);min-height:5rem}
.sx:hover{border-color:var(--accent)}
.sx[aria-current]{border-color:var(--strong)}
.sx .sicon,.sx .sglyph{width:40px;height:40px;margin:0;font-size:1.3rem}
.sx .sglyph{border-radius:9px}
.sx-t{display:flex;flex-direction:column;min-width:0}
.sx-t strong{font-family:var(--head);font-size:1.05rem}
.sx-t small{color:var(--muted);font-size:.82rem;line-height:1.6}
h1{font-size:clamp(2.2rem,5vw,4.2rem);line-height:1.2}
h1 span{max-width:100%}
html[lang=en] h1{font-size:clamp(1.9rem,4.4vw,3.6rem)}
html[lang=en] h1 span{display:inline}
.hero{padding:3.5rem 0 5rem}
.read{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2rem 3rem;align-items:start;background:var(--card);border:1px solid var(--rule);padding:2rem}
.read .h{font-size:1.15rem;line-height:2;max-width:26em;margin:0}
.read .v{writing-mode:vertical-rl;font-feature-settings:"vert" 1;font-size:1.15rem;line-height:2;height:15em;width:10em;max-width:100%;margin:0}
.read .cap{display:block;font-family:var(--head);font-size:.75rem;color:var(--muted);letter-spacing:.08em;margin-bottom:.5rem}
@media (max-width:52rem){.sxs{grid-template-columns:minmax(0,1fr)}.read{grid-template-columns:minmax(0,1fr)}}

@media (max-width:40rem){
.grp a,.grp button,.langhint a{display:inline-flex;align-items:center;justify-content:center;min-width:2.75rem;min-height:2.75rem}
.langhint p{padding:.25rem 0}

.actions a:not(.btn){display:inline-flex;align-items:center;min-height:2.75rem}
.copy,.chk,.try-ctl input[type=range]{min-height:2.75rem}
.cmp-layer,.cmp[data-vert] .cmp-layer{padding-top:3.5rem}
.series a{padding:.4rem .6rem;font-size:.88rem}
}
.hero-sample{display:none}
.giant{font-family:"Dokusho UD Mincho",serif;font-size:clamp(11rem,30vw,26rem);line-height:.95;color:var(--strong);align-self:center;justify-self:end;margin-right:-.05em;user-select:none}
.facts{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1rem 2rem;margin:0 0 5rem;padding:1.1rem 0 0;border-top:1px solid var(--rule)}
.facts dt{font-family:var(--head);font-size:.72rem;letter-spacing:.12em;color:var(--muted);margin:0 0 .15rem}
.facts dd{margin:0;font-family:var(--head);font-size:.95rem}
.cap2{display:flex;justify-content:space-between;gap:1rem;font-family:var(--head);font-size:.75rem;letter-spacing:.06em;color:var(--muted);margin-bottom:.4rem}
.fams{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:2rem}
.fam{border-top:1px solid var(--rule);padding-top:.7rem}
.fam-s{font-size:3rem;line-height:1.4}
.fm{font-family:"Dokusho UD Mincho",serif}
.fmb{font-family:"Dokusho UD Mincho",serif;font-weight:700}
.fg{font-family:"Dokusho UD Gothic",sans-serif}
.fgb{font-family:"Dokusho UD Gothic",sans-serif;font-weight:700}
.ex{display:flex;flex-wrap:wrap;gap:.5rem;margin:.5rem 0 1rem}
.ex button{font:inherit;font-family:var(--head);font-size:.85rem;color:var(--ink);background:none;border:1px solid var(--rule);padding:.35rem .9rem;min-height:2.75rem;cursor:pointer}
.ex button:hover{border-color:var(--accent)}
@media (max-width:52rem){.facts{grid-template-columns:repeat(2,minmax(0,1fr))}.fams{grid-template-columns:minmax(0,1fr)}.giant{display:none}.hero{grid-template-columns:minmax(0,1fr)}
.hero-sample{display:block;font-family:"Dokusho UD Mincho",serif;font-size:clamp(1.5rem,6vw,2.75rem);line-height:1.25;margin:1rem 0 1.5rem;white-space:nowrap}}
"""



def _grid(color: str) -> str:
    """字の格子 (1 字 = 1 em の升目。升の左右の線は列の中央から 0.5 em ずつ) の SVG。色は CSS の変数に使えないので、明暗で別に作る"""
    return ("url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 200 100' preserveAspectRatio='none'%3E"
            f"%3Cpath d='M50 .5H150M50 0V100M150 0V100' fill='none' stroke='%23{color}' vector-effect='non-scaling-stroke'/%3E%3C/svg%3E\")")


STYLE = STYLE.replace("GRIDLIGHT", _grid("b3aa96")).replace("GRIDDARK", _grid("5c5648"))

SCRIPT_HEAD = """(function(){var d=document.documentElement;d.classList.add('js');try{var s=localStorage,f=s.getItem('dud-face'),
t=s.getItem('dud-theme');if(f==='gothic')d.dataset.face='gothic';if(t==='light'||t==='dark')d.dataset.theme=t}catch(e){}})();"""

# 言語の案内 (lang_hint)。ブラウザの第一の言語が ja かどうかで、このページ (html の lang) と違うときだけ出す。
# 鍵 hayate-lang-hint は Reader・Library と同じ (同じオリジンなので、どのページで閉じても、シリーズのどのページでも出なくなる)
SCRIPT_LANG_HINT = """(function(){var h=document.querySelector('.langhint');if(!h)return;var K='hayate-lang-hint';
try{if(localStorage.getItem(K)==='off')return}catch(e){}
var n=navigator,first=((n.languages&&n.languages[0])||n.language||'').toLowerCase(),ja=first.indexOf('ja')===0;
if(!first||ja===(document.documentElement.lang==='ja'))return;
function off(){h.hidden=true;try{localStorage.setItem(K,'off')}catch(e){}}
h.hidden=false;h.querySelector('button').addEventListener('click',off);
document.querySelectorAll('.grp a[lang]').forEach(function(a){a.addEventListener('click',function(){try{localStorage.setItem(K,'off')}catch(e){}})})})();"""

SCRIPT_BODY = """(function(){var d=document.documentElement;
function save(k,v){try{localStorage.setItem('dud-'+k,v)}catch(e){}}
function theme(){return d.dataset.theme||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light')}
function sync(){var cur={face:d.dataset.face||'mincho',theme:theme()};
document.querySelectorAll('.bar button').forEach(function(b){b.setAttribute('aria-pressed',String(cur[b.dataset.set]===b.dataset.value))})}
matchMedia('(prefers-color-scheme: dark)').addEventListener('change',sync);
document.querySelectorAll('.bar button').forEach(function(b){b.addEventListener('click',function(){var k=b.dataset.set,v=b.dataset.value;
if(k==='face'){if(v==='gothic')d.dataset.face='gothic';else delete d.dataset.face}
else d.dataset.theme=v;save(k,v);sync()})});
sync()})();"""

# 言語を切り替えたとき、試し書きの状態 (文・書体・比べる相手・大きさ・縦書き・境目の位置)、開いていた「くわしく見る」、読んでいた節を、
# 切り替えた先のページで戻す (sessionStorage に 1 度だけ置く)。日英のページは同じ並びで作るので、番号で対応する。
# 数が違う・値が正しくないときは戻さない。試し書きの部品が組み上がった後 (TRY_SCRIPT の後) に動かす
SCRIPT_SWITCH = """(function(){var K='dokusho-lang-switch',ds=document.querySelectorAll('details.more'),ss=document.querySelectorAll('main>section'),
$=function(i){return document.getElementById(i)},tr=document.querySelector('.try'),text=$('try-text'),size=$('try-size'),vert=$('try-vert'),pos=$('cmp-pos'),
ok=!!(tr&&text&&size&&vert&&pos);
function fire(e,t){e.dispatchEvent(new Event(t,{bubbles:true}))}
try{var o=JSON.parse(sessionStorage.getItem(K)||'null');sessionStorage.removeItem(K);
if(o){if(ok&&o.t&&typeof o.t.text==='string'){var t=o.t;text.value=t.text;fire(text,'input');
if(+t.size>=+size.min&&+t.size<=+size.max){size.value=t.size;fire(size,'input')}
if(!!t.vert!==vert.checked){vert.checked=!!t.vert;fire(vert,'change')}
['face','target'].forEach(function(k){var b=tr.querySelector('[data-try'+k+'="'+t[k]+'"]');if(b&&b.getAttribute('aria-pressed')!=='true')b.click()});
if(+t.pos>=0&&+t.pos<=100){pos.value=t.pos;fire(pos,'input')}}
if(o.n===ds.length)o.open.forEach(function(i){ds[i].open=true});
if(o.n===ds.length&&o.m===ss.length&&o.s>=0&&ss[o.s])ss[o.s].scrollIntoView()}}catch(e){}
document.querySelectorAll('.grp a[lang]').forEach(function(a){a.addEventListener('click',function(){var open=[],s=-1,t=null;
ds.forEach(function(x,i){if(x.open)open.push(i)});ss.forEach(function(x,i){if(x.getBoundingClientRect().top<=1)s=i});
if(ok)t={text:text.value,size:size.value,vert:vert.checked,face:tr.dataset.face,target:tr.dataset.target,pos:pos.value};
try{sessionStorage.setItem(K,JSON.stringify({n:ds.length,m:ss.length,open:open,s:s,t:t}))}catch(e){}})})})();"""


TRY_SCRIPT = r"""(function(){var tr=document.querySelector('.try'),cmp=document.getElementById('cmp');if(!tr||!window.FontFace||!cmp)return;
var text=document.getElementById('try-text'),size=document.getElementById('try-size'),out=document.getElementById('try-size-out'),
vert=document.getElementById('try-vert'),btn=document.getElementById('try-load'),status=document.getElementById('try-status'),
ours=document.getElementById('try-ours'),ud=document.getElementById('try-ud'),box=document.getElementById('cmp-box'),pos=document.getElementById('cmp-pos'),
scroller=box.querySelector('.cmp-scroll'),content=box.querySelector('.cmp-content'),
wanted=false,raw='',position=50;
function msg(k){var t=document.querySelector('template[data-msg="'+k+'"]');status.replaceChildren();if(t)status.appendChild(t.content.cloneNode(true))}
function faceName(kind,face){return 'Try '+(kind==='ours'?'Dokusho UD ':kind==='udp'?'BIZ UDP ':'BIZ UD ')+(face==='gothic'?'Gothic':'Mincho')}
var reg={};
function get(kind,face){var n=faceName(kind,face);if(reg[n])return reg[n];
var f=new FontFace(n,'url('+tr.getAttribute('data-'+kind+'-'+face)+')');reg[n]=f.load().then(function(x){document.fonts.add(x)},function(e){delete reg[n];throw e});return reg[n]}
function load(face){var tg=tr.dataset.target;msg('loading');btn.disabled=true;
return Promise.all([get('ours',face),get(tg,face)]).then(function(){btn.disabled=false;msg('done');layout()},function(){btn.disabled=false;msg('fail')})}
/* 先に組んだ層の改行を残して、もう一方でも収まらない行を折り返す。
   2 つの層に同じ改行を使い、行・列を対応させる。 */
function wrap(layer,t,v){var prev=null,res='',range=document.createRange();
layer.style.whiteSpace='break-spaces';layer.style.overflowWrap='anywhere';layer.textContent=t;
var node=layer.firstChild;
if(node){for(var i=0;i<t.length;){var ch=String.fromCodePoint(t.codePointAt(i)),end=i+ch.length;
if(ch==='\n'){prev=null;res+=ch;i=end;continue}
range.setStart(node,i);range.setEnd(node,end);var r=Array.from(range.getClientRects()).find(function(rect){return rect.width&&rect.height});
if(r&&prev&&(v?r.left<prev.left-r.width/2:r.top>prev.top+r.height/2))res+='\n';
if(r)prev=r;res+=ch;i=end}}
layer.style.whiteSpace='';layer.style.overflowWrap='';return res}
function layout(){var v=cmp.hasAttribute('data-vert'),res=wrap(ud,raw,v);
res=wrap(ours,res,v);ours.textContent=res;ud.textContent=res;
if(v){var cols=res.split('\n').length,style=getComputedStyle(ours);
box.style.setProperty('--vert-width',Math.ceil(cols*parseFloat(style.lineHeight)+parseFloat(style.paddingLeft)+parseFloat(style.paddingRight))+'px')}
else box.style.removeProperty('--vert-width');
box.toggleAttribute('data-overflow',scroller.scrollWidth>scroller.clientWidth);syncClip()}
function render(){raw=text.value;tr.style.setProperty('--try-size',size.value+'px');out.textContent=size.value+'px';layout()}
function syncClip(){
var offset=scroller.scrollWidth-scroller.clientWidth+scroller.scrollLeft;
content.style.setProperty('--clip',(offset+scroller.clientWidth*position/100)+'px')}
function setPos(p){position=Math.max(0,Math.min(100,p));pos.value=Math.round(position);
box.style.setProperty('--pos',position+'%');syncClip()}
pos.addEventListener('input',function(){setPos(Number(pos.value))});
scroller.addEventListener('scroll',syncClip);
var drag=false;function at(e){var b=box.getBoundingClientRect();setPos((e.clientX-b.left)/b.width*100)}
box.addEventListener('pointerdown',function(e){if(e.pointerType==='touch'&&box.hasAttribute('data-overflow')&&!e.target.closest('.cmp-knob'))return;drag=true;box.setPointerCapture(e.pointerId);at(e)});
box.addEventListener('pointermove',function(e){if(drag)at(e)});
box.addEventListener('pointerup',function(){drag=false});box.addEventListener('pointercancel',function(){drag=false});
tr.querySelectorAll('[data-ex]').forEach(function(b){b.addEventListener('click',function(){var t=document.querySelector('template[data-extext="'+b.dataset.ex+'"]');if(t){text.value=t.content.textContent;render()}})});
text.addEventListener('input',render);size.addEventListener('input',render);
vert.addEventListener('change',function(){if(vert.checked)cmp.setAttribute('data-vert','');else cmp.removeAttribute('data-vert');layout()});
btn.addEventListener('click',function(){wanted=true;load(tr.dataset.face)});
tr.querySelectorAll('[data-tryface]').forEach(function(b){b.addEventListener('click',function(){tr.dataset.face=b.dataset.tryface;cmp.dataset.face=b.dataset.tryface;
tr.querySelectorAll('[data-tryface]').forEach(function(c){c.setAttribute('aria-pressed',String(c===b))});if(wanted)load(b.dataset.tryface);else layout()})});
cmp.dataset.face=tr.dataset.face;cmp.dataset.target=tr.dataset.target;
tr.querySelectorAll('[data-trytarget]').forEach(function(b){b.addEventListener('click',function(){tr.dataset.target=b.dataset.trytarget;cmp.dataset.target=b.dataset.trytarget;
tr.querySelectorAll('[data-trytarget]').forEach(function(c){c.setAttribute('aria-pressed',String(c===b))});if(wanted)load(tr.dataset.face);else layout()})});
window.addEventListener('resize',layout);if(document.fonts&&document.fonts.ready)document.fonts.ready.then(layout);
render()})();"""


COPY_SCRIPT = """(function(){var st=document.getElementById('copy-status');if(!st||!navigator.clipboard)return;
document.querySelectorAll('.codes pre').forEach(function(pre){var en=document.documentElement.lang==='en',b=document.createElement('button');
b.type='button';b.className='copy';b.textContent=en?'Copy':'コピー';b.setAttribute('aria-label',en?'Copy the CSS':'CSS をコピー');
function say(ok){st.textContent='';setTimeout(function(){st.textContent=ok?(en?'Copied':'コピーしました'):(en?'Could not copy':'コピーできませんでした')},50)}
function fallback(){var r=document.createRange();r.selectNodeContents(pre);var sel=getSelection();sel.removeAllRanges();sel.addRange(r);var ok=false;try{ok=document.execCommand('copy')}catch(e){}sel.removeAllRanges();say(ok)}
b.addEventListener('click',function(){navigator.clipboard.writeText(pre.textContent).then(function(){say(true)},fallback)});
pre.parentNode.insertBefore(b,pre.nextSibling)})})();"""


def series_nav() -> str:
    """ページの上のシリーズの行き来 (Reader・Library・読書 UD)。今のページに aria-current"""
    def item(ja_url: str, en_url: str, ja: str, en: str, mark: str, current: bool = False) -> str:
        cur = ' aria-current="page"' if current else ""
        return f'<li><a href="{L(ja_url, en_url)}"{cur}>{mark}{L(ja, en)}</a></li>'
    icon = lambda f: f'<img class="sicon" src="{BASE}landing/series-{f}.svg" width="22" height="22" alt="">'
    items = (item(READER, READER + "en/", "Hayate Reader", "Hayate Reader", icon("reader")) + item(LIBRARY, LIBRARY + "en/", "Hayate Library", "Hayate Library", icon("library"))
             + item(PAGES, PAGES + "en/", "読書 UD", "Dokusho UD", '<span class="sglyph" aria-hidden="true">読</span>', True))
    return f'<nav class="series" aria-label="{L("Hayate シリーズ", "The Hayate series")}"><ul>{items}</ul></nav>'


def controls() -> str:
    def group(key: str, ja_label: str, en_label: str, items: list[tuple[str, str, str]]) -> str:
        buttons = "".join(f'<button type="button" data-set="{key}" data-value="{value}" aria-pressed="false">{L(ja, en)}</button>'
                          for value, ja, en in items)
        return f'<div class="grp needjs" role="group" aria-label="{L(ja_label, en_label)}">{buttons}</div>'
    lang = (f'<div class="grp" role="group" aria-label="{L("言語", "Language")}">'
            f'<a href="{L("./", "../")}" lang="ja"{" aria-current=\"true\"" if LANG == "ja" else ""}>日本語</a>'
            f'<a href="{L("en/", "./")}" lang="en"{" aria-current=\"true\"" if LANG == "en" else ""}>English</a></div>')
    return ('<div class="bar">'
            + group("face", "本文の書体", "Body typeface", [("mincho", "明朝", "Mincho"), ("gothic", "ゴシック", "Gothic")])
            + lang
            + group("theme", "表示", "Theme", [("light", "明", "Light"), ("dark", "暗", "Dark")])
            + "</div>")


def lang_hint() -> str:
    """もう 1 つの言語のページがあることの案内 (Reader・Library と同じ)。ブラウザの第一の言語がこのページの言語と違うときだけ、
    SCRIPT_LANG_HINT が出す (自動では移らない。閉じるか言語を選んだら、その後は出さない)。文言は案内する先の言語で書く"""
    if LANG == "ja":
        return ('<div class="langhint" lang="en" hidden><div class="wrap"><p>This page is also available in English. '
                '<a href="en/">Read in English</a></p><button type="button" aria-label="Close">×</button></div></div>')
    return ('<div class="langhint" lang="ja" hidden><div class="wrap"><p><span class="ph">このページは</span><span class="ph">日本語でも</span><span class="ph">読めます。</span>'
            '<a href="../">日本語で読む</a></p><button type="button" aria-label="閉じる">×</button></div></div>')


def body_html(full: dict[str, tuple[str, int]]) -> str:
    readme_ja = (ROOT / "README.md").read_text(encoding="utf-8")
    readme_en = (ROOT / "README.en.md").read_text(encoding="utf-8")
    css = html.escape(usage_css(readme_ja, "## 使い方") if LANG == "ja" else usage_css(readme_en, "## Usage"))
    version = spec.VERSION
    try_html = try_section(full)
    cards = "".join(
        f'<li class="card"><div>{bi("h3", f["ja"], f["en"])}{bi("p", f["p_ja"], f["p_en"])}</div><div class="demo">{f["demo"]}</div></li>'
        for f in features())
    assert len(KUSAMAKURA) % CHARS_PER_LINE == 0
    tate = f"<p>{KUSAMAKURA}</p>"
    read_html = f'''<section id="read">
{bi("h2", "本として読む", "Reading it as a book", extra=' data-sub="As a book"')}
{bi("p", "横組と縦組を、|本のページのように|並べました。", "Horizontal and vertical setting, laid out like the pages of a book.", "intro")}
<div class="read">
<div><span class="cap">{bi("span", "横組", "Horizontal")}</span><p class="h" lang="ja">{KUSAMAKURA_FULL}</p></div>
<div><span class="cap">{bi("span", "縦組", "Vertical")}</span><p class="v" lang="ja">{KUSAMAKURA}</p></div>
</div>
</section>'''
    series_html = '<ul class="sxs">' + "".join(
        f'<li><a class="sx" href="{L(ju, ju + "en/")}"{cur}>{mark}<span class="sx-t"><strong>{bi("span", nj, ne)}</strong><small>{bi("span", dj, de)}</small></span></a></li>'
        for ju, cur, mark, nj, ne, dj, de in (
            (READER, "", f'<img class="sicon" src="{BASE}landing/series-reader.svg" width="40" height="40" alt="">', "Hayate Reader", "Hayate Reader", "縦書き対応の EPUB・コミック|リーダー。|本を読む", "An EPUB and comic reader for vertical Japanese. For reading"),
            (LIBRARY, "", f'<img class="sicon" src="{BASE}landing/series-library.svg" width="40" height="40" alt="">', "Hayate Library", "Hayate Library", "本棚。|本を探して、|お使いのリーダーで|開く", "A shelf for your books. Find a book and open it in your reader"),
            (PAGES, ' aria-current="page"', '<span class="sglyph" aria-hidden="true">読</span>', "読書 UD", "Dokusho UD", "このページ", "This page"))) + "</ul>"
    links = [
        ("specimen.html", "文章の見本", "Text specimen", "書体・大きさ・|縦横を切り替えて|見比べる", "Switch typefaces, sizes and directions (Japanese)"),
        ("versions.html", "版ごとの変化", "Changes by version", "公開した各版を|同じ文で|見比べる", "Compare every release on the same text (Japanese)"),
        (REPOSITORY, "GitHub", "GitHub", "ソースとリリース、Issue", "Source, releases and issues"),
        ("OFL.txt", "ライセンス（OFL）", "License (OFL)", "SIL Open Font License 1.1", "SIL Open Font License 1.1"),
    ]
    link_items = "".join(
        f'<li><a href="{url if url.startswith("http") else BASE + url}">{bi("span", ja, en)}{bi("small", sja, sen)}</a></li>' for url, ja, en, sja, sen in links)
    sbom = (f'<li><a href="{L(SBOM_JA, SBOM_EN)}">' + L('SBOM と証明<small><span class="ph">配布物の材料と、</span><span class="ph">ビルドの証明を</span><span class="ph">確かめる</span></small>',
            'SBOM and attestations<small>Verify what the files are made of and how they were built</small>') + '</a></li>')
    return f"""
<a class="skip" href="#main">{bi("span", "本文へ", "Skip to content")}</a>{lang_hint()}
<div class="wrap">
<div class="top">{series_nav()}{controls()}</div>
<main id="main">
<div class="hero">
<div>
{bi("h1", '<span class="tm">読書 UD明朝</span>・<span>読書 UDゴシック</span>', '<span class="tm">Dokusho UD Mincho</span> and <span>Dokusho UD Gothic</span>')}
{bi("p", "本を読むためのフォントです。", "Fonts for reading books.", "lead")}
{bi("p", "縦書きでも横書きでも、印刷された日本語の本と同じ組み方になります。",
    "Text is set the way printed Japanese books are, both horizontally and vertically.", "sub")}
<p class="hero-sample" lang="ja">読書の時間 <span lang="en">Reading</span></p>
<div class="actions">
<a class="btn" href="{RELEASES}">{bi("span", f"ダウンロード（{version}）", f"Download ({version})")}<small>{bi("span", "最新のリリースのページが開きます", "Opens the latest release on GitHub")}</small></a>
<a href="#try">{bi("span", "まず打って試す ↓", "Try typing first ↓")}</a>
</div>
</div>
<div class="giant" aria-hidden="true">読</div>
</div>
<dl class="facts">
<div><dt>{bi("span", "ライセンス", "License")}</dt><dd>SIL Open Font License 1.1</dd></div>
<div><dt>{bi("span", "形式", "Formats")}</dt><dd>TTF・WOFF2</dd></div>
<div><dt>{bi("span", "組方向", "Direction")}</dt><dd>{bi("span", "横組・縦組", "Horizontal and vertical")}</dd></div>
<div><dt>{bi("span", "太さ", "Weights")}</dt><dd>Regular・Bold</dd></div>
</dl>



{try_html}

<section>
{bi("h2", "読書と|組版のための|調整", "Tuned for reading and typesetting", extra=' data-sub="Tuned for reading"')}
{bi("p", "モリサワの BIZ UD明朝・BIZ UDゴシックを元に、欧字だけを同じデザインのプロポーショナルな BIZ UDP の字にしました。",
    "The fonts are based on Morisawa’s BIZ UD Mincho and BIZ UD Gothic, with only the Latin letters taken from BIZ UDP, the proportional version of the same design.", "intro")}
{bi("p", "下の見本は、|このページで読み込んだ|読書 UD で組んでいます。|元の BIZ UD と違うところは|並べて見比べられます。",
    "The samples below are set in Dokusho UD loaded by this page. Where it differs from the original BIZ UD, the two are shown side by side.", "intro")}
<ul class="list">{cards}</ul>
</section>

{read_html}

<section>
{bi("h2", "使い方", "Usage", extra=' data-sub="Usage"')}
<div class="usage">
{bi("p", "パソコンで使うには、GitHub のリリースから使いたい書体の TTF ファイルをダウンロードしてインストールします。書体を選べる読書アプリやワープロなどで「読書 UD明朝」か「読書 UDゴシック」を選びます。", "To use the fonts on your computer, download the TTF files you want from the GitHub release and install them. In a reading app, word processor or other app with a font picker, choose Dokusho UD Mincho or Dokusho UD Gothic.")}
{bi("p", "ウェブサイトで使うには、リリースの WOFF2 ファイルを用意し、次の例のように CSS で読み込みます。", "For a website, download the WOFF2 files from the release and load them in CSS as shown below.")}
<div class="codes"><pre lang="en"><code>{css}</code></pre><p id="copy-status" class="sr" role="status" aria-live="polite"></p></div>
</div>
</section>

<section id="download">
{bi("h2", "ダウンロード", "Download", extra=' data-sub="Download"')}
<div class="actions">
<a class="btn" href="{RELEASES}">{bi("span", f"ダウンロード（{version}）", f"Download ({version})")}<small>{bi("span", "最新のリリースのページが開きます", "Opens the latest release on GitHub")}</small></a>
<a href="{BASE}specimen.html">{bi("span", "文章の見本を見る", "Text specimen")}</a>
</div>
</section>

<section id="series">
{bi("h2", "Hayate シリーズ", "The Hayate series", extra=' data-sub="The series"')}
{series_html}
</section>

<section>
{bi("h2", "リンク", "Links", extra=' data-sub="Links"')}
<ul class="links">{link_items}{sbom}</ul>
</section>
</main>
<footer>
{bi("p", f"ライセンスは <a href=\"{BASE}OFL.txt\">SIL Open Font License 1.1</a> です。個人でも商用でも無料で使え、アプリや文書に同梱して配れます。フォント単体での販売はできません。",
    f"Licensed under the <a href=\"{BASE}OFL.txt\">SIL Open Font License 1.1</a>. Free for personal and commercial use, and free to bundle with apps and documents; the fonts may not be sold by themselves.")}
{bi("p", "このフォントはモリサワとは関係がありません。", "These fonts are not affiliated with Morisawa.")}
</footer>
</div>
"""


class TextCollector(HTMLParser):
    """body の中の文字を、太字の要素・元の BIZ UD で組む要素・それ以外に分けて集める"""
    VOID = {"meta", "link", "br", "img", "input", "hr"}
    BOLD = {"h1", "h2", "h3", "strong", "b"}

    def __init__(self):
        super().__init__()
        self.stack: list[tuple[str, bool, bool, bool, bool, bool]] = []
        self.text = {"all": set(), "bold": set(), "ud": set(), "udp": set(), "tm": set()}
        self.in_body = False

    def handle_starttag(self, tag, attrs):
        if tag == "body":
            self.in_body = True
        if tag in self.VOID:
            return
        classes = (dict(attrs).get("class") or "").split()
        parent = self.stack[-1] if self.stack else ("", False, False, False, False, False)
        bold = parent[1] or tag in self.BOLD or "btn" in classes or "series" in classes or "gb" in classes
        ud = parent[2] or "ud" in classes
        udp = parent[4] or "udp" in classes
        tm = parent[5] or "tm" in classes
        skip = parent[3] or tag in ("script", "style", "pre", "title")
        self.stack.append((tag, bold, ud, skip, udp, tm))

    def handle_endtag(self, tag):
        if tag in self.VOID or not self.stack:
            return
        self.stack.pop()

    def handle_data(self, data):
        if not self.in_body or not self.stack:
            return
        _, bold, ud, skip, udp, tm = self.stack[-1]
        if skip:
            return
        chars = {c for c in data if not c.isspace()}
        if tm:
            self.text["tm"].update(chars)  # 題の明朝の部分は、明朝の太字のサブセットだけに入れる (ゴシックの太字には入れない)
            return
        if udp:
            self.text["udp"].update(chars)
            if not ud:
                return
        (self.text["ud"] if ud else self.text["bold"] if bold else self.text["all"]).update(chars)


def collect(page: str) -> dict[str, set[str]]:
    parser = TextCollector()
    parser.feed(page)
    return parser.text


def make_subset(source: Path, chars: set[str], out: Path) -> bytes:
    """chars だけを収めた WOFF2 のサブセット。組版の機能 (GSUB・GPOS) と name 表は残す"""
    options = subset.Options()
    options.layout_features = ["*"]
    options.name_IDs = ["*"]
    options.name_languages = ["*"]
    options.name_legacy = True
    options.notdef_outline = True
    options.glyph_names = False
    options.hinting = True
    options.flavor = "woff2"
    options.drop_tables += ["meta"]
    font = TTFont(source, recalcTimestamp=False)
    subsetter = subset.Subsetter(options)
    subsetter.populate(text="".join(sorted(chars)))
    subsetter.subset(font)
    out.parent.mkdir(parents=True, exist_ok=True)
    font.flavor = "woff2"
    font.save(out)
    return out.read_bytes()


def verify_shaping(source: Path, subset_font: Path, chars: set[str], texts: list[str]) -> None:
    """サブセットが元のフォントと同じに組めることを HarfBuzz で確かめる (縦組の字形 (vert・vrt2)、約物、小書きの仮名を含む)。
    字ごと・用字系ごとと、ページの縦組の文を、字形の輪郭と送り・ずれが一致するまで比べる。違えばビルドを止める"""
    from harfbuzz_shape import Shaper

    def outline(font: TTFont, name: str) -> str:
        glyf = font["glyf"]
        glyph = glyf[name]
        coords = list(glyph.getCoordinates(glyf)[0]) if glyph.numberOfContours else []
        return hashlib.sha256(repr(coords).encode()).hexdigest()[:12]

    with tempfile.TemporaryDirectory() as tmp:
        plain = Path(tmp) / "subset.ttf"
        font = TTFont(subset_font)
        font.flavor = None
        font.save(plain)
        ours, reference = TTFont(plain), TTFont(source)
        sub_shaper, ref_shaper = Shaper(plain), Shaper(source)

        def shaped(shaper, font, text, script, vertical):
            order = font.getGlyphOrder()
            return [(outline(font, order[g]), *rest) for g, _, *rest in shaper.shape(text, "ja", vertical=vertical, script=script)]

        cases = [(text, None) for text in texts if set(text) <= chars]  # 収めていない字を含む文は、そのフォントでは使わない
        for char in sorted(chars):
            cases += [(char, script) for script in (None, "Hira", "Kana", "Hani", "Latn")]
        try:
            for text, script in cases:
                for vertical in (True, False):
                    if shaped(sub_shaper, ours, text, script, vertical) != shaped(ref_shaper, reference, text, script, vertical):
                        raise SystemExit(f"{subset_font.name}: the subset shapes {text[:12]!r} (script {script}, vertical {vertical}) "
                                         f"differently from {source.name}")
        finally:
            sub_shaper.close()
            ref_shaper.close()


def font_faces(page_text: dict[str, set[str]]) -> list[tuple[str, int, str, bool]]:
    """サブセットを _site/landing/ に作り、(書体名, 太さ, ファイル名, 先読みするか) の一覧を返す。
    page_text はそのページの字。サブセットはページごとに作る (英語のページは、日本語のページの説明の字が要らないぶん小さい。
    同じ字の組なら、内容のハッシュが同じなので同じファイルになる)"""
    ascii_chars = {chr(c) for c in range(0x20, 0x7F)} - {" "}
    regular = page_text["all"] | ascii_chars
    bold = page_text["bold"] | ascii_chars
    ud = page_text["ud"]
    udp = page_text["udp"]
    tm = page_text["tm"]
    faces: list[tuple[str, int, str, bool]] = []
    jobs = []
    # 見出しとボタンは常にゴシックの太字。本文は明朝かゴシックの標準 (切り替え)
    for family in spec.FAMILIES:
        key = family["key"].lower()
        name = f"Dokusho UD {key.capitalize()}"
        jobs.append((name, 400, f"dokusho-{key}-regular", SITE / "fonts" / spec.output_name(family, "Regular"), regular))
        if key == "gothic":
            jobs.append((name, 700, f"dokusho-{key}-bold", SITE / "fonts" / spec.output_name(family, "Bold"), bold))
        else:
            # 題の「読書 UD明朝」だけが使う、明朝の太字 (本物の太字。合成の太字は使わない)
            jobs.append((name, 700, f"dokusho-{key}-bold", SITE / "fonts" / spec.output_name(family, "Bold"), tm))
        jobs.append((f"BIZ UD {key.capitalize()}", 400, f"bizud-{key}-regular", SITE / "sources" / f"{family['ud']}-Regular.ttf", ud))
        # BIZ UDP は、使っている字 (欧字の見本と試し書きの初めの文) だけ。比べる相手に選んだときに初めて使われる
        jobs.append((f"BIZ UDP {key.capitalize()}", 400, f"bizudp-{key}-regular", SITE / "sources" / f"{family['udp']}-Regular.ttf", udp))
    folder = SITE / "landing"
    for family_name, weight, stem, source, chars in jobs:
        tmp = folder / f"{stem}.woff2"
        data = make_subset(source, chars, tmp)
        if "dokusho" in stem:
            verify_shaping(source, tmp, chars, VERTICAL_TEXTS)
        digest = hashlib.sha256(data).hexdigest()[:8]
        final = folder / f"{stem}.{digest}.woff2"
        tmp.replace(final)
        faces.append((family_name, weight, final.name, stem == "dokusho-gothic-bold"))
    return faces


def face_css(faces: list[tuple[str, int, str, bool]]) -> tuple[str, str]:
    """今のページ (BASE) から見た @font-face と先読みの link"""
    css = "\n".join(f'@font-face{{font-family:"{name}";font-weight:{weight};font-style:normal;font-display:swap;'
                    f'src:url("{BASE}landing/{file}") format("woff2")}}' for name, weight, file, _ in faces)
    preload = "".join(f'<link rel="preload" href="{BASE}landing/{file}" as="font" type="font/woff2" crossorigin>' for _, _, file, pre in faces if pre)
    return css, preload


def set_lang(lang: str) -> None:
    global LANG, BASE
    LANG, BASE = lang, "" if lang == "ja" else "../"


def page_html(body: str, faces: list[tuple[str, int, str, bool]]) -> str:
    """1 つの言語のページ全体 (set_lang で言語を選んでから呼ぶ)"""
    esc = html.escape
    css, preload = face_css(faces)
    ja_url, en_url = PAGES, PAGES + "en/"
    meta = (f'<meta name="description" content="{esc(DESCRIPTION[LANG])}">\n'
            f'<link rel="alternate" hreflang="ja" href="{ja_url}">\n<link rel="alternate" hreflang="en" href="{en_url}">\n'
            f'<link rel="alternate" hreflang="x-default" href="{ja_url}">\n'
            f'<meta property="og:type" content="website">\n<meta property="og:site_name" content="{esc(TITLE[LANG])}">\n'
            f'<meta property="og:title" content="{esc(TITLE[LANG])}">\n'
            f'<meta property="og:description" content="{esc(DESCRIPTION[LANG])}">\n'
            f'<meta property="og:url" content="{L(ja_url, en_url)}">\n<meta property="og:locale" content="{L("ja_JP", "en_US")}">\n'
            f'<meta property="og:locale:alternate" content="{L("en_US", "ja_JP")}">\n<meta name="twitter:card" content="summary">')
    return f"""<!doctype html>
<html lang="{LANG}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(TITLE[LANG])}</title>
{meta}
<meta name="color-scheme" content="light dark">
{preload}
<script>{SCRIPT_HEAD}</script>
<style>
{css}
{STYLE}</style>
</head>
<body>{body}<script>{SCRIPT_BODY}</script>
<script>{TRY_SCRIPT}</script>
<script>{COPY_SCRIPT}</script>
<script>{SCRIPT_SWITCH}</script>
<script>{SCRIPT_LANG_HINT}</script>
</body>
</html>
"""


def build() -> list[Path]:
    """_site/index.html (日本語)・_site/en/index.html (英語) と _site/landing/*.woff2 を作る"""
    full = full_fonts()
    (SITE / "landing").mkdir(parents=True, exist_ok=True)
    # シリーズの並びの印 (SVG)。元は Reader・Library の docs/logo.svg から印だけを取り出したもので、各リポジトリの
    # scripts/landing/icons/*.svg と同じ中身。隣にそのリポジトリがあれば照合し、食い違えば止める (無ければ飛ばす)
    for icon in sorted((ROOT / "scripts" / "landing_icons").glob("*.svg")):
        for repo in ("hayate-reader", "hayate-library"):
            origin = ROOT.parent / repo / "scripts" / "landing" / "icons" / icon.name
            if origin.exists() and origin.read_bytes() != icon.read_bytes():
                raise SystemExit(f"scripts/landing_icons/{icon.name} が {repo} の印と食い違う。{repo} の scripts/landing/icons/{icon.name} をコピーし直す")
        shutil.copyfile(icon, SITE / "landing" / f"series-{icon.name}")
    bodies = {}
    for lang in ("ja", "en"):
        set_lang(lang)
        bodies[lang] = body_html(full)
    texts = [collect(f"<body>{b}</body>") for b in bodies.values()]
    faces = {lang: font_faces(text) for lang, text in zip(bodies, texts)}
    for lang, out in (("ja", SITE / "index.html"), ("en", SITE / "en" / "index.html")):
        set_lang(lang)
        out.parent.mkdir(exist_ok=True)
        out.write_text(page_html(bodies[lang], faces[lang]), encoding="utf-8")
    set_lang("ja")
    return sorted((SITE / "landing").glob("*.woff2"))


def main() -> int:
    files = build()
    total = sum(p.stat().st_size for p in files)
    for path in files:
        print(f"{path.name}: {path.stat().st_size:,} bytes")
    print(f"index.html: {(SITE / 'index.html').stat().st_size:,} bytes, en/index.html: {(SITE / 'en' / 'index.html').stat().st_size:,} bytes, fonts total {total:,} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
