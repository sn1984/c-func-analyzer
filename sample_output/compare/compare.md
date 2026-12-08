# 比較: ガソリン vs ディーゼル

> cfa compare による自動比較（関数名で対応付け）。判定の『同一』は空白・コメントを除いた字句が一致。

## 関数
（差分列の `+` は ディーゼル のみ、`-` は ガソリン のみにある要素）
- 同一: 9 / 差分あり: 2 / ディーゼルのみ: 2

- グローバル変数: ガソリンのみ 0 / ディーゼルのみ 1 / 共通 5
  - ディーゼルのみ: `Egr_Position`

- マクロ: ガソリンのみ 0 / ディーゼルのみ 0 / 共通 28

- 値が異なるマクロ:
  - `DIAG_MAX_SENSOR`: ガソリン=`6u` / ディーゼル=`8u`
  - `ENGINE_TYPE`: ガソリン=`ENGINE_GASOLINE` / ディーゼル=`ENGINE_DIESEL`
- 構造体: ガソリンのみ 0 / ディーゼルのみ 0 / 共通 2


## 排他制御
- ロック: ガソリンのみ 1 / ディーゼルのみ 1 / 共通 4
  - ガソリンのみ: `ExclusiveArea(SchM):Diag_DIAG_EXCLUSIVE_AREA_2`
  - ディーゼルのみ: `割込み禁止:INTERRUPTS`

- 排他の警告: ガソリン 1件 / ディーゼル 2件
- 排他漏れ候補: ガソリン 3件 / ディーゼル 3件

## 診断ID
- 診断ID: ガソリンのみ 0 / ディーゼルのみ 0 / 共通 7

## キュー
- キュー構造体: ガソリンのみ 0 / ディーゼルのみ 0 / 共通 1


## 差分のある共通関数（上位200件）

| 関数 | 判定 | 行数 | ロック差 | ガード差 | 呼出し先差 | 書込変数差 | 診断API差 |
|---|---|---|---|---|---|---|---|
| Diag_AdcIsr | 差分あり(ロック/呼出し先) | 13→11 | -ExclusiveArea(SchM):Diag_DIAG_EXCLUSIVE_AREA_2 |  | -SchM_Enter_Diag_DIAG_EXCLUSIVE_AREA_2 -SchM_Exit_Diag_DIAG_EXCLUSIVE_AREA_2 |  |  |
| Diag_CheckSensorRange | 差分あり(ロック/呼出し先) | 10→12 | +割込み禁止:INTERRUPTS |  | +ResumeAllInterrupts +SuspendAllInterrupts |  |  |

## ガソリンのみの関数
なし

## ディーゼルのみの関数
`Egr_IsStuck`, `Egr_Update`
