# Zizai Diagrams v0.6.0

独立型の図示用Pythonライブラリ。業務全体を横スイムレーン、タスク内のToDoを横BPMN（基本記号サブセット）、ロードマップをガントチャートで定義し、編集可能なPowerPoint図形・テキスト・コネクタへ変換する。Node.js、VSIX、スライドエンジンは不要。

## インストール（Windows / PowerShell）

```powershell
cd zizai-diagrams
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\python.exe -m zizai_diagrams examples/all-diagrams.md -o workflow.pptx --json workflow.json
```

`python-pptx` 1.x（MIT、https://github.com/scanny/python-pptx）をPPTX出力に採用。インストール時には依存パッケージの取得が必要だが、変換時は外部通信不要。構文解析・CSS・座標計算は標準ライブラリ中心。PNG検証・寸法取得には Pillow を使用。Python 3.10以上。

## 構文

```markdown
:: graph swimlane
# データ分析業務
::: lane L01 label="依頼者"
node T01 label="分析依頼"
node T03 label="結果確認"
:::
::: lane L02 label="データ担当"
node T02 label="データ抽出" detail="task03.md" class=important
:::
T01 -> T02 -> T03
:: graph swimlane
```

```markdown
:: graph bpmn
# データ抽出
start S01
node D01 label="SQL作成"
node D02 label="ドライラン"
check G01 label="実行可能？"
node D03 label="SQL修正"
node D04 label="SQL実行"
end E01
S01 -> D01 -> D02 -> G01
G01 -> D04 label="OK"
G01 -> D03 label="NG"
D03 -> D02
D04 -> E01
:: graph bpmn
```

- `:: graph swimlane` / `:: graph bpmn` で開始・終了（同一記法）。1ファイルに複数の図を定義可能。`#` はタイトル。
- `::: lane ID label="表示名"` 〜 `:::` で所属を定義。レーン順は定義順。レーンを使用する場合は全ノードがいずれかのレーンに所属する。
- `node`（処理）、`start`（開始円）、`end`（終了円）、`check`（排他分岐）、`parallel`（並列分岐・合流）。IDは図内で一意。
- 引用符の外側に `->` があれば接続行。`A -> B -> C` は2本のエッジ。ラベルやCSSクラスは個別の接続行で指定する。
- ノード属性：`label`、`class`、`description`、`detail`、`icon`。`description` と `detail`は中間データに保持するメタデータで、PPTX内のリンクには未変換。
- レーン属性：`label`、`class`。エッジ属性：`label`、`class`。
- 不明なID、構文・属性、未対応CSSはエラーとして報告する。

## ガントチャート（v0.6.0）

```markdown
:: graph gantt
# 開発スケジュール
::: period P01 label="2026年" weight=1
period P01_1 label="上期"
period P01_2 label="下期"
:::
::: period P02 label="2027～2029年" weight=2
period P02_1 label="2027年"
period P02_2 label="2028年"
period P02_3 label="2029年"
:::
::: lane L01 label="開発"
bar A label="機能開発" start=P01_2 end=P02_1 icon=python
:::
:: graph gantt
```

- 大ピリオドは `::: period ID label="表示名" weight=1` 〜 `:::`、中ピリオドは内部の `period ID label="表示名" weight=1`。2階層まで。IDはピリオド全体で一意。
- `weight` は有限の正数（小数可）、既定1。同じ親・同じ階層内でのみ比率を計算する。大ピリオドは時間軸全体を、中ピリオドは親の幅を分割する。記述順が横方向の順序。日付は解釈しない。
- 中ピリオドがない大ピリオドはヘッダーを縦結合する。`start` / `end` には大・中いずれのIDも指定可。開始の左端から終了の右端まで（両端を含む）。
- 描画要素は `bar` のみ。ID、`label`、`start`、`end` 必須。`class`、`icon` 任意。レーン内の重複期間は縦に自動配置する。エッジは未対応。矢印・マーカーは bar のCSS形状として対応（独立した構文は追加しない）。
- CSS: `graph.gantt`, `graph.gantt lane`, `graph.gantt lane-label`, `period.major`, `period.minor`, `graph.gantt grid`, `bar`, `bar icon`。期間バーの幅はピリオドから決定しCSSでは上書きしない。円・正方形は height を直径・一辺に使用する。ヘッダーの高さは階層ごとのCSSで設定する。
- 中間データの `periods` に各ピリオドの矩形、親ID、weight、ラベルを保持。barは `nodes` に格納する。共通の図形・文字・PPTX出力処理を再利用。
- `examples/gantt.md` 単体、`examples/all-diagrams.md` で3種類の図を出力可能。

```powershell
python -m zizai_diagrams examples/all-diagrams.md -o all-diagrams.pptx
```

## 配置

座標の原点は左上、単位はCSS px。既定1280×720px（1px=9525EMU）。フィードバックエッジを除いた有向グラフから列を算出し、レーンまたは分岐ごとに行を割り当てる。ノードのX座標は接続順で決定し、同一レーン・同一列の複数ノードは縦にずらす。エッジは必ず右側面中央から左側面中央へ接続し、水平・垂直線で図形を迂回する。ループも右出発・左到着。レイアウトは縦横比を保って描画領域に収める。

## CSS

同梱 `zizai_diagrams/theme.css` が既定テーマ。追加CSSは `--css custom.css` で上書きする。

```css
:root { --blue: #164F73; }
graph.swimlane { gap: 64px; }
node.important { background-color: var(--blue); color: #ffffff; }
graph.bpmn node.check { width: 60px; height: 60px; }
edge { stroke: #183451; stroke-width: 2px; }
```

対応範囲：要素・クラス・子孫・直下・カンマ区切りセレクター、詳細度、`:root` のCSS変数と `var()`。色は16進数・transparent・none、長さは非負px。プロパティは同梱テーマ参照。`font-family`、`min-width` も使用可能。一般のCSS全体、Flexbox/Grid、疑似要素には未対応。CSSで適用する対象によって有効なプロパティは異なる（例：`edge` はstroke等）。経路確保のため最小余白を設ける。影は明示的に無効化。

## Python API / スライドエンジン連携

```python
from pathlib import Path
from zizai_diagrams import compile_diagrams, export_pptx

source = Path('examples/swimlane.md').read_text(encoding='utf-8')
layouts = compile_diagrams(source, width=1280, height=720)
export_pptx(layouts, 'workflow.pptx')

# 親コンテナ内に配置するための中間データ
layout = compile_diagrams(source, width=1100, height=540, origin=(90, 100))[0]
```

`compile_diagrams` は図ごとに `width`, `height`, `shapes`, `texts`, `images`, `connectors`, `warnings`, `nodes`, `title`, `type`, `background`, `scale` を返す。既存 `zizai_slides/layout.py` の `shapes` / `texts` のフィールドを参考にした拡張契約で、`connectors[].points` は直角折れ線座標。現行スライドエンジン自体には変更を加えていないため、その出力側でellipse/diamond/connectors対応、描画順序（背景→エッジ→ノード→文字）、座標オフセット、`:::: graph src=...` の呼び出しを追加する必要がある。`draw_into(slide, layout)` はpython-pptxで既存スライドに追記できるAPI。

## テスト

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

構文解析、未定義ID、CSS、順方向・逆方向ポート、ノード衝突回避、レーン配置、並列/自己ループ、PPTX内部XMLを検証。サンプル2図をLibreOfficeでレンダリングして確認。

## v0.1.0 の範囲・制約

- BPMN 2.0の完全実装ではない。メッセージフロー・イベント種別・データオブジェクト・プール等は未実装。
- CSS解析・描画処理のスライドエンジンとの共通ライブラリ化は未実施。中間データ互換を意識した独立実装。
- PPTX内のノード、文字、直角接続線の各線分は編集可能。ただしPowerPoint上でノードを移動した場合の経路自動追従・再計算は未実装。
- 図形との衝突回避を行う。接続線同士の交差/共有、エッジラベルと他要素の衝突の完全な回避は保証しない。
- HTML/SVG出力、VSCode拡張、既存スライドへの実際の組込み、Windows実機テストは未実施。


## SVGアイコン辞書（v0.4.0）

17種類のSVGをパッケージ内 `zizai_diagrams/assets/icons/` に同梱。初期登録・ネットワークアクセス不要。通常ノードに `icon=ID` で割り当てる。BPMN・スイムレーン共通。アイコンの色・縦横比を保持し、ノード左に配置。ノードの左右側面接続ルールは変更しない。

| 分類 | ID |
|---|---|
| Microsoft | `ms.excel`, `ms.ppt`, `ms.word`, `ms.outlook`, `ms.pam`, `ms.onedrive` |
| Google Cloud | `gcp`, `gcp.bigquery`, `gcp.storage`, `gcp.cloudrun` |
| その他 | `slack`, `tableau`, `python`, `duckdb`, `github`, `vscode`, `kiro` |

```markdown
:: graph bpmn
# データ分析フロー
node A label="データ抽出" icon=gcp.bigquery
node B label="集計" icon=ms.excel
node C label="資料作成" icon=ms.ppt
node D label="共有" icon=slack
A -> B -> C -> D
:: graph bpmn
```

```powershell
python -m pip install .
python -m zizai_diagrams icons list
python -m zizai_diagrams examples/icons.md -o icons.pptx
```

- 同梱フォルダの `ms/excel.svg` を `ms.excel` として参照。名前空間の区切りは `.`。従来の `bigquery`, `cloud-storage`, `cloud-run` も互換エイリアスとして利用可能（独自登録の旧IDがあればそちらを優先）。
- 外部登録先 `~/.zizai/icons/`（Windows `%USERPROFILE%\.zizai\icons\`）または `--icon-dir` で同梱アイコンを上書きできる。同一フォルダ・同一IDではSVGをPNGより優先。IDは大文字小文字、ハイフン、アンダースコアを区別しないが名前空間は区別する。未登録IDはエラー。
- `icons register` は個別登録。`icons import` はZIP内のファイル名から登録。`--namespace gcp` を付けると `gcp.<ファイル名>` になる（公式ZIPのファイル名によっては個別登録が必要）。既存外部登録はZIP取込で上書きしない。

```powershell
python -m zizai_diagrams icons register BigQuery.svg --name gcp.bigquery
python -m zizai_diagrams icons import custom-icons.zip --namespace custom
```

```css
node icon { width: 32px; gap: 8px; }
```

PPTX内にはSVG原本とPNG互換画像が格納される。同梱SVG用の小さなPNGは `assets/fallback` に別管理・事前生成しているため、同梱アイコンの利用ではCairoSVG/Cairo不要。独自SVGの登録・出力は `python -m pip install ".[svg]"` とCairoランタイムが必要（登録自体はCairo不要）。SVGは自己完結型のみ（外部参照・埋込画像・style要素などは拒否）。PNG互換性は維持。PowerPoint上でアイコンの移動・拡縮可能。内部パスは個別編集不可。Windows実機の表示は未検証。

Python API: `IconRegistry(directory=None)`, `register_icon(path, name, directory=None)`, `register_png(...)`, `import_zip(path, directory=None, namespace=None)`, `compile_diagrams(..., icon_dir=None)`。JSONの `images` はローカルパスを持つため別環境では画像ファイルも必要。PPTXは画像内蔵。

アイコンは第三者カタログから取得したSVG（GCPはGoogle Cloud旧版アイコン、Officeは旧版ロゴ含む）。公式サイトから直接取得した最新ロゴではない。出典・商標上の注意は `zizai_diagrams/assets/icons/SOURCES.md` を参照。公開・再配布する場合は各ブランドの利用条件を確認すること。

## v0.5.0 検証

従来17件＋ガント7件の合計24件の自動テストを実行。3図をLibreOfficeで描画確認。Windows・PowerPoint実機と既存スライドエンジンへの組み込みは未検証。


## v0.6.0 ガントチャートの表現拡張

既存の `bar` 構文、2段ピリオド、同親・同階層 weight 配分は変更なし。

```markdown
bar A label="構築\n検証" start=P01_1:0.25 end=P01_2:0.75 class=planned
bar B label="リリース" start=P02_1:0.5 end=P02_1:0.5 class=marker
```

```css
bar.planned { shape: arrow; border-style: dashed; border-color: #3e70d0; border-width: 1px; background-opacity: 0.4; }
bar.marker { shape: circle; height: 14px; background-color: #ff4975; label-position: bottom; label-width: 180px; label-height: 40px; label-gap: 3px; }
period.major.focus grid { background-color: #fff2f5; }
```

- `start=ID:0.25` は該当ピリオドの左端から25%の位置。`end=ID:0.75` は75%の位置。値は0～1、親・子どちらも指定可。省略時は start=0、end=1。期間バーは正の幅が必要。円・正方形のみ同一位置の start/end が可能。円・正方形は指定区間の中央に配置し、時間軸の端では図形がはみ出さないよう位置を補正する。
- `shape`: `rect`（既定）、`arrow`、`circle`、`square`。ガントのbar用。arrowは右向きのネイティブPowerPoint図形、circleとsquareは高さを直径・一辺にする。
- `border-style`: `solid`、`dashed`、`dotted`、`none`。`background-opacity` は塗りの不透明度（0=透明、1=不透明）。`opacity` は図形の塗り・枠線と文字の不透明度（アイコンには適用しない）。両方指定すると塗りの不透明度は積になる。
- `label-position`: `inside`、`top`、`bottom`。円・正方形は既定で bottom、それ以外は inside。外部ラベルは `label-width`、`label-height`、`label-gap` で領域を指定する。重なる場合は同一レーン内で縦方向に自動配置する。外部ラベルとアイコンの併用、円・正方形へのアイコン指定は未対応。
- ガントの `label` では `\n` で明示改行。文字は領域内で折り返し、必要に応じ縮小する。
- `period.major.focus grid` で指定した大ピリオドに属する列全体の背景を変更できる。`period.minor.CLASS grid` も利用可。対象の period に class 属性を指定する。
- `graph.gantt title` に背景色、幅、角丸を指定するとタイトル背景を描画する。上下で異なる角丸には未対応。
- 中間データの図形に `borderStyle`、`opacity`、`backgroundOpacity` を追加。文字にも `opacity` を追加。既存の構造は維持。

### 添付図の再現例

```powershell
python -m zizai_diagrams examples/gantt-reference.md --css examples/gantt-reference.css --width 1376 --height 428 -o gantt-reference.pptx
```

再現例は画像を貼り付けるのではなく、編集可能なPowerPoint図形・テキストとして生成。フォント、タイトルの角丸、細かな位置などは元画像と完全一致しない。実際の時間長ではなく表示ピリオド内の比率で位置を決定する。従来24件＋追加6件、計30件のテストが成功。3図と再現例のLibreOfficeレンダリングを確認。Windows/PowerPoint実機、Slide Studio組み込み、公開リポジトリへのpushは未実施。

## v0.7.0: アイコン・Markdown表・Slide Studio連携アダプター

- ガントの円・正方形および外部ラベルに icon を指定可能。外部ラベルの左にアイコンを配置し、ラベル領域ごと重複回避する。マーカーを拡大しない。明示的な inside の場合はマーカー内の上部にアイコン、下部に文字を置く。小さなマーカーでは文字も縮小するため外部ラベルを推奨。
- 表は `::: table standard` / `simple` / `stripe`。クラスは任意追加可能。通常のMarkdown表と `:---` / `:---:` / `---:` に対応。`columns="2:5:2"` は列幅の比率、`width=100%` は利用可能幅（左右の表paddingを除く）に対する割合。
- セル結合はセル末尾の `{colspan=2}` / `{rowspan=2}`。結合済みセルの位置は後続行から省略する。列数は区切り行で決定。見出しと本文の縦結合は不可。セル単位のCSSクラス・SVG指定は `{class=important icon=ms.excel}`。セル全体が `[完了]{.turquoise-light}` の場合はインラインラベルとして描画（任意の複合インライン記法は未対応）。
- CSS: `table th` / `table td` / `table.standard td:first-child` / `table.stripe tbody tr:nth-child(odd) td`。`text-align`、`vertical-align`、`border` および方向別の `border-bottom` 等（solid/none）、`border-collapse: collapse` を追加。表は個別の編集可能な図形と文字として出力する（PowerPointのネイティブ表オブジェクトではない）。

```markdown
::: table standard columns="2:5:2" width=100%
| 項目 | 内容 | 状態 |
|:---|:---|:---:|
| 抽出 {icon=gcp.bigquery} | データ取得 | [完了]{.turquoise-light} |
:::
```

```powershell
python -m zizai_diagrams examples/tables.md -o tables.pptx
```

### Slide Studio連携（独立アダプター）

既存 `zizai_slides` をPythonからimport可能にした環境で、`zizai_diagrams.slide_bridge` を利用する。既存スライドのレイアウトを使い、埋め込み領域のみ図示エンジンへ委譲。図・表は同じ座標データからHTML（SVG）とPPTX（ネイティブオブジェクト）を生成する。参照先は入力Markdownのあるディレクトリ配下。`height` の既定は図400px、表280px。通常のMarkdown表は既存スライドエンジンに委譲する。

```markdown
:::: graph src="swimlane.md" height=400px
```

```powershell
python -m zizai_diagrams.slide_bridge examples/slide-integration.md -o slides.pptx --html slides.html
```

現行GitHub mainの `compile_deck` / `Layout` / `export_editable` / `document_html` のインターフェースを参照して作成した。既存VSIXの呼び出し先変更や既存パッケージの修正は行っていない。既存エンジンとの結合動作は未検証。公開GitHubへのpushはDNSエラーのため未実施。同梱ロゴの再配布条件は引き続き各ブランドのガイドラインを確認すること。
