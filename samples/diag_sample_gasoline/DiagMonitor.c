/* センサ診断モニタ（ガソリン/ディーゼル共通＋固有） */
#include "Std_Types.h"
#include "DiagCfg.h"
#include "DiagQueue.h"
#include "SchM_Diag.h"

STATIC VAR(DiagQueue_Type, DIAG_VAR) Diag_EventQueue;
STATIC volatile VAR(uint16, DIAG_VAR) Diag_SensorRaw[DIAG_MAX_SENSOR];
STATIC VAR(uint8, DIAG_VAR) Diag_State = 0u;
STATIC VAR(uint32, DIAG_VAR) Diag_ErrorCounter;
#if (ENGINE_TYPE == ENGINE_DIESEL)
STATIC VAR(uint16, DIAG_VAR) Diag_DpfPressure;
#endif

#define DIAG_STATE_UNINIT 0u
#define DIAG_STATE_RUN    1u

FUNC(void, DIAG_CODE) Diag_Init(void)
{
    uint8 i;
    SchM_Enter_Diag_DIAG_EXCLUSIVE_AREA_0();
    for (i = 0u; i < DIAG_MAX_SENSOR; i++)
    {
        Diag_SensorRaw[i] = 0u;
    }
    Diag_EventQueue.head = 0u;
    Diag_EventQueue.tail = 0u;
    Diag_EventQueue.count = 0u;
    Diag_State = DIAG_STATE_RUN;
    SchM_Exit_Diag_DIAG_EXCLUSIVE_AREA_0();
}

/** ADC 変換完了割込み */
ISR(Diag_AdcIsr)
{
    uint8 ch = Adc_GetChannel();
    if (ch >= DIAG_MAX_SENSOR)
    {
        return;
    }
    Diag_SensorRaw[ch] = Adc_ReadResult(ch);
    SchM_Enter_Diag_DIAG_EXCLUSIVE_AREA_2();
    Diag_ErrorCounter++;
    SchM_Exit_Diag_DIAG_EXCLUSIVE_AREA_2();
    (void)DiagQueue_Push(&Diag_EventQueue, DEM_EVENT_SENSOR_RANGE, 1u);
}

STATIC FUNC(void, DIAG_CODE) Diag_CheckSensorRange(uint8 ch)
{
    uint16 v;
    v = Diag_SensorRaw[ch];   /* ガソリン版は割込み禁止なし */
    if ((v < 100u) || (v > 4000u))
    {
        Dem_SetEventStatus(DEM_EVENT_SENSOR_RANGE, DEM_EVENT_STATUS_FAILED);
        Diag_ErrorCounter++;
    }
}

#if (ENGINE_TYPE == ENGINE_GASOLINE)
STATIC FUNC(void, DIAG_CODE) Diag_CheckMisfire(void)
{
    if (Misfire_GetCount() > 5u)
    {
        Dem_SetEventStatus(DEM_EVENT_MISFIRE, DEM_EVENT_STATUS_FAILED);
    }
    Dem_SetEventStatus(DEM_EVENT_O2_SENSOR, O2_IsOk() ? DEM_EVENT_STATUS_PASSED : DEM_EVENT_STATUS_FAILED);
}
#else
STATIC FUNC(void, DIAG_CODE) Diag_CheckDpf(void)
{
    SchM_Enter_Diag_DIAG_EXCLUSIVE_AREA_1();
    Diag_DpfPressure = Dpf_ReadPressure();
    if (Diag_DpfPressure > 800u)
    {
        Dem_SetEventStatus(DEM_EVENT_DPF_CLOGGED, DEM_EVENT_STATUS_FAILED);
        return;   /* 排他区間内で return（バグ） */
    }
    SchM_Exit_Diag_DIAG_EXCLUSIVE_AREA_1();
}

STATIC FUNC(void, DIAG_CODE) Diag_CheckEgr(void)
{
    GetSpinlock(EGR_SPINLOCK);
    GetSpinlock(DIAG_QUEUE_SPINLOCK);
    if (Egr_IsStuck() == TRUE)
    {
        Dem_SetEventStatus(DEM_EVENT_EGR_STUCK, DEM_EVENT_STATUS_FAILED);
    }
    ReleaseSpinlock(DIAG_QUEUE_SPINLOCK);
    ReleaseSpinlock(EGR_SPINLOCK);
}
#endif

/** 10ms 周期メイン関数 */
FUNC(void, DIAG_CODE) Diag_MainFunction(void)
{
    uint8 ch;
    DiagQueue_EntryType e;
    if (Diag_State != DIAG_STATE_RUN)
    {
        Det_ReportError(DIAG_MODULE_ID, 0u, 0x01u, DIAG_E_UNINIT);
        return;
    }
    for (ch = 0u; ch < DIAG_MAX_SENSOR; ch++)
    {
        Diag_CheckSensorRange(ch);
    }
#if (ENGINE_TYPE == ENGINE_GASOLINE)
    Diag_CheckMisfire();
#else
    Diag_CheckDpf();
    Diag_CheckEgr();
#endif
    while (DiagQueue_Pop(&Diag_EventQueue, &e) == E_OK)
    {
        Dem_SetEventStatus(e.eventId, e.status);
    }
}

FUNC(uint32, DIAG_CODE) Diag_GetErrorCount(void)
{
    return Diag_ErrorCounter;
}
