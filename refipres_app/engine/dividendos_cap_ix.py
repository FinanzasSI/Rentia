"""
Dividendos de fuente extranjera para personas físicas — Cap. VIII del
Título IV LISR (Art. 140 y siguientes), a los que en la práctica de este
proyecto se hace referencia como "Cap. IX Dividendos" para distinguirlos
del "Cap. IX Otros ingresos" (interés + cambiario + inflación, ver
cap_ix_fisica.py).

Reglas implementadas:
  1. Acumulación: el dividendo (ya convertido a pesos al tipo de cambio
     de la fecha de pago, Art. 20 CFF) se acumula al ingreso gravable
     ordinario de la persona física (Art. 140, primer párrafo).
  2. Impuesto adicional del 10% (Art. 140, penúltimo párrafo LISR): sobre
     el monto del dividendo, adicional al ISR que resulte de la tarifa
     del Art. 152. Este proyecto asume, siguiendo el criterio ya usado en
     el expediente que originó este módulo, que el 10% adicional también
     aplica a dividendos de fuente extranjera — CONFIRMAR este punto para
     el caso concreto, ya que el texto del Art. 140 se refiere en forma
     expresa a dividendos de personas morales RESIDENTES EN MÉXICO, y su
     extensión a dividendos de sociedades extranjeras no es unánime en la
     práctica.
  3. El impuesto extranjero retenido sobre el dividendo (si lo hay) se
     maneja aparte, vía el acreditamiento del Art. 5 (ver credit_art5.py)
     — no se resta aquí del ingreso acumulable.

No se modela aquí el acreditamiento indirecto del ISR corporativo pagado
por la sociedad que reparte el dividendo (ver credit_art5.py,
`calcular_acreditamiento_indirecto`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


TASA_ADICIONAL_ART_140 = 0.10


@dataclass
class DividendoExtranjero:
    descripcion: str
    fecha_pago: str
    monto_moneda_extranjera: float
    tipo_cambio: float
    moneda: str = "USD"
    pais_fuente: str = "Estados Unidos"
    impuesto_extranjero_retenido_moneda_extranjera: float = 0.0

    @property
    def monto_mxn(self) -> float:
        return round(self.monto_moneda_extranjera * self.tipo_cambio, 2)

    @property
    def impuesto_extranjero_retenido_mxn(self) -> float:
        return round(self.impuesto_extranjero_retenido_moneda_extranjera * self.tipo_cambio, 2)


@dataclass
class ResultadoDividendosCapIX:
    total_dividendos_mxn: float
    impuesto_adicional_10_mxn: float
    total_impuesto_extranjero_retenido_mxn: float
    tasa_adicional: float
    detalle: list
    explicacion: str


def calcular_dividendos_cap_ix(
    dividendos: Iterable[DividendoExtranjero],
    tasa_adicional: float = TASA_ADICIONAL_ART_140,
) -> ResultadoDividendosCapIX:
    total = 0.0
    total_imp_extranjero = 0.0
    detalle = []
    for d in dividendos:
        monto = d.monto_mxn
        imp = d.impuesto_extranjero_retenido_mxn
        total += monto
        total_imp_extranjero += imp
        detalle.append(
            {
                "descripcion": d.descripcion,
                "fecha_pago": d.fecha_pago,
                "pais_fuente": d.pais_fuente,
                "monto_mxn": monto,
                "impuesto_extranjero_retenido_mxn": imp,
            }
        )

    total = round(total, 2)
    adicional = round(total * tasa_adicional, 2)
    total_imp_extranjero = round(total_imp_extranjero, 2)

    explicacion = (
        f"Total de dividendos de fuente extranjera acumulables = {total:,.2f} MXN "
        f"(cada uno convertido al tipo de cambio de su fecha de pago). "
        f"Impuesto adicional Art. 140 = {total:,.2f} x {tasa_adicional:.0%} = "
        f"{adicional:,.2f} MXN. Impuesto extranjero retenido sobre estos dividendos "
        f"= {total_imp_extranjero:,.2f} MXN (se maneja por separado vía "
        f"acreditamiento Art. 5, no se resta aquí del ingreso acumulable)."
    )

    return ResultadoDividendosCapIX(
        total_dividendos_mxn=total,
        impuesto_adicional_10_mxn=adicional,
        total_impuesto_extranjero_retenido_mxn=total_imp_extranjero,
        tasa_adicional=tasa_adicional,
        detalle=detalle,
        explicacion=explicacion,
    )
