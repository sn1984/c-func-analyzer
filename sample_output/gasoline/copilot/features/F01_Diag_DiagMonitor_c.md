# 機能 F01: Diag* (DiagMonitor.c)

> この文書は C 静的解析ツール (cfa) が自動生成した解析結果です。機能名は関数名の接頭辞から機械的に付けた仮称です。

## 概要データ
- プロジェクト: ガソリン
- 関数数: 4 / 行数: 41 / 複雑度合計: 8
- ファイル: `DiagMonitor.c`
- 入口関数(他機能から呼ばれる/公開): `Diag_Init`, `Diag_AdcIsr`, `Diag_GetErrorCount`
- 呼び出し元のない関数(起点): `Diag_Init`, `Diag_AdcIsr`, `Diag_GetErrorCount`
- ISR: `Diag_AdcIsr`
- 書き込むグローバル変数: `Diag_SensorRaw`, `Diag_ErrorCounter`, `Diag_EventQueue`, `Diag_State`
- 参照のみのグローバル変数: なし
- 使用ロック: `ExclusiveArea(SchM):Diag_DIAG_EXCLUSIVE_AREA_0 x1`, `ExclusiveArea(SchM):Diag_DIAG_EXCLUSIVE_AREA_2 x1`
- キュー操作: `DiagQueue_Push`
- ガード処理数: 1 / 排他警告数: 0
- 診断ID(Dem/Dcm等の第1引数): `DEM_EVENT_SENSOR_RANGE`
- 依存先機能: `F03 DiagQueue* (DiagQueue.c)`
- 利用元機能: `F02 Diag* (DiagMonitor.c)`
- 外部API(定義が解析範囲外): `Adc_GetChannel`, `Adc_ReadResult`, `Dem_SetEventStatus`, `SchM_Enter_Diag_DIAG_EXCLUSIVE_AREA_0`, `SchM_Enter_Diag_DIAG_EXCLUSIVE_AREA_2`, `SchM_Exit_Diag_DIAG_EXCLUSIVE_AREA_0`, `SchM_Exit_Diag_DIAG_EXCLUSIVE_AREA_2`
- 関係する #if 条件: なし
- 入口関数のコメント:  ADC 変換完了割込み

## この機能に関係する排他漏れ候補
- [高] `Diag_ErrorCounter`: 排他区間内と区間外の両方でアクセス / 保護ロック `ExclusiveArea(SchM):Diag_DIAG_EXCLUSIVE_AREA_2` / 排他なし書込 `Diag_CheckSensorRange` / 排他なし読取 `Diag_GetErrorCount` / ISR関連 `Diag_AdcIsr`
- [高] `Diag_SensorRaw`: 排他区間内と区間外の両方でアクセス / 保護ロック `ExclusiveArea(SchM):Diag_DIAG_EXCLUSIVE_AREA_0` / 排他なし書込 `Diag_AdcIsr` / 排他なし読取 `Diag_CheckSensorRange` / ISR関連 `Diag_AdcIsr`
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

#### 関数 `Diag_AdcIsr`  (DiagMonitor.c:34-46, 13行)
- シグネチャ: `ISR(Diag_AdcIsr)`
- ヘッダコメント:  ADC 変換完了割込み
- 属性: 実行コンテキスト=ISR / ISRから到達: Diag_AdcIsr
- 複雑度: 2 / 最大ループ深さ: 0 / return数: 1
- 呼び出し元: なし
- 呼び出し先(内部): `DiagQueue_Push`
- 呼び出し先(外部API/未定義): `Adc_GetChannel`, `Adc_ReadResult`, `SchM_Enter_Diag_DIAG_EXCLUSIVE_AREA_2`, `SchM_Exit_Diag_DIAG_EXCLUSIVE_AREA_2`
- グローバル変数: 読取 なし / 書込 `Diag_ErrorCounter`, `Diag_SensorRaw` / 読み書き なし / アドレス渡し `Diag_EventQueue`
- 排他区間:
  - ExclusiveArea(SchM) `Diag_DIAG_EXCLUSIVE_AREA_2` 行42-44 (SchM_Enter_Diag_DIAG_EXCLUSIVE_AREA_2→SchM_Exit_Diag_DIAG_EXCLUSIVE_AREA_2) 区間内: 書込 `Diag_ErrorCounter`, 読取 なし, 呼出し なし
- ガード処理:
  - 行37 [早期リターン(入口ガード)/範囲チェック] 条件 `(ch >= DIAG_MAX_SENSOR)` → return
- キュー操作の呼び出し: `DiagQueue_Push`

#### 関数 `Diag_CheckSensorRange`  (DiagMonitor.c:48-57, 10行)
- シグネチャ: `STATIC FUNC(void, DIAG_CODE) Diag_CheckSensorRange(uint8 ch)`
- 属性: static(ファイル内)
- 複雑度: 3 / 最大ループ深さ: 0 / return数: 0
- 呼び出し元: `Diag_MainFunction`
- 呼び出し先(内部): なし
- 呼び出し先(外部API/未定義): `Dem_SetEventStatus`
- グローバル変数: 読取 `Diag_SensorRaw` / 書込 `Diag_ErrorCounter` / 読み書き なし
- 診断API: `Dem_SetEventStatus(DEM_EVENT_SENSOR_RANGE)`

#### 関数 `Diag_GetErrorCount`  (DiagMonitor.c:120-123, 4行)
- シグネチャ: `FUNC(uint32, DIAG_CODE) Diag_GetErrorCount(void)`
- 複雑度: 1 / 最大ループ深さ: 0 / return数: 1
- 呼び出し元: なし
- 呼び出し先(内部): なし
- 呼び出し先(外部API/未定義): なし
- グローバル変数: 読取 `Diag_ErrorCounter` / 書込 なし / 読み書き なし
