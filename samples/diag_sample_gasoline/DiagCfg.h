#ifndef DIAGCFG_H
#define DIAGCFG_H
#define ENGINE_GASOLINE 1u
#define ENGINE_DIESEL   2u
#ifndef ENGINE_TYPE
#define ENGINE_TYPE ENGINE_GASOLINE
#endif
#define DIAG_DTC_QUEUE_SIZE 16u
#define DIAG_MAX_SENSOR     6u
#define DEM_EVENT_MISFIRE        10u
#define DEM_EVENT_O2_SENSOR      11u
#define DEM_EVENT_DPF_CLOGGED    20u
#define DEM_EVENT_EGR_STUCK      21u
#define DEM_EVENT_SENSOR_RANGE   30u
#define DIAG_MODULE_ID 0x80u
#define DIAG_E_PARAM_POINTER 0x01u
#define DIAG_E_UNINIT        0x02u
#endif
