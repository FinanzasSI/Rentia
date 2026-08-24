"""
Determinación de Regímenes Fiscales Preferentes (REFIPRES) — Arts. 176-178
LISR — y su interacción con las reglas de transparencia fiscal de
entidades y figuras jurídicas extranjeras (Arts. 4-A y 4-B LISR).

Orden de análisis que sigue este módulo (ver README para citas completas):

  Paso 1 — Sede de dirección efectiva (Art. 4-A). Si la entidad extranjera
  tiene su administración principal del negocio o sede de dirección
  efectiva en México, tributa como persona moral residente en México y
  este módulo NO aplica (se sale del análisis de REFIPRES/4-B).

  Paso 2 — Transparencia fiscal (Art. 4-B). Si la entidad/figura es
  fiscalmente transparente en su país de constitución y no cae en el
  supuesto del Paso 1, el contribuyente acumula directamente su
  proporción de la utilidad fiscal de la entidad (calculada conforme a
  Título II), EN EL EJERCICIO EN QUE SE GENERA, sin importar la tasa
  efectiva que haya pagado la entidad. En este caso NO se aplica el
  análisis de REFIPRES (la nota de varias fuentes especializadas indica
  que 4-B tiene prioridad sobre 176-178 cuando hay transparencia).

  Paso 3 — REFIPRES (Art. 176). Si la entidad NO es transparente (es una
  entidad "opaca" que sí es sujeto de impuesto en su jurisdicción), se
  analiza si sus ingresos están sujetos a un régimen fiscal preferente:
    (a) Prueba de tasa: ingresos no gravados en el extranjero, o gravados
        a una tasa efectiva menor al 75% de la tasa de ISR que se
        causaría en México sobre esos ingresos.
    (b) Excepción de actividad empresarial: no se consideran REFIPRES los
        ingresos obtenidos por una entidad extranjera que realice
        actividades empresariales, SALVO que sus ingresos pasivos
        representen más del 20% de la totalidad de sus ingresos, o que
        más del 50% de sus ingresos provengan de fuente de riqueza
        ubicada en México o sean deducciones autorizadas de partes
        relacionadas en México.

  Si el resultado es que SÍ hay REFIPRES, el ingreso gravable se
  determina conforme al Art. 177 (proporción de participación x utilidad
  fiscal de la entidad extranjera, calculada según reglas de Título II) y
  se acumula en el ejercicio en que se genera (con acreditamiento del
  impuesto extranjero pagado, en los mismos términos del Art. 5).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .models import EntidadExtranjera


@dataclass
class ResultadoTransparencia:
    residente_mexico_4a: bool
    transparente_4b: bool
    aplica_refipres: bool
    razon: str


def clasificar_entidad(entidad: EntidadExtranjera) -> ResultadoTransparencia:
    if entidad.tiene_sede_direccion_efectiva_en_mexico:
        return ResultadoTransparencia(
            residente_mexico_4a=True,
            transparente_4b=False,
            aplica_refipres=False,
            razon=(
                "Art. 4-A: la entidad tiene su administración principal o sede de "
                "dirección efectiva en México, por lo que tributa como persona moral "
                "residente en México (Títulos II-VI), no bajo el régimen de "
                "transparencia ni REFIPRES."
            ),
        )
    if entidad.es_transparente_fiscal:
        return ResultadoTransparencia(
            residente_mexico_4a=False,
            transparente_4b=True,
            aplica_refipres=False,
            razon=(
                "Art. 4-B: la entidad/figura es fiscalmente transparente en su país "
                "de constitución. El contribuyente acumula directamente su proporción "
                "de la utilidad fiscal en el ejercicio en que se genera, "
                "independientemente de la tasa que haya pagado la entidad. No se "
                "analiza bajo REFIPRES."
            ),
        )
    return ResultadoTransparencia(
        residente_mexico_4a=False,
        transparente_4b=False,
        aplica_refipres=True,
        razon=(
            "La entidad no es transparente ni tiene sede de dirección efectiva en "
            "México: es una entidad 'opaca' y corresponde analizar si sus ingresos "
            "están sujetos a REFIPRES (Art. 176)."
        ),
    )


@dataclass
class ResultadoPruebaTasa:
    tasa_efectiva_extranjera: float
    tasa_referencia_mexico: float
    umbral_75_por_ciento: float
    es_refipre_por_tasa: bool


def prueba_tasa_75(
    tasa_efectiva_extranjera: float,
    tasa_isr_mexico: float = 0.30,
) -> ResultadoPruebaTasa:
    """Art. 176, primer párrafo: se consideran REFIPRES los ingresos no
    gravados en el extranjero o gravados con un ISR inferior al 75% del
    ISR que se causaría y pagaría en México.
    """
    umbral = round(tasa_isr_mexico * 0.75, 4)
    return ResultadoPruebaTasa(
        tasa_efectiva_extranjera=tasa_efectiva_extranjera,
        tasa_referencia_mexico=tasa_isr_mexico,
        umbral_75_por_ciento=umbral,
        es_refipre_por_tasa=tasa_efectiva_extranjera < umbral,
    )


@dataclass
class ResultadoExcepcionEmpresarial:
    aplica_excepcion: bool
    porcentaje_ingresos_pasivos: float
    porcentaje_ingresos_fuente_mexicana: float
    razon: str


def evaluar_excepcion_actividad_empresarial(
    entidad: EntidadExtranjera,
    limite_ingresos_pasivos: float = 0.20,
    limite_ingresos_fuente_mexicana: float = 0.50,
) -> ResultadoExcepcionEmpresarial:
    """Art. 176, excepción de actividades empresariales: no se consideran
    ingresos REFIPRES los que deriven de actividades empresariales de la
    entidad extranjera, salvo que sus ingresos pasivos representen más del
    20% de sus ingresos totales, o que más del 50% de sus ingresos
    provengan de fuente de riqueza en México / sean deducciones
    autorizadas de partes relacionadas en México (en cuyo caso la
    excepción NO aplica y sí se analiza REFIPRES).
    """
    if entidad.ingresos_totales_entidad_mxn <= 0:
        return ResultadoExcepcionEmpresarial(
            aplica_excepcion=False,
            porcentaje_ingresos_pasivos=0.0,
            porcentaje_ingresos_fuente_mexicana=0.0,
            razon="Sin ingresos totales reportados para la entidad; no se puede evaluar la excepción.",
        )

    pct_pasivos = entidad.ingresos_pasivos_entidad_mxn / entidad.ingresos_totales_entidad_mxn
    pct_mx = entidad.ingresos_fuente_mexicana_entidad_mxn / entidad.ingresos_totales_entidad_mxn

    if pct_pasivos > limite_ingresos_pasivos:
        return ResultadoExcepcionEmpresarial(
            aplica_excepcion=False,
            porcentaje_ingresos_pasivos=pct_pasivos,
            porcentaje_ingresos_fuente_mexicana=pct_mx,
            razon=(
                f"Los ingresos pasivos ({pct_pasivos:.1%}) exceden el límite de "
                f"{limite_ingresos_pasivos:.0%} permitido para la excepción de actividad "
                "empresarial; la excepción NO aplica."
            ),
        )
    if pct_mx > limite_ingresos_fuente_mexicana:
        return ResultadoExcepcionEmpresarial(
            aplica_excepcion=False,
            porcentaje_ingresos_pasivos=pct_pasivos,
            porcentaje_ingresos_fuente_mexicana=pct_mx,
            razon=(
                f"Más del {limite_ingresos_fuente_mexicana:.0%} de los ingresos de la "
                f"entidad provienen de fuente de riqueza en México ({pct_mx:.1%}); la "
                "excepción de actividad empresarial NO aplica."
            ),
        )
    return ResultadoExcepcionEmpresarial(
        aplica_excepcion=True,
        porcentaje_ingresos_pasivos=pct_pasivos,
        porcentaje_ingresos_fuente_mexicana=pct_mx,
        razon=(
            f"Ingresos pasivos ({pct_pasivos:.1%}) dentro del límite de "
            f"{limite_ingresos_pasivos:.0%} y baja proporción de fuente mexicana "
            f"({pct_mx:.1%}): aplica la excepción de actividad empresarial, por lo que "
            "estos ingresos NO se consideran sujetos a REFIPRES."
        ),
    )


@dataclass
class ResultadoTransparente4B:
    ingreso_gravable_mxn: float
    impuesto_extranjero_acreditable_mxn: float
    explicacion: str


def calcular_ingreso_transparente_4b(
    entidad: EntidadExtranjera,
    tasa_isr_mexico: float = 0.30,
) -> ResultadoTransparente4B:
    """Art. 4-B: el contribuyente acumula, en el ejercicio en que se
    genera, su proporción de la utilidad fiscal de la entidad/figura
    transparente (calculada conforme a Título II), sin importar si hubo
    distribución efectiva ni la tasa que haya pagado la entidad. El
    impuesto pagado en el extranjero por la entidad es acreditable en la
    misma proporción, en los términos del Art. 5.
    """
    ingreso_gravable = round(entidad.utilidad_fiscal_mxn * entidad.porcentaje_participacion, 2)
    impuesto_proporcional = round(
        entidad.impuesto_pagado_extranjero_entidad_mxn * entidad.porcentaje_participacion, 2
    )
    isr_atribuible_mx = round(ingreso_gravable * tasa_isr_mexico, 2)
    impuesto_acreditable = min(impuesto_proporcional, isr_atribuible_mx)
    return ResultadoTransparente4B(
        ingreso_gravable_mxn=ingreso_gravable,
        impuesto_extranjero_acreditable_mxn=impuesto_acreditable,
        explicacion=(
            f"Art. 4-B: se acumula la utilidad fiscal de la entidad transparente "
            f"({entidad.utilidad_fiscal_mxn:,.2f} MXN) en proporción a la participación "
            f"({entidad.porcentaje_participacion:.1%}) = {ingreso_gravable:,.2f} MXN, "
            f"con acreditamiento proporcional del impuesto extranjero pagado, topado al "
            f"ISR mexicano atribuible ({impuesto_acreditable:,.2f} MXN)."
        ),
    )


@dataclass
class DeterminacionRefipre:
    entidad_nombre: str
    resultado_transparencia: ResultadoTransparencia
    prueba_tasa: Optional[ResultadoPruebaTasa] = None
    excepcion_empresarial: Optional[ResultadoExcepcionEmpresarial] = None
    es_refipre: bool = False
    ingreso_gravable_mxn: float = 0.0
    impuesto_extranjero_acreditable_mxn: float = 0.0
    explicacion: list = field(default_factory=list)


def determinar_refipre(
    entidad: EntidadExtranjera,
    tasa_isr_mexico: float = 0.30,
) -> DeterminacionRefipre:
    """Corre el análisis completo de 3 pasos descrito arriba y, si aplica
    REFIPRES, calcula el ingreso gravable proporcional (Art. 177,
    simplificado) y el impuesto extranjero acreditable proporcional
    (mismos términos que el Art. 5).
    """
    explicacion = []
    transparencia = clasificar_entidad(entidad)
    explicacion.append(transparencia.razon)

    if not transparencia.aplica_refipres:
        return DeterminacionRefipre(
            entidad_nombre=entidad.nombre,
            resultado_transparencia=transparencia,
            es_refipre=False,
            explicacion=explicacion,
        )

    excepcion = evaluar_excepcion_actividad_empresarial(entidad)
    explicacion.append(excepcion.razon)

    if excepcion.aplica_excepcion:
        return DeterminacionRefipre(
            entidad_nombre=entidad.nombre,
            resultado_transparencia=transparencia,
            excepcion_empresarial=excepcion,
            es_refipre=False,
            explicacion=explicacion,
        )

    tasa_efectiva = entidad.tasa_efectiva_extranjera
    if tasa_efectiva is None:
        utilidad = entidad.utilidad_fiscal_mxn
        tasa_efectiva = (
            entidad.impuesto_pagado_extranjero_entidad_mxn / utilidad if utilidad > 0 else 0.0
        )
        explicacion.append(
            f"Tasa efectiva extranjera no proporcionada; aproximada como impuesto pagado "
            f"/ utilidad fiscal = {tasa_efectiva:.2%}."
        )

    prueba = prueba_tasa_75(tasa_efectiva, tasa_isr_mexico)
    explicacion.append(
        (
            f"Tasa efectiva extranjera ({prueba.tasa_efectiva_extranjera:.2%}) "
            f"{'es menor' if prueba.es_refipre_por_tasa else 'NO es menor'} al 75% de la "
            f"tasa mexicana de referencia ({prueba.tasa_referencia_mexico:.0%}), es decir, "
            f"al umbral de {prueba.umbral_75_por_ciento:.2%}."
        )
    )

    if not prueba.es_refipre_por_tasa:
        return DeterminacionRefipre(
            entidad_nombre=entidad.nombre,
            resultado_transparencia=transparencia,
            excepcion_empresarial=excepcion,
            prueba_tasa=prueba,
            es_refipre=False,
            explicacion=explicacion,
        )

    ingreso_gravable = round(entidad.utilidad_fiscal_mxn * entidad.porcentaje_participacion, 2)
    impuesto_acreditable_proporcional = round(
        entidad.impuesto_pagado_extranjero_entidad_mxn * entidad.porcentaje_participacion, 2
    )
    isr_atribuible_mx = round(ingreso_gravable * tasa_isr_mexico, 2)
    impuesto_acreditable = min(impuesto_acreditable_proporcional, isr_atribuible_mx)

    explicacion.append(
        (
            f"SÍ aplica REFIPRES. Ingreso gravable = utilidad fiscal de la entidad "
            f"({entidad.utilidad_fiscal_mxn:,.2f} MXN) x % de participación "
            f"({entidad.porcentaje_participacion:.1%}) = {ingreso_gravable:,.2f} MXN. "
            f"Impuesto extranjero acreditable (Art. 177, en los términos del Art. 5, "
            f"topado al ISR mexicano atribuible) = {impuesto_acreditable:,.2f} MXN."
        )
    )

    return DeterminacionRefipre(
        entidad_nombre=entidad.nombre,
        resultado_transparencia=transparencia,
        excepcion_empresarial=excepcion,
        prueba_tasa=prueba,
        es_refipre=True,
        ingreso_gravable_mxn=ingreso_gravable,
        impuesto_extranjero_acreditable_mxn=impuesto_acreditable,
        explicacion=explicacion,
    )
