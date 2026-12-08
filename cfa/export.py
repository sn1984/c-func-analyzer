"""JSON / CSV / DOT / Copilot向けMarkdown の出力。"""
import csv
import json
import os
import re


def _j(x):
    return " ".join(str(i) for i in x) if isinstance(x, (list, tuple, set)) else ("" if x is None else str(x))


def strip_for_json(a, include_source=True):
    out = dict(a)
    funcs = {}
    for k, f in a["functions"].items():
        g = {kk: vv for kk, vv in f.items() if not kk.startswith("_")}
        if not include_source:
            g.pop("source", None)
        funcs[k] = g
    out["functions"] = funcs
    out["concurrency"] = dict(a["concurrency"], lock_api_usage=dict(a["concurrency"]["lock_api_usage"]))
    return out


def write_json(a, path, include_source=True):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(strip_for_json(a, include_source), f, ensure_ascii=False, indent=1, default=list)


def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            w.writerow([_j(x) for x in r])


def write_csvs(a, outdir):
    d = os.path.join(outdir, "csv")
    os.makedirs(d, exist_ok=True)
    F = a["functions"]
    feats = {ft["id"]: ft["name"] for ft in a["features"]}
    write_csv(os.path.join(d, "functions.csv"),
              ["関数", "ファイル", "行", "行数", "機能ID", "機能名", "static", "実行コンテキスト", "ISRから到達", "シグネチャ", "コメント(1行目)",
               "呼び出し元数", "呼び出し先数", "呼び出し元", "呼び出し先", "外部API", "間接呼出し数", "循環的複雑度", "最大ループ深さ",
               "グローバル読取", "グローバル書込", "グローバル読書", "排他区間数", "使用ロック", "排他警告", "ガード数", "ガード種別",
               "キュー操作", "診断API呼出", "#if条件", "未使用(static)"],
              [[k, f["file"], f["line"], f["loc"], f.get("feature"), feats.get(f.get("feature"), ""), f["static"], f["context"],
                f["reached_from_isr"], f["signature"], (f.get("comment") or "").split("\n")[0], f["fan_in"], f["fan_out"],
                f["callers"], f["callees"], f.get("external_calls", []), len(f.get("indirect_calls", [])), f.get("complexity"),
                f.get("max_loop_depth"), f.get("globals_read", []), f.get("globals_written", []), f.get("globals_rw", []),
                len(f.get("critical_sections", [])), sorted({s["kind"] + ":" + s["resource"] for s in f.get("critical_sections", [])}),
                [w["type"] for w in f.get("lock_warnings", [])], len(f.get("guards", [])),
                sorted({k2 for g in f.get("guards", []) for k2 in g["kinds"]}),
                sorted({q["name"] for q in f.get("queue_ops", [])}),
                [f"{x['api']}({x['id']})" for x in f.get("diag_calls", [])], f.get("cond", []), f.get("unused")]
               for k, f in sorted(F.items(), key=lambda kv: (kv[1]["file"], kv[1]["line"]))])
    write_csv(os.path.join(d, "features.csv"),
              ["機能ID", "機能名(自動)", "関数数", "行数", "複雑度合計", "ファイル", "入口関数", "書込グローバル", "参照のみグローバル",
               "使用ロック", "キュー操作", "ガード数", "排他警告数", "診断ID", "ISR", "依存先機能", "利用元機能", "外部API", "#if条件", "メンバ関数"],
              [[ft["id"], ft["name"], ft["size"], ft["loc"], ft["complexity"], ft["files"], ft["entry_points"],
                ft["globals_written"], ft["globals_read_only"], [f"{k}x{v}" for k, v in ft["locks"].items()], ft["queue_ops"],
                ft["guards"], ft["lock_warnings"], ft["diag_ids"], ft["isr"],
                [f"{k}({feats.get(k,'')})" for k in ft["depends_on_features"]], [f"{k}({feats.get(k,'')})" for k in ft["used_by_features"]],
                ft["external_apis"], ft["conditions"], ft["members"]] for ft in a["features"]])
    write_csv(os.path.join(d, "critical_sections.csv"),
              ["関数", "ファイル", "開始行", "終了行", "種別", "ロック/リソース", "取得API", "解放API", "読取グローバル", "書込グローバル",
               "区間内呼出し", "外側のロック", "早期解放行"],
              [[k, f["file"], s["start"], s["end"] or "未解放", s["kind"], s["resource"], s["enter_api"], s.get("exit_api", ""),
                s["globals_read"], s["globals_written"], s["calls"], s["nested_in"], s.get("early_exits", [])]
               for k, f in F.items() for s in f.get("critical_sections", [])])
    write_csv(os.path.join(d, "lock_warnings.csv"), ["種別", "関数", "ファイル", "行", "詳細"],
              [[w["type"], w["function"], w["file"], w["line"], w["detail"]] for w in a["concurrency"]["warnings"]])
    write_csv(os.path.join(d, "race_candidates.csv"),
              ["グローバル変数", "重要度", "理由", "保護ロック", "保護して触る関数", "排他なし書込", "排他なし読取", "ISR関連", "volatile"],
              [[r["global"], r["severity"], r["reason"], r["locks"], r["protected_in"], r["unprotected_write"],
                r["unprotected_read"], r["isr"], r["volatile"]] for r in a["concurrency"]["race_candidates"]])
    write_csv(os.path.join(d, "guards.csv"), ["関数", "ファイル", "行", "種別", "条件", "動作", "対象引数", "対象グローバル", "エラー報告"],
              [[k, f["file"], g["line"], g["kinds"], g["condition"], g["action"], g["params"], g["globals"], g["error_calls"]]
               for k, f in F.items() for g in f.get("guards", [])])
    write_csv(os.path.join(d, "queues.csv"), ["関数", "ファイル", "行", "役割", "キュー構造体", "キュー変数", "呼ぶキュー操作", "排他あり", "常に排他内で呼ばれる", "コンテキスト", "ISRから到達"],
              [[q["function"], q["file"], q["line"], q["role"], q["queue_structs"], q["queue_globals"], q["calls_queue_ops"],
                q["has_lock"], q["always_called_in_cs"], q["context"], q["reached_from_isr"]] for q in a["queues"]["functions"]])
    write_csv(os.path.join(d, "config_switches.csv"), ["マクロ", "出現数", "影響行数", "定義値", "定義場所", "影響関数", "ファイル", "インクルードガード"],
              [[s["macro"], s["occurrences"], s["lines_affected"], s["defined_values"], s["defined_in"], s["functions"], s["files"], s["include_guard"]]
               for s in a["config"]["switches"]])
    write_csv(os.path.join(d, "globals.csv"), ["変数", "型", "ファイル", "行", "static", "extern", "const", "volatile", "配列", "初期値", "読む関数", "書く関数", "関係機能", "#if条件"],
              [[g["name"], g["type"], g["file"], g["line"], g["static"], g["extern"], g["const"], g["volatile"], g["array"], g["init"],
                g["readers"], g["writers"], g["features"], g["cond"]] for g in a["globals"].values()])
    write_csv(os.path.join(d, "diag_ids.csv"), ["ID(第1引数)", "種別", "API", "呼ぶ関数"],
              [[x["id"], x["kinds"], x["apis"], x["functions"]] for x in a["diag"]["ids"]])
    write_csv(os.path.join(d, "structs.csv"), ["名前", "種別", "ファイル", "行", "フィールド", "キュー風", "使用関数"],
              [[s["name"], s["kind"], s["file"], s["line"], [f"{x['type']} {x['name']}" for x in s["fields"]], s.get("is_queue_like"), s.get("used_by", [])]
               for s in a["structs"]])
    write_csv(os.path.join(d, "macros.csv"), ["名前", "引数", "値", "ファイル", "行", "#if条件"],
              [[m["name"], m["params"] or "", m["value"], m["file"], m["line"], m["cond"]] for ms in a["macros"].values() for m in ms])
    return d


def write_dot(a, path, feature=None):
    F = a["functions"]
    feats = {ft["id"]: ft for ft in a["features"]}
    lines = ["digraph callgraph {", '  rankdir=LR; node [shape=box, fontsize=10, fontname="Meiryo"];']
    for ft in a["features"]:
        if feature and ft["id"] != feature:
            continue
        lines.append(f'  subgraph "cluster_{ft["id"]}" {{ label="{ft["id"]} {esc(ft["name"])}"; style=rounded;')
        for m in ft["members"]:
            f = F[m]
            attr = []
            if f.get("critical_sections"):
                attr.append('color="#c0392b"')
            if f["context"] == "ISR":
                attr.append('style=filled, fillcolor="#fde2e2"')
            lines.append(f'    "{esc(m)}" [{", ".join(attr)}];')
        lines.append("  }")
    for k, f in F.items():
        for c in f["callees"]:
            if feature and not (F[k].get("feature") == feature or F[c].get("feature") == feature):
                continue
            lines.append(f'  "{esc(k)}" -> "{esc(c)}";')
    lines.append("}")
    with open(path, "w", encoding="utf-8") as fp:
        fp.write("\n".join(lines))


def esc(s):
    return str(s).replace('"', '\\"')


# ---------------------------------------------------------------- Copilot 向け Markdown
def _list(xs, n=40):
    xs = list(xs)
    if not xs:
        return "なし"
    s = ", ".join(f"`{x}`" for x in xs[:n])
    return s + (f" ほか{len(xs) - n}件" if len(xs) > n else "")


def func_block(f, include_code=False, code_limit=200):
    L = [f"#### 関数 `{f['name']}`  ({f['file']}:{f['line']}-{f['end_line']}, {f['loc']}行)"]
    L.append(f"- シグネチャ: `{f['signature']}`")
    if f.get("comment"):
        L.append("- ヘッダコメント: " + f["comment"].replace("\n", " / "))
    attrs = []
    if f["static"]:
        attrs.append("static(ファイル内)")
    if f["context"]:
        attrs.append("実行コンテキスト=" + f["context"])
    if f["reached_from_isr"]:
        attrs.append("ISRから到達: " + ", ".join(f["reached_from_isr"]))
    if f.get("always_called_in_cs"):
        attrs.append("常に呼び出し元の排他区間内で呼ばれる")
    if f.get("unused"):
        attrs.append("未使用(呼び出し元なし)")
    if attrs:
        L.append("- 属性: " + " / ".join(attrs))
    if f.get("cond"):
        L.append("- 有効条件(#if): " + " かつ ".join(f"`{c}`" for c in f["cond"]))
    L.append(f"- 複雑度: {f.get('complexity')} / 最大ループ深さ: {f.get('max_loop_depth')} / return数: {f.get('returns')}")
    L.append(f"- 呼び出し元: {_list(f['callers'])}")
    L.append(f"- 呼び出し先(内部): {_list(f['callees'])}")
    L.append(f"- 呼び出し先(外部API/未定義): {_list(f.get('external_calls', []))}")
    if f.get("indirect_calls"):
        L.append(f"- 関数ポインタ経由の呼び出し: {_list([c['expr'] for c in f['indirect_calls']])}")
    L.append(f"- グローバル変数: 読取 {_list(f.get('globals_read', []))} / 書込 {_list(f.get('globals_written', []))} / 読み書き {_list(f.get('globals_rw', []))}"
             + (f" / アドレス渡し {_list(f.get('globals_addr', []))}" if f.get("globals_addr") else ""))
    if f.get("critical_sections"):
        L.append("- 排他区間:")
        for s in f["critical_sections"]:
            L.append(f"  - {s['kind']} `{s['resource']}` 行{s['start']}-{s['end'] or '未解放'} ({s['enter_api']}→{s.get('exit_api', '?')})"
                     f" 区間内: 書込 {_list(s['globals_written'])}, 読取 {_list(s['globals_read'])}, 呼出し {_list(s['calls'])}"
                     + (f", 外側ロック {_list(s['nested_in'])}" if s["nested_in"] else "")
                     + (f", 早期解放 行{s['early_exits']}" if s.get("early_exits") else ""))
    if f.get("called_in_cs_by"):
        L.append(f"- 排他区間内から呼ばれる箇所: {_list(f['called_in_cs_by'])}")
    if f.get("lock_warnings"):
        L.append("- 排他の警告: " + "; ".join(f"{w['type']}(行{w['line']}: {w['detail']})" for w in f["lock_warnings"]))
    if f.get("guards"):
        L.append("- ガード処理:")
        for g in f["guards"]:
            L.append(f"  - 行{g['line']} [{'/'.join(g['kinds'])}] 条件 `{g['condition']}` → {g['action']}"
                     + (f" (エラー報告: {', '.join(g['error_calls'])})" if g["error_calls"] else ""))
    if f.get("queue_ops"):
        L.append(f"- キュー操作の呼び出し: {_list(sorted({q['name'] for q in f['queue_ops']}))}")
    if f.get("diag_calls"):
        L.append("- 診断API: " + ", ".join(f"`{d['api']}({d['id']})`" for d in f["diag_calls"]))
    if f.get("strings"):
        L.append(f"- 文字列リテラル: {_list(f['strings'], 8)}")
    if include_code and f.get("source"):
        src = f["source"].split("\n")
        if len(src) > code_limit:
            src = src[:code_limit] + [f"/* ... 以下 {len(src) - code_limit} 行省略 ... */"]
        L.append("```c\n" + "\n".join(src) + "\n```")
    return "\n".join(L)


def feature_md(a, ft, include_code=False):
    F = a["functions"]
    feats = {x["id"]: x["name"] for x in a["features"]}
    L = [f"# 機能 {ft['id']}: {ft['name']}", "",
         "> この文書は C 静的解析ツール (cfa) が自動生成した解析結果です。機能名は関数名の接頭辞から機械的に付けた仮称です。", "",
         "## 概要データ",
         f"- プロジェクト: {a['summary']['project']}",
         f"- 関数数: {ft['size']} / 行数: {ft['loc']} / 複雑度合計: {ft['complexity']}",
         f"- ファイル: {_list(ft['files'])}",
         f"- 入口関数(他機能から呼ばれる/公開): {_list(ft['entry_points'])}",
         f"- 呼び出し元のない関数(起点): {_list(ft['roots'])}",
         f"- ISR: {_list(ft['isr'])}",
         f"- 書き込むグローバル変数: {_list(ft['globals_written'])}",
         f"- 参照のみのグローバル変数: {_list(ft['globals_read_only'])}",
         f"- 使用ロック: {_list([f'{k} x{v}' for k, v in ft['locks'].items()])}",
         f"- キュー操作: {_list(ft['queue_ops'])}",
         f"- ガード処理数: {ft['guards']} / 排他警告数: {ft['lock_warnings']}",
         f"- 診断ID(Dem/Dcm等の第1引数): {_list(ft['diag_ids'])}",
         f"- 依存先機能: {_list([f'{k} {feats.get(k, chr(32))}' for k in ft['depends_on_features']])}",
         f"- 利用元機能: {_list([f'{k} {feats.get(k, chr(32))}' for k in ft['used_by_features']])}",
         f"- 外部API(定義が解析範囲外): {_list(ft['external_apis'])}",
         f"- 関係する #if 条件: {_list(ft['conditions'])}",
         ]
    if ft["comments"]:
        L.append("- 入口関数のコメント: " + " / ".join(ft["comments"]))
    # 関連する排他漏れ候補
    gset = set(ft["globals_written"]) | set(ft["globals_read_only"])
    races = [r for r in a["concurrency"]["race_candidates"] if r["global"] in gset]
    if races:
        L += ["", "## この機能に関係する排他漏れ候補"]
        for r in races:
            L.append(f"- [{r['severity']}] `{r['global']}`: {r['reason']} / 保護ロック {_list(r['locks'])} / "
                     f"排他なし書込 {_list(r['unprotected_write'])} / 排他なし読取 {_list(r['unprotected_read'])} / ISR関連 {_list(r['isr'])}")
    L += ["", "## 関数詳細"]
    for m in ft["members"]:
        L += ["", func_block(F[m], include_code)]
    return "\n".join(L) + "\n"


def safe_name(s):
    return re.sub(r"[^\w\-]+", "_", s).strip("_")[:50]


def write_copilot_md(a, outdir, include_code=False):
    d = os.path.join(outdir, "copilot")
    fd = os.path.join(d, "features")
    os.makedirs(fd, exist_ok=True)
    S = a["summary"]
    idx = ["# 解析結果サマリ（Copilot に渡す用）", "",
           "> C 静的解析ツール (cfa) の自動生成。各機能の詳細は features/ 配下の Markdown を参照。", "",
           "## 規模",
           f"- プロジェクト: {S['project']}",
           f"- ファイル: {S['files']} (.c {S['c_files']} / .h {S['h_files']}) / 総行数: {S['lines']}",
           f"- 関数: {S['functions']} (static {S['static_functions']}) / グローバル変数: {S['globals']} / 構造体: {S['structs']} / enum: {S['enums']} / マクロ: {S['macros']}",
           f"- 排他区間: {S['critical_sections']} / 排他警告: {S['lock_warnings']} / ガード処理: {S['guards']}",
           f"- 構文解析できなかった行: {S['parse_error_lines']}（マクロ多用箇所。解析精度に影響）",
           f"- ISR: {_list(S['isr_functions'])}", "",
           "## 機能一覧（自動グルーピング）", "",
           "| ID | 仮称 | 関数数 | 行数 | 入口関数 | ロック | キュー操作 | 診断ID | ファイル |", "|---|---|---|---|---|---|---|---|---|"]
    paths = []
    for ft in a["features"]:
        idx.append(f"| {ft['id']} | {ft['name']} | {ft['size']} | {ft['loc']} | {', '.join(ft['entry_points'][:5])} | "
                   f"{', '.join(ft['locks'])} | {', '.join(ft['queue_ops'][:5])} | {', '.join(ft['diag_ids'][:5])} | {', '.join(ft['files'][:3])} |")
        p = os.path.join(fd, f"{ft['id']}_{safe_name(ft['name'])}.md")
        with open(p, "w", encoding="utf-8") as f:
            f.write(feature_md(a, ft, include_code))
        paths.append(p)
    C = a["concurrency"]
    idx += ["", "## 排他制御", "", "| ロック | 種別 | 区間数 | 使う関数 | 区間内で書くグローバル | 区間内で読むグローバル |", "|---|---|---|---|---|---|"]
    for L in C["locks"]:
        idx.append(f"| {L['resource']} | {L['kind']} | {L['sections']} | {', '.join(L['functions'][:8])} | {', '.join(L['globals_written'][:8])} | {', '.join(L['globals_read'][:8])} |")
    idx += ["", "### 排他の警告"] + [f"- {w['type']}: `{w['function']}` ({w['file']}:{w['line']}) {w['detail']}" for w in C["warnings"]] or ["- なし"]
    idx += ["", "### 排他漏れ候補（グローバル変数）"] + [
        f"- [{r['severity']}] `{r['global']}`: {r['reason']} / 保護ロック {_list(r['locks'])} / 排他なし書込 {_list(r['unprotected_write'])} / 排他なし読取 {_list(r['unprotected_read'])} / ISR関連 {_list(r['isr'])}"
        for r in C["race_candidates"]] or ["- なし"]
    Q = a["queues"]
    idx += ["", "## キュー", f"- キュー風の構造体: " + (", ".join(f"`{q['name']}`({', '.join(q['index_fields'])})" for q in Q["queue_structs"]) or "なし"),
            f"- キューのグローバル実体: " + (", ".join(f"`{i['name']}`:{i['type']}" for i in Q["instances"]) or "なし")]
    for q in Q["functions"]:
        idx.append(f"- `{q['function']}` 役割 {_list(q['role'])} / 排他あり {q['has_lock']} / 呼ぶ操作 {_list(q['calls_queue_ops'])} / コンテキスト {q['context'] or '-'} / ISRから到達 {_list(q['reached_from_isr'])}")
    G = a["guards"]
    idx += ["", "## ガード処理", "- 種別ごとの件数: " + (", ".join(f"{k}={v}" for k, v in G["kind_counts"].items()) or "なし"),
            "- NULLチェックのないポインタ引数（公開関数）: " + (", ".join(f"`{m['function']}`({', '.join(m['unchecked_pointer_params'])})" for m in G["missing_null_check_candidates"]) or "なし")]
    idx += ["", "## #if 切替マクロ（上位）"]
    for s in [x for x in a["config"]["switches"] if not x["include_guard"]][:30]:
        idx.append(f"- `{s['macro']}` 出現{s['occurrences']} 影響行{s['lines_affected']} 定義値 {_list(s['defined_values'])} 影響関数 {_list(s['functions'], 15)}")
    idx += ["", "## 診断ID"]
    for x in a["diag"]["ids"][:200]:
        idx.append(f"- `{x['id']}` {', '.join(x['kinds'])} {', '.join(x['apis'])} ← {_list(x['functions'], 10)}")
    p = os.path.join(d, "index.md")
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(idx) + "\n")
    return p, paths
