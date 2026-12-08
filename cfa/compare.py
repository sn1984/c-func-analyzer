"""2つの解析結果（analysis.json）の簡易比較。比較は補助機能。"""
import json
import os
import re

from .export import write_csv


def load(path):
    if os.path.isdir(path):
        path = os.path.join(path, "analysis.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def norm_name(n, strips):
    for rx in strips:
        n = re.sub(rx, "", n)
    return n


def fsig(f):
    return {
        "locks": sorted({f"{s['kind']}:{s['resource']}" for s in f.get("critical_sections", [])}),
        "guards": sorted({g["condition"] for g in f.get("guards", [])}),
        "callees": sorted({c.split("@")[0] for c in f.get("callees", [])} | set(f.get("external_calls", []))),
        "globals_w": sorted(set(f.get("globals_written", [])) | set(f.get("globals_rw", []))),
        "globals_r": sorted(f.get("globals_read", [])),
        "diag": sorted({f"{d['api']}({d['id']})" for d in f.get("diag_calls", [])}),
        "queue": sorted({q["name"] for q in f.get("queue_ops", [])}),
        "cond": f.get("cond", []),
    }


def diff_list(a, b):
    a, b = set(a), set(b)
    return sorted(b - a), sorted(a - b)  # 追加(Bのみ), 削除(Aのみ)


def compare(pa, pb, outdir, name_a="A", name_b="B", strips=()):
    A, B = load(pa), load(pb)
    os.makedirs(outdir, exist_ok=True)
    strips = [re.compile(s) for s in strips]
    fa = {norm_name(f["name"], strips): f for f in A["functions"].values()}
    fb = {norm_name(f["name"], strips): f for f in B["functions"].values()}
    rows = []
    for n in sorted(set(fa) | set(fb)):
        x, y = fa.get(n), fb.get(n)
        if x and not y:
            rows.append([n, f"{name_a}のみ", x["file"], "", "", "", "", "", "", "", ""])
            continue
        if y and not x:
            rows.append([n, f"{name_b}のみ", "", y["file"], "", "", "", "", "", "", ""])
            continue
        same = x.get("body_hash") == y.get("body_hash")
        sx, sy = fsig(x), fsig(y)
        ch = []
        cols = []
        for k, label in (("locks", "ロック"), ("guards", "ガード"), ("callees", "呼出し先"), ("globals_w", "書込変数"), ("diag", "診断API"), ("queue", "キュー"), ("cond", "#if")):
            add, rem = diff_list(sx[k], sy[k])
            cols.append(("+" + " +".join(add) if add else "") + (" " if add and rem else "") + ("-" + " -".join(rem) if rem else ""))
            if add or rem:
                ch.append(label)
        status = "同一" if same else ("差分あり(" + "/".join(ch) + ")" if ch else "差分あり(処理内容)")
        rows.append([n, status, x["file"], y["file"], f"{x['loc']}→{y['loc']}"] + cols + [""])
    header = ["関数(正規化名)", "判定", f"{name_a}ファイル", f"{name_b}ファイル", "行数", "ロック差", "ガード差", "呼出し先差", "書込変数差", "診断API差", "キュー差", "#if差", "備考"]
    rows = [r[:13] + [""] * (13 - len(r[:13])) for r in rows]
    write_csv(os.path.join(outdir, "compare_functions.csv"), header, rows)

    def setdiff(key_a, key_b, label):
        return (f"- {label}: {name_a}のみ {len(key_a - key_b)} / {name_b}のみ {len(key_b - key_a)} / 共通 {len(key_a & key_b)}\n"
                + (f"  - {name_a}のみ: " + ", ".join(f"`{x}`" for x in sorted(key_a - key_b)[:80]) + "\n" if key_a - key_b else "")
                + (f"  - {name_b}のみ: " + ", ".join(f"`{x}`" for x in sorted(key_b - key_a)[:80]) + "\n" if key_b - key_a else ""))

    cnt = {}
    for r in rows:
        k = r[1].split("(")[0]
        cnt[k] = cnt.get(k, 0) + 1
    md = [f"# 比較: {name_a} vs {name_b}", "", "> cfa compare による自動比較（関数名で対応付け）。判定の『同一』は空白・コメントを除いた字句が一致。", "",
          "## 関数", f"（差分列の `+` は {name_b} のみ、`-` は {name_a} のみにある要素）", "- " + " / ".join(f"{k}: {v}" for k, v in cnt.items()), ""]
    md.append(setdiff(set(A["globals"]), set(B["globals"]), "グローバル変数"))
    md.append(setdiff({m for m in A["macros"]}, {m for m in B["macros"]}, "マクロ"))
    # 値の違うマクロ
    vd = []
    for m in sorted(set(A["macros"]) & set(B["macros"])):
        va = sorted({x["value"] for x in A["macros"][m]})
        vb = sorted({x["value"] for x in B["macros"][m]})
        if va != vb:
            vd.append(f"  - `{m}`: {name_a}=`{' | '.join(va)}` / {name_b}=`{' | '.join(vb)}`")
    if vd:
        md.append("- 値が異なるマクロ:\n" + "\n".join(vd[:200]))
    md.append(setdiff({s["name"] for s in A["structs"]}, {s["name"] for s in B["structs"]}, "構造体"))
    sd = []
    sa = {s["name"]: s for s in A["structs"]}
    for s in B["structs"]:
        if s["name"] in sa:
            fa_ = {f"{x['type']} {x['name']}" for x in sa[s["name"]]["fields"]}
            fb_ = {f"{x['type']} {x['name']}" for x in s["fields"]}
            if fa_ != fb_:
                sd.append(f"  - `{s['name']}`: {name_a}のみ {sorted(fa_ - fb_)} / {name_b}のみ {sorted(fb_ - fa_)}")
    if sd:
        md.append("- フィールドが異なる構造体:\n" + "\n".join(sd))
    md += ["", "## 排他制御",
           setdiff({l["lock"] for l in A["concurrency"]["locks"]}, {l["lock"] for l in B["concurrency"]["locks"]}, "ロック"),
           f"- 排他の警告: {name_a} {len(A['concurrency']['warnings'])}件 / {name_b} {len(B['concurrency']['warnings'])}件",
           f"- 排他漏れ候補: {name_a} {len(A['concurrency']['race_candidates'])}件 / {name_b} {len(B['concurrency']['race_candidates'])}件",
           "", "## 診断ID", setdiff({x["id"] for x in A["diag"]["ids"]}, {x["id"] for x in B["diag"]["ids"]}, "診断ID"),
           "## キュー", setdiff({q["name"] for q in A["queues"]["queue_structs"]}, {q["name"] for q in B["queues"]["queue_structs"]}, "キュー構造体"),
           "", "## 差分のある共通関数（上位200件）", "", "| 関数 | 判定 | 行数 | ロック差 | ガード差 | 呼出し先差 | 書込変数差 | 診断API差 |", "|---|---|---|---|---|---|---|---|"]
    for r in [r for r in rows if r[1].startswith("差分")][:200]:
        md.append("| " + " | ".join(str(x).replace("|", "\\|") for x in [r[0], r[1], r[4], r[5], r[6], r[7], r[8], r[9]]) + " |")
    md += ["", f"## {name_a}のみの関数", ", ".join(f"`{r[0]}`" for r in rows if r[1] == f"{name_a}のみ") or "なし",
           "", f"## {name_b}のみの関数", ", ".join(f"`{r[0]}`" for r in rows if r[1] == f"{name_b}のみ") or "なし"]
    p = os.path.join(outdir, "compare.md")
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    return p
