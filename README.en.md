# Dokusho UD Mincho and Dokusho UD Gothic

[![Build](https://github.com/hayatedayon/dokusho-ud-fonts/actions/workflows/build.yml/badge.svg)](https://github.com/hayatedayon/dokusho-ud-fonts/actions/workflows/build.yml)
[![Release](https://img.shields.io/github/v/release/hayatedayon/dokusho-ud-fonts?sort=semver&display_name=tag)](https://github.com/hayatedayon/dokusho-ud-fonts/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/hayatedayon/dokusho-ud-fonts/total)](https://github.com/hayatedayon/dokusho-ud-fonts/releases)
[![License: OFL-1.1](https://img.shields.io/badge/license-OFL--1.1-blue)](OFL.txt)
<br>
![Format](https://img.shields.io/badge/format-TrueType-555)
[![Built with fontTools](https://img.shields.io/badge/built%20with-fontTools%204.68.0-3776AB?logo=python&logoColor=white)](https://github.com/fonttools/fonttools)

[日本語](README.md)

Fonts for reading books. They are based on Morisawa's [BIZ UDMincho](https://github.com/googlefonts/morisawa-biz-ud-mincho) and [BIZ UDGothic](https://github.com/googlefonts/morisawa-biz-ud-gothic), with the Latin letters taken from BIZ UDPMincho and BIZ UDPGothic respectively, the proportional versions of the same designs. They let you set text the way printed Japanese books are set, both horizontally and vertically.

![Specimen of Dokusho UD Mincho and Dokusho UD Gothic: vertical body text, and horizontal Japanese and Latin text](docs/images/specimen.svg)

| | Dokusho UD Mincho | Dokusho UD Gothic |
| --- | --- | --- |
| Japanese name | 読書 UD明朝 | 読書 UDゴシック |
| Weights | Regular, Bold | Regular, Bold |
| Files | `DokushoUDMincho-Regular.ttf`, `.woff2` and so on | `DokushoUDGothic-Regular.ttf`, `.woff2` and so on |

## Tuned for reading and typesetting

- Kana, kanji and punctuation sit on a full-width grid (solid setting), and Latin letters have their own widths, so English words inside Japanese text are not split by gaps.
- When set upright in vertical text, `“ ”` take the forms of `〝 〟` and `‘ ’` take their single-stroke forms. Copying and searching still use the original characters.
- Use `halt` and `vhal` to trim individual punctuation marks, or `chws` and `vchw` to trim only consecutive brackets and punctuation as in printed books. Headings can use proportional setting (`palt`, `vpal`).
- Latin kerning for frequent pairs is on by default. It also tightens letters before punctuation, as in `T.` and `P,`.
- The line spacing for `line-height: normal` depends on the app. The font's line metric is 1.5 times the type size, up from 1 em through 1.007.
- `𠮷` and the vertical kana repeat marks `〱 〲` were added using BIZ UD glyph parts: the top of `圭` and the bottom of `吉` for `𠮷`, and `〳` or `〴` joined to `〵` for the repeat marks.
- Fractions, superscripts, subscripts, tabular figures and half-width alphanumerics for tate-chu-yoko (`hwid`) are available.
- Symbols in Latin text take BIZ UDP's glyphs, so `It’s` and `“Hello”` have no full-width gaps around them.
- Select `ss01` to use the full-width BIZ UD forms for `‘ ’ “ ”`, `ss02` to use BIZ UDP forms for the supported Latin symbols even when the language is set to Japanese, and `ss03` for the ruby kana trial.
- The hinting for Latin letters is based on BIZ UDP's, and the added digits carry vertical-only hinting.

The full list and examples are in [docs/FEATURES.en.md](docs/FEATURES.en.md).

## Download

Download the TTF or WOFF2 files from the [latest release](https://github.com/hayatedayon/dokusho-ud-fonts/releases/latest).

The [introduction page](https://hayatedayon.github.io/dokusho-ud-fonts/) is on GitHub Pages. See the [text specimen](https://hayatedayon.github.io/dokusho-ud-fonts/specimen.html) and the [changes by version](https://hayatedayon.github.io/dokusho-ud-fonts/versions.html) to compare them in real text (Japanese pages).

## Usage

Install the fonts on your device to use them in documents, or load them on the web with this CSS:

```css
@font-face {
  font-family: "Dokusho UD Mincho";
  src: url("DokushoUDMincho-Regular.woff2") format("woff2"),
       url("DokushoUDMincho-Regular.ttf") format("truetype");
}

body {
  font-family: "Dokusho UD Mincho", serif;
  text-spacing-trim: normal; /* trim consecutive brackets and punctuation */
}
```

## Why

One way to set horizontal Japanese books is to put kana, kanji and punctuation on a full-width grid (solid setting in the [Requirements for Japanese Text Layout](https://www.w3.org/TR/jlreq/)), and set Latin letters in a proportional typeface. BIZ UD uses monospaced Latin letters, while BIZ UDP gives punctuation its own widths.

| | Kana and punctuation | Latin letters |
| --- | --- | --- |
| BIZ UD | Full width, on the grid | Monospaced half width (`i` is as wide as `W`) |
| BIZ UDP | Their own widths (a full stop is 60% of full width, an opening bracket half) | Their own widths |
| **Dokusho UD** | **Full width, as BIZ UD** | **Their own widths, as BIZ UDP** |

![The same sentence set in BIZ UDMincho, BIZ UDPMincho and Dokusho UD Mincho](docs/images/comparison.svg)

Apart from the changes described above, including those to the quotation marks, the vertical forms (`vert`, `vrt2`) and advances of kana, kanji and punctuation, and the kanji of JIS levels 1 and 2, come from BIZ UD.

## Inherited from the original fonts

Greek and Cyrillic letters are full width, as in BIZ UD, and few of the extended Latin letters are included. For Greek, Russian and similar text, combine these fonts with another Latin typeface.

## Known limitations

### Overlapping dashes in vertical text in Safari

In Safari 27.2 on macOS 15.8.2, `writing-mode: vertical-rl` or `vertical-lr` with `text-orientation: upright` gives the vertical `⸺` (U+2E3A) and `⸻` (U+2E3B) an advance of 1 em, overlapping the next character. The whole strings `あ⸺い` and `あ⸻い` measure 3 em instead of 4 em and 5 em. We observed the same result in 1.009 and 1.010 for both Mincho and Gothic, in Regular and Bold, with no `font-feature-settings` specified, with `"vert" 1`, and with `"vrt2" 1` (supplementary CI runs 44199462703 and 44211421561).

In 1.010, `text-orientation: mixed` gives `⸺` an advance of 2 em and `⸻` an advance of 3 em and avoids overlap with the next character in the same measured environment. It also changes their orientation, so choose it to suit the text. iOS Safari is untested.

### Parenthesis shapes and spacing in vertical text

The white parentheses `⦅ ⦆` (U+2985 and U+2986) added in 1.011 share horizontal and vertical forms with `｟ ｠` (U+FF5F and U+FF60). However, the Unicode Vertical_Orientation property differs: R (rotate the horizontal glyph by 90 degrees) for `⦅ ⦆` and Tr (use the vertical form when available) for `｟ ｠`. Some engines therefore draw them differently (supplementary CI run 44623794218).

- In Safari 27.2 with `text-orientation: upright`, only `⦅ ⦆` are drawn in the horizontal shape (horizontal text and mixed are the same).
- In vertical text, DirectWrite (Windows) does not use the vertical forms for `⦅ ⦆` and draws the horizontal glyphs rotated by 90 degrees; they look almost the same, with slightly less space next to the neighbouring characters.
- CoreText and Edge match `｟ ｠` in horizontal and vertical text.

These differences in shape and spacing come from how the apps handle the Unicode vertical orientation property and cannot be evened out in the font. For vertical body text, use `｟ ｠`, which gives the same vertical forms in every environment we checked.

## SBOM and attestations

Each release includes one CycloneDX JSON bill of materials (SBOM), `DokushoUD-<version>.cdx.json`, listing the Python build dependencies, the eight BIZ UD/UDP source files and the eight distributed font files, their SHA-256 hashes, licenses and build relationships. Earlier releases do not gain these files retroactively. Use a GitHub CLI with `gh attestation` support to verify provenance, the font's SBOM attestation and the provenance of the SBOM file itself:

```sh
# 1.010 is an example: use the version you downloaded.
gh attestation verify DokushoUDMincho-Regular.ttf --repo hayatedayon/dokusho-ud-fonts \
  --signer-workflow hayatedayon/dokusho-ud-fonts/.github/workflows/release.yml
gh attestation verify DokushoUDMincho-Regular.ttf --repo hayatedayon/dokusho-ud-fonts \
  --signer-workflow hayatedayon/dokusho-ud-fonts/.github/workflows/release.yml \
  --predicate-type https://cyclonedx.org/bom
gh attestation verify DokushoUD-1.010.cdx.json --repo hayatedayon/dokusho-ud-fonts \
  --signer-workflow hayatedayon/dokusho-ud-fonts/.github/workflows/release.yml
```

For each file downloaded from a release with attestations, run the command for the attestation you want to check. The signer restriction checks that the attestation came from the release workflow. See [building and verification](docs/DEVELOPMENT.en.md#sbom-and-attestations) for generation and schema validation.

## License

[SIL Open Font License 1.1](OFL.txt). Free for personal and commercial use, and free to bundle with apps and documents; the fonts may not be sold by themselves. The copyright notices of the original fonts are in OFL.txt.

The copyright notice and the full text of the license, which the OFL requires in each copy, are inside the fonts (the copyright and license fields of the name table), so the files alone suffice for those notices when you redistribute them unchanged and users can easily view those fields.

These fonts are not affiliated with Morisawa. Please report problems as issues in this repository.

## Documents

- [Features and changes](docs/FEATURES.en.md)
- [Building and checking](docs/DEVELOPMENT.en.md)
- [Proofing records](docs/PROOFING.md) (Japanese)
- [Change log (FONTLOG.txt)](FONTLOG.txt)
