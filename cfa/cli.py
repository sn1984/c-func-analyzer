"""コマンドライン入口。

  python -m cfa analyze <ソースのフォルダ> -o <出力フォルダ> [--name 名前] [--config rules.json]
  python -m cfa explain <出力フォルダ> [--mode feature|overview|review|all] [--features F01,F02]
  python -m cfa compare <解析結果A> <解析結果B> -o <出力フォルダ> [--name-a ガソリン --name-b ディーゼル] [--explain]
  python -m cfa install-skill [--repo <リポジトリのフォルダ>]
  python -m cfa rules > rules.json     （既定ルールを書き出してカスタマイズ）
"""
import argparse
import json
import os
import sys
import time


def _utf8_console():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


TOOL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def resolve_input(path):
    """入力パスを解決する。カレントフォルダ基準で見つからなければ、ツール（cfa.bat）のフォルダ基準でも探す。"""
    if path is None or os.path.isabs(path) or os.path.exists(path):
        return os.path.abspath(path) if path else path
    alt = os.path.join(TOOL_DIR, path)
    if os.path.exists(alt):
        print(f"  ※ {path} はカレントフォルダに無いため、ツールのフォルダ基準で使います: {alt}")
        return alt
    raise SystemExit(f"見つかりません: {path}\n  （探した場所: {os.path.abspath(path)} / {alt}）")


def cmd_analyze(a):
    from .patterns import load_rules
    from .extract import extract_project
    from .analysis import analyze
    from .export import write_json, write_csvs, write_dot, write_copilot_md
    from .html_report import write_html
    t = time.time()
    rules = load_rules(resolve_input(a.config))
    src = resolve_input(a.source)
    name = a.name or os.path.basename(src.rstrip("\\/"))
    out = os.path.abspath(a.output or (name + "_cfa"))
    os.makedirs(out, exist_ok=True)

    def prog(i, n, p):
        if i == 1 or i == n or i % 50 == 0:
            print(f"  解析中 {i}/{n}: {os.path.relpath(p, src) if os.path.isdir(src) else p}", flush=True)

    print(f"[1/3] 構文解析: {src}")
    excludes = list(a.exclude or []) + list(rules.get("exclude", []))
    if a.exclude_file:
        with open(resolve_input(a.exclude_file), encoding="utf-8-sig") as ef:
            excludes += [l.strip() for l in ef if l.strip() and not l.strip().startswith("#")]
    if excludes:
        print("  除外パターン: " + ", ".join(excludes))
    recs = extract_project(src, rules, exclude=tuple(excludes), progress=prog)
    if not recs:
        raise SystemExit("C ソース（.c/.h）が見つかりません。")
    print("[2/3] 横断解析（呼び出し関係・機能グルーピング・排他/キュー/ガード）")
    res = analyze(recs, rules, name)
    print("[3/3] 出力")
    write_json(res, os.path.join(out, "analysis.json"), include_source=not a.no_source)
    write_html(res, os.path.join(out, "report.html"), include_source=not a.no_source)
    write_csvs(res, out)
    write_dot(res, os.path.join(out, "callgraph.dot"))
    idx, paths = write_copilot_md(res, out, include_code=a.include_code)
    S = res["summary"]
    print(f"\n完了 ({time.time() - t:.1f}秒)  ファイル {S['files']} / 行 {S['lines']} / 関数 {S['functions']} / 機能 {S['features']}"
          f" / 排他区間 {S['critical_sections']} / 排他警告 {S['lock_warnings']} / 排他漏れ候補 {len(res['concurrency']['race_candidates'])}")
    if S["parse_error_lines"]:
        print(f"  注意: 構文解析できなかった行が {S['parse_error_lines']} 行あります（report.html の「ファイル」タブ参照）")
    print(f"  レポート : {os.path.join(out, 'report.html')}")
    print(f"  CSV      : {os.path.join(out, 'csv')}")
    print(f"  Copilot用: {idx} ほか {len(paths)} 機能")


def cmd_explain(a):
    from .copilot import explain
    extra = a.copilot_arg or []
    explain(resolve_input(a.result), mode=a.mode, features=a.features, model=a.model, copilot_cmd=a.copilot_cmd,
            extra=extra, max_chars=a.max_chars, timeout=a.timeout, dry_run=a.dry_run)


def cmd_compare(a):
    from .compare import compare
    out = os.path.abspath(a.output)
    a.a, a.b = resolve_input(a.a), resolve_input(a.b)
    p = compare(a.a, a.b, out, a.name_a, a.name_b, a.strip or [])
    print(f"比較結果: {p}\n         {os.path.join(out, 'compare_functions.csv')}")
    if a.explain:
        from .copilot import explain_diff
        explain_diff(out, os.path.abspath(a.a), os.path.abspath(a.b), a.name_a, a.name_b, model=a.model,
                     copilot_cmd=a.copilot_cmd, dry_run=a.dry_run)


def cmd_install_skill(a):
    from .copilot import install_skill, install_skill_personal
    p = install_skill(os.path.abspath(a.repo)) if a.repo else install_skill_personal()
    print(f"Skill を配置しました: {p}")


def cmd_rules(a):
    from .patterns import DEFAULT_RULES
    print(json.dumps(DEFAULT_RULES, ensure_ascii=False, indent=2))


def main(argv=None):
    _utf8_console()
    ap = argparse.ArgumentParser(prog="cfa", description="C機能構造解析ツール（静的解析・AI不使用）")
    sp = ap.add_subparsers(dest="cmd", required=True)

    p = sp.add_parser("analyze", help="Cソースを解析してレポートを出力")
    p.add_argument("source", help="解析するフォルダ（またはファイル）")
    p.add_argument("-o", "--output", help="出力フォルダ（既定: <名前>_cfa）")
    p.add_argument("--name", help="プロジェクト名（レポート表示用）")
    p.add_argument("--config", help="検出ルールの JSON（python -m cfa rules で雛形を出力）")
    p.add_argument("--exclude", action="append",
                   help="除外するフォルダ/ファイル（複数可）。名前・相対パス・ワイルドカード可。例: test, BSW/Dem, *_stub.c, Cfg/*.h")
    p.add_argument("--exclude-file", help="除外パターンを1行1つ書いたテキストファイル（# はコメント）")
    p.add_argument("--include-code", action="store_true", help="Copilot用 Markdown に関数のソースも含める")
    p.add_argument("--no-source", action="store_true", help="report.html / analysis.json にソースを含めない")
    p.set_defaults(func=cmd_analyze)

    p = sp.add_parser("explain", help="解析結果を GitHub Copilot CLI に渡して説明書を作る")
    p.add_argument("result", help="analyze の出力フォルダ")
    p.add_argument("--mode", default="feature", choices=["feature", "overview", "review", "all"])
    p.add_argument("--features", help="対象の機能ID（カンマ区切り。例: F01,F03）")
    p.add_argument("--model", help="Copilot CLI のモデル名（--model に渡す）")
    p.add_argument("--copilot-cmd", help="copilot コマンドのパス（既定: PATH 上の copilot）")
    p.add_argument("--copilot-arg", action="append", help="copilot に追加で渡す引数（複数可）")
    p.add_argument("--max-chars", type=int, default=60000, help="1回に渡す Markdown の最大文字数（超えると分割）")
    p.add_argument("--timeout", type=int, default=900, help="1回あたりのタイムアウト秒")
    p.add_argument("--dry-run", action="store_true", help="実行せずにコマンドだけ表示")
    p.set_defaults(func=cmd_explain)

    p = sp.add_parser("compare", help="2つの解析結果を簡易比較（補助機能）")
    p.add_argument("a", help="解析結果フォルダ A（analysis.json を含む）")
    p.add_argument("b", help="解析結果フォルダ B")
    p.add_argument("-o", "--output", default="compare_cfa")
    p.add_argument("--name-a", default="A")
    p.add_argument("--name-b", default="B")
    p.add_argument("--strip", action="append", help="関数名の対応付け前に除去する正規表現（例: ^Gsl_ ）")
    p.add_argument("--explain", action="store_true", help="Copilot CLI で差分説明も作る")
    p.add_argument("--model")
    p.add_argument("--copilot-cmd")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_compare)

    p = sp.add_parser("install-skill", help="Copilot 用 Skill を配置（既定: ~/.copilot/skills）")
    p.add_argument("--repo", help="指定したリポジトリの .github/skills に配置")
    p.set_defaults(func=cmd_install_skill)

    p = sp.add_parser("rules", help="既定の検出ルールを JSON で出力")
    p.set_defaults(func=cmd_rules)

    a = ap.parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    main()
