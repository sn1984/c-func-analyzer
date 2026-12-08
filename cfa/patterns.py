"""検出ルール（排他・キュー・ガード・診断イベント・マクロ置換）の既定値。

すべて正規表現で、JSON設定ファイル（--config）で上書き・追加できる。
"""
import json
import re
from copy import deepcopy

DEFAULT_RULES = {
    # 解析から除外するフォルダ/ファイル（名前・ルートからの相対パス・ワイルドカード）
    "exclude": [],

    # 解析前に行う軽いテキスト置換（行数は変えない）。AUTOSAR のコンパイラ抽象化マクロ等。
    # [正規表現, 置換文字列]
    "macro_substitutions": [
        [r"\bFUNC_P2VAR\s*\(\s*([^,()]+),[^()]*?,[^()]*?\)", r"\1 *"],
        [r"\bFUNC_P2CONST\s*\(\s*([^,()]+),[^()]*?,[^()]*?\)", r"const \1 *"],
        [r"\bFUNC\s*\(\s*([^,()]+),[^()]*?\)", r"\1"],
        [r"\bCONSTP2VAR\s*\(\s*([^,()]+),[^()]*?,[^()]*?\)", r"\1 * const"],
        [r"\bCONSTP2CONST\s*\(\s*([^,()]+),[^()]*?,[^()]*?\)", r"const \1 * const"],
        [r"\bP2VAR\s*\(\s*([^,()]+),[^()]*?,[^()]*?\)", r"\1 *"],
        [r"\bP2CONST\s*\(\s*([^,()]+),[^()]*?,[^()]*?\)", r"const \1 *"],
        [r"\bP2FUNC\s*\(\s*([^,()]+),[^(),]*?,\s*(\w+)\s*\)", r"\1 (*\2)"],
        [r"\bCONST\s*\(\s*([^,()]+),[^()]*?\)", r"const \1"],
        [r"\bVAR\s*\(\s*([^,()]+),[^()]*?\)", r"\1"],
        [r"\bSTATIC\b", "static"],
        [r"\b(LOCAL_INLINE|INLINE|__inline__|__inline|__forceinline)\b", "inline"],
        [r"\b(__far|__near|__interrupt|__irq|_Noreturn)\b", ""],
    ],

    # 排他制御: enter / exit の呼び出し名パターン。kind はレポートの分類名。
    # resource: "arg0" = 第1引数をロック名とする / "suffix" = 関数名の Enter/Exit 以降をロック名とする / 固定文字列
    "locks": [
        {"kind": "SpinLock", "enter": r"(?i)^(Os_)?(Get|Acquire|Take|Lock)_?Spin_?Lock\w*$|^spin_lock\w*$|^(Os_)?TryToGetSpinlock$",
         "exit": r"(?i)^(Os_)?(Release|Give|Unlock)_?Spin_?Lock\w*$|^spin_unlock\w*$", "resource": "arg0"},
        {"kind": "ExclusiveArea(SchM)", "enter": r"^SchM_Enter_(\w+)$", "exit": r"^SchM_Exit_(\w+)$", "resource": "suffix"},
        {"kind": "割込み禁止", "enter": r"(?i)^(Os_)?(Suspend(All|OS)Interrupts|DisableAllInterrupts|Disable_?Interrupts?|Di|__?disable_?irq|taskENTER_CRITICAL\w*|portDISABLE_INTERRUPTS|local_irq_save|local_irq_disable)$",
         "exit": r"(?i)^(Os_)?(Resume(All|OS)Interrupts|EnableAllInterrupts|Enable_?Interrupts?|Ei|__?enable_?irq|taskEXIT_CRITICAL\w*|portENABLE_INTERRUPTS|local_irq_restore|local_irq_enable)$",
         "resource": "INTERRUPTS"},
        {"kind": "Resource/Mutex", "enter": r"(?i)^(GetResource|pthread_mutex_lock|pthread_mutex_trylock|mutex_lock\w*|osMutexAcquire|xSemaphoreTake\w*|rt_mutex_take|k_mutex_lock|sem_wait|WaitSemaphore)$",
         "exit": r"(?i)^(ReleaseResource|pthread_mutex_unlock|mutex_unlock\w*|osMutexRelease|xSemaphoreGive\w*|rt_mutex_release|k_mutex_unlock|sem_post|ReleaseSemaphore)$",
         "resource": "arg0"},
        {"kind": "CriticalSection", "enter": r"(?i)^\w*(Enter_?Critical\w*|ENTER_CRITICAL\w*|Lock_?Int\w*|EnterProtect\w*)$",
         "exit": r"(?i)^\w*(Exit_?Critical\w*|Leave_?Critical\w*|EXIT_CRITICAL\w*|Unlock_?Int\w*|ExitProtect\w*)$",
         "resource": "suffix"},
    ],

    # キュー: 関数名・構造体フィールド名・OS API
    "queue": {
        "func_name": r"(?i)(queue|fifo|ring_?buf|ringbuffer|circ_?buf|enqueue|dequeue|mailbox|msgbuf|_push$|_pop$|^push|^pop|_put$|_get$)",
        "os_api": r"(?i)^(xQueue\w+|osMessageQueue\w+|IocSend\w*|IocReceive\w*|IocWrite\w*|IocRead\w*|SendMessage|ReceiveMessage|mq_send|mq_receive|k_msgq_\w+|rt_mq_\w+)$",
        "struct_fields": r"(?i)^(head|tail|front|rear|rd(_?idx|_?pos|_?ptr)?|wr(_?idx|_?pos|_?ptr)?|read_?(idx|index|pos|ptr)|write_?(idx|index|pos|ptr)|in(_?idx)?|out(_?idx)?|count|cnt|num|size|len|capacity)$",
        "min_queue_fields": 2,
    },

    # ガード処理
    "guards": {
        "null": r"^(NULL|NULL_PTR|nullptr|0|\(void\s*\*\)\s*0)$",
        "error_report": r"(?i)^(Det_ReportError|Det_ReportRuntimeError|assert|ASSERT\w*|\w*_ASSERT\w*|DEV_ERROR\w*|\w*_DET_REPORT\w*|configASSERT|BUG_ON|WARN_ON)$",
        "state_name": r"(?i)(state|status|mode|phase|init|initialized|ready|busy|enabled|active|flag)",
        "early_return_window": 6,
    },

    # 診断（Diag）系 API。第1引数を ID として集計する。
    "diag": [
        {"kind": "Dem(イベント/DTC)", "pattern": r"^Dem_\w+$"},
        {"kind": "Dcm(診断サービス)", "pattern": r"^Dcm_\w+$"},
        {"kind": "FiM(機能抑止)", "pattern": r"^FiM_\w+$"},
        {"kind": "Det(開発エラー)", "pattern": r"^Det_\w+$"},
        {"kind": "NvM(不揮発)", "pattern": r"^NvM_\w+$"},
    ],

    # 機能グルーピングで名前の先頭語として無視する語
    # 1機能の最大関数数（超えると再分割）
    "max_feature_size": 80,
    "ignore_prefixes": ["static", "get", "set", "is", "do", "on", "the", "my", "local", "l", "s", "g", "p"],
}


def load_rules(path=None):
    rules = deepcopy(DEFAULT_RULES)
    if path:
        with open(path, encoding="utf-8") as f:
            user = json.load(f)
        for k, v in user.items():
            if k.endswith("_append") and isinstance(v, list):
                rules[k[:-7]].extend(v)
            elif isinstance(v, dict) and isinstance(rules.get(k), dict):
                rules[k].update(v)
            else:
                rules[k] = v
    return compile_rules(rules)


def compile_rules(rules):
    r = dict(rules)
    r["_subs"] = [(re.compile(a), b) for a, b in rules["macro_substitutions"]]
    r["_locks"] = [dict(l, _enter=re.compile(l["enter"]), _exit=re.compile(l["exit"])) for l in rules["locks"]]
    q = rules["queue"]
    r["_q_func"] = re.compile(q["func_name"])
    r["_q_api"] = re.compile(q["os_api"])
    r["_q_field"] = re.compile(q["struct_fields"])
    g = rules["guards"]
    r["_g_null"] = re.compile(g["null"])
    r["_g_err"] = re.compile(g["error_report"])
    r["_g_state"] = re.compile(g["state_name"])
    r["_diag"] = [(d["kind"], re.compile(d["pattern"])) for d in rules["diag"]]
    return r
