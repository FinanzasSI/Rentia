import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from engine.calculator import calcular_todo
from engine.cap_ix_fisica import calcular_cap_ix_otros_ingresos
from engine.dividendos_cap_ix import DividendoExtranjero, calcular_dividendos_cap_ix
from engine.inflation import calcular_ajuste_anual_inflacion
from engine.models import (
    Contribuyente,
    GananciaCapitalExtranjera,
    TipoContribuyente,
)


def _contribuyente_pm() -> Contribuyente:
    return Contribuyente(
        id=1, nombre="ACME SA de CV", rfc="ACM010101AAA", tipo=TipoContribuyente.PERSONA_MORAL,
        ejercicio_fiscal=2026, tasa_isr_aplicable=0.30,
    )


def _ganancia_capital(monto_ganancia_mxn: float) -> GananciaCapitalExtranjera:
    # ingreso 200,000, costo actualizado (factor 1.0) 100,000, gastos 0 -> ganancia 100,000
    # ajustamos ingreso para lograr la ganancia deseada con costo/gastos en 0 y factor 1
    return GananciaCapitalExtranjera(
        id=1, contribuyente_id=1, pais_fuente="US", descripcion="Venta acciones",
        costo_adquisicion_moneda_extranjera=0, ingreso_enajenacion_moneda_extranjera=monto_ganancia_mxn,
        gastos_venta_moneda_extranjera=0, moneda="MXN",
        tipo_cambio_adquisicion=1.0, tipo_cambio_enajenacion=1.0,
        inpc_adquisicion=100.0, inpc_enajenacion=100.0,
    )


def test_ganancia_capital_se_suma_al_total_ingreso():
    contribuyente = _contribuyente_pm()
    resultado = calcular_todo(
        contribuyente, ingresos_directos=[], entidades=[],
        ganancias_capital=[_ganancia_capital(100_000)],
    )
    assert resultado.total_ganancia_capital_mxn == pytest.approx(100_000)
    assert resultado.total_ingreso_gravable_extranjero_mxn == pytest.approx(100_000)
    assert len(resultado.ganancias_capital) == 1


def test_ajuste_inflacion_no_se_mezcla_con_total_ingreso():
    contribuyente = _contribuyente_pm()
    ajuste = calcular_ajuste_anual_inflacion(
        saldos_mensuales_creditos=[0] * 12,
        saldos_mensuales_deudas=[1_000_000] * 12,
        inpc_diciembre_ejercicio=140.0,
        inpc_diciembre_ejercicio_anterior=130.0,
    )
    resultado = calcular_todo(
        contribuyente, ingresos_directos=[], entidades=[],
        ganancias_capital=[], ajuste_inflacion=ajuste,
    )
    # El ajuste queda disponible por separado...
    assert resultado.ajuste_inflacion is ajuste
    assert resultado.ajuste_inflacion.tipo == "acumulable"
    assert resultado.ajuste_inflacion.monto > 0
    # ...pero NO se mezcla en el total de ingreso gravable de fuente extranjera
    # (es un ajuste general de Título II, no un ingreso de fuente extranjera).
    assert resultado.total_ingreso_gravable_extranjero_mxn == 0.0


def test_sin_ganancias_capital_ni_ajuste_default_a_none_y_vacio():
    contribuyente = _contribuyente_pm()
    resultado = calcular_todo(contribuyente, ingresos_directos=[], entidades=[])
    assert resultado.ganancias_capital == []
    assert resultado.ajuste_inflacion is None
    assert resultado.total_ganancia_capital_mxn == 0.0
    assert resultado.cap_ix_otros_ingresos == []
    assert resultado.dividendos_cap_ix is None
    assert resultado.total_cap_ix_otros_ingresos_mxn == 0.0
    assert resultado.total_dividendos_cap_ix_mxn == 0.0


def test_cap_ix_otros_ingresos_y_dividendos_se_suman_al_total():
    contribuyente = _contribuyente_pm()
    cap_ix = calcular_cap_ix_otros_ingresos(
        saldos_mensuales_usd=[1_000] * 12,
        tipo_cambio_cierre_actual=17.0,
        tipo_cambio_cierre_anterior=20.0,
        inpc_diciembre_ejercicio=110.0,
        inpc_diciembre_ejercicio_anterior=100.0,
    )
    dividendos = calcular_dividendos_cap_ix(
        [DividendoExtranjero(descripcion="X", fecha_pago="2023-01-01",
                              monto_moneda_extranjera=100, tipo_cambio=20.0)]
    )
    resultado = calcular_todo(
        contribuyente, ingresos_directos=[], entidades=[],
        cap_ix_otros_ingresos=[cap_ix], dividendos_cap_ix=dividendos,
    )
    assert resultado.total_cap_ix_otros_ingresos_mxn == pytest.approx(
        cap_ix.total_otros_ingresos_cap_ix_mxn
    )
    assert resultado.total_dividendos_cap_ix_mxn == pytest.approx(2_000.0)
    assert resultado.total_impuesto_adicional_dividendos_mxn == pytest.approx(200.0)
    assert resultado.total_ingreso_gravable_extranjero_mxn == pytest.approx(
        cap_ix.total_otros_ingresos_cap_ix_mxn + 2_000.0
    )
