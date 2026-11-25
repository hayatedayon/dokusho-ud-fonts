# 読書 UD明朝・読書 UDゴシック

[![Build](https://github.com/hayatedayon/dokusho-ud-fonts/actions/workflows/build.yml/badge.svg)](https://github.com/hayatedayon/dokusho-ud-fonts/actions/workflows/build.yml)
[![Release](https://img.shields.io/github/v/release/hayatedayon/dokusho-ud-fonts?sort=semver&display_name=tag)](https://github.com/hayatedayon/dokusho-ud-fonts/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/hayatedayon/dokusho-ud-fonts/total)](https://github.com/hayatedayon/dokusho-ud-fonts/releases)
[![License: OFL-1.1](https://img.shields.io/badge/license-OFL--1.1-blue)](OFL.txt)
<br>
![Format](https://img.shields.io/badge/format-TrueType-555)
[![Built with fontTools](https://img.shields.io/badge/built%20with-fontTools%204.68.0-3776AB?logo=python&logoColor=white)](https://github.com/fonttools/fonttools)

[English](README.en.md)

読書 UD明朝と読書 UDゴシックは、縦書きでも横書きでも、印刷された日本語の本のように組める読書用のフォントです。
モリサワの [BIZ UD明朝](https://github.com/googlefonts/morisawa-biz-ud-mincho) と [BIZ UDゴシック](https://github.com/googlefonts/morisawa-biz-ud-gothic) を元に、欧字にはそれぞれ、同じデザインで字ごとの幅を持つ BIZ UDP明朝と BIZ UDPゴシックの字を使いました。

![読書 UD明朝と読書 UDゴシックの見本。縦組の本文と、和文・欧文の横組](docs/images/specimen.svg)

| | 読書 UD明朝 | 読書 UDゴシック |
| --- | --- | --- |
| 英語名 | Dokusho UD Mincho | Dokusho UD Gothic |
| ウェイト | Regular・Bold | Regular・Bold |
| ファイル | `DokushoUDMincho-Regular.ttf`・`.woff2` など | `DokushoUDGothic-Regular.ttf`・`.woff2` など |

## 読書と組版のための調整

- 和文は仮名・漢字と句読点や括弧などの約物を全角のマス目に置くベタ組にし、欧字は字ごとの幅で組むので、和文に英語を入れても語の途中が空きません。
- 縦組で正立する `“ ”` は `〝 〟`、`‘ ’` はその 1 画の形で表示し、コピーや検索では元の文字を使います。
- `halt`・`vhal` で約物を一字ずつ、`chws`・`vchw` で隣り合う括弧や句読点の間だけを本のように詰められ、見出しには `palt`・`vpal` の詰め組が使えます。
- よく使う欧字の組み合わせや `T.`・`P,` のような欧字と句読点の間を控えめに詰めるカーニングが、既定で働きます。
- `line-height: normal` の行送りはアプリによって変わりますが、基準となるフォントの値は文字サイズの 1.5 倍で、1.007 以前は 1 倍でした。
- BIZ UD の字をもとに、`𠮷` は「圭」の上の「土」と「吉」の下の「口」から、縦組のくの字点 `〱 〲` は `〳`・`〴` と `〵` から作って加えました。
- 分数や上付き・下付きの数字、等幅の数字を組めます。
- 縦中横には `hwid` で半角にした英数字を使えます。
- 欧文の記号には BIZ UDP の字を使うため、`It’s` や `“Hello”` の記号の前後に全角分の空きができません。
- 必要に応じて、`ss01` で `‘ ’ “ ”` を BIZ UD の全角の字に、`ss02` で日本語指定でも対象の欧文記号を BIZ UDP の字に切り替え、`ss03` で試作のルビ仮名を選べます。
- 欧字のヒンティングは BIZ UDP をもとにしており、追加した数字には縦方向のヒンティングを付けました。

機能の一覧と指定の例は [機能と変更点](docs/FEATURES.md) で確認できます。

## ダウンロード

[最新のリリース](https://github.com/hayatedayon/dokusho-ud-fonts/releases/latest)から、必要な書体の TTF または WOFF2 をダウンロードしてください。
書体の紹介は [GitHub Pages](https://hayatedayon.github.io/dokusho-ud-fonts/) でも読めます。
実際の文章で書体を見比べるには [文章の見本](https://hayatedayon.github.io/dokusho-ud-fonts/specimen.html)、公開した版の違いを見るには [版ごとの変化](https://hayatedayon.github.io/dokusho-ud-fonts/versions.html) をご覧ください。

## 使い方

文書で使うときは端末にフォントをインストールし、Web で使うときは次の例のように CSS で読み込んでください。

```css
@font-face {
  font-family: "Dokusho UD Mincho";
  src: url("DokushoUDMincho-Regular.woff2") format("woff2"),
       url("DokushoUDMincho-Regular.ttf") format("truetype");
}

body {
  font-family: "Dokusho UD Mincho", serif;
  text-spacing-trim: normal; /* 続いた括弧や句読点の間を詰める */
}
```

## なぜ合成したか

日本語の本の横組では、例えば仮名・漢字・約物を全角のマス目に置くベタ組（[日本語組版処理の要件（JLReq）](https://www.w3.org/TR/jlreq/?lang=ja) を参照）と、字ごとの幅を持つ欧文書体を組み合わせます。
BIZ UD では欧字が等幅で、BIZ UDP では約物が字ごとの幅になるため、どちらか一方ではこの組み方になりません。

| | 仮名・約物 | 欧字 |
| --- | --- | --- |
| BIZ UD | 全角（マス目に並ぶ） | 半角の等幅（`i` も `W` も同じ幅） |
| BIZ UDP | 字ごとの幅（句点は全角の 6 割、始め括弧は半分） | 字ごとの幅 |
| **読書 UD** | **全角（BIZ UD と同じ）** | **字ごとの幅（BIZ UDP と同じ）** |

![BIZ UD明朝、BIZ UDP明朝、読書 UD明朝で同じ文を組んだ比較](docs/images/comparison.svg)

引用符など、先に挙げた調整を除き、和文（仮名・漢字・約物）の縦組の字形（`vert`・`vrt2`）と縦の字送り、JIS 第 1・第 2 水準の漢字は BIZ UD から受け継いでいます。

## 元のフォントから受け継いだこと

ギリシャ文字とキリル文字は BIZ UD と同じ全角で、拡張ラテン文字はほとんど収録していません。
ギリシャ語やロシア語などの文章を組むときは、ほかの欧文書体と組み合わせてください。

## 既知の制限

### Safari で縦組のダッシュが重なる

Safari 27.2（macOS 15.8.2）で `writing-mode: vertical-rl` または `vertical-lr` に `text-orientation: upright` を組み合わせると、`⸺`（U+2E3A）と `⸻`（U+2E3B）の送りが 1 em になり、次の字に重なります。
`あ⸺い` と `あ⸻い` の全体の送りは、本来はそれぞれ 4 em と 5 em ですが、実測ではどちらも 3 em でした。
1.009 と 1.010 では、読書 UD明朝・読書 UDゴシックの Regular と Bold で、`font-feature-settings` の指定なし・`"vert" 1`・`"vrt2" 1` のどの条件でも同じ結果でした（補助 CI run 44199462703・44211421561）。
同じ環境で 1.010 に `text-orientation: mixed` を指定すると、`⸺` は 2 em、`⸻` は 3 em を送り、次の字と重なりませんでした。
`mixed` では字の向きも変わるため、組み方に合わせて選んでください。
iOS Safari でのダッシュの送りは確認していません。

### 縦組で二重括弧の形や間隔が変わる

1.011 で追加した `⦅ ⦆`（U+2985・U+2986）には、横組・縦組それぞれで `｟ ｠`（U+FF5F・U+FF60）と同じ字形を用意しました。
Unicode の縦組の向き（Vertical_Orientation）は、`⦅ ⦆` が R（横組の字形を 90 度回す）、`｟ ｠` が Tr（縦組の字形があれば使う）なので、アプリによって見え方が違います（補助 CI run 44623794218）。

- Safari 27.2 では、`text-orientation: upright` を指定した縦組で `⦅ ⦆` だけが横組の形のまま出て、横組や `mixed` では `｟ ｠` と同じ形になります。
- DirectWrite（Windows）の縦組では `⦅ ⦆` の横組の字形を 90 度回して描くため、`｟ ｠` とほぼ同じに見えますが、隣の字との間が少し詰まります。
- CoreText と Edge では、横組・縦組のどちらでも `⦅ ⦆` と `｟ ｠` が同じ形で表示されました。

この字形と字間の差は、各アプリが Unicode の縦組の向きの指定を扱うときに生じるため、フォント側の設定ではそろえられません。
縦組の本文に `｟ ｠` を使うと、確かめたどの環境でも同じ縦組の字形になります。

## SBOM と証明

リリースには材料と依存を記した部品表（SBOM）を CycloneDX 形式の JSON ファイル `DokushoUD-<版>.cdx.json` として 1 つ添えます。
部品表にはビルドに使う Python の依存パッケージ、元の BIZ UD・BIZ UDP の 8 ファイルと配布フォントの 8 ファイルを載せ、ファイルの SHA-256 とライセンス、どの材料から作ったかを記録します。
部品表を添えるようになる前のリリースには、あとから追加していません。
`gh attestation` が使える GitHub CLI で、フォントのビルドの来歴、フォントに対応する SBOM の証明、SBOM 自体のビルドの来歴を確かめられます。

```sh
# 1.010 は例です。ダウンロードした版のファイル名に置き換えます。
gh attestation verify DokushoUDMincho-Regular.ttf --repo hayatedayon/dokusho-ud-fonts \
  --signer-workflow hayatedayon/dokusho-ud-fonts/.github/workflows/release.yml
gh attestation verify DokushoUDMincho-Regular.ttf --repo hayatedayon/dokusho-ud-fonts \
  --signer-workflow hayatedayon/dokusho-ud-fonts/.github/workflows/release.yml \
  --predicate-type https://cyclonedx.org/bom
gh attestation verify DokushoUD-1.010.cdx.json --repo hayatedayon/dokusho-ud-fonts \
  --signer-workflow hayatedayon/dokusho-ud-fonts/.github/workflows/release.yml
```

証明が付くリリースからダウンロードしたファイルごとに、確かめたい証明に対応するコマンドを実行してください。
`--signer-workflow` にリリース用ワークフローを指定しているので、そのワークフローが作った証明かどうかも確かめられます。
部品表の作り方と形式の検査は [作り方と確認の「SBOM と証明」](docs/DEVELOPMENT.md#sbom-と証明) にまとめています。

## ライセンス

このフォントは [SIL Open Font License 1.1](OFL.txt) で配布しています。
個人でも商用でも無料で使え、アプリや文書に同梱して配れます。
フォントだけを単体で販売することはできません。
元のフォントの著作権表示は `OFL.txt` に記載しています。
配布するフォントの一つ一つに、OFL が求める著作権表示と使用許諾の全文を `name` テーブルの著作権表示とライセンスの欄に入れています。
配布したフォントをそのまま再配布し、利用者がこれらの欄を容易に読めるなら、著作権表示と条文を別ファイルで添える必要はありません。
読書 UD はモリサワから独立したプロジェクトです。
不具合を見つけたら、このリポジトリの Issue からお知らせください。

## 資料

- 組版機能の一覧や設定の例は [機能と変更点](docs/FEATURES.md) で読めます。
- 自分でビルドするときは [作り方と確認](docs/DEVELOPMENT.md) の手順を参照してください。
- 測定した環境と結果は [校正と確認の記録](docs/PROOFING.md) にまとめています。
- 版ごとの変更内容は [変更履歴（FONTLOG.txt）](FONTLOG.txt) にあります。
