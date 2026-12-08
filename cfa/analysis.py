"""抽出結果を横断的に解析する（呼び出しグラフ・機能グルーピング・排他/キュー/ガード/#if集計）。"""
import os
import re
from collections import Counter, defaultdict

ISR_RX = re.compile(r"(?i)(^ISR$|_?isr\b|isr_|_irq|irqhandler|_handler$|^Os_Isr|Interrupt$|_Int$)")
TASK_RX = re.compile(r"(?i)(^TASK$|^Task_|_Task$|MainFunction|_main$|^main$|Cyclic|Scheduler|_\d+ms$)")


# ---------------------------------------------------------------- 名前の整理
def split_words(name):
    parts = []
    for tok in re.split(r"_+", name):
        if not tok:
            continue
        parts.extend(re.findall(r"[A-Z]+(?=[A-Z][a-z]|\d|$)|[A-Z]?[a-z]+|[A-Z]+|\d+", tok) or [tok])
    return parts


def name_prefix(name, depth=1, ignore=()):
    toks = [t for t in re.split(r"_+", name) if t]
    if len(toks) > 1:
        w = toks
    else:
        w = split_words(name)
    w = [x for x in w if x.lower() not in ignore] or w
    if len(w) <= depth:
        return None
    return "_".join(w[:depth]) if len(toks) > 1 else "".join(w[:depth])


# ---------------------------------------------------------------- コミュニティ検出（依存なしの Louvain 簡易実装）
def louvain(nodes, edges, resolution=1.0, max_pass=10):
    """nodes: list, edges: dict[(a,b)] = w (a<b). 戻り値: node->community id"""
    comm = {n: i for i, n in enumerate(nodes)}
    adj = defaultdict(dict)
    for (a, b), w in edges.items():
        adj[a][b] = adj[a].get(b, 0) + w
        adj[b][a] = adj[b].get(a, 0) + w
    level_nodes = list(nodes)
    member = {n: [n] for n in nodes}
    for _ in range(max_pass):
        m2 = sum(sum(v.values()) for v in adj.values())
        if m2 == 0:
            break
        deg = {n: sum(adj[n].values()) for n in level_nodes}
        c_of = {n: n for n in level_nodes}
        tot = dict(deg)
        moved_any = False
        for _it in range(20):
            moved = 0
            for n in level_nodes:
                cn = c_of[n]
                links = defaultdict(float)
                for nb, w in adj[n].items():
                    if nb != n:
                        links[c_of[nb]] += w
                tot[cn] -= deg[n]
                best, best_gain = cn, links.get(cn, 0) - resolution * tot[cn] * deg[n] / m2
                for c, w in links.items():
                    g = w - resolution * tot[c] * deg[n] / m2
                    if g > best_gain + 1e-12:
                        best, best_gain = c, g
                tot[best] += deg[n]
                if best != cn:
                    c_of[n] = best
                    moved += 1
            if not moved:
                break
            moved_any = True
        if not moved_any:
            break
        # 集約
        new_member = defaultdict(list)
        for n in level_nodes:
            new_member[c_of[n]].extend(member[n])
        new_adj = defaultdict(dict)
        for a, nbs in adj.items():
            ca = c_of.get(a, a)
            for b, w in nbs.items():
                cb = c_of.get(b, b)
                new_adj[ca][cb] = new_adj[ca].get(cb, 0) + w
        if len(new_member) == len(level_nodes):
            break
        adj, member, level_nodes = new_adj, dict(new_member), list(new_member.keys())
    result = {}
    for cid, (_, ms) in enumerate(sorted(member.items(), key=lambda kv: -len(kv[1]))):
        for n in ms:
            result[n] = cid
    return result


# ---------------------------------------------------------------- メイン
def analyze(recs, rules, project_name=""):
    files = recs
    funcs = {}
    dup = Counter()
    for r in recs:
        for f in r["functions"]:
            key = f["name"]
            if key in funcs:
                dup[key] += 1
                key = f"{f['name']}@{f['file']}:{f['line']}"
            f["id"] = key
            funcs[key] = f
    by_name = defaultdict(list)
    for k, f in funcs.items():
        by_name[f["name"]].append(k)

    globals_ = {}
    for r in recs:
        for g in r["globals"]:
            if g["name"] in globals_ and globals_[g["name"]].get("extern") is False:
                globals_[g["name"]].setdefault("also_declared", []).append(f"{r['path']}:{g['line']}")
                continue
            gg = dict(g, file=r["path"])
            if g["name"] in globals_:
                gg.setdefault("also_declared", []).append(f"{globals_[g['name']]['file']}:{globals_[g['name']]['line']}")
            globals_[g["name"]] = gg
    macros = {}
    for r in recs:
        for m in r["macros"]:
            macros.setdefault(m["name"], []).append(dict(m, file=r["path"]))
    structs = [dict(s) for r in recs for s in r["structs"]]
    enums = [dict(e) for r in recs for e in r["enums"]]
    typedefs = [dict(t, file=r["path"]) for r in recs for t in r["typedefs"]]
    prototypes = defaultdict(list)
    for r in recs:
        for p in r["prototypes"]:
            prototypes[p["name"]].append(dict(p, file=r["path"]))

    # ---- 呼び出しグラフ
    callers = defaultdict(set)
    callees = defaultdict(set)
    external_calls = Counter()
    for k, f in funcs.items():
        for c in f.get("calls", []):
            tgt = resolve(c["name"], f, by_name, funcs)
            if tgt:
                callees[k].add(tgt)
                callers[tgt].add(k)
            elif c["name"] not in macros:
                external_calls[c["name"]] += 1
    for k, f in funcs.items():
        f["callees"] = sorted(callees[k])
        f["callers"] = sorted(callers[k])
        f["external_calls"] = sorted({c["name"] for c in f.get("calls", []) if not resolve(c["name"], f, by_name, funcs) and c["name"] not in macros})
        f["fan_in"] = len(callers[k])
        f["fan_out"] = len(callees[k])
        f["recursive"] = k in callees[k]
        f["context"] = "ISR" if is_isr(f) else ("TASK/周期" if TASK_RX.search(f["name"]) or re.match(r"\s*TASK\s*\(", f.get("signature", "")) else "")
        f["unused"] = not callers[k] and f["static"]

    # 実行コンテキストの伝播（ISR から到達できる関数）
    isr_reach = defaultdict(set)
    for k, f in funcs.items():
        if f["context"] == "ISR":
            for n in reach(k, callees):
                isr_reach[n].add(f["name"])
    for k, f in funcs.items():
        f["reached_from_isr"] = sorted(isr_reach.get(k, []))

    # ---- 機能グルーピング
    features = build_features(funcs, callees, globals_, rules)

    # ---- 排他制御の横断解析
    concurrency = analyze_concurrency(funcs, callers, globals_)
    queues = analyze_queues(funcs, structs, globals_, rules)
    guards = analyze_guards(funcs)
    config = analyze_config(recs, funcs, macros)
    diag = analyze_diag(funcs)

    for f in funcs.values():
        f["feature"] = next((ft["id"] for ft in features if f["id"] in ft["members"]), None)

    # 構造体の利用関数
    type_users = defaultdict(set)
    for k, f in funcs.items():
        for t in f.get("types_used", []):
            type_users[t].add(k)
    for s in structs:
        s["used_by"] = sorted(type_users.get(s["name"], []))
        s["is_queue_like"] = s["name"] in queues["queue_struct_names"]
    for e in enums:
        e["used_by"] = sorted({k for k, f in funcs.items() if set(f.get("enum_consts_used", [])) & {i["name"] for i in e["items"]}})
    for g in globals_.values():
        g["readers"] = sorted(k for k, f in funcs.items() if g["name"] in f.get("globals_read", []) or g["name"] in f.get("globals_rw", []))
        g["writers"] = sorted(k for k, f in funcs.items() if g["name"] in f.get("globals_written", []))
        g["features"] = sorted({funcs[k]["feature"] for k in g["readers"] + g["writers"] if funcs[k]["feature"] is not None})

    summary = {
        "project": project_name,
        "files": len(files), "c_files": sum(1 for r in recs if r["path"].endswith(".c")),
        "h_files": sum(1 for r in recs if r["path"].endswith(".h")),
        "lines": sum(r["lines"] for r in recs),
        "functions": len(funcs), "static_functions": sum(1 for f in funcs.values() if f["static"]),
        "globals": len(globals_), "structs": len(structs), "enums": len(enums), "macros": len(macros),
        "typedefs": len(typedefs), "features": len(features),
        "critical_sections": sum(len(f.get("critical_sections", [])) for f in funcs.values()),
        "lock_warnings": sum(len(f.get("lock_warnings", [])) for f in funcs.values()),
        "guards": sum(len(f.get("guards", [])) for f in funcs.values()),
        "parse_error_lines": sum(r["parse_errors"] for r in recs),
        "duplicate_function_names": sorted(dup.keys()),
        "isr_functions": sorted(k for k, f in funcs.items() if f["context"] == "ISR"),
    }
    return {
        "summary": summary, "files": [{k: v for k, v in r.items() if k not in ("functions",)} | {"functions": [f["id"] for f in r["functions"]]} for r in recs],
        "functions": funcs, "globals": globals_, "macros": macros, "structs": structs, "enums": enums,
        "typedefs": typedefs, "prototypes": dict(prototypes), "external_calls": dict(external_calls.most_common()),
        "features": features, "concurrency": concurrency, "queues": queues, "guards": guards, "config": config, "diag": diag,
    }


def resolve(name, f, by_name, funcs):
    ks = by_name.get(name)
    if not ks:
        return None
    if len(ks) == 1:
        return ks[0]
    same = [k for k in ks if funcs[k]["file"] == f["file"]]
    return same[0] if same else ks[0]


def is_isr(f):
    if ISR_RX.search(f["name"]):
        return True
    sig = f.get("signature", "")
    return bool(re.match(r"\s*(ISR|ISR2|ISR1|INTERRUPT|__interrupt)\s*\(", sig))


def reach(start, callees):
    seen, stack = set(), [start]
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        stack.extend(callees.get(n, ()))
    return seen


# ---------------------------------------------------------------- 機能
def build_features(funcs, callees, globals_, rules):
    ignore = set(rules.get("ignore_prefixes", []))
    keys = sorted(funcs)
    edges = Counter()

    def add(a, b, w):
        if a == b:
            return
        if a > b:
            a, b = b, a
        edges[(a, b)] += w

    for k in keys:
        for c in callees[k]:
            add(k, c, 1.0)
    # 共有グローバル変数（多数の関数から使われるハブ変数は除外）
    users = defaultdict(set)
    for k in keys:
        f = funcs[k]
        for g in f.get("globals_written", []) + f.get("globals_read", []) + f.get("globals_rw", []):
            users[g].add(k)
    for g, us in users.items():
        if 2 <= len(us) <= 12:
            us = sorted(us)
            w = 0.6 / (len(us) - 1)
            for i in range(len(us)):
                for j in range(i + 1, len(us)):
                    add(us[i], us[j], w * 2)
    # 名前の接頭辞・ファイル
    groups = defaultdict(list)
    for k in keys:
        p = name_prefix(funcs[k]["name"], 2, ignore) or name_prefix(funcs[k]["name"], 1, ignore)
        if p:
            groups[("p", p.lower())].append(k)
        groups[("f", funcs[k]["file"])].append(k)
    for (kind, _), ms in groups.items():
        if len(ms) < 2 or len(ms) > 80:
            continue
        w = (0.8 if kind == "p" else 0.4) / (len(ms) - 1) * 2
        for i in range(len(ms)):
            for j in range(i + 1, len(ms)):
                add(ms[i], ms[j], w)
    comm = louvain(keys, dict(edges), resolution=1.0)
    groups = defaultdict(list)
    for k, c in comm.items():
        groups[c].append(k)
    # 大きすぎるまとまりは解像度を上げて再分割
    max_size = rules.get("max_feature_size", 80)
    changed = True
    nid = max(groups) + 1 if groups else 0
    while changed:
        changed = False
        for c, ms in list(groups.items()):
            if len(ms) <= max_size:
                continue
            mset = set(ms)
            sub_e = {e: w for e, w in edges.items() if e[0] in mset and e[1] in mset}
            sub = louvain(sorted(ms), sub_e, resolution=2.0)
            parts = defaultdict(list)
            for k, sc in sub.items():
                parts[sc].append(k)
            if len(parts) <= 1:
                continue
            del groups[c]
            for pm in parts.values():
                groups[nid] = pm
                nid += 1
            changed = True
    # どこともつながらない単独関数はファイルごとにまとめる
    singles = defaultdict(list)
    for c, ms in list(groups.items()):
        if len(ms) == 1:
            singles[funcs[ms[0]]["file"]].append(ms[0])
            del groups[c]
    for fpath, ms in singles.items():
        groups[nid] = ms
        nid += 1

    features = []
    member_of = {}
    for i, (c, ms) in enumerate(sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))):
        fid = f"F{i + 1:02d}"
        for m in ms:
            member_of[m] = fid
    for i, (c, ms) in enumerate(sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))):
        fid = f"F{i + 1:02d}"
        ms = sorted(ms, key=lambda k: (funcs[k]["file"], funcs[k]["line"]))
        mset = set(ms)
        entry = [k for k in ms if not funcs[k]["static"] and (not set(funcs[k]["callers"]) & mset or set(funcs[k]["callers"]) - mset)]
        roots = [k for k in ms if not funcs[k]["callers"]]
        ext_users = Counter()
        deps = Counter()
        for k in ms:
            for c in funcs[k]["callers"]:
                if c not in mset:
                    ext_users[member_of.get(c)] += 1
            for c in callees[k]:
                if c not in mset:
                    deps[member_of.get(c)] += 1
        g_w = Counter()
        g_r = Counter()
        for k in ms:
            for g in funcs[k].get("globals_written", []) + funcs[k].get("globals_rw", []):
                g_w[g] += 1
            for g in funcs[k].get("globals_read", []):
                g_r[g] += 1
        locks = Counter()
        for k in ms:
            for s in funcs[k].get("critical_sections", []):
                locks[f"{s['kind']}:{s['resource']}"] += 1
        files = Counter(funcs[k]["file"] for k in ms)
        name = feature_name(ms, funcs, ignore, files)
        diag_ids = sorted({d["id"] for k in ms for d in funcs[k].get("diag_calls", []) if d["id"]})
        conds = Counter(c for k in ms for c in funcs[k].get("cond", []))
        features.append({
            "id": fid, "name": name, "members": ms, "size": len(ms),
            "files": [f for f, _ in files.most_common()],
            "entry_points": entry, "roots": roots,
            "loc": sum(funcs[k]["loc"] for k in ms),
            "complexity": sum(funcs[k].get("complexity", 1) for k in ms),
            "globals_written": [g for g, _ in g_w.most_common()],
            "globals_read_only": [g for g, _ in g_r.most_common() if g not in g_w],
            "used_by_features": {k: v for k, v in ext_users.most_common() if k},
            "depends_on_features": {k: v for k, v in deps.most_common() if k},
            "external_apis": sorted({e for k in ms for e in funcs[k].get("external_calls", [])}),
            "locks": dict(locks.most_common()),
            "queue_ops": sorted({q["name"] for k in ms for q in funcs[k].get("queue_ops", [])}),
            "guards": sum(len(funcs[k].get("guards", [])) for k in ms),
            "lock_warnings": sum(len(funcs[k].get("lock_warnings", [])) for k in ms),
            "diag_ids": diag_ids,
            "conditions": [c for c, _ in conds.most_common(10)],
            "isr": [k for k in ms if funcs[k]["context"] == "ISR"],
            "comments": [funcs[k]["comment"].split("\n")[0] for k in entry[:5] if funcs[k].get("comment")],
        })
    return features


def feature_name(ms, funcs, ignore, files):
    names = [funcs[k]["name"] for k in ms]
    best = None
    for depth in (2, 1):
        cnt = Counter(name_prefix(n, depth, ignore) for n in names)
        cnt.pop(None, None)
        if cnt:
            p, c = cnt.most_common(1)[0]
            if c >= max(2, len(names) * 0.4) or (len(names) == 1):
                best = p
                break
    main_file = os.path.basename(files.most_common(1)[0][0])
    if len(names) > 1 and all(not funcs[k]["callers"] and not funcs[k]["callees"] for k in ms) and len(files) == 1:
        return f"{main_file} の独立関数群" if not best else f"{best}* ({main_file}, 独立関数群)"
    if len(names) == 1:
        return f"{names[0]} ({main_file})"
    if best:
        return f"{best}* ({main_file})"
    # 最も呼ばれている／入口の関数名
    top = max(ms, key=lambda k: (len(funcs[k]["callees"]), -funcs[k]["line"]))
    return f"{funcs[top]['name']} 周辺 ({main_file})"


# ---------------------------------------------------------------- 排他
def analyze_concurrency(funcs, callers, globals_):
    locks = {}
    order_pairs = Counter()
    warnings = []
    protected_access = defaultdict(lambda: defaultdict(set))  # g -> lock -> funcs
    for k, f in funcs.items():
        for s in f.get("critical_sections", []):
            lk = f"{s['kind']}:{s['resource']}"
            L = locks.setdefault(lk, {"lock": lk, "kind": s["kind"], "resource": s["resource"], "functions": set(),
                                      "sections": 0, "globals_written": set(), "globals_read": set(), "calls": set(),
                                      "max_lines": 0, "apis": set()})
            L["functions"].add(k)
            L["sections"] += 1
            L["globals_written"].update(s["globals_written"])
            L["globals_read"].update(s["globals_read"])
            L["calls"].update(s["calls"])
            L["apis"].add(s["enter_api"] + (" / " + s.get("exit_api", "?") if s.get("exit_api") else ""))
            if s["end"]:
                L["max_lines"] = max(L["max_lines"], s["end"] - s["start"])
            for g in s["globals_written"] + s["globals_read"]:
                protected_access[g][lk].add(k)
            for outer in s["nested_in"]:
                order_pairs[(outer, lk)] += 1
        for w in f.get("lock_warnings", []):
            warnings.append(dict(w, function=k, file=f["file"]))
    # 呼び出し元で排他されているか（全呼び出し元が区間内で呼んでいる）
    called_in_cs = defaultdict(set)
    for k, f in funcs.items():
        for s in f.get("critical_sections", []):
            for c in s["calls"]:
                called_in_cs[c].add((k, f"{s['kind']}:{s['resource']}"))
    for k, f in funcs.items():
        cs_callers = {c for c, _ in called_in_cs.get(f["name"], set())}
        f["always_called_in_cs"] = bool(f["callers"]) and set(f["callers"]) <= cs_callers
        f["called_in_cs_by"] = sorted({f"{c} [{l}]" for c, l in called_in_cs.get(f["name"], set())})
    # ロック順序の逆転（デッドロック候補）
    for (a, b), n in order_pairs.items():
        if (b, a) in order_pairs and a < b:
            warnings.append({"type": "ロック取得順序の逆転（デッドロック候補）", "function": "-", "file": "-", "line": 0,
                             "detail": f"{a} → {b} と {b} → {a} の両方の順序が存在"})
    # 排他漏れ候補: あるグローバル変数が区間内でも区間外でもアクセスされている
    races = []
    for g in sorted(globals_):
        if globals_[g].get("const"):
            continue
        inside = protected_access.get(g, {})
        outside_w, outside_r = set(), set()
        writers_all = set()
        for k, f in funcs.items():
            acc_w = g in f.get("globals_written", []) or g in f.get("globals_rw", [])
            acc_r = g in f.get("globals_read", [])
            if acc_w:
                writers_all.add(k)
            if not (acc_w or acc_r):
                continue
            in_cs_here = any(g in s["globals_written"] + s["globals_read"] for s in f.get("critical_sections", []))
            if f.get("always_called_in_cs"):
                continue
            # 区間外のアクセスがあるかは近似: 区間内だけで触っていれば外アクセス無しとする
            only_in_cs = in_cs_here and all_access_in_cs(f, g)
            if not only_in_cs:
                (outside_w if acc_w else outside_r).add(k)
        isr_users = sorted(k for k in writers_all | outside_r | outside_w if funcs[k]["context"] == "ISR" or funcs[k]["reached_from_isr"])
        isr_writer = any(k in isr_users for k in writers_all)
        if inside and (outside_w or outside_r) and (writers_all):
            sev = "高" if outside_w else ("中" if isr_writer else "低")
            races.append({"global": g, "severity": sev,
                          "reason": "排他区間内と区間外の両方でアクセス",
                          "locks": sorted(inside.keys()), "protected_in": sorted({x for v in inside.values() for x in v}),
                          "unprotected_write": sorted(outside_w), "unprotected_read": sorted(outside_r), "isr": isr_users,
                          "volatile": globals_[g].get("volatile", False)})
        elif not inside and isr_users and len(writers_all | outside_r | outside_w) > 1 and writers_all:
            non_isr_w = [k for k in writers_all if k not in isr_users]
            sev = "高" if (isr_writer and non_isr_w) else "中"
            races.append({"global": g, "severity": sev, "reason": "ISRと他の関数で共有され排他なし",
                          "locks": [], "protected_in": [], "unprotected_write": sorted(outside_w),
                          "unprotected_read": sorted(outside_r), "isr": isr_users,
                          "volatile": globals_[g].get("volatile", False)})
    for L in locks.values():
        for key in ("functions", "globals_written", "globals_read", "calls", "apis"):
            L[key] = sorted(L[key])
    return {"locks": sorted(locks.values(), key=lambda x: (-x["sections"], x["lock"])),
            "order_pairs": [{"outer": a, "inner": b, "count": n} for (a, b), n in order_pairs.most_common()],
            "warnings": warnings, "race_candidates": races,
            "lock_api_usage": Counter(lc["api"] for f in funcs.values() for lc in f.get("lock_calls", []))}


def all_access_in_cs(f, g):
    """関数内の g へのアクセス行がすべて排他区間内か（行番号で近似判定）。"""
    secs = [(s["start"], s["end"] or 10 ** 9) for s in f.get("critical_sections", [])]
    lines = f.get("global_access_lines", {}).get(g)
    if lines is None:
        return False
    return all(any(a <= ln <= b for a, b in secs) for ln in lines)


# ---------------------------------------------------------------- キュー
def analyze_queues(funcs, structs, globals_, rules):
    rx = rules["_q_field"]
    qstructs = []
    for s in structs:
        hits = [fl["name"] for fl in s["fields"] if fl["name"] and rx.match(fl["name"])]
        has_buf = any("[]" in fl["type"] or "*" in fl["type"] for fl in s["fields"])
        if len(hits) >= rules["queue"]["min_queue_fields"] and has_buf:
            qstructs.append({"name": s["name"], "file": s["file"], "line": s["line"], "index_fields": hits,
                             "fields": [fl["name"] for fl in s["fields"]]})
    qnames = {q["name"] for q in qstructs}
    instances = []
    for g in globals_.values():
        base = re.sub(r"\b(const|volatile|static|struct|union)\b", "", g["type"]).strip()
        if base in qnames:
            instances.append({"name": g["name"], "type": base, "file": g["file"], "line": g["line"]})
    inst_names = {i["name"] for i in instances}
    qfuncs = []
    for k, f in funcs.items():
        uses_struct = sorted(set(f.get("types_used", [])) & qnames)
        uses_inst = sorted((set(f.get("globals_read", [])) | set(f.get("globals_written", [])) | set(f.get("globals_rw", [])) | set(f.get("globals_addr", []))) & inst_names)
        ops = f.get("queue_ops", [])
        if not (f.get("is_queue_func") or uses_struct or uses_inst or ops):
            continue
        role = []
        n = f["name"].lower()
        if re.search(r"(enqueue|push|put|send|write|add|insert|post|wr)", n):
            role.append("投入(producer)")
        if re.search(r"(dequeue|pop|get|receive|read|remove|take|fetch|rd)", n):
            role.append("取出(consumer)")
        if re.search(r"(init|clear|reset|flush)", n):
            role.append("初期化/クリア")
        if re.search(r"(full|empty|count|size|len|avail|free)", n):
            role.append("状態参照")
        qfuncs.append({"function": k, "file": f["file"], "line": f["line"], "role": role,
                       "queue_structs": uses_struct, "queue_globals": uses_inst,
                       "calls_queue_ops": sorted({o["name"] for o in ops}),
                       "has_lock": bool(f.get("critical_sections")),
                       "always_called_in_cs": f.get("always_called_in_cs", False),
                       "context": f["context"], "reached_from_isr": f["reached_from_isr"],
                       "guards": [g["condition"] for g in f.get("guards", [])][:6]})
    return {"queue_structs": qstructs, "queue_struct_names": sorted(qnames), "instances": instances, "functions": qfuncs}


# ---------------------------------------------------------------- ガード
def analyze_guards(funcs):
    kinds = Counter()
    missing = []
    for k, f in funcs.items():
        for g in f.get("guards", []):
            for kk in g["kinds"]:
                kinds[kk] += 1
        ptr_params = [p["name"] for p in f["params"] if p["name"] and "*" in p["decl"]]
        if ptr_params and not f["static"]:
            checked = {p for g in f.get("guards", []) if "NULLチェック" in g["kinds"] for p in g["params"]}
            # 条件文字列にも名前があれば確認済みとする
            for g in f.get("guards", []):
                for p in ptr_params:
                    if re.search(r"\b" + re.escape(p) + r"\b", g["condition"]):
                        checked.add(p)
            un = [p for p in ptr_params if p not in checked]
            if un:
                missing.append({"function": k, "file": f["file"], "line": f["line"], "unchecked_pointer_params": un})
    return {"kind_counts": dict(kinds.most_common()), "missing_null_check_candidates": missing}


# ---------------------------------------------------------------- #if 切替
def analyze_config(recs, funcs, macros):
    sw = defaultdict(lambda: {"files": set(), "occurrences": 0, "functions": set(), "lines": 0})
    for r in recs:
        for c in r["conditions"]:
            names = set(re.findall(r"\b[A-Za-z_]\w*\b", c["cond"])) - {"if", "ifdef", "ifndef", "elif", "defined"}
            for n in names:
                s = sw[n]
                s["files"].add(r["path"])
                s["occurrences"] += 1
                s["lines"] += c["end"] - c["line"]
    for k, f in funcs.items():
        for c in f.get("cond", []):
            for n in set(re.findall(r"\b[A-Za-z_]\w*\b", c)) - {"defined"}:
                if n in sw:
                    sw[n]["functions"].add(k)
        # 関数本体内の #if
    for r in recs:
        for c in r["conditions"]:
            names = set(re.findall(r"\b[A-Za-z_]\w*\b", c["cond"])) - {"if", "ifdef", "ifndef", "elif", "defined"}
            for f in r["functions"]:
                if f["line"] < c["line"] <= f["end_line"]:
                    for n in names:
                        sw[n]["functions"].add(f["id"])
    out = []
    for n, s in sw.items():
        if re.fullmatch(r"\d+[uUlL]*", n):
            continue
        defs = macros.get(n, [])
        out.append({"macro": n, "occurrences": s["occurrences"], "files": sorted(s["files"]),
                    "functions": sorted(s["functions"]), "lines_affected": s["lines"],
                    "defined_values": sorted({d["value"] for d in defs}), "defined_in": sorted({f"{d['file']}:{d['line']}" for d in defs}),
                    "include_guard": bool(re.search(r"_H_?$|_H_INCLUDED|_INCLUDED$", n))})
    out.sort(key=lambda x: (x["include_guard"], -len(x["functions"]), -x["occurrences"]))
    return {"switches": out}


def analyze_diag(funcs):
    by_id = defaultdict(lambda: {"kinds": set(), "apis": set(), "functions": set()})
    for k, f in funcs.items():
        for d in f.get("diag_calls", []):
            key = d["id"] or "(引数なし)"
            e = by_id[key]
            e["kinds"].add(d["kind"])
            e["apis"].add(d["api"])
            e["functions"].add(k)
    items = [{"id": i, "kinds": sorted(e["kinds"]), "apis": sorted(e["apis"]), "functions": sorted(e["functions"])}
             for i, e in by_id.items()]
    items.sort(key=lambda x: (x["kinds"], x["id"]))
    api_counts = Counter(d["api"] for f in funcs.values() for d in f.get("diag_calls", []))
    return {"ids": items, "api_counts": dict(api_counts.most_common())}
