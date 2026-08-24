"""
Ganancias de capital por enajenación de bienes en el extranjero (acciones,
títulos valor, inmuebles, etc.) — Título IV Cap. IV LISR (personas
físicas) / reglas de Título II (personas morales) para la determinación
de la utilidad en enajenación de activos.

Mecánica implementada (simplificada, ver README):
  ganancia gravable = ingreso por enajenación
                       - costo comprobado de adquisición ACTUALIZADO por
                         el factor de actualización (Art. 6 / Art. 124)
                       - gastos de la operación (notariales, comisiones, etc.)

IMPORTANTE: para acciones de emisoras MEXICANAS, el Art. 124 exige
ajustes adicionales al costo por CUFIN, pérdidas fiscales de la emisora
durante el periodo de tenencia, y otras partidas — mecanismo que NO
aplica a acciones de emisoras extranjeras (CUFIN es un concepto
corporativo mexicano) y por tanto no se modela aquí. Para bienes
distintos a acciones (inmuebles, etc.) pueden aplicar reglas adicionales
de actualización de mejoras/construcciones no cubiertas por este cálculo
simplificado.
"""

from __future__ import annotations

from dataclasses import dataclass

from .inflation import factor_actualizacion


@dataclass
class ResultadoGananciaCapital:
    factor_actualizacion: float
    costo_adquisicion_actualizado_mxn: float
    ingreso_enajenacion_mxn: float
    gastos_venta_mxn: float
    ganancia_gravable_mxn: float
    explicacion: str


def calcular_ganancia_capital(
    ingreso_enajenacion_mxn: float,
    costo_adquisicion_mxn: float,
    inpc_enajenacion: float,
    inpc_adquisicion: float,
    gastos_venta_mxn: float = 0.0,
) -> ResultadoGananciaCapital:
    factor = factor_actualizacion(inpc_enajenacion, inpc_adquisicion)
    costo_actualizado = round(costo_adquisicion_mxn * factor, 2)
    ganancia = round(ingreso_enajenacion_mxn - costo_actualizado - gastos_venta_mxn, 2)

    explicacion = (
        f"Factor de actualización = INPC enajenación ({inpc_enajenacion}) / INPC adquisición "
        f"({inpc_adquisicion}) = {factor}. Costo actualizado = {costo_adquisicion_mxn:,.2f} MXN x "
        f"{factor} = {costo_actualizado:,.2f} MXN. Ganancia gravable = ingreso de enajenación "
        f"({ingreso_enajenacion_mxn:,.2f} MXN) - costo actualizado ({costo_actualizado:,.2f} MXN) - "
        f"gastos de la operación ({gastos_venta_mxn:,.2f} MXN) = {ganancia:,.2f} MXN."
    )

    return ResultadoGananciaCapital(
        factor_actualizacion=factor,
        costo_adquisicion_actualizado_mxn=costo_actualizado,
        ingreso_enajenacion_mxn=round(ingreso_enajenacion_mxn, 2),
        gastos_venta_mxn=round(gastos_venta_mxn, 2),
        ganancia_gravable_mxn=ganancia,
        explicacion=explicacion,
    )
