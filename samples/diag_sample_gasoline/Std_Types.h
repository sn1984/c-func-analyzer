#ifndef STD_TYPES_H
#define STD_TYPES_H
typedef unsigned char uint8;
typedef unsigned short uint16;
typedef unsigned long uint32;
typedef uint8 Std_ReturnType;
typedef uint8 boolean;
#define E_OK      ((Std_ReturnType)0u)
#define E_NOT_OK  ((Std_ReturnType)1u)
#define TRUE  1u
#define FALSE 0u
#define NULL_PTR ((void *)0)
#define FUNC(rettype, memclass) rettype
#define P2VAR(ptrtype, memclass, ptrclass) ptrtype *
#define P2CONST(ptrtype, memclass, ptrclass) const ptrtype *
#define VAR(type, memclass) type
#define STATIC static
#endif
