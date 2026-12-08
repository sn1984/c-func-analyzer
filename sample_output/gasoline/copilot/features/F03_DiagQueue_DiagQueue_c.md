# 機能 F03: DiagQueue* (DiagQueue.c)

> この文書は C 静的解析ツール (cfa) が自動生成した解析結果です。機能名は関数名の接頭辞から機械的に付けた仮称です。

## 概要データ
- プロジェクト: ガソリン
- 関数数: 3 / 行数: 42 / 複雑度合計: 8
- ファイル: `DiagQueue.c`
- 入口関数(他機能から呼ばれる/公開): `DiagQueue_Push`, `DiagQueue_Pop`, `DiagQueue_GetCount`
- 呼び出し元のない関数(起点): `DiagQueue_GetCount`
- ISR: なし
- 書き込むグローバル変数: なし
- 参照のみのグローバル変数: なし
- 使用ロック: `SpinLock:DIAG_QUEUE_SPINLOCK x2`
- キュー操作: なし
- ガード処理数: 3 / 排他警告数: 0
- 診断ID(Dem/Dcm等の第1引数): `DIAG_MODULE_ID`
- 依存先機能: なし
- 利用元機能: `F01 Diag* (DiagMonitor.c)`, `F02 Diag* (DiagMonitor.c)`
- 外部API(定義が解析範囲外): `Det_ReportError`, `GetSpinlock`, `ReleaseSpinlock`
- 関係する #if 条件: なし
- 入口関数のコメント: キューにイベントを投入する（ISRからも呼ばれる） /  キューから取り出す

## 関数詳細

#### 関数 `DiagQueue_Push`  (DiagQueue.c:8-27, 20行)
- シグネチャ: `FUNC(Std_ReturnType, DIAG_CODE) DiagQueue_Push(P2VAR(DiagQueue_Type, AUTOMATIC, DIAG_VAR) q, uint16 eventId, uint8 status)`
- ヘッダコメント: キューにイベントを投入する（ISRからも呼ばれる）
- 属性: ISRから到達: Diag_AdcIsr
- 複雑度: 3 / 最大ループ深さ: 0 / return数: 2
- 呼び出し元: `Diag_AdcIsr`
- 呼び出し先(内部): なし
- 呼び出し先(外部API/未定義): `Det_ReportError`, `GetSpinlock`, `ReleaseSpinlock`
- グローバル変数: 読取 なし / 書込 なし / 読み書き なし
- 排他区間:
  - SpinLock `DIAG_QUEUE_SPINLOCK` 行16-25 (GetSpinlock→ReleaseSpinlock) 区間内: 書込 なし, 読取 なし, 呼出し なし
- ガード処理:
  - 行11 [NULLチェック/エラー報告/早期リターン(入口ガード)] 条件 `(q == NULL_PTR)` → return (エラー報告: Det_ReportError)
- 診断API: `Det_ReportError(DIAG_MODULE_ID)`

#### 関数 `DiagQueue_Pop`  (DiagQueue.c:30-47, 18行)
- シグネチャ: `FUNC(Std_ReturnType, DIAG_CODE) DiagQueue_Pop(P2VAR(DiagQueue_Type, AUTOMATIC, DIAG_VAR) q, P2VAR(DiagQueue_EntryType, AUTOMATIC, DIAG_VAR) out)`
- ヘッダコメント:  キューから取り出す
- 複雑度: 4 / 最大ループ深さ: 0 / return数: 3
- 呼び出し元: `Diag_MainFunction`
- 呼び出し先(内部): なし
- 呼び出し先(外部API/未定義): `GetSpinlock`, `ReleaseSpinlock`
- グローバル変数: 読取 なし / 書込 なし / 読み書き なし
- 排他区間:
  - SpinLock `DIAG_QUEUE_SPINLOCK` 行36-45 (GetSpinlock→ReleaseSpinlock) 区間内: 書込 なし, 読取 なし, 呼出し なし, 早期解放 行[39]
- ガード処理:
  - 行32 [NULLチェック/早期リターン(入口ガード)] 条件 `((q == NULL_PTR) || (out == NULL_PTR))` → return
  - 行37 [早期リターン(入口ガード)] 条件 `(q->count == 0u)` → return

#### 関数 `DiagQueue_GetCount`  (DiagQueue.c:49-52, 4行)
- シグネチャ: `FUNC(uint8, DIAG_CODE) DiagQueue_GetCount(P2CONST(DiagQueue_Type, AUTOMATIC, DIAG_VAR) q)`
- 複雑度: 1 / 最大ループ深さ: 0 / return数: 1
- 呼び出し元: なし
- 呼び出し先(内部): なし
- 呼び出し先(外部API/未定義): なし
- グローバル変数: 読取 なし / 書込 なし / 読み書き なし
