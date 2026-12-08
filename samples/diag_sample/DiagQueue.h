#ifndef DIAGQUEUE_H
#define DIAGQUEUE_H
#include "Std_Types.h"
#include "DiagCfg.h"
typedef struct {
    uint16 eventId;
    uint8  status;
} DiagQueue_EntryType;

typedef struct {
    DiagQueue_EntryType buf[DIAG_DTC_QUEUE_SIZE];
    uint8 head;
    uint8 tail;
    uint8 count;
} DiagQueue_Type;

extern FUNC(Std_ReturnType, DIAG_CODE) DiagQueue_Push(P2VAR(DiagQueue_Type, AUTOMATIC, DIAG_VAR) q, uint16 eventId, uint8 status);
extern FUNC(Std_ReturnType, DIAG_CODE) DiagQueue_Pop(P2VAR(DiagQueue_Type, AUTOMATIC, DIAG_VAR) q, P2VAR(DiagQueue_EntryType, AUTOMATIC, DIAG_VAR) out);
#endif
