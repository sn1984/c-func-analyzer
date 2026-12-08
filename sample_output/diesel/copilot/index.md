# 解析結果サマリ（Copilot に渡す用）

> C 静的解析ツール (cfa) の自動生成。各機能の詳細は features/ 配下の Markdown を参照。

## 規模
- プロジェクト: ディーゼル
- ファイル: 6 (.c 3 / .h 3) / 総行数: 253
- 関数: 13 (static 4) / グローバル変数: 6 / 構造体: 2 / enum: 0 / マクロ: 28
- 排他区間: 9 / 排他警告: 1 / ガード処理: 6
- 構文解析できなかった行: 0（マクロ多用箇所。解析精度に影響）
- ISR: `Diag_AdcIsr`

## 機能一覧（自動グルーピング）

| ID | 仮称 | 関数数 | 行数 | 入口関数 | ロック | キュー操作 | 診断ID | ファイル |
|---|---|---|---|---|---|---|---|---|
| F01 | Diag* (DiagMonitor.c) | 8 | 95 | Diag_Init, Diag_AdcIsr, Diag_MainFunction, Diag_GetErrorCount | ExclusiveArea(SchM):Diag_DIAG_EXCLUSIVE_AREA_0, 割込み禁止:INTERRUPTS, ExclusiveArea(SchM):Diag_DIAG_EXCLUSIVE_AREA_1, SpinLock:EGR_SPINLOCK, SpinLock:DIAG_QUEUE_SPINLOCK | DiagQueue_Pop, DiagQueue_Push | DEM_EVENT_DPF_CLOGGED, DEM_EVENT_EGR_STUCK, DEM_EVENT_MISFIRE, DEM_EVENT_O2_SENSOR, DEM_EVENT_SENSOR_RANGE | DiagMonitor.c |
| F02 | DiagQueue* (DiagQueue.c) | 3 | 42 | DiagQueue_Push, DiagQueue_Pop, DiagQueue_GetCount | SpinLock:DIAG_QUEUE_SPINLOCK |  | DIAG_MODULE_ID | DiagQueue.c |
| F03 | Egr* (EgrCtrl.c) | 2 | 12 | Egr_Update, Egr_IsStuck | SpinLock:DIAG_QUEUE_SPINLOCK, SpinLock:EGR_SPINLOCK |  |  | EgrCtrl.c |

## 排他制御

| ロック | 種別 | 区間数 | 使う関数 | 区間内で書くグローバル | 区間内で読むグローバル |
|---|---|---|---|---|---|
| DIAG_QUEUE_SPINLOCK | SpinLock | 4 | DiagQueue_Pop, DiagQueue_Push, Diag_CheckEgr, Egr_Update | Egr_Position |  |
| EGR_SPINLOCK | SpinLock | 2 | Diag_CheckEgr, Egr_Update | Egr_Position |  |
| Diag_DIAG_EXCLUSIVE_AREA_0 | ExclusiveArea(SchM) | 1 | Diag_Init | Diag_EventQueue, Diag_SensorRaw, Diag_State |  |
| Diag_DIAG_EXCLUSIVE_AREA_1 | ExclusiveArea(SchM) | 1 | Diag_CheckDpf | Diag_DpfPressure | Diag_DpfPressure |
| INTERRUPTS | 割込み禁止 | 1 | Diag_CheckSensorRange |  | Diag_SensorRaw |

### 排他の警告
- 排他区間内での return/goto: `Diag_CheckDpf` (DiagMonitor.c:76) ExclusiveArea(SchM):Diag_DIAG_EXCLUSIVE_AREA_1
- ロック取得順序の逆転（デッドロック候補）: `-` (-:0) SpinLock:DIAG_QUEUE_SPINLOCK → SpinLock:EGR_SPINLOCK と SpinLock:EGR_SPINLOCK → SpinLock:DIAG_QUEUE_SPINLOCK の両方の順序が存在

### 排他漏れ候補（グローバル変数）
- [高] `Diag_ErrorCounter`: ISRと他の関数で共有され排他なし / 保護ロック なし / 排他なし書込 `Diag_AdcIsr`, `Diag_CheckSensorRange` / 排他なし読取 `Diag_GetErrorCount` / ISR関連 `Diag_AdcIsr`
- [高] `Diag_SensorRaw`: 排他区間内と区間外の両方でアクセス / 保護ロック `ExclusiveArea(SchM):Diag_DIAG_EXCLUSIVE_AREA_0`, `割込み禁止:INTERRUPTS` / 排他なし書込 `Diag_AdcIsr` / 排他なし読取 なし / ISR関連 `Diag_AdcIsr`
- [低] `Diag_State`: 排他区間内と区間外の両方でアクセス / 保護ロック `ExclusiveArea(SchM):Diag_DIAG_EXCLUSIVE_AREA_0` / 排他なし書込 なし / 排他なし読取 `Diag_MainFunction` / ISR関連 なし

## キュー
- キュー風の構造体: `DiagQueue_Type`(head, tail, count)
- キューのグローバル実体: `Diag_EventQueue`:DiagQueue_Type
- `Diag_Init` 役割 `初期化/クリア` / 排他あり True / 呼ぶ操作 なし / コンテキスト - / ISRから到達 なし
- `Diag_AdcIsr` 役割 なし / 排他あり False / 呼ぶ操作 `DiagQueue_Push` / コンテキスト ISR / ISRから到達 `Diag_AdcIsr`
- `Diag_MainFunction` 役割 なし / 排他あり False / 呼ぶ操作 `DiagQueue_Pop` / コンテキスト TASK/周期 / ISRから到達 なし
- `DiagQueue_Push` 役割 `投入(producer)` / 排他あり True / 呼ぶ操作 なし / コンテキスト - / ISRから到達 `Diag_AdcIsr`
- `DiagQueue_Pop` 役割 `取出(consumer)` / 排他あり True / 呼ぶ操作 なし / コンテキスト - / ISRから到達 なし
- `DiagQueue_GetCount` 役割 `取出(consumer)`, `状態参照` / 排他あり False / 呼ぶ操作 なし / コンテキスト - / ISRから到達 なし

## ガード処理
- 種別ごとの件数: 早期リターン(入口ガード)=6, 範囲チェック=2, エラー報告=2, NULLチェック=2, 状態チェック=1
- NULLチェックのないポインタ引数（公開関数）: `DiagQueue_GetCount`(q)

## #if 切替マクロ（上位）
- `ENGINE_TYPE` 出現4 影響行42 定義値 `ENGINE_DIESEL` 影響関数 `Diag_CheckDpf`, `Diag_CheckEgr`, `Diag_CheckMisfire`, `Diag_MainFunction`
- `ENGINE_GASOLINE` 出現2 影響行38 定義値 `1u` 影響関数 `Diag_CheckDpf`, `Diag_CheckEgr`, `Diag_CheckMisfire`, `Diag_MainFunction`
- `ENGINE_DIESEL` 出現1 影響行2 定義値 `2u` 影響関数 なし

## 診断ID
- `DEM_EVENT_DPF_CLOGGED` Dem(イベント/DTC) Dem_SetEventStatus ← `Diag_CheckDpf`
- `DEM_EVENT_EGR_STUCK` Dem(イベント/DTC) Dem_SetEventStatus ← `Diag_CheckEgr`
- `DEM_EVENT_MISFIRE` Dem(イベント/DTC) Dem_SetEventStatus ← `Diag_CheckMisfire`
- `DEM_EVENT_O2_SENSOR` Dem(イベント/DTC) Dem_SetEventStatus ← `Diag_CheckMisfire`
- `DEM_EVENT_SENSOR_RANGE` Dem(イベント/DTC) Dem_SetEventStatus ← `Diag_CheckSensorRange`
- `e.eventId` Dem(イベント/DTC) Dem_SetEventStatus ← `Diag_MainFunction`
- `DIAG_MODULE_ID` Det(開発エラー) Det_ReportError ← `DiagQueue_Push`, `Diag_MainFunction`
