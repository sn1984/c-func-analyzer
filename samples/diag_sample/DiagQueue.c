/* DTC イベント用リングバッファ */
#include "DiagQueue.h"
#include "Os.h"

/**
 * キューにイベントを投入する（ISRからも呼ばれる）
 */
FUNC(Std_ReturnType, DIAG_CODE) DiagQueue_Push(P2VAR(DiagQueue_Type, AUTOMATIC, DIAG_VAR) q, uint16 eventId, uint8 status)
{
    Std_ReturnType ret = E_NOT_OK;
    if (q == NULL_PTR)
    {
        Det_ReportError(DIAG_MODULE_ID, 0u, 0x10u, DIAG_E_PARAM_POINTER);
        return E_NOT_OK;
    }
    GetSpinlock(DIAG_QUEUE_SPINLOCK);
    if (q->count < DIAG_DTC_QUEUE_SIZE)
    {
        q->buf[q->head].eventId = eventId;
        q->buf[q->head].status = status;
        q->head = (uint8)((q->head + 1u) % DIAG_DTC_QUEUE_SIZE);
        q->count++;
        ret = E_OK;
    }
    ReleaseSpinlock(DIAG_QUEUE_SPINLOCK);
    return ret;
}

/** キューから取り出す */
FUNC(Std_ReturnType, DIAG_CODE) DiagQueue_Pop(P2VAR(DiagQueue_Type, AUTOMATIC, DIAG_VAR) q, P2VAR(DiagQueue_EntryType, AUTOMATIC, DIAG_VAR) out)
{
    if ((q == NULL_PTR) || (out == NULL_PTR))
    {
        return E_NOT_OK;
    }
    GetSpinlock(DIAG_QUEUE_SPINLOCK);
    if (q->count == 0u)
    {
        ReleaseSpinlock(DIAG_QUEUE_SPINLOCK);
        return E_NOT_OK;
    }
    *out = q->buf[q->tail];
    q->tail = (uint8)((q->tail + 1u) % DIAG_DTC_QUEUE_SIZE);
    q->count--;
    ReleaseSpinlock(DIAG_QUEUE_SPINLOCK);
    return E_OK;
}

FUNC(uint8, DIAG_CODE) DiagQueue_GetCount(P2CONST(DiagQueue_Type, AUTOMATIC, DIAG_VAR) q)
{
    return q->count;   /* 排他なし・NULLチェックなし */
}
