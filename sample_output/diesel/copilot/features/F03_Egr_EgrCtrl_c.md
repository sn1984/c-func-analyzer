# 機能 F03: Egr* (EgrCtrl.c)

> この文書は C 静的解析ツール (cfa) が自動生成した解析結果です。機能名は関数名の接頭辞から機械的に付けた仮称です。

## 概要データ
- プロジェクト: ディーゼル
- 関数数: 2 / 行数: 12 / 複雑度合計: 3
- ファイル: `EgrCtrl.c`
- 入口関数(他機能から呼ばれる/公開): `Egr_Update`, `Egr_IsStuck`
- 呼び出し元のない関数(起点): `Egr_Update`
- ISR: なし
- 書き込むグローバル変数: `Egr_Position`
- 参照のみのグローバル変数: なし
- 使用ロック: `SpinLock:DIAG_QUEUE_SPINLOCK x1`, `SpinLock:EGR_SPINLOCK x1`
- キュー操作: なし
- ガード処理数: 0 / 排他警告数: 0
- 診断ID(Dem/Dcm等の第1引数): なし
- 依存先機能: なし
- 利用元機能: `F01 Diag* (DiagMonitor.c)`
- 外部API(定義が解析範囲外): `GetSpinlock`, `ReleaseSpinlock`
- 関係する #if 条件: なし

## 関数詳細

#### 関数 `Egr_Update`  (EgrCtrl.c:5-12, 8行)
- シグネチャ: `FUNC(void, EGR_CODE) Egr_Update(uint8 pos)`
- 複雑度: 1 / 最大ループ深さ: 0 / return数: 0
- 呼び出し元: なし
- 呼び出し先(内部): なし
- 呼び出し先(外部API/未定義): `GetSpinlock`, `ReleaseSpinlock`
- グローバル変数: 読取 なし / 書込 `Egr_Position` / 読み書き なし
- 排他区間:
  - SpinLock `DIAG_QUEUE_SPINLOCK` 行7-11 (GetSpinlock→ReleaseSpinlock) 区間内: 書込 `Egr_Position`, 読取 なし, 呼出し なし
  - SpinLock `EGR_SPINLOCK` 行8-10 (GetSpinlock→ReleaseSpinlock) 区間内: 書込 `Egr_Position`, 読取 なし, 呼出し なし, 外側ロック `SpinLock:DIAG_QUEUE_SPINLOCK`

#### 関数 `Egr_IsStuck`  (EgrCtrl.c:14-17, 4行)
- シグネチャ: `FUNC(boolean, EGR_CODE) Egr_IsStuck(void)`
- 属性: 常に呼び出し元の排他区間内で呼ばれる
- 複雑度: 2 / 最大ループ深さ: 0 / return数: 1
- 呼び出し元: `Diag_CheckEgr`
- 呼び出し先(内部): なし
- 呼び出し先(外部API/未定義): なし
- グローバル変数: 読取 `Egr_Position` / 書込 なし / 読み書き なし
- 排他区間内から呼ばれる箇所: `Diag_CheckEgr [SpinLock:DIAG_QUEUE_SPINLOCK]`, `Diag_CheckEgr [SpinLock:EGR_SPINLOCK]`
