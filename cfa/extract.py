"""Cソースから関数・型・マクロ・グローバル変数・呼び出し・排他・キュー・ガードを抽出する。"""
import fnmatch
import hashlib
import os
import re

import tree_sitter_c
from tree_sitter import Language, Parser

C_LANG = Language(tree_sitter_c.language())

SRC_EXT = (".c", ".h", ".inc")
BRANCH_NODES = {"if_statement", "while_statement", "for_statement", "do_statement",
                "case_statement", "conditional_expression"}
LOOP_NODES = {"while_statement", "for_statement", "do_statement"}


def txt(node):
    return node.text.decode("utf-8", "replace") if node is not None else ""


def short(s, n=160):
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def iter_nodes(node):
    stack = [node]
    while stack:
        n = stack.pop()
        yield n
        stack.extend(reversed(n.children))


def read_source(path):
    with open(path, "rb") as f:
        raw = f.read()
    for enc in ("utf-8", "cp932", "euc-jp", "latin-1"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", "replace"), "latin-1"


def _excluded(rel, patterns):
    """rel: ルートからの相対パス（/ 区切り）。パターンはフォルダ名・ファイル名・相対パスの glob。"""
    name = rel.rsplit("/", 1)[-1]
    for p in patterns:
        p = p.replace("\\", "/").strip("/")
        if not p:
            continue
        if fnmatch.fnmatch(name, p) or fnmatch.fnmatch(rel, p) or rel == p or rel.startswith(p + "/"):
            return True
    return False


def find_sources(root, exclude=()):
    out = []
    if os.path.isfile(root):
        return [root]
    pats = list(exclude)
    for d, dirs, files in os.walk(root):
        reld = os.path.relpath(d, root).replace(os.sep, "/")
        reld = "" if reld == "." else reld + "/"
        dirs[:] = sorted(x for x in dirs if not x.startswith(".") and not _excluded(reld + x, pats))
        for f in sorted(files):
            if f.lower().endswith(SRC_EXT) and not _excluded(reld + f, pats):
                out.append(os.path.join(d, f))
    return out


def preprocess(text, rules):
    """1行ずつマクロ置換（行番号を保つ）。"""
    lines = text.split("\n")
    out = []
    for ln in lines:
        for rx, rep in rules["_subs"]:
            if rx.search(ln):
                ln = rx.sub(rep, ln)
        out.append(ln)
    return "\n".join(out)


# ---------------------------------------------------------------- 宣言子の解析
def declarator_name(node):
    """宣言子から識別子名を取り出す。"""
    while node is not None:
        if node.type in ("identifier", "field_identifier", "type_identifier"):
            return txt(node)
        if node.type == "parenthesized_declarator":
            node = next((c for c in node.named_children), None)
            continue
        nxt = node.child_by_field_name("declarator")
        if nxt is None:
            ids = [c for c in node.named_children if c.type in ("identifier", "field_identifier")]
            return txt(ids[0]) if ids else None
        node = nxt
    return None


def find_function_declarator(node):
    while node is not None:
        if node.type == "function_declarator":
            return node
        node = node.child_by_field_name("declarator")
    return None


def preproc_context(node):
    """node を囲む #if/#ifdef 条件の一覧（外側から）。"""
    conds = []
    child = node
    p = node.parent
    while p is not None:
        if p.type in ("preproc_if", "preproc_ifdef", "preproc_elif", "preproc_elifdef"):
            if p.type in ("preproc_ifdef", "preproc_elifdef"):
                head = txt(p.children[0]).strip()
                cond = ("!defined(" if "ifndef" in head or "elifndef" in head else "defined(") + txt(p.child_by_field_name("name")) + ")"
            else:
                cond = short(txt(p.child_by_field_name("condition")), 120)
            alt = p.child_by_field_name("alternative")
            if alt is not None and (child == alt):
                cond = "!(" + cond + ")"
            conds.append(cond)
        elif p.type == "preproc_else":
            pass  # 親の preproc_if で否定として扱う
        child = p
        p = p.parent
    conds.reverse()
    return conds


def leading_comment(node, src_lines):
    """直前のコメント（関数ヘッダコメント）を取得。"""
    prev = node.prev_sibling
    comments = []
    expect_line = node.start_point[0]
    while prev is not None and prev.type == "comment" and prev.end_point[0] >= expect_line - 2:
        comments.append(txt(prev))
        expect_line = prev.start_point[0]
        prev = prev.prev_sibling
    if not comments:
        return ""
    c = "\n".join(reversed(comments))
    c = re.sub(r"^\s*/\*+|\*+/\s*$", "", c, flags=re.M)
    c = re.sub(r"^\s*(\*|//+)\s?", "", c, flags=re.M)
    lines = [l.rstrip() for l in c.split("\n") if l.strip() and not re.fullmatch(r"[\s*=\-#/]+", l)]
    return "\n".join(lines[:15])


# ---------------------------------------------------------------- 関数本体の解析
def is_write(ident):
    """識別子が代入先（書き込み）か。&x で渡す場合は "addr"。"""
    n = ident
    p = n.parent
    if p is not None and p.type == "pointer_expression" and txt(p).lstrip().startswith("&"):
        return "addr"
    while p is not None and p.type in ("field_expression", "subscript_expression", "parenthesized_expression", "pointer_expression"):
        if p.type in ("field_expression", "subscript_expression") and p.child_by_field_name("argument") != n:
            return False
        n = p
        p = p.parent
    if p is None:
        return False
    if p.type == "assignment_expression" and p.child_by_field_name("left") == n:
        return True
    if p.type == "update_expression":
        return True
    return False


def call_name(call):
    f = call.child_by_field_name("function")
    if f is None:
        return None, True
    if f.type == "identifier":
        return txt(f), False
    if f.type == "parenthesized_expression":
        inner = [c for c in f.named_children]
        if inner and inner[0].type == "identifier":
            return txt(inner[0]), False
    return short(txt(f), 60), True  # 関数ポインタ・構造体メンバ経由（間接呼び出し）


def call_args(call):
    a = call.child_by_field_name("arguments")
    if a is None:
        return []
    return [short(txt(c), 80) for c in a.named_children if c.type != "comment"]


def match_lock(name, rules):
    for l in rules["_locks"]:
        m = l["_enter"].match(name)
        if m:
            return l, "enter", m
        m = l["_exit"].match(name)
        if m:
            return l, "exit", m
    return None, None, None


def lock_resource(rule, m, args, name):
    res = rule.get("resource", "arg0")
    if res == "arg0":
        return args[0] if args else name
    if res == "suffix":
        if m and m.groups():
            g = [x for x in m.groups() if x]
            if g:
                s = g[-1]
                s = re.sub(r"(?i)^(enter|exit|leave)_?(critical)?_?", "", s)
                return s or rule["kind"]
        return rule["kind"]
    return res


def analyze_function(fn_node, body, rules, local_names):
    """関数本体を走査してイベント列を作り、各種情報を集計する。"""
    calls, indirect = [], []
    idents = []          # (pos, name, write, line)
    events = []          # 位置順のイベント
    complexity = 1
    max_loop_depth = 0
    returns = 0
    strings = []
    types_used = set()
    tokens = []
    for n in iter_nodes(body):
        t = n.type
        if n.child_count == 0 and t != "comment":
            tokens.append(txt(n))
        if t in BRANCH_NODES:
            complexity += 1
        elif t == "binary_expression":
            op = n.child_by_field_name("operator")
            if op is not None and txt(op) in ("&&", "||"):
                complexity += 1
        if t in LOOP_NODES:
            d = sum(1 for a in ancestors(n, body) if a.type in LOOP_NODES) + 1
            max_loop_depth = max(max_loop_depth, d)
        if t == "call_expression":
            name, ind = call_name(n)
            args = call_args(n)
            line = n.start_point[0] + 1
            if ind:
                indirect.append({"expr": name, "line": line})
                events.append((n.start_byte, "icall", name, line, args))
            else:
                calls.append({"name": name, "line": line, "args": args})
                events.append((n.start_byte, "call", name, line, (args, followed_by_return(n, body))))
        elif t == "identifier":
            p = n.parent
            if p is not None and p.type == "call_expression" and p.child_by_field_name("function") == n:
                continue
            nm = txt(n)
            idents.append((n.start_byte, nm, is_write(n), n.start_point[0] + 1))
            events.append((n.start_byte, "ident", nm, n.start_point[0] + 1, is_write(n)))
        elif t == "return_statement":
            returns += 1
            events.append((n.start_byte, "return", "", n.start_point[0] + 1, None))
        elif t == "goto_statement":
            events.append((n.start_byte, "goto", txt(n.child_by_field_name("label")), n.start_point[0] + 1, None))
        elif t == "string_literal":
            strings.append(short(txt(n), 80))
        elif t == "type_identifier":
            types_used.add(txt(n))
        elif t in ("struct_specifier", "union_specifier", "enum_specifier"):
            nm = n.child_by_field_name("name")
            if nm is not None:
                types_used.add(txt(nm))
    # 関数末尾（閉じ括弧）を暗黙の return とする
    events.append((body.end_byte, "end", "", body.end_point[0] + 1, None))
    events.sort(key=lambda e: e[0])
    norm = " ".join(tokens)
    return {
        "calls": calls, "indirect_calls": indirect, "idents": idents, "events": events,
        "complexity": complexity, "max_loop_depth": max_loop_depth, "returns": returns,
        "strings": strings[:30], "types_used": sorted(types_used),
        "body_hash": hashlib.sha1(norm.encode()).hexdigest()[:12],
        "tokens": tokens,
    }


def followed_by_return(call, body):
    """call を含む文の後ろ（同じブロック内）に return があるか（早期リターン経路での解放の判定用）。"""
    st = call.parent
    if st is None or st.type != "expression_statement":
        return False
    blk = st.parent
    if blk is None or blk == body:
        return False
    after = False
    for c in blk.named_children:
        if c == st:
            after = True
            continue
        if after and c.type in ("return_statement", "goto_statement", "break_statement", "continue_statement"):
            return True
    return False


def ancestors(n, stop):
    p = n.parent
    while p is not None and p != stop:
        yield p
        p = p.parent


def local_declared_names(fn_node):
    names = set()
    for n in iter_nodes(fn_node):
        if n.type in ("declaration", "parameter_declaration"):
            for c in n.children_by_field_name("declarator"):
                nm = declarator_name(c.child_by_field_name("declarator") if c.type == "init_declarator" else c)
                if nm:
                    names.add(nm)
    return names


def critical_sections(fname, events, rules, global_names):
    """イベント列から排他区間を復元し、警告を出す。"""
    stack = []
    sections, warnings = [], []
    lock_calls = []
    early_released = set()
    for pos, kind, name, line, extra in events:
        if kind == "call":
            extra, early = extra
            rule, act, m = match_lock(name, rules)
            if rule:
                res = lock_resource(rule, m, extra, name)
                lock_calls.append({"api": name, "action": act, "kind": rule["kind"], "resource": res, "line": line})
                if act == "enter":
                    if any(s["kind"] == rule["kind"] and s["resource"] == res for s in stack) and rule["kind"] != "割込み禁止":
                        warnings.append({"type": "同一ロックの二重取得", "line": line, "detail": f"{rule['kind']}:{res}"})
                    sec = {"kind": rule["kind"], "resource": res, "enter_api": name, "start": line, "end": None,
                           "globals_read": set(), "globals_written": set(), "calls": [],
                           "nested_in": [f"{s['kind']}:{s['resource']}" for s in stack]}
                    stack.append(sec)
                elif early:
                    # 早期リターン経路での解放: 区間は閉じずに、直後の return を許可する
                    hit = [s for s in stack if s["kind"] == rule["kind"] and (s["resource"] == res or rule["kind"] == "割込み禁止")]
                    if not hit:
                        warnings.append({"type": "対応する取得のない解放", "line": line, "detail": f"{name}({', '.join(extra)})"})
                    for s in hit:
                        early_released.add(id(s))
                        s.setdefault("early_exits", []).append(line)
                else:
                    idx = next((i for i in range(len(stack) - 1, -1, -1)
                                if stack[i]["kind"] == rule["kind"] and (stack[i]["resource"] == res or rule["kind"] == "割込み禁止")), None)
                    if idx is None:
                        warnings.append({"type": "対応する取得のない解放", "line": line, "detail": f"{name}({', '.join(extra)})"})
                        continue
                    if idx != len(stack) - 1:
                        warnings.append({"type": "解放順序が取得順と逆でない", "line": line,
                                         "detail": f"{rule['kind']}:{res} を内側のロックより先に解放"})
                    sec = stack.pop(idx)
                    sec["end"] = line
                    sec["exit_api"] = name
                    sections.append(sec)
                continue
            for s in stack:
                s["calls"].append(name)
        elif kind == "icall":
            for s in stack:
                s["calls"].append("(*)" + name)
        elif kind == "ident" and name in global_names:
            for s in stack:
                (s["globals_written"] if extra is True else s["globals_read"]).add(name)
        elif kind in ("return", "goto") and stack:
            if all(id(s) in early_released for s in stack):
                early_released.clear()
                continue
            early_released.clear()
            warnings.append({"type": "排他区間内での return/goto", "line": line,
                             "detail": ", ".join(f"{s['kind']}:{s['resource']}" for s in stack) + (f" (goto {name})" if name else "")})
        elif kind == "end" and stack:
            for s in stack:
                warnings.append({"type": "関数終了時に未解放", "line": s["start"], "detail": f"{s['kind']}:{s['resource']} ({s['enter_api']})"})
                s["end"] = None
                sections.append(s)
            stack = []
    for s in sections:
        s["globals_read"] = sorted(s["globals_read"])
        s["globals_written"] = sorted(s["globals_written"])
        s["calls"] = sorted(set(s["calls"]))
    sections.sort(key=lambda s: s["start"])
    return sections, warnings, lock_calls


def guard_analysis(body, params, rules, global_names):
    """ガード処理（NULLチェック・範囲チェック・状態チェック・早期リターン・エラー報告）を検出。"""
    guards = []
    stmts = [c for c in body.named_children if c.type != "comment"]
    window = rules["guards"]["early_return_window"]
    for idx, n in enumerate(iter_nodes(body)):
        if n.type != "if_statement":
            continue
        cond = n.child_by_field_name("condition")
        cons = n.child_by_field_name("consequence")
        if cond is None:
            continue
        ctext = short(txt(cond), 140)
        exits = None
        if cons is not None:
            for c in iter_nodes(cons):
                if c.type in ("return_statement", "goto_statement", "break_statement", "continue_statement"):
                    exits = c.type.replace("_statement", "")
                    break
        err_calls = []
        if cons is not None:
            for c in iter_nodes(cons):
                if c.type == "call_expression":
                    nm, _ = call_name(c)
                    if nm and rules["_g_err"].match(nm):
                        err_calls.append(nm)
        kinds = set()
        idents_in_cond = set()
        for c in iter_nodes(cond):
            if c.type == "binary_expression":
                op = txt(c.child_by_field_name("operator"))
                l, r = c.child_by_field_name("left"), c.child_by_field_name("right")
                lt, rt = txt(l).strip(), txt(r).strip()
                if op in ("==", "!=") and (rules["_g_null"].match(rt) or rules["_g_null"].match(lt)):
                    kinds.add("NULLチェック")
                elif op in ("<", ">", "<=", ">="):
                    kinds.add("範囲チェック")
            elif c.type == "unary_expression" and txt(c).startswith("!"):
                arg = c.child_by_field_name("argument")
                if arg is not None and arg.type == "identifier" and txt(arg) in params:
                    kinds.add("NULLチェック")
            if c.type == "identifier":
                idents_in_cond.add(txt(c))
        if any(rules["_g_state"].search(i) for i in idents_in_cond if i in global_names or "." in ctext or "->" in ctext):
            kinds.add("状態チェック")
        top_level = n.parent == body and n in stmts[:window]
        if exits and top_level:
            kinds.add("早期リターン(入口ガード)")
        if err_calls:
            kinds.add("エラー報告")
        if not kinds or (kinds == {"範囲チェック"} and not exits and not err_calls):
            continue  # ただの分岐は除外（脱出もエラー報告もない範囲比較は通常ロジックとみなす）
        if not exits and not err_calls and "状態チェック" not in kinds and "NULLチェック" not in kinds:
            continue
        guards.append({"kinds": sorted(kinds), "condition": ctext, "line": n.start_point[0] + 1,
                       "action": exits or ("報告のみ" if err_calls else "分岐"),
                       "params": sorted(idents_in_cond & set(params)),
                       "globals": sorted(idents_in_cond & global_names),
                       "error_calls": err_calls})
    # 条件式の外での assert/Det 呼び出し
    for n in iter_nodes(body):
        if n.type == "call_expression":
            nm, _ = call_name(n)
            if nm and rules["_g_err"].match(nm) and not any(a.type == "if_statement" for a in ancestors(n, body)):
                guards.append({"kinds": ["アサーション/エラー報告"], "condition": short(txt(n), 140),
                               "line": n.start_point[0] + 1, "action": "報告", "params": [], "globals": [], "error_calls": [nm]})
    guards.sort(key=lambda g: g["line"])
    return guards


# ---------------------------------------------------------------- ファイル単位
def parse_file(path, root, rules, parser):
    text, enc = read_source(path)
    orig_lines = text.split("\n")
    pre = preprocess(text, rules)
    tree = parser.parse(pre.encode("utf-8"))
    rel = os.path.relpath(path, root) if os.path.isdir(root) else os.path.basename(path)
    rel = rel.replace(os.sep, "/")
    rec = {"path": rel, "encoding": enc, "lines": len(orig_lines), "includes": [], "functions": [],
           "prototypes": [], "structs": [], "enums": [], "typedefs": [], "macros": [], "globals": [],
           "conditions": [], "parse_errors": 0}
    root_node = tree.root_node
    err_lines = set()
    for n in iter_nodes(root_node):
        t = n.type
        if t == "ERROR" or n.is_missing:
            err_lines.add(n.start_point[0] + 1)
        elif t == "preproc_include":
            rec["includes"].append(txt(n.child_by_field_name("path")).strip('"<>'))
        elif t in ("preproc_def", "preproc_function_def"):
            nm = txt(n.child_by_field_name("name"))
            val = n.child_by_field_name("value")
            prm = n.child_by_field_name("parameters")
            rec["macros"].append({"name": nm, "params": txt(prm) if prm is not None else None,
                                  "value": short(txt(val), 120) if val is not None else "",
                                  "line": n.start_point[0] + 1, "cond": preproc_context(n)})
        elif t in ("preproc_if", "preproc_ifdef", "preproc_elif"):
            if t == "preproc_ifdef":
                head = txt(n.children[0]).strip()
                c = ("#ifndef " if "ifndef" in head else "#ifdef ") + txt(n.child_by_field_name("name"))
            else:
                c = "#" + t.replace("preproc_", "") + " " + short(txt(n.child_by_field_name("condition")), 120)
            rec["conditions"].append({"cond": c, "line": n.start_point[0] + 1, "end": n.end_point[0] + 1})
        elif t == "function_definition":
            rec["functions"].append(parse_function(n, rel, orig_lines, rules))
        elif t in ("struct_specifier", "union_specifier") and n.child_by_field_name("body") is not None:
            rec["structs"].append(parse_struct(n, rel))
        elif t == "enum_specifier" and n.child_by_field_name("body") is not None:
            rec["enums"].append(parse_enum(n, rel))
        elif t == "type_definition":
            for d in n.children_by_field_name("declarator"):
                tn = declarator_name(d)
                ty = n.child_by_field_name("type")
                rec["typedefs"].append({"name": tn, "type": short(txt(ty), 60) if ty is not None else "",
                                        "line": n.start_point[0] + 1,
                                        "is_func_ptr": find_function_declarator(d) is not None})
        elif t == "declaration" and in_file_scope(n):
            parse_declaration(n, rel, rec)
    rec["parse_errors"] = len(err_lines)
    rec["error_lines"] = sorted(err_lines)[:20]
    # 匿名 struct の typedef 名を付ける
    for s in rec["structs"]:
        if not s["name"]:
            p = s.pop("_node_parent_typedef", None)
        s.pop("_node_parent_typedef", None)
    return rec


def in_file_scope(n):
    p = n.parent
    while p is not None:
        if p.type in ("function_definition", "compound_statement", "struct_specifier", "union_specifier", "parameter_list"):
            return False
        if p.type == "translation_unit":
            return True
        p = p.parent
    return True


def parse_declaration(n, rel, rec):
    spec = [txt(c) for c in n.children if c.type in ("storage_class_specifier", "type_qualifier")]
    ty = n.child_by_field_name("type")
    for d in n.children_by_field_name("declarator"):
        inner = d.child_by_field_name("declarator") if d.type == "init_declarator" else d
        fd = find_function_declarator(inner)
        nm = declarator_name(inner)
        if not nm:
            continue
        if fd is not None and not _is_func_pointer_var(inner):
            rec["prototypes"].append({"name": nm, "line": n.start_point[0] + 1, "signature": short(txt(n), 200),
                                      "static": "static" in spec})
            continue
        init = d.child_by_field_name("value") if d.type == "init_declarator" else None
        rec["globals"].append({
            "name": nm, "type": short(txt(ty), 60) if ty is not None else "", "line": n.start_point[0] + 1,
            "static": "static" in spec, "extern": "extern" in spec, "const": "const" in spec or "const" in txt(ty or n)[:0],
            "volatile": "volatile" in spec, "array": "[" in txt(inner), "decl": short(txt(n), 160),
            "init": short(txt(init), 80) if init is not None else "", "cond": preproc_context(n)})
        if "const" in txt(n).split("=")[0].split():
            rec["globals"][-1]["const"] = True


def _is_func_pointer_var(d):
    # (*name)(args) は関数ポインタ変数
    n = d
    while n is not None:
        if n.type == "function_declarator":
            inner = n.child_by_field_name("declarator")
            return inner is not None and inner.type == "parenthesized_declarator"
        n = n.child_by_field_name("declarator")
    return False


def parse_struct(n, rel):
    nm = n.child_by_field_name("name")
    name = txt(nm) if nm is not None else ""
    if not name and n.parent is not None and n.parent.type == "type_definition":
        ds = n.parent.children_by_field_name("declarator")
        if ds:
            name = declarator_name(ds[0]) or ""
    fields = []
    body = n.child_by_field_name("body")
    for f in body.named_children:
        if f.type != "field_declaration":
            continue
        ft = f.child_by_field_name("type")
        for d in f.children_by_field_name("declarator"):
            fields.append({"name": declarator_name(d), "type": short(txt(ft), 50) + ("*" if "*" in txt(d) else "") + ("[]" if "[" in txt(d) else "")})
    return {"name": name or f"(anonymous@{n.start_point[0]+1})", "kind": n.type.split("_")[0], "file": rel,
            "line": n.start_point[0] + 1, "fields": fields}


def parse_enum(n, rel):
    nm = n.child_by_field_name("name")
    name = txt(nm) if nm is not None else ""
    if not name and n.parent is not None and n.parent.type == "type_definition":
        ds = n.parent.children_by_field_name("declarator")
        if ds:
            name = declarator_name(ds[0]) or ""
    items = []
    for e in n.child_by_field_name("body").named_children:
        if e.type == "enumerator":
            v = e.child_by_field_name("value")
            items.append({"name": txt(e.child_by_field_name("name")), "value": short(txt(v), 40) if v is not None else ""})
    return {"name": name or f"(anonymous@{n.start_point[0]+1})", "file": rel, "line": n.start_point[0] + 1, "items": items}


def parse_function(n, rel, orig_lines, rules):
    decl = n.child_by_field_name("declarator")
    fd = find_function_declarator(decl)
    name = declarator_name(fd.child_by_field_name("declarator")) if fd is not None else declarator_name(decl)
    params = []
    if fd is not None:
        pl = fd.child_by_field_name("parameters")
        if pl is not None:
            for p in pl.named_children:
                if p.type == "parameter_declaration":
                    pn = declarator_name(p.child_by_field_name("declarator")) if p.child_by_field_name("declarator") is not None else None
                    params.append({"name": pn, "decl": short(txt(p), 80)})
                elif p.type == "variadic_parameter":
                    params.append({"name": "...", "decl": "..."})
    if name in ("ISR", "ISR1", "ISR2", "TASK", "ALARMCALLBACK") and params:
        # OSEK/AUTOSAR の ISR(name) / TASK(name) 形式
        name = params[0]["name"] or params[0]["decl"]
        params = []
    spec = [txt(c) for c in n.children if c.type == "storage_class_specifier"]
    ty = n.child_by_field_name("type")
    body = n.child_by_field_name("body")
    s, e = n.start_point[0], n.end_point[0]
    head_end = body.start_point[0] if body is not None else e
    signature = " ".join(l.strip() for l in orig_lines[s: head_end + 1])
    signature = short(signature.split("{")[0], 240)
    fi = {
        "name": name or f"(unknown@{s+1})", "file": rel, "line": s + 1, "end_line": e + 1, "loc": e - s + 1,
        "signature": signature, "return_type": short(txt(ty), 40) + ("*" if decl is not None and decl.type == "pointer_declarator" else ""),
        "params": params, "static": "static" in spec, "inline": "inline" in txt(n)[: max(1, (body.start_byte - n.start_byte) if body is not None else 0)].split(),
        "comment": leading_comment(n, orig_lines), "cond": preproc_context(n),
        "source": "\n".join(orig_lines[s: e + 1]),
    }
    fi["_body"] = body
    fi["_node"] = n
    return fi


# ---------------------------------------------------------------- 全体
def extract_project(root, rules, exclude=(), progress=None):
    parser = Parser(C_LANG)
    files = find_sources(root, exclude)
    recs = []
    for i, p in enumerate(files):
        if progress:
            progress(i + 1, len(files), p)
        recs.append(parse_file(p, root, rules, parser))
    # グローバル変数名集合（関数内の識別子解決用）
    global_names = set()
    for r in recs:
        for g in r["globals"]:
            global_names.add(g["name"])
    macro_names = {m["name"] for r in recs for m in r["macros"]}
    type_names = {t["name"] for r in recs for t in r["typedefs"] if t["name"]} | {
        "int", "char", "short", "long", "unsigned", "signed", "float", "double", "void", "size_t",
        "uint8_t", "uint16_t", "uint32_t", "uint64_t", "int8_t", "int16_t", "int32_t", "int64_t", "bool", "_Bool"}
    enum_consts = {it["name"] for r in recs for en in r["enums"] for it in en["items"]}
    # 関数本体の詳細解析
    for r in recs:
        for f in r["functions"]:
            body, node = f.pop("_body"), f.pop("_node")
            pnames = {p["name"] for p in f["params"] if p["name"]}
            if body is None:
                continue
            locals_ = local_declared_names(node) | pnames
            visible_globals = global_names - locals_
            a = analyze_function(node, body, rules, locals_)
            # (型名)(式) のキャストが関数呼び出しに見えるものを除外
            a["calls"] = [c for c in a["calls"] if c["name"] not in type_names]
            a["events"] = [e for e in a["events"] if not (e[1] == "call" and e[2] in type_names)]
            f["calls"] = a["calls"]
            f["indirect_calls"] = a["indirect_calls"]
            f["complexity"] = a["complexity"]
            f["max_loop_depth"] = a["max_loop_depth"]
            f["returns"] = a["returns"]
            f["strings"] = a["strings"]
            f["types_used"] = a["types_used"]
            f["body_hash"] = a["body_hash"]
            f["token_count"] = len(a["tokens"])
            gr, gw = set(), set()
            macros_used = set()
            consts_used = set()
            acc_lines = {}
            ga = set()
            for _, nm, w, ln in a["idents"]:
                if nm in visible_globals:
                    if w == "addr":
                        ga.add(nm)
                        continue
                    (gw if w else gr).add(nm)
                    acc_lines.setdefault(nm, []).append(ln)
                elif nm in macro_names:
                    macros_used.add(nm)
                elif nm in enum_consts:
                    consts_used.add(nm)
            f["globals_read"] = sorted(gr - gw)
            f["globals_written"] = sorted(gw - gr)
            f["globals_rw"] = sorted(gr & gw)
            f["globals_addr"] = sorted(ga - gr - gw)
            f["global_access_lines"] = {k: sorted(set(v)) for k, v in sorted(acc_lines.items())}
            f["macros_used"] = sorted(macros_used | {c["name"] for c in a["calls"] if c["name"] in macro_names})
            f["enum_consts_used"] = sorted(consts_used)
            secs, warns, lcalls = critical_sections(f["name"], a["events"], rules, visible_globals)
            f["critical_sections"] = secs
            f["lock_warnings"] = warns
            f["lock_calls"] = lcalls
            f["guards"] = guard_analysis(body, pnames, rules, visible_globals)
            # キュー操作・診断API
            f["queue_ops"] = [c for c in a["calls"] if rules["_q_api"].match(c["name"]) or rules["_q_func"].search(c["name"])]
            diag = []
            for c in a["calls"]:
                for kind, rx in rules["_diag"]:
                    if rx.match(c["name"]):
                        diag.append({"kind": kind, "api": c["name"], "id": c["args"][0] if c["args"] else "", "line": c["line"]})
                        break
            f["diag_calls"] = diag
            # 自身がキュー操作関数か
            f["is_queue_func"] = bool(rules["_q_func"].search(f["name"]))
    return recs
