# cfa — C機能構造解析ツール

C ソースコードを静的解析して「どんな機能があり、どう動き、何を守っているか」を細かく可視化するツールです。

- **解析は AI を使いません。** tree-sitter による構文解析とルールベースの解析だけで、オフラインで完結します（外部送信なし）。
- 出力はブラウザで開く `report.html`（1ファイル、オフライン閲覧可）、Excel で開ける CSV、GitHub Copilot に渡しやすい機能別 Markdown。
- 任意で、解析結果を **GitHub Copilot CLI** に渡して自然文の「機能説明書」に翻訳できます（`cfa explain`）。そのための Copilot 用 Skill も同梱しています。

## 何がわかるか

| 観点 | 内容 |
|---|---|
| 機能 | 呼び出し関係・共有グローバル変数・関数名の接頭辞・ファイルから関数を自動グルーピングし「機能」として一覧化。入口関数、起点（周期タスク/ISR 候補）、機能間の依存、外部 API |
| 関数 | シグネチャ、ヘッダコメント、呼び出し元/先、関数ポインタ呼出し、グローバル変数の読み/書き/アドレス渡し、複雑度、#if 有効条件、ソース |
| 排他制御 | SpinLock（GetSpinlock 等）、ExclusiveArea（SchM_Enter/Exit）、割込み禁止（SuspendAllInterrupts / DisableInterrupts 等）、Resource/Mutex を検出。ロックごとに保護している変数・区間内の呼び出し |
| 排他の警告 | 区間内での return/goto、関数終了時の未解放、対応のない解放、同一ロックの二重取得、**ロック取得順序の逆転（デッドロック候補）** |
| 排他漏れ候補 | 区間内と区間外の両方でアクセスされるグローバル変数、ISR と他関数で共有され排他のない変数（重要度 高/中/低）。呼び出し元が常に排他内で呼ぶ関数は考慮 |
| ISR | `ISR(name)` や名前から ISR を判定し、ISR から到達する関数を追跡 |
| キュー | head/tail/count 等を持つキュー風構造体、その実体、投入側/取出し側の関数、排他の有無、OS のキュー API |
| ガード | NULL チェック、範囲チェック、状態チェック、入口の早期リターン、Det/assert 等のエラー報告。**NULL チェックのないポインタ引数**の候補 |
| #if 切替 | 条件コンパイルのマクロと、それで有効/無効が切り替わる関数（仕向け切替の把握） |
| 診断 | Dem / Dcm / FiM / Det / NvM の呼び出しと、第1引数（イベントID等）ごとの利用関数 |
| データ | グローバル変数・構造体・enum・マクロ・typedef と、それを使う関数 |

AUTOSAR のコンパイラ抽象化マクロ（`FUNC()`, `P2VAR()`, `P2CONST()`, `VAR()`, `CONST()`, `STATIC`, `INLINE` 等）は解析前に置き換えるので、そのまま解析できます。文字コードは UTF-8 / Shift_JIS(CP932) / EUC-JP を自動判定します。

## セットアップ（Windows）

1. Python 3.10 以上をインストール（`python --version` で確認）
2. このフォルダで `setup.bat` を実行
   - 社内ネットワークで PyPI に出られない場合も、同梱の `wheels\` から自動でオフラインインストールします（Windows 64bit / Python 3.10〜3.14）

## 使い方

### 1. 解析する

```bat
cfa.bat analyze D:\src\DiagDiesel -o out\diesel --name ディーゼル
```

出力（`out\diesel\`）:

| ファイル | 内容 |
|---|---|
| `report.html` | メインのレポート。タブ: 概要 / 機能 / 関数 / 排他制御 / キュー / ガード / #if切替 / 診断ID / データ / ファイル。関数名をクリックすると詳細とソース（排他区間・ガード・警告行を色分け）が開きます |
| `csv\*.csv` | functions / features / critical_sections / lock_warnings / race_candidates / guards / queues / config_switches / globals / diag_ids / structs / macros（Excel でそのまま開ける UTF-8 BOM 付き） |
| `copilot\index.md` | 全体サマリ（Copilot に渡す用） |
| `copilot\features\Fxx_*.md` | 機能ごとの詳細（Copilot に渡す用。既定ではソースコード本文を含めない） |
| `analysis.json` | 全解析結果（compare や独自加工用） |
| `callgraph.dot` | 呼び出しグラフ（Graphviz で描画可能） |

オプション:

- `--exclude <パターン>` … 解析から除外するフォルダ/ファイル（複数指定可。下記「一部を除外する」参照）
- `--exclude-file excludes.txt` … 除外パターンを1行1つ書いたファイル
- `--include-code` … Copilot 用 Markdown に関数のソースも含める（説明の精度は上がるが、コードを Copilot に渡すことになる）
- `--no-source` … report.html / analysis.json にソースを含めない（レポートを配布する場合など）
- `--config rules.json` … 検出ルールのカスタマイズ（下記）

#### パスの指定

ソースフォルダ・`--config`・`--exclude-file`・explain/compare の入力フォルダは、絶対パスでも相対パスでも指定できます。相対パスはまずカレントフォルダ基準で探し、見つからなければ **cfa.bat のあるフォルダ基準** で探します（例: `cfa.bat analyze ..\src\Diag` は、cfa.bat の隣の階層にある src を指せます）。出力フォルダ（`-o`）の相対パスはカレントフォルダ基準です。

#### 一部を除外する

指定フォルダ配下のうち不要な部分は `--exclude` で外せます。パターンはソースフォルダからの相対パスで、フォルダ名・ファイル名・ワイルドカード（`*` `?`）が使えます。

```bat
rem 名前が test のフォルダをすべて除外（どの階層でも）
cfa.bat analyze D:\src\Diag -o out\diag --exclude test
rem 特定のサブフォルダだけ除外
cfa.bat analyze D:\src\Diag -o out\diag --exclude BSW\Dem --exclude Tools\Gen
rem ファイル名のパターンで除外
cfa.bat analyze D:\src\Diag -o out\diag --exclude *_stub.c --exclude Cfg\*_PBcfg.c
```

除外が多い場合はテキストファイルにまとめて `--exclude-file excludes.txt` で指定できます（1行1パターン、`#` 以降はコメント）。`rules.json` の `"exclude": [...]` に書いておくこともできます。指定した除外パターンは実行時に表示されます。

### 2. Copilot CLI で説明書にする（任意）

事前に GitHub Copilot CLI を用意します（`npm install -g @github/copilot` → `copilot` を一度起動してログイン）。

```bat
rem 全機能の説明書
cfa.bat explain out\diesel
rem 全体概要＋全機能＋排他/キュー/ガードのレビュー
cfa.bat explain out\diesel --mode all
rem 一部の機能だけ
cfa.bat explain out\diesel --features F01,F03
rem 実行せずに、Copilot に渡すコマンドだけ確認
cfa.bat explain out\diesel --mode all --dry-run
```

- 結果は `out\diesel\explain\` に機能ごとの Markdown と、まとめた `機能説明書.md` として保存されます。
- 内部では `copilot -p "<指示> @features/F01_xxx.md" -s --no-ask-user --deny-tool=shell --deny-tool=write` を機能ごとに実行します（Copilot にはファイルの変更やコマンド実行をさせません）。
- 大きな機能の Markdown は `--max-chars`（既定 60000 文字）で関数単位に分割して渡します。
- `--model <名前>` で Copilot CLI のモデル指定、`--copilot-cmd` で copilot のパス指定、`--copilot-arg` で追加引数を渡せます。

### 3. Copilot 用 Skill

`skills\c-feature-explainer\SKILL.md` が Copilot 用の Skill です。解析結果の読み方、守るルール（入力にない事実を作らない、推測は明記、警告は断定しない）、モード別（feature / overview / review / diff）の出力形式を定義しています。

- `cfa explain` は解析結果フォルダ内（`copilot\.github\skills\`）に自動で配置して使います。
- Copilot CLI や VS Code の Copilot Chat で手動で使う場合:
  ```bat
  rem 個人用（~\.copilot\skills）に配置
  cfa.bat install-skill
  rem 特定のリポジトリ（.github\skills）に配置
  cfa.bat install-skill --repo D:\src\MyRepo
  ```
  その後 Copilot に「/c-feature-explainer スキルで @out/diesel/copilot/features/F01_xxx.md を説明して」のように依頼します。

### 4. 2つのコードを比較する（補助機能）

```bat
cfa.bat analyze D:\src\DiagGasoline -o out\gasoline --name ガソリン
cfa.bat analyze D:\src\DiagDiesel   -o out\diesel   --name ディーゼル
cfa.bat compare out\gasoline out\diesel -o out\compare --name-a ガソリン --name-b ディーゼル
rem Copilot で差分説明も作る
cfa.bat compare out\gasoline out\diesel -o out\compare --name-a ガソリン --name-b ディーゼル --explain
```

- `compare.md` / `compare_functions.csv`: 関数ごとに「同一 / 差分あり（ロック・ガード・呼出し先・書込変数・診断API・キュー・#if のどれが違うか） / 片方のみ」、グローバル変数・マクロ値・構造体フィールド・ロック・診断ID の差。
- 関数名に仕向けごとの接頭辞がある場合は `--strip "^Gsl_" --strip "^Dsl_"` のように正規表現で除いてから対応付けできます。

## 検出ルールのカスタマイズ

```bat
cfa.bat rules > rules.json
```

で既定ルールを書き出し、編集して `--config rules.json` で指定します。主な項目:

- `locks`: 排他 API の enter / exit パターン（正規表現）とロック名の取り方（`arg0` = 第1引数、`suffix` = 関数名の後半）
- `macro_substitutions`: 解析前のマクロ置換（独自のコンパイラ抽象化マクロや `__far` 等の拡張キーワード）
- `queue`: キュー関数名・OS API・キュー構造体のフィールド名
- `guards`: NULL とみなす値、エラー報告 API、状態変数名のパターン
- `diag`: 診断 API のパターン
- `max_feature_size`: 1機能の最大関数数（超えると細かく再分割）

キー名の末尾に `_append` を付けると既定に追加になります（例: `"locks_append": [ {...} ]`）。

## 制約・注意

- プリプロセッサは実行しません。`#if` の両方の分岐を解析し、各関数に有効条件を付けて表示します。
- 排他区間は関数内の字句順で判定します（実行経路を完全には追跡しません）。関数をまたぐロック（A 関数で取得し B 関数で解放）は警告になります。
- マクロで関数や文を生成している箇所は構文解析できないことがあります。件数は「概要」と「ファイル」タブに表示されるので、必要なら `macro_substitutions` に置換を追加してください。
- 機能のグルーピングと仮称は機械的なものです。正式な機能名は Copilot の説明書や人の判断で付けてください。

## 構成

```
cfa\            ツール本体（Python）
  extract.py    構文解析・関数単位の解析（排他区間、ガード等）
  analysis.py   横断解析（呼び出しグラフ、機能グルーピング、排他漏れ候補、キュー、#if）
  export.py     CSV / JSON / DOT / Copilot 用 Markdown
  html_report.py report.html
  compare.py    2つの解析結果の比較
  copilot.py    Copilot CLI 連携
  patterns.py   検出ルールの既定値
skills\c-feature-explainer\SKILL.md   Copilot 用 Skill
samples\        動作確認用サンプル（ディーゼル版 / ガソリン版の簡易 Diag コード）
sample_output\  サンプルの解析結果
wheels\         オフラインインストール用パッケージ
```
