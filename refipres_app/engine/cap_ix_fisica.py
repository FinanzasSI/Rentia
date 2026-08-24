"""
Cap. IX (Título IV LISR, "De los demás ingresos") para personas físicas
con inversiones/cuentas denominadas en moneda extranjera — intereses,
resultado cambiario y ajuste anual por inflación, bajo la opción
simplificada que suele referenciarse como Art. 221 o Art. 239 del RLISR
(el número exacto de artículo es uno de los puntos abiertos del caso que
originó este módulo — ver README y `Lori_Cambios_Dudas_Recomendaciones`;
CONFIRMAR el fundamento correcto antes de usar esto en una declaración
real).

POR QUÉ ESTO NO ES `inflation.py`:
`inflation.py` modela el Ajuste Anual por Inflación de los Arts. 44-46
LISR, que aplica únicamente a personas morales (Título II) sobre créditos
y deudas en general. Lo que se modela aquí es distinto: es el tratamiento
que, en la práctica de algunos despachos, se da al saldo en moneda
extranjera de una persona física (cuentas bancarias/de inversión en el
extranjero) dentro del Cap. IX, separando su rendimiento en dos
componentes:
  1. Un "resultado cambiario": la variación en pesos de un mismo saldo en
     dólares, atribuible pura y exclusivamente al movimiento del tipo de
     cambio entre el cierre del ejercicio anterior y el cierre del
     ejercicio actual.
  2. Un "ajuste anual por inflación": aplicando, por analogía con el
     mecanismo de los Arts. 44-46, el factor de ajuste anual (INPC
     diciembre actual / INPC diciembre anterior − 1) sobre el saldo
     promedio mensual, ya expresado en pesos.

MÉTODO IMPLEMENTADO (simplificado, saldo promedio mensual):
  saldo_promedio_usd = promedio de los saldos en USD al último día de
    cada uno de los meses del ejercicio (12 valores).
  resultado_cambiario_mxn = saldo_promedio_usd x (TC_cierre_actual -
    TC_cierre_anterior)
  ajuste_inflacion_mxn = (saldo_promedio_usd x TC_cierre_anterior) x
    factor_ajuste_anual_inpc

Esta es una aproximación razonable y documentada, NO una réplica
garantizada de la fórmula exacta que use un despacho o el SAT — por eso
cada resultado incluye una `explicacion` detallada y una `advertencia`
recordando confirmar el fundamento legal exacto (Art. 221 vs. 239 RLISR)
para el caso concreto antes de usarlo en una declaración real.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .inflation import factor_ajuste_anual, saldo_promedio


ADVERTENCIA_FUNDAMENTO_LEGAL = (
    "Este cálculo usa una opción simplificada (saldo promedio mensual) por "
    "analogía con el Art. 44 LISR, aplicada aquí a una persona física bajo "
    "el Cap. IX del Título IV. Confirmar el fundamento legal exacto (se ha "
    "visto citado tanto el Art. 221 como el Art. 239 del RLISR en distintos "
    "papeles de trabajo) antes de usar este resultado en una declaración "
    "real."
)


@dataclass
class ResultadoCapIXOtrosIngresos:
    saldo_promedio_usd: float
    tipo_cambio_cierre_actual: float
    tipo_cambio_cierre_anterior: float
    resultado_cambiario_mxn: float
    factor_ajuste_anual: float
    ajuste_inflacion_mxn: float
    interes_mxn: float
    total_otros_ingresos_cap_ix_mxn: float
    explicacion: str
    advertencia: str = ADVERTENCIA_FUNDAMENTO_LEGAL


def calcular_cap_ix_otros_ingresos(
    saldos_mensuales_usd: Sequence[float],
    tipo_cambio_cierre_actual: float,
    tipo_cambio_cierre_anterior: float,
    inpc_diciembre_ejercicio: float,
    inpc_diciembre_ejercicio_anterior: float,
    interes_moneda_extranjera: float = 0.0,
    tipo_cambio_interes: float | None = None,
) -> ResultadoCapIXOtrosIngresos:
    """Determina el "Cap. IX Otros ingresos" (interés + resultado
    cambiario + ajuste anual por inflación) de una cuenta/inversión en
    moneda extranjera de una persona física, bajo la opción simplificada
    descrita arriba.

    `saldos_mensuales_usd`: saldo en USD al último día de cada uno de los
    12 meses del ejercicio (orden irrelevante, deben ser 12 valores para
    un ejercicio completo, o los meses efectivamente activos si la cuenta
    se abrió/cerró durante el año).
    `interes_moneda_extranjera`: interés devengado en el ejercicio, en la
    moneda de la cuenta (ya se captura aparte porque normalmente proviene
    directo del estado de cuenta/1099-INT, no del saldo promedio).
    `tipo_cambio_interes`: tipo de cambio a aplicar al interés; si se omite
    se usa `tipo_cambio_cierre_actual` como aproximación.
    """
    saldo_prom = saldo_promedio(saldos_mensuales_usd)
    resultado_cambiario = round(
        saldo_prom * (tipo_cambio_cierre_actual - tipo_cambio_cierre_anterior), 2
    )
    factor = factor_ajuste_anual(inpc_diciembre_ejercicio, inpc_diciembre_ejercicio_anterior)
    ajuste_inflacion = round(saldo_prom * tipo_cambio_cierre_anterior * factor, 2)

    tc_interes = tipo_cambio_interes if tipo_cambio_interes is not None else tipo_cambio_cierre_actual
    interes_mxn = round(interes_moneda_extranjera * tc_interes, 2)

    total = round(interes_mxn + resultado_cambiario + ajuste_inflacion, 2)

    explicacion = (
        f"Saldo promedio mensual = {saldo_prom:,.2f} USD. "
        f"Resultado cambiario = {saldo_prom:,.2f} USD x ({tipo_cambio_cierre_actual} - "
        f"{tipo_cambio_cierre_anterior}) = {resultado_cambiario:,.2f} MXN. "
        f"Factor de ajuste anual = ({inpc_diciembre_ejercicio} / {inpc_diciembre_ejercicio_anterior}) - 1 "
        f"= {factor:.6f}. Ajuste por inflación = ({saldo_prom:,.2f} USD x {tipo_cambio_cierre_anterior}) x "
        f"{factor:.6f} = {ajuste_inflacion:,.2f} MXN. "
        f"Interés = {interes_moneda_extranjera:,.2f} x {tc_interes} = {interes_mxn:,.2f} MXN. "
        f"Total Cap. IX Otros ingresos = {interes_mxn:,.2f} + {resultado_cambiario:,.2f} + "
        f"{ajuste_inflacion:,.2f} = {total:,.2f} MXN."
    )

    return ResultadoCapIXOtrosIngresos(
        saldo_promedio_usd=saldo_prom,
        tipo_cambio_cierre_actual=tipo_cambio_cierre_actual,
        tipo_cambio_cierre_anterior=tipo_cambio_cierre_anterior,
        resultado_cambiario_mxn=resultado_cambiario,
        factor_ajuste_anual=factor,
        ajuste_inflacion_mxn=ajuste_inflacion,
        interes_mxn=interes_mxn,
        total_otros_ingresos_cap_ix_mxn=total,
        explicacion=explicacion,
    )
