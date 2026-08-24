"""
Modelos de datos del motor de cálculo.

Estos modelos representan la información mínima necesaria para determinar:
  1) Ingresos de fuente extranjera acumulables (personas físicas y morales).
  2) El acreditamiento del ISR pagado en el extranjero (Art. 5 LISR).
  3) Si una inversión en el extranjero cae en el régimen de REFIPRES
     (Arts. 176-178 LISR) o debe tratarse como entidad/figura transparente
     (Arts. 4-A y 4-B LISR).

IMPORTANTE: estos modelos son una simplificación con fines de cálculo y
organización. No sustituyen el análisis de un especialista fiscal para
casos reales, sobre todo en la calificación de "actividad empresarial",
la prueba de sustancia económica, y la determinación de participación
efectiva en fracciones I-VI del artículo 177.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class TipoContribuyente(str, Enum):
    PERSONA_FISICA = "persona_fisica"
    PERSONA_MORAL = "persona_moral"


class TipoIngreso(str, Enum):
    """Clasificación de ingresos relevante para Art. 176 LISR (REFIPRES).

    La lista de "ingresos pasivos" conforme al artículo 176, segundo
    párrafo, incluye: intereses; dividendos; regalías; ganancias en la
    enajenación de acciones, títulos valor o bienes intangibles; ganancias
    en operaciones financieras derivadas; comisiones y mediaciones;
    ingresos por servicios prestados fuera del país en que resida o se
    ubique el establecimiento del contribuyente; y arrendamiento. Todo lo
    demás (ventas/servicios ordinarios con sustancia operativa) se
    considera, para estos efectos, ingreso "activo"/empresarial.
    """

    INTERESES = "intereses"
    DIVIDENDOS = "dividendos"
    REGALIAS = "regalias"
    GANANCIA_CAPITAL = "ganancia_capital"           # enajenación de acciones/títulos/bienes intangibles
    OPERACIONES_FINANCIERAS_DERIVADAS = "derivados"
    COMISIONES_MEDIACION = "comisiones_mediacion"
    SERVICIOS_FUERA_PAIS = "servicios_fuera_pais"
    ARRENDAMIENTO = "arrendamiento"
    ACTIVIDAD_EMPRESARIAL = "actividad_empresarial"  # ingreso "activo"
    OTRO = "otro"


PASSIVE_INCOME_TYPES = {
    TipoIngreso.INTERESES,
    TipoIngreso.DIVIDENDOS,
    TipoIngreso.REGALIAS,
    TipoIngreso.GANANCIA_CAPITAL,
    TipoIngreso.OPERACIONES_FINANCIERAS_DERIVADAS,
    TipoIngreso.COMISIONES_MEDIACION,
    TipoIngreso.SERVICIOS_FUERA_PAIS,
    TipoIngreso.ARRENDAMIENTO,
}


@dataclass
class Contribuyente:
    id: Optional[int]
    nombre: str
    rfc: str
    tipo: TipoContribuyente
    ejercicio_fiscal: int
    tasa_isr_aplicable: float = 0.30
    """Tasa de ISR de referencia en México para efectos de la prueba del
    75% (Art. 176). Para personas morales normalmente 30%. Para personas
    físicas depende de la tarifa progresiva del Art. 152 y en rigor
    debería aproximarse con la tasa marginal esperada del contribuyente;
    se deja como parámetro configurable."""


@dataclass
class IngresoFuenteExtranjera:
    """Un ingreso obtenido directamente del extranjero (no a través de una
    entidad/figura extranjera intermedia) — Título IV (PF) o Título II (PM),
    sujeto a acumulación y, en su caso, acreditamiento bajo el Art. 5."""

    id: Optional[int]
    contribuyente_id: int
    pais_fuente: str
    tipo_ingreso: TipoIngreso
    monto_moneda_extranjera: float
    moneda: str
    tipo_cambio_dof: float
    impuesto_pagado_extranjero_moneda_extranjera: float = 0.0
    descripcion: str = ""

    @property
    def monto_mxn(self) -> float:
        return round(self.monto_moneda_extranjera * self.tipo_cambio_dof, 2)

    @property
    def impuesto_pagado_extranjero_mxn(self) -> float:
        return round(self.impuesto_pagado_extranjero_moneda_extranjera * self.tipo_cambio_dof, 2)


@dataclass
class EntidadExtranjera:
    """Una entidad o figura jurídica extranjera en la que el contribuyente
    participa, relevante para el análisis de transparencia fiscal
    (Arts. 4-A/4-B) y REFIPRES (Arts. 176-178)."""

    id: Optional[int]
    contribuyente_id: int
    nombre: str
    pais_residencia: str
    es_transparente_fiscal: bool
    """True si, conforme a la legislación del país donde esté constituida,
    es una figura fiscalmente transparente (Art. 4-B) — sus ingresos se
    consideran obtenidos directamente por el contribuyente, en cualquier
    proporción, independientemente de la tasa que paguen."""
    tiene_sede_direccion_efectiva_en_mexico: bool = False
    """Art. 4-A: si la administración principal del negocio o la sede de
    dirección efectiva está en México, la entidad tributa como persona
    moral residente en México (Títulos II-VI) y deja de analizarse bajo
    4-B/REFIPRES."""
    porcentaje_participacion: float = 0.0  # 0-1
    ingresos_totales_entidad_mxn: float = 0.0
    ingresos_pasivos_entidad_mxn: float = 0.0
    deducciones_autorizadas_entidad_mxn: float = 0.0
    ingresos_fuente_mexicana_entidad_mxn: float = 0.0
    impuesto_pagado_extranjero_entidad_mxn: float = 0.0
    tasa_efectiva_extranjera: Optional[float] = None
    """Tasa efectiva de ISR (o equivalente) pagada por la entidad en el
    extranjero sobre su utilidad, expresada como fracción (0-1). Si no se
    proporciona, se puede aproximar como impuesto_pagado / utilidad_fiscal."""

    @property
    def utilidad_fiscal_mxn(self) -> float:
        return round(
            self.ingresos_totales_entidad_mxn - self.deducciones_autorizadas_entidad_mxn, 2
        )


@dataclass
class GastoEntidadExtranjera:
    """Un gasto/deducción itemizado de una entidad extranjera (Art. 4-B,
    último párrafo: los gastos e inversiones de la entidad se deducen en
    la misma proporción en que se acumularon sus ingresos; y para
    REFIPRES, Art. 177: la utilidad fiscal se calcula conforme a Título II,
    que reconoce deducciones autorizadas). La suma de estos gastos
    alimenta `EntidadExtranjera.deducciones_autorizadas_entidad_mxn`."""

    id: Optional[int]
    entidad_id: int
    categoria: str  # p.ej. "Sueldos y salarios", "Renta", "Honorarios", "Depreciación", "Intereses pagados"
    monto_mxn: float
    descripcion: str = ""


@dataclass
class GananciaCapitalExtranjera:
    """Ganancia (o pérdida) por enajenación de un bien en el extranjero
    (típicamente acciones/títulos valor) — ver capital_gains.py para la
    mecánica de cálculo (costo actualizado por INPC)."""

    id: Optional[int]
    contribuyente_id: int
    pais_fuente: str
    descripcion: str
    costo_adquisicion_moneda_extranjera: float
    ingreso_enajenacion_moneda_extranjera: float
    gastos_venta_moneda_extranjera: float
    moneda: str
    tipo_cambio_adquisicion: float
    tipo_cambio_enajenacion: float
    inpc_adquisicion: float
    inpc_enajenacion: float
    impuesto_pagado_extranjero_moneda_extranjera: float = 0.0
    fecha_adquisicion: str = ""
    fecha_enajenacion: str = ""

    @property
    def costo_adquisicion_mxn(self) -> float:
        return round(self.costo_adquisicion_moneda_extranjera * self.tipo_cambio_adquisicion, 2)

    @property
    def ingreso_enajenacion_mxn(self) -> float:
        return round(self.ingreso_enajenacion_moneda_extranjera * self.tipo_cambio_enajenacion, 2)

    @property
    def gastos_venta_mxn(self) -> float:
        return round(self.gastos_venta_moneda_extranjera * self.tipo_cambio_enajenacion, 2)

    @property
    def impuesto_pagado_extranjero_mxn(self) -> float:
        return round(self.impuesto_pagado_extranjero_moneda_extranjera * self.tipo_cambio_enajenacion, 2)


@dataclass
class AjusteInflacionInput:
    """Insumos para el ajuste anual por inflación (Arts. 44-46, solo
    personas morales): saldos al último día de cada mes del ejercicio."""

    id: Optional[int]
    contribuyente_id: int
    saldos_mensuales_creditos: list = field(default_factory=list)
    saldos_mensuales_deudas: list = field(default_factory=list)
    inpc_diciembre_ejercicio: float = 0.0
    inpc_diciembre_ejercicio_anterior: float = 0.0


def sumar_gastos(gastos) -> float:
    """Suma el total de gastos itemizados de una entidad — alimenta
    `deducciones_autorizadas_entidad_mxn`."""
    return round(sum(g.monto_mxn for g in gastos), 2)
