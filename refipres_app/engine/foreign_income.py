"""
Acumulación de ingresos de fuente extranjera obtenidos directamente
(sin entidad extranjera intermedia), para personas físicas y morales.

Referencia: Título IV LISR (personas físicas, según el capítulo que
corresponda al tipo de ingreso) y Título II LISR (personas morales,
Art. 1 fracción I y Art. 16, que obligan a acumular la totalidad de sus
ingresos, incluidos los de fuente extranjera). El acreditamiento del
impuesto pagado en el extranjero se calcula aparte (ver credit_art5.py).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Iterable

from .models import IngresoFuenteExtranjera, TipoIngreso


@dataclass
class ResumenIngresosExtranjeros:
    total_acumulable_mxn: float
    total_impuesto_extranjero_mxn: float
    por_tipo_ingreso: dict
    por_pais: dict
    detalle: list


def acumular_ingresos_extranjeros(
    ingresos: Iterable[IngresoFuenteExtranjera],
) -> ResumenIngresosExtranjeros:
    """Suma los ingresos de fuente extranjera capturados y los agrupa por
    tipo de ingreso y por país, que es como después se organiza el
    acreditamiento del Art. 5 (por "bolsa" de ingreso/país).
    """
    total = 0.0
    total_imp = 0.0
    por_tipo: dict[str, float] = defaultdict(float)
    por_pais: dict[str, float] = defaultdict(float)
    detalle = []

    for ing in ingresos:
        monto = ing.monto_mxn
        imp = ing.impuesto_pagado_extranjero_mxn
        total += monto
        total_imp += imp
        por_tipo[ing.tipo_ingreso.value] += monto
        por_pais[ing.pais_fuente] += monto
        detalle.append(
            {
                "pais_fuente": ing.pais_fuente,
                "tipo_ingreso": ing.tipo_ingreso.value,
                "monto_mxn": monto,
                "impuesto_extranjero_mxn": imp,
                "descripcion": ing.descripcion,
            }
        )

    return ResumenIngresosExtranjeros(
        total_acumulable_mxn=round(total, 2),
        total_impuesto_extranjero_mxn=round(total_imp, 2),
        por_tipo_ingreso=dict(por_tipo),
        por_pais=dict(por_pais),
        detalle=detalle,
    )
