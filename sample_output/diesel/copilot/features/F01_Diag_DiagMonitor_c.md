# 機能 F01: Diag* (DiagMonitor.c)

> この文書は C 静的解析ツール (cfa) が自動生成した解析結果です。機能名は関数名の接頭辞から機械的に付けた仮称です。

## 概要データ
- プロジェクト: ディーゼル
- 関数数: 8 / 行数: 95 / 複雑度合計: 19
- ファイル: `DiagMonitor.c`
- 入口関数(他機能から呼ばれる/公開): `Diag_Init`, `Diag_AdcIsr`, `Diag_MainFunction`, `Diag_GetErrorCount`
- 呼び出し元のない関数(起点): `Diag_Init`, `Diag_AdcIsr`, `Diag_MainFunction`, `Diag_GetErrorCount`
- ISR: `Diag_AdcIsr`
- 書き込むグローバル変数: `Diag_SensorRaw`, `Diag_ErrorCounter`, `Diag_EventQueue`, `Diag_State`, `Diag_DpfPressure`
- 参照のみのグローバル変数: なし
- 使用ロック: `ExclusiveArea(SchM):Diag_DIAG_EXCLUSIVE_AREA_0 x1`, `割込み禁止:INTERRUPTS x1`, `ExclusiveArea(SchM):Diag_DIAG_EXCLUSIVE_AREA_1 x1`, `SpinLock:EGR_SPINLOCK x1`, `SpinLock:DIAG_QUEUE_SPINLOCK x1`
- キュー操作: `DiagQueue_Pop`, `DiagQueue_Push`
- ガード処理数: 3 / 排他警告数: 1
- 診断ID(Dem/Dcm等の第1引数): `DEM_EVENT_DPF_CLOGGED`, `DEM_EVENT_EGR_STUCK`, `DEM_EVENT_MISFIRE`, `DEM_EVENT_O2_SENSOR`, `DEM_EVENT_SENSOR_RANGE`, `DIAG_MODULE_ID`, `e.eventId`
- 依存先機能: `F02 DiagQueue* (DiagQueue.c)`, `F03 Egr* (EgrCtrl.c)`
- 利用元機能: なし
- 外部API(定義が解析範囲外): `Adc_GetChannel`, `Adc_ReadResult`, `Dem_SetEventStatus`, `Det_ReportError`, `Dpf_ReadPressure`, `GetSpinlock`, `Misfire_GetCount`, `O2_IsOk`, `ReleaseSpinlock`, `ResumeAllInterrupts`, `SchM_Enter_Diag_DIAG_EXCLUSIVE_AREA_0`, `SchM_Enter_Diag_DIAG_EXCLUSIVE_AREA_1`, `SchM_Exit_Diag_DIAG_EXCLUSIVE_AREA_0`, `SchM_Exit_Diag_DIAG_EXCLUSIVE_AREA_1`, `SuspendAllInterrupts`
- 関係する #if 条件: `!((ENGINE_TYPE == ENGINE_GASOLINE))`, `(ENGINE_TYPE == ENGINE_GASOLINE)`
- 入口関数のコメント:  ADC 変換完了割込み /  10ms 周期メイン関数

## この機能に関係する排他漏れ候補
- [高] `Diag_ErrorCounter`: ISRと他の関数で共有され排他なし / 保護ロック なし / 排他なし書込 `Diag_AdcIsr`, `Diag_CheckSensorRange` / 排他なし読取 `Diag_GetErrorCount` / ISR関連 `Diag_AdcIsr`
- [高] `Diag_SensorRaw`: 排他区間内と区間外の両方でアクセス / 保護ロック `ExclusiveArea(SchM):Diag_DIAG_EXCLUSIVE_AREA_0`, `割込み禁止:INTERRUPTS` / 排他なし書込 `Diag_AdcIsr` / 排他なし読取 なし / ISR関連 `Diag_AdcIsr`
- [低] `Diag_State`: 排他区間内と区間外の両方でアクセス / 保護ロック `ExclusiveArea(SchM):Diag_DIAG_EXCLUSIVE_AREA_0` / 排他なし書込 なし / 排他なし読取 `Diag_MainFunction` / ISR関連 なし

## 関数詳細

#### 関数 `Diag_Init`  (DiagMonitor.c:18-31, 14行)
- シグネチャ: `FUNC(void, DIAG_CODE) Diag_Init(void)`
- 複雑度: 2 / 最大ループ深さ: 1 / return数: 0
- 呼び出し元: なし
- 呼び出し先(内部): なし
- 呼び出し先(外部API/未定義): `SchM_Enter_Diag_DIAG_EXCLUSIVE_AREA_0`, `SchM_Exit_Diag_DIAG_EXCLUSIVE_AREA_0`
- グローバル変数: 読取 なし / 書込 `Diag_EventQueue`, `Diag_SensorRaw`, `Diag_State` / 読み書き なし
- 排他区間:
  - ExclusiveArea(SchM) `Diag_DIAG_EXCLUSIVE_AREA_0` 行21-30 (SchM_Enter_Diag_DIAG_EXCLUSIVE_AREA_0→SchM_Exit_Diag_DIAG_EXCLUSIVE_AREA_0) 区間内: 書込 `Diag_EventQueue`, `Diag_SensorRaw`, `Diag_State`, 読取 なし, 呼出し なし

#### 関数 `Diag_AdcIsr`  (DiagMonitor.c:34-44, 11行)
- シグネチャ: `ISR(Diag_AdcIsr)`
- ヘッダコメント:  ADC 変換完了割込み
- 属性: 実行コンテキスト=ISR / ISRから到達: Diag_AdcIsr
- 複雑度: 2 / 最大ループ深さ: 0 / return数: 1
- 呼び出し元: なし
- 呼び出し先(内部): `DiagQueue_Push`
- 呼び出し先(外部API/未定義): `Adc_GetChannel`, `Adc_ReadResult`
- グローバル変数: 読取 なし / 書込 `Diag_ErrorCounter`, `Diag_SensorRaw` / 読み書き なし / アドレス渡し `Diag_EventQueue`
- ガード処理:
  - 行37 [早期リターン(入口ガード)/範囲チェック] 条件 `(ch >= DIAG_MAX_SENSOR)` → return
- キュー操作の呼び出し: `DiagQueue_Push`

#### 関数 `Diag_CheckSensorRange`  (DiagMonitor.c:46-57, 12行)
- シグネチャ: `STATIC FUNC(void, DIAG_CODE) Diag_CheckSensorRange(uint8 ch)`
- 属性: static(ファイル内)
- 複雑度: 3 / 最大ループ深さ: 0 / return数: 0
- 呼び出し元: `Diag_MainFunction`
- 呼び出し先(内部): なし
- 呼び出し先(外部API/未定義): `Dem_SetEventStatus`, `ResumeAllInterrupts`, `SuspendAllInterrupts`
- グローバル変数: 読取 `Diag_SensorRaw` / 書込 `Diag_ErrorCounter` / 読み書き なし
- 排他区間:
  - 割込み禁止 `INTERRUPTS` 行49-51 (SuspendAllInterrupts→ResumeAllInterrupts) 区間内: 書込 なし, 読取 `Diag_SensorRaw`, 呼出し なし
- 診断API: `Dem_SetEventStatus(DEM_EVENT_SENSOR_RANGE)`

#### 関数 `Diag_CheckMisfire`  (DiagMonitor.c:60-67, 8行)
- シグネチャ: `STATIC FUNC(void, DIAG_CODE) Diag_CheckMisfire(void)`
- 属性: static(ファイル内)
- 有効条件(#if): `(ENGINE_TYPE == ENGINE_GASOLINE)`
- 複雑度: 3 / 最大ループ深さ: 0 / return数: 0
- 呼び出し元: `Diag_MainFunction`
- 呼び出し先(内部): なし
- 呼び出し先(外部API/未定義): `Dem_SetEventStatus`, `Misfire_GetCount`, `O2_IsOk`
- グローバル変数: 読取 なし / 書込 なし / 読み書き なし
- 診断API: `Dem_SetEventStatus(DEM_EVENT_MISFIRE)`, `Dem_SetEventStatus(DEM_EVENT_O2_SENSOR)`

#### 関数 `Diag_CheckDpf`  (DiagMonitor.c:69-79, 11行)
- シグネチャ: `STATIC FUNC(void, DIAG_CODE) Diag_CheckDpf(void)`
- 属性: static(ファイル内)
- 有効条件(#if): `!((ENGINE_TYPE == ENGINE_GASOLINE))`
- 複雑度: 2 / 最大ループ深さ: 0 / return数: 1
- 呼び出し元: `Diag_MainFunction`
- 呼び出し先(内部): なし
- 呼び出し先(外部API/未定義): `Dem_SetEventStatus`, `Dpf_ReadPressure`, `SchM_Enter_Diag_DIAG_EXCLUSIVE_AREA_1`, `SchM_Exit_Diag_DIAG_EXCLUSIVE_AREA_1`
- グローバル変数: 読取 なし / 書込 なし / 読み書き `Diag_DpfPressure`
- 排他区間:
  - ExclusiveArea(SchM) `Diag_DIAG_EXCLUSIVE_AREA_1` 行71-78 (SchM_Enter_Diag_DIAG_EXCLUSIVE_AREA_1→SchM_Exit_Diag_DIAG_EXCLUSIVE_AREA_1) 区間内: 書込 `Diag_DpfPressure`, 読取 `Diag_DpfPressure`, 呼出し `Dem_SetEventStatus`, `Dpf_ReadPressure`
- 排他の警告: 排他区間内での return/goto(行76: ExclusiveArea(SchM):Diag_DIAG_EXCLUSIVE_AREA_1)
- ガード処理:
  - 行73 [早期リターン(入口ガード)/範囲チェック] 条件 `(Diag_DpfPressure > 800u)` → return
- 診断API: `Dem_SetEventStatus(DEM_EVENT_DPF_CLOGGED)`

#### 関数 `Diag_CheckEgr`  (DiagMonitor.c:81-91, 11行)
- シグネチャ: `STATIC FUNC(void, DIAG_CODE) Diag_CheckEgr(void)`
- 属性: static(ファイル内)
- 有効条件(#if): `!((ENGINE_TYPE == ENGINE_GASOLINE))`
- 複雑度: 2 / 最大ループ深さ: 0 / return数: 0
- 呼び出し元: `Diag_MainFunction`
- 呼び出し先(内部): `Egr_IsStuck`
- 呼び出し先(外部API/未定義): `Dem_SetEventStatus`, `GetSpinlock`, `ReleaseSpinlock`
- グローバル変数: 読取 なし / 書込 なし / 読み書き なし
- 排他区間:
  - SpinLock `EGR_SPINLOCK` 行83-90 (GetSpinlock→ReleaseSpinlock) 区間内: 書込 なし, 読取 なし, 呼出し `Dem_SetEventStatus`, `Egr_IsStuck`
  - SpinLock `DIAG_QUEUE_SPINLOCK` 行84-89 (GetSpinlock→ReleaseSpinlock) 区間内: 書込 なし, 読取 なし, 呼出し `Dem_SetEventStatus`, `Egr_IsStuck`, 外側ロック `SpinLock:EGR_SPINLOCK`
- 診断API: `Dem_SetEventStatus(DEM_EVENT_EGR_STUCK)`

#### 関数 `Diag_MainFunction`  (DiagMonitor.c:95-118, 24行)
- シグネチャ: `FUNC(void, DIAG_CODE) Diag_MainFunction(void)`
- ヘッダコメント:  10ms 周期メイン関数
- 属性: 実行コンテキスト=TASK/周期
- 複雑度: 4 / 最大ループ深さ: 1 / return数: 1
- 呼び出し元: なし
- 呼び出し先(内部): `DiagQueue_Pop`, `Diag_CheckDpf`, `Diag_CheckEgr`, `Diag_CheckMisfire`, `Diag_CheckSensorRange`
- 呼び出し先(外部API/未定義): `Dem_SetEventStatus`, `Det_ReportError`
- グローバル変数: 読取 `Diag_State` / 書込 なし / 読み書き なし / アドレス渡し `Diag_EventQueue`
- ガード処理:
  - 行99 [エラー報告/早期リターン(入口ガード)/状態チェック] 条件 `(Diag_State != DIAG_STATE_RUN)` → return (エラー報告: Det_ReportError)
- キュー操作の呼び出し: `DiagQueue_Pop`
- 診断API: `Det_ReportError(DIAG_MODULE_ID)`, `Dem_SetEventStatus(e.eventId)`

#### 関数 `Diag_GetErrorCount`  (DiagMonitor.c:120-123, 4行)
- シグネチャ: `FUNC(uint32, DIAG_CODE) Diag_GetErrorCount(void)`
- 複雑度: 1 / 最大ループ深さ: 0 / return数: 1
- 呼び出し元: なし
- 呼び出し先(内部): なし
- 呼び出し先(外部API/未定義): なし
- グローバル変数: 読取 `Diag_ErrorCounter` / 書込 なし / 読み書き なし
