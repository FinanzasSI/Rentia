"""
Ajuste Anual por Inflación — Arts. 44-46 LISR (personas morales, Título II)
y Factor de Actualización general (Art. 6 LISR, usado también para
actualizar el costo de adquisición en ganancias de capital — ver
capital_gains.py).

IMPORTANTE (simplificaciones, ver README):
  - El Art. 44 excluye ciertas partidas del cálculo de créditos y deudas
    (p. ej. acciones, divisas extranjeras, créditos con partes
    relacionadas residentes en el extranjero no son "créditos" para este
    efecto; anticipos de clientes y pasivos ligados a partidas no
    deducibles no son "deudas"). Este módulo NO filtra automáticamente
    esas partidas — asume que el usuario ya capturó únicamente los saldos
    que la ley reconoce como créditos/deudas para este cálculo.
  - Solo aplica a personas morales (Título II). Las personas físicas no
    determinan ajuste anual por inflación sobre sus ingresos.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


def factor_ajuste_anual(inpc_diciembre_ejercicio: float, inpc_diciembre_ejercicio_anterior: float) -> float:
    """Art. 44, fracción III: factor = (INPC dic. del ejercicio / INPC dic.
    del ejercicio inmediato anterior) - 1.
    """
    if inpc_diciembre_ejercicio_anterior <= 0:
        raise ValueError("El INPC de diciembre del ejercicio anterior debe ser mayor a cero.")
    return round((inpc_diciembre_ejercicio / inpc_diciembre_ejercicio_anterior) - 1, 6)


def factor_actualizacion(inpc_mas_reciente: float, inpc_mas_antiguo: float) -> float:
    """Art. 6 LISR (regla general de actualización): factor = INPC del mes
    más reciente del periodo / INPC del mes más antiguo del periodo. Se
    reutiliza para actualizar el costo de adquisición en ganancias de
    capital (Art. 124 y análogos).
    """
    if inpc_mas_antiguo <= 0:
        raise ValueError("El INPC más antiguo debe ser mayor a cero.")
    return round(inpc_mas_reciente / inpc_mas_antiguo, 6)


def saldo_promedio(saldos_mensuales: Sequence[float]) -> float:
    """Art. 44: promedio de los saldos al último día de cada uno de los
    meses del ejercicio (créditos o deudas, según corresponda).
    """
    saldos = [s for s in saldos_mensuales if s is not None]
    if not saldos:
        return 0.0
    return round(sum(saldos) / len(saldos), 2)


@dataclass
class ResultadoAjusteInflacion:
    factor: float
    saldo_promedio_creditos: float
    saldo_promedio_deudas: float
    tipo: str  # "acumulable" | "deducible" | "neutro"
    monto: float
    explicacion: str


def calcular_ajuste_anual_inflacion(
    saldos_mensuales_creditos: Sequence[float],
    saldos_mensuales_deudas: Sequence[float],
    inpc_diciembre_ejercicio: float,
    inpc_diciembre_ejercicio_anterior: float,
) -> ResultadoAjusteInflacion:
    """Arts. 44-46 LISR: determina si el ajuste anual por inflación del
    ejercicio es acumulable (deudas > créditos) o deducible (créditos >
    deudas), y su monto.
    """
    factor = factor_ajuste_anual(inpc_diciembre_ejercicio, inpc_diciembre_ejercicio_anterior)
    prom_creditos = saldo_promedio(saldos_mensuales_creditos)
    prom_deudas = saldo_promedio(saldos_mensuales_deudas)

    diferencia = prom_deudas - prom_creditos
    monto = round(abs(diferencia) * factor, 2)

    if diferencia > 0:
        tipo = "acumulable"
        explicacion = (
            f"Saldo promedio de deudas ({prom_deudas:,.2f} MXN) es mayor al de créditos "
            f"({prom_creditos:,.2f} MXN). Ajuste anual por inflación ACUMULABLE (Art. 44) = "
            f"({prom_deudas:,.2f} - {prom_creditos:,.2f}) x factor de ajuste anual "
            f"({factor:.4%}) = {monto:,.2f} MXN."
        )
    elif diferencia < 0:
        tipo = "deducible"
        explicacion = (
            f"Saldo promedio de créditos ({prom_creditos:,.2f} MXN) es mayor al de deudas "
            f"({prom_deudas:,.2f} MXN). Ajuste anual por inflación DEDUCIBLE (Art. 44) = "
            f"({prom_creditos:,.2f} - {prom_deudas:,.2f}) x factor de ajuste anual "
            f"({factor:.4%}) = {monto:,.2f} MXN."
        )
    else:
        tipo = "neutro"
        explicacion = "Saldo promedio de créditos y deudas es igual: no hay ajuste anual por inflación."

    return ResultadoAjusteInflacion(
        factor=factor,
        saldo_promedio_creditos=prom_creditos,
        saldo_promedio_deudas=prom_deudas,
        tipo=tipo,
        monto=monto,
        explicacion=explicacion,
    )
