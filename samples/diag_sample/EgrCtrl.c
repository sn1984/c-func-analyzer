#include "Std_Types.h"
#include "Os.h"
STATIC VAR(uint8, EGR_VAR) Egr_Position;

FUNC(void, EGR_CODE) Egr_Update(uint8 pos)
{
    GetSpinlock(DIAG_QUEUE_SPINLOCK);
    GetSpinlock(EGR_SPINLOCK);     /* Diag_CheckEgr と逆順 → デッドロック候補 */
    Egr_Position = pos;
    ReleaseSpinlock(EGR_SPINLOCK);
    ReleaseSpinlock(DIAG_QUEUE_SPINLOCK);
}

FUNC(boolean, EGR_CODE) Egr_IsStuck(void)
{
    return (Egr_Position == 0xFFu) ? TRUE : FALSE;
}
