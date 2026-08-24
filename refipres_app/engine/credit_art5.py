"""
Acreditamiento del ISR pagado en el extranjero — Artículo 5 LISR.

Reglas clave implementadas (simplificadas para fines de cálculo, ver
disclaimer en README):

  1. El acreditamiento directo del impuesto pagado en el extranjero sobre
     un ingreso NO puede exceder el ISR mexicano que corresponda a ese
     mismo ingreso ("límite por bolsa" — en la práctica el Art. 5 exige un
     cálculo por cada tipo de ingreso / país, no un acreditamiento global
     sin tope). Aquí se modela como un límite por cada "bolsa" de ingreso
     que el usuario defina (por tipo de ingreso, por país, o combinado).

  2. Adicionalmente existe un límite global: la suma de acreditamientos no
     puede exceder el ISR mexicano total correspondiente a la totalidad de
     los ingresos de fuente extranjera del ejercicio.

  3. Acreditamiento indirecto (dividendos de sociedades extranjeras a
     personas morales residentes en México, o a personas físicas a través
     de ciertas estructuras): permite acreditar el ISR corporativo pagado
     por la sociedad extranjera que reparte el dividendo, en proporción a
     la participación accionaria, SIEMPRE que se cumpla el porcentaje
     mínimo de tenencia accionaria y el periodo de tenencia que exige la
     ley. Se modela con un parámetro configurable de umbral mínimo (por
     default 10%, que es la referencia usual en estos regímenes) — debe
     confirmarse contra el texto vigente para el caso concreto.

No se modela aquí la limitante adicional que aplica cuando el
acreditamiento indirecto proviene de varios niveles corporativos
(sub-subsidiarias), ni las reglas de conversión cambiaria específicas del
Art. 5 (se asume que los montos ya vienen convertidos a MXN al tipo de
cambio aplicable).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class ResultadoAcreditamiento:
    isr_mexicano_atribuible_ingreso: float
    impuesto_extranjero_pagado: float
    monto_acreditable: float
    excedente_no_acreditable: float
    limitado_por_tope: bool


def calcular_acreditamiento_directo(
    ingreso_mxn: float,
    impuesto_extranjero_pagado_mxn: float,
    tasa_isr_mexico: float,
) -> ResultadoAcreditamiento:
    """Límite por "bolsa": el acreditamiento de un ingreso específico no
    puede exceder el ISR mexicano que correspondería a ese ingreso, es
    decir, ingreso_mxn * tasa_isr_mexico.
    """
    isr_atribuible = round(ingreso_mxn * tasa_isr_mexico, 2)
    acreditable = min(impuesto_extranjero_pagado_mxn, isr_atribuible)
    excedente = max(0.0, round(impuesto_extranjero_pagado_mxn - acreditable, 2))
    return ResultadoAcreditamiento(
        isr_mexicano_atribuible_ingreso=isr_atribuible,
        impuesto_extranjero_pagado=round(impuesto_extranjero_pagado_mxn, 2),
        monto_acreditable=round(acreditable, 2),
        excedente_no_acreditable=excedente,
        limitado_por_tope=impuesto_extranjero_pagado_mxn > isr_atribuible,
    )


@dataclass
class ResultadoAcreditamientoIndirecto:
    cumple_requisito_tenencia: bool
    isr_corporativo_extranjero_proporcional: float
    monto_acreditable: float
    motivo_rechazo: Optional[str] = None


def calcular_acreditamiento_indirecto(
    dividendo_percibido_mxn: float,
    utilidad_fiscal_sociedad_extranjera_mxn: float,
    isr_pagado_sociedad_extranjera_mxn: float,
    porcentaje_tenencia_accionaria: float,
    tasa_isr_mexico: float,
    umbral_minimo_tenencia: float = 0.10,
) -> ResultadoAcreditamientoIndirecto:
    """Acreditamiento indirecto simplificado: se prorratea el ISR pagado
    por la sociedad extranjera en la proporción que el dividendo percibido
    representa de su utilidad fiscal, y se aplica el mismo tope del
    Art. 5 (no exceder el ISR mexicano atribuible).

    Requiere verificar el porcentaje mínimo de tenencia accionaria
    (parametrizable; confirmar el porcentaje y periodo exigidos por la
    ley para el caso concreto, incluida la tenencia mínima de 6 meses que
    suele exigirse en este tipo de reglas).
    """
    if porcentaje_tenencia_accionaria < umbral_minimo_tenencia:
        return ResultadoAcreditamientoIndirecto(
            cumple_requisito_tenencia=False,
            isr_corporativo_extranjero_proporcional=0.0,
            monto_acreditable=0.0,
            motivo_rechazo=(
                f"Tenencia accionaria ({porcentaje_tenencia_accionaria:.1%}) es menor al "
                f"umbral mínimo configurado ({umbral_minimo_tenencia:.1%})."
            ),
        )

    if utilidad_fiscal_sociedad_extranjera_mxn <= 0:
        return ResultadoAcreditamientoIndirecto(
            cumple_requisito_tenencia=True,
            isr_corporativo_extranjero_proporcional=0.0,
            monto_acreditable=0.0,
            motivo_rechazo="La sociedad extranjera no tiene utilidad fiscal positiva en el periodo.",
        )

    proporcion = dividendo_percibido_mxn / utilidad_fiscal_sociedad_extranjera_mxn
    isr_proporcional = round(isr_pagado_sociedad_extranjera_mxn * proporcion, 2)
    isr_atribuible_mexico = round(dividendo_percibido_mxn * tasa_isr_mexico, 2)
    acreditable = min(isr_proporcional, isr_atribuible_mexico)

    return ResultadoAcreditamientoIndirecto(
        cumple_requisito_tenencia=True,
        isr_corporativo_extranjero_proporcional=isr_proporcional,
        monto_acreditable=round(acreditable, 2),
    )


def calcular_limite_global(
    isr_mexicano_total_del_ejercicio: float,
    total_ingresos_gravables_mxn: float,
    total_ingresos_fuente_extranjera_mxn: float,
    suma_acreditamientos_por_bolsa: float,
) -> float:
    """Tope global adicional: la suma de todos los acreditamientos no
    puede exceder el ISR mexicano que, en proporción, corresponde a los
    ingresos de fuente extranjera dentro del ISR total del ejercicio.
    """
    if total_ingresos_gravables_mxn <= 0:
        return 0.0
    isr_atribuible_extranjero = round(
        isr_mexicano_total_del_ejercicio
        * (total_ingresos_fuente_extranjera_mxn / total_ingresos_gravables_mxn),
        2,
    )
    return round(min(suma_acreditamientos_por_bolsa, isr_atribuible_extranjero), 2)
