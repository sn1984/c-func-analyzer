"""解析結果（copilot/*.md）を GitHub Copilot CLI に渡して自然文の説明書を作る。

ツール本体の解析には AI を使わない。このモジュールは利用者が任意で実行する「翻訳」工程。
Copilot CLI: `copilot -p "<prompt>" -s --no-ask-user` （@パス でファイルを参照）
"""
import glob
import os
import shutil
import subprocess
import sys
import time

SKILL_NAME = "c-feature-explainer"
HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_SRC = os.path.join(os.path.dirname(HERE), "skills", SKILL_NAME)

PROMPTS = {
    "overview": "/{skill} スキルを使って（使えない場合は @{skillmd} の手順に従って）、@{target} を読み、"
                "このソフトウェア全体の機能構成の説明書を日本語の Markdown で書いてください。モード: overview。"
                "ファイルの作成・編集やコマンド実行はせず、説明書の本文だけを出力してください。",
    "feature": "/{skill} スキルを使って（使えない場合は @{skillmd} の手順に従って）、@{target} を読み、"
               "この機能の説明書を日本語の Markdown で書いてください。モード: feature。"
               "ファイルの作成・編集やコマンド実行はせず、説明書の本文だけを出力してください。",
    "review": "/{skill} スキルを使って（使えない場合は @{skillmd} の手順に従って）、@{target} を読み、"
              "排他制御・キュー・ガード処理の観点でレビュー結果を日本語の Markdown で書いてください。モード: review。"
              "ファイルの作成・編集やコマンド実行はせず、本文だけを出力してください。",
    "diff": "/{skill} スキルを使って（使えない場合は @{skillmd} の手順に従って）、{target} を読み、"
            "2つの仕向け（{name_a} と {name_b}）の機能差分の説明を日本語の Markdown で書いてください。モード: diff。"
            "ファイルの作成・編集やコマンド実行はせず、本文だけを出力してください。",
}


def find_copilot(cmd=None):
    exe = cmd or os.environ.get("CFA_COPILOT_CMD") or "copilot"
    found = shutil.which(exe)
    return found or exe


def install_skill(dest_root):
    """SKILL.md を dest_root/.github/skills/<name>/ にコピーする。"""
    dst = os.path.join(dest_root, ".github", "skills", SKILL_NAME)
    os.makedirs(dst, exist_ok=True)
    for f in os.listdir(SKILL_SRC):
        shutil.copy2(os.path.join(SKILL_SRC, f), os.path.join(dst, f))
    return dst


def install_skill_personal():
    dst = os.path.join(os.path.expanduser("~"), ".copilot", "skills", SKILL_NAME)
    os.makedirs(dst, exist_ok=True)
    for f in os.listdir(SKILL_SRC):
        shutil.copy2(os.path.join(SKILL_SRC, f), os.path.join(dst, f))
    return dst


def split_large(md_path, max_chars):
    """大きすぎる機能 Markdown を関数単位で分割する。"""
    with open(md_path, encoding="utf-8") as f:
        text = f.read()
    if len(text) <= max_chars:
        return [md_path]
    head, sep, rest = text.partition("## 関数詳細")
    blocks = ["#### 関数" + b for b in rest.split("#### 関数")[1:]]
    parts, cur = [], ""
    for b in blocks:
        if cur and len(head) + len(cur) + len(b) > max_chars:
            parts.append(cur)
            cur = ""
        cur += b
    if cur:
        parts.append(cur)
    out = []
    base = md_path[:-3]
    for i, p in enumerate(parts, 1):
        pp = f"{base}.part{i}.md"
        with open(pp, "w", encoding="utf-8") as f:
            f.write(head + f"\n（分割 {i}/{len(parts)}）\n\n## 関数詳細\n\n" + p)
        out.append(pp)
    return out


def run_copilot(exe, prompt, cwd, model=None, extra=None, timeout=900, dry_run=False, log=print):
    args = [exe, "-p", prompt, "-s", "--no-ask-user", "--deny-tool=shell", "--deny-tool=write"]
    if model:
        args += ["--model", model]
    if extra:
        args += extra
    if dry_run:
        log("  [dry-run] cd " + cwd + " && " + " ".join(f'"{a}"' if " " in a else a for a in args))
        return 0, "(dry-run)"
    try:
        p = subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    except FileNotFoundError:
        raise SystemExit(f"Copilot CLI が見つかりません: {exe}\n"
                         "  npm install -g @github/copilot でインストールし、copilot を一度起動してログインしてください。\n"
                         "  別の場所にある場合は --copilot-cmd でパスを指定できます。")
    except subprocess.TimeoutExpired:
        return 124, ""
    out = decode(p.stdout)
    if p.returncode != 0:
        log("  Copilot CLI がエラー終了しました: " + decode(p.stderr)[-800:])
    return p.returncode, out


def decode(b):
    for enc in ("utf-8", "cp932"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode("utf-8", "replace")


def explain(result_dir, mode="feature", features=None, model=None, copilot_cmd=None, extra=None,
            max_chars=60000, timeout=900, dry_run=False, log=print):
    cdir = os.path.join(result_dir, "copilot")
    if not os.path.isdir(cdir):
        raise SystemExit(f"{cdir} がありません。先に analyze を実行してください。")
    install_skill(cdir)  # 解析結果フォルダ内にプロジェクトスキルとして配置
    skillmd = f".github/skills/{SKILL_NAME}/SKILL.md"
    exe = find_copilot(copilot_cmd)
    outd = os.path.join(result_dir, "explain")
    os.makedirs(outd, exist_ok=True)
    targets = []
    if mode in ("overview", "all"):
        targets.append(("overview", "index.md", "00_全体概要.md"))
    if mode in ("feature", "review", "all"):
        fs = sorted(glob.glob(os.path.join(cdir, "features", "F*.md")))
        fs = [f for f in fs if ".part" not in f]
        if features:
            want = {x.strip() for x in features.split(",")}
            fs = [f for f in fs if os.path.basename(f).split("_")[0] in want]
        for f in fs:
            for part in split_large(f, max_chars):
                rel = os.path.relpath(part, cdir).replace(os.sep, "/")
                m = "review" if mode == "review" else "feature"
                targets.append((m, rel, os.path.basename(part)))
        if mode in ("review", "all"):
            targets.append(("review", "index.md", "99_排他キューガード_レビュー.md"))
    results = []
    for i, (m, rel, outname) in enumerate(targets, 1):
        log(f"[{i}/{len(targets)}] {m}: {rel}")
        prompt = PROMPTS[m].format(skill=SKILL_NAME, skillmd=skillmd, target=rel)
        t = time.time()
        rc, out = run_copilot(exe, prompt, cdir, model, extra, timeout, dry_run, log)
        if dry_run:
            continue
        if rc == 0 and out.strip():
            p = os.path.join(outd, ("review_" if m == "review" and outname.startswith("F") else "") + outname)
            with open(p, "w", encoding="utf-8") as f:
                f.write(out.strip() + "\n")
            results.append(p)
            log(f"    -> {p} ({time.time() - t:.0f}s)")
        elif rc != 0 and not dry_run:
            log(f"    失敗 (終了コード {rc})")
    if results:
        book = os.path.join(outd, "機能説明書.md")
        with open(book, "w", encoding="utf-8") as f:
            f.write("# 機能説明書（cfa 解析結果を GitHub Copilot で文章化）\n\n"
                    "> 本文は Copilot が解析結果から生成したものです。事実関係は report.html / CSV で確認してください。\n\n")
            for p in sorted(results):
                with open(p, encoding="utf-8") as g:
                    f.write(g.read() + "\n\n---\n\n")
        log(f"まとめ: {book}")
    return results


def explain_diff(compare_dir, dir_a, dir_b, name_a, name_b, model=None, copilot_cmd=None, extra=None, timeout=900, dry_run=False, log=print):
    """compare.md と両方の index.md を渡して差分説明を作る。"""
    install_skill(compare_dir)
    skillmd = f".github/skills/{SKILL_NAME}/SKILL.md"
    # Copilot が参照できるよう、比較フォルダに index をコピー
    for src, nm in ((dir_a, name_a), (dir_b, name_b)):
        shutil.copy2(os.path.join(src, "copilot", "index.md"), os.path.join(compare_dir, f"index_{safe(nm)}.md"))
    target = f"@compare.md と @index_{safe(name_a)}.md と @index_{safe(name_b)}.md"
    prompt = PROMPTS["diff"].format(skill=SKILL_NAME, skillmd=skillmd, target=target, name_a=name_a, name_b=name_b)
    rc, out = run_copilot(find_copilot(copilot_cmd), prompt, compare_dir, model, extra, timeout, dry_run, log)
    if rc == 0 and out.strip() and not dry_run:
        p = os.path.join(compare_dir, "差分説明.md")
        with open(p, "w", encoding="utf-8") as f:
            f.write(out.strip() + "\n")
        log(f"-> {p}")
        return p
    return None


def safe(s):
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in s)
