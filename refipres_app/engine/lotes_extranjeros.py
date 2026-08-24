"""
Enajenación de valores extranjeros (acciones, ETFs, fondos) capturados por
LOTE (fecha de adquisición, fecha de venta, producto y costo en moneda
extranjera) — típicamente tomados del detalle "Proceeds from Broker and
Barter Exchange Transactions" de un 1099-B (u origen equivalente).

IMPORTANTE — por qué existe este módulo (ver discusión del caso Lori):
El resultado en dólares que reporta un 1099-B (columna "Gain/Loss") NO es
la ganancia o pérdida gravable para efectos de la LISR. El 1099-B:
  a) neta todo en dólares, sin convertir a pesos en cada fecha;
  b) aplica reglas propias del ISR estadounidense (wash sale, Box A/D,
     etc.) ajenas a la legislación mexicana.
Para el cálculo mexicano (Título IV, Cap. IV LISR) cada lote debe
convertirse a pesos POR SEPARADO: el costo de adquisición al tipo de
cambio de su fecha de compra, y el ingreso de enajenación al tipo de
cambio de su fecha de venta (Art. 20 CFF) — y sólo después, opcionalm, se
actualiza el costo por inflación (Art. 6 / Art. 124, ver capital_gains.py).
Este módulo hace exactamente esa conversión lote por lote y arma los
`GananciaCapitalExtranjera` que consume capital_gains.py / calculator.py.

El 1099-B (o el estado de cuenta del bróker) sigue siendo la FUENTE de las
fechas y montos en moneda extranjera de cada lote — solo se descarta su
resultado neto en USD, no sus datos crudos.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Optional

from .models import GananciaCapitalExtranjera
from .tipo_cambio import TablaTipoCambio


@dataclass
class LoteVentaExtranjero:
    """Una fila individual del detalle de un 1099-B (u origen análogo):
    una compra específica que se vendió en una fecha específica."""

    descripcion: str
    fecha_adquisicion: str  # "AAAA-MM-DD"
    fecha_venta: str  # "AAAA-MM-DD"
    producto_moneda_extranjera: float  # 1099-B Box 1d (proceeds), bruto
    costo_moneda_extranjera: float  # 1099-B Box 1e (cost or other basis)
    cantidad: Optional[float] = None
    gastos_venta_moneda_extranjera: float = 0.0
    moneda: str = "USD"
    pais_fuente: str = "Estados Unidos"
    impuesto_pagado_extranjero_moneda_extranjera: float = 0.0


def construir_ganancias_capital_desde_lotes(
    contribuyente_id: int,
    lotes: Iterable[LoteVentaExtranjero],
    tabla_tc: TablaTipoCambio,
    tabla_inpc_mensual: dict,
) -> List[GananciaCapitalExtranjera]:
    """Convierte una lista de `LoteVentaExtranjero` (montos en moneda
    extranjera, sin convertir) en objetos `GananciaCapitalExtranjera`
    (con tipo de cambio de compra y de venta ya asignado por fecha, y el
    INPC de cada mes correspondiente para la actualización del costo).

    `tabla_inpc_mensual`: dict {"AAAA-MM": inpc_valor} con el INPC del mes
    de cada fecha de adquisición/venta involucrada (Art. 6 LISR: se usa el
    INPC del mes inmediato anterior a aquel en que se actualiza el bien,
    salvo que el usuario ya haya resuelto ese detalle al capturar la
    tabla). Debe cubrir todos los meses de las fechas de los lotes.

    No se aplican aquí las reglas de EE.UU. de wash sale ni la
    clasificación short/long term del 1099-B: para la LISR mexicana solo
    importa la ganancia o pérdida en pesos de cada operación.
    """

    def inpc_de(fecha_str: str) -> float:
        clave = fecha_str[:7]  # "AAAA-MM"
        if clave not in tabla_inpc_mensual:
            raise KeyError(
                f"Falta el INPC del mes {clave} en tabla_inpc_mensual "
                f"(requerido por la fecha {fecha_str})."
            )
        return tabla_inpc_mensual[clave]

    resultado: List[GananciaCapitalExtranjera] = []
    for i, lote in enumerate(lotes):
        tc_compra = tabla_tc.consultar(lote.fecha_adquisicion)
        tc_venta = tabla_tc.consultar(lote.fecha_venta)
        resultado.append(
            GananciaCapitalExtranjera(
                id=None,
                contribuyente_id=contribuyente_id,
                pais_fuente=lote.pais_fuente,
                descripcion=f"{lote.descripcion}"
                + (f" ({lote.cantidad} unidades)" if lote.cantidad is not None else "")
                + f" — lote #{i + 1}",
                costo_adquisicion_moneda_extranjera=lote.costo_moneda_extranjera,
                ingreso_enajenacion_moneda_extranjera=lote.producto_moneda_extranjera,
                gastos_venta_moneda_extranjera=lote.gastos_venta_moneda_extranjera,
                moneda=lote.moneda,
                tipo_cambio_adquisicion=tc_compra,
                tipo_cambio_enajenacion=tc_venta,
                inpc_adquisicion=inpc_de(lote.fecha_adquisicion),
                inpc_enajenacion=inpc_de(lote.fecha_venta),
                impuesto_pagado_extranjero_moneda_extranjera=lote.impuesto_pagado_extranjero_moneda_extranjera,
                fecha_adquisicion=lote.fecha_adquisicion,
                fecha_enajenacion=lote.fecha_venta,
            )
        )
    return resultado


def resumen_lotes_en_dolares(lotes: Iterable[LoteVentaExtranjero]) -> dict:
    """Solo para referencia/cruce contra el 1099-B: replica el total en
    USD (proceeds - cost, sin FX ni INPC) para poder comparar contra el
    total que reporta el bróker y confirmar que no se perdió ningún lote
    al capturar los datos. Este total en USD NO es la cifra a declarar."""
    proceeds = sum(l.producto_moneda_extranjera for l in lotes)
    cost = sum(l.costo_moneda_extranjera for l in lotes)
    return {
        "total_proceeds_usd": round(proceeds, 2),
        "total_cost_usd": round(cost, 2),
        "resultado_neto_usd_sin_fx": round(proceeds - cost, 2),
    }
