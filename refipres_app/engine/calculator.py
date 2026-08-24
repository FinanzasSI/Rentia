"""
Orquestador: junta ingresos de fuente extranjera directos + entidades
extranjeras (transparentes / REFIPRES) en un solo resultado por
contribuyente y ejercicio fiscal.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional

from .capital_gains import calcular_ganancia_capital
from .cap_ix_fisica import ResultadoCapIXOtrosIngresos
from .dividendos_cap_ix import ResultadoDividendosCapIX
from .foreign_income import acumular_ingresos_extranjeros, ResumenIngresosExtranjeros
from .inflation import ResultadoAjusteInflacion
from .models import Contribuyente, EntidadExtranjera, GananciaCapitalExtranjera, IngresoFuenteExtranjera
from .refipres import (
    calcular_ingreso_transparente_4b,
    clasificar_entidad,
    determinar_refipre,
)


@dataclass
class ResultadoEntidad:
    nombre: str
    via: str  # "4A_residente_mx" | "4B_transparente" | "refipre" | "no_refipre_opaca"
    ingreso_gravable_mxn: float
    impuesto_extranjero_acreditable_mxn: float
    detalle: object


@dataclass
class ResultadoGananciaCapitalItem:
    descripcion: str
    pais_fuente: str
    resultado: object  # ResultadoGananciaCapital


@dataclass
class ResultadoConsolidado:
    contribuyente: str
    ejercicio_fiscal: int
    ingresos_directos: ResumenIngresosExtranjeros
    entidades: list
    ganancias_capital: list
    ajuste_inflacion: Optional[ResultadoAjusteInflacion]
    total_ingreso_gravable_extranjero_mxn: float
    total_impuesto_extranjero_acreditable_mxn: float
    total_ganancia_capital_mxn: float
    cap_ix_otros_ingresos: list = field(default_factory=list)
    """Lista de `ResultadoCapIXOtrosIngresos` (uno por cuenta/inversión en
    moneda extranjera de una persona física) — ver cap_ix_fisica.py.
    Vacía para personas morales o cuando no aplica este capítulo."""
    dividendos_cap_ix: Optional[ResultadoDividendosCapIX] = None
    """Resultado de dividendos_cap_ix.py (Cap. VIII/Art. 140, dividendos
    de fuente extranjera + 10% adicional), si se proporcionó."""
    total_cap_ix_otros_ingresos_mxn: float = 0.0
    total_dividendos_cap_ix_mxn: float = 0.0
    total_impuesto_adicional_dividendos_mxn: float = 0.0


def calcular_todo(
    contribuyente: Contribuyente,
    ingresos_directos: Iterable[IngresoFuenteExtranjera],
    entidades: Iterable[EntidadExtranjera],
    ganancias_capital: Iterable[GananciaCapitalExtranjera] = (),
    ajuste_inflacion: Optional[ResultadoAjusteInflacion] = None,
    cap_ix_otros_ingresos: Iterable[ResultadoCapIXOtrosIngresos] = (),
    dividendos_cap_ix: Optional[ResultadoDividendosCapIX] = None,
) -> ResultadoConsolidado:
    """`cap_ix_otros_ingresos` y `dividendos_cap_ix` son resultados YA
    calculados (ver cap_ix_fisica.calcular_cap_ix_otros_ingresos y
    dividendos_cap_ix.calcular_dividendos_cap_ix) que este orquestador
    simplemente suma al ingreso gravable total — mantienen el criterio,
    usado en el caso que originó este módulo, de separar Cap. IX Otros
    ingresos / Cap. IX Dividendos / Cap. IV Enajenación de acciones en
    lugar de mezclarlos en un solo bloque de "ingresos directos"."""
    resumen_directos = acumular_ingresos_extranjeros(ingresos_directos)

    resultados_entidades: list[ResultadoEntidad] = []
    total_ingreso = resumen_directos.total_acumulable_mxn
    total_impuesto_acreditable = 0.0  # el de ingresos directos se calcula aparte, por bolsa (credit_art5)

    resultados_ganancia_capital = []
    total_ganancia_capital = 0.0
    for gc in ganancias_capital:
        r = calcular_ganancia_capital(
            ingreso_enajenacion_mxn=gc.ingreso_enajenacion_mxn,
            costo_adquisicion_mxn=gc.costo_adquisicion_mxn,
            inpc_enajenacion=gc.inpc_enajenacion,
            inpc_adquisicion=gc.inpc_adquisicion,
            gastos_venta_mxn=gc.gastos_venta_mxn,
        )
        resultados_ganancia_capital.append(
            ResultadoGananciaCapitalItem(descripcion=gc.descripcion, pais_fuente=gc.pais_fuente, resultado=r)
        )
        total_ganancia_capital += r.ganancia_gravable_mxn
        total_ingreso += r.ganancia_gravable_mxn

    for entidad in entidades:
        clasif = clasificar_entidad(entidad)

        if clasif.residente_mexico_4a:
            resultados_entidades.append(
                ResultadoEntidad(
                    nombre=entidad.nombre,
                    via="4A_residente_mx",
                    ingreso_gravable_mxn=0.0,
                    impuesto_extranjero_acreditable_mxn=0.0,
                    detalle=clasif,
                )
            )
            continue

        if clasif.transparente_4b:
            r4b = calcular_ingreso_transparente_4b(entidad, contribuyente.tasa_isr_aplicable)
            resultados_entidades.append(
                ResultadoEntidad(
                    nombre=entidad.nombre,
                    via="4B_transparente",
                    ingreso_gravable_mxn=r4b.ingreso_gravable_mxn,
                    impuesto_extranjero_acreditable_mxn=r4b.impuesto_extranjero_acreditable_mxn,
                    detalle=r4b,
                )
            )
            total_ingreso += r4b.ingreso_gravable_mxn
            total_impuesto_acreditable += r4b.impuesto_extranjero_acreditable_mxn
            continue

        determinacion = determinar_refipre(entidad, contribuyente.tasa_isr_aplicable)
        resultados_entidades.append(
            ResultadoEntidad(
                nombre=entidad.nombre,
                via="refipre" if determinacion.es_refipre else "no_refipre_opaca",
                ingreso_gravable_mxn=determinacion.ingreso_gravable_mxn,
                impuesto_extranjero_acreditable_mxn=determinacion.impuesto_extranjero_acreditable_mxn,
                detalle=determinacion,
            )
        )
        if determinacion.es_refipre:
            total_ingreso += determinacion.ingreso_gravable_mxn
            total_impuesto_acreditable += determinacion.impuesto_extranjero_acreditable_mxn

    cap_ix_otros_ingresos = list(cap_ix_otros_ingresos)
    total_cap_ix_otros = round(
        sum(r.total_otros_ingresos_cap_ix_mxn for r in cap_ix_otros_ingresos), 2
    )
    total_ingreso += total_cap_ix_otros

    total_dividendos_cap_ix = 0.0
    total_impuesto_adicional_dividendos = 0.0
    if dividendos_cap_ix is not None:
        total_dividendos_cap_ix = dividendos_cap_ix.total_dividendos_mxn
        total_impuesto_adicional_dividendos = dividendos_cap_ix.impuesto_adicional_10_mxn
        total_ingreso += total_dividendos_cap_ix

    return ResultadoConsolidado(
        contribuyente=contribuyente.nombre,
        ejercicio_fiscal=contribuyente.ejercicio_fiscal,
        ingresos_directos=resumen_directos,
        entidades=resultados_entidades,
        ganancias_capital=resultados_ganancia_capital,
        ajuste_inflacion=ajuste_inflacion,
        total_ingreso_gravable_extranjero_mxn=round(total_ingreso, 2),
        total_impuesto_extranjero_acreditable_mxn=round(total_impuesto_acreditable, 2),
        total_ganancia_capital_mxn=round(total_ganancia_capital, 2),
        cap_ix_otros_ingresos=cap_ix_otros_ingresos,
        dividendos_cap_ix=dividendos_cap_ix,
        total_cap_ix_otros_ingresos_mxn=total_cap_ix_otros,
        total_dividendos_cap_ix_mxn=total_dividendos_cap_ix,
        total_impuesto_adicional_dividendos_mxn=total_impuesto_adicional_dividendos,
    )
