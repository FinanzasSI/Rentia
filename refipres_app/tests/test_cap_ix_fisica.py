import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from engine.cap_ix_fisica import calcular_cap_ix_otros_ingresos


def test_resultado_cambiario_positivo_cuando_peso_se_deprecia():
    # saldo promedio 1,000 USD; TC subió de 17 a 20 -> ganancia cambiaria en pesos
    r = calcular_cap_ix_otros_ingresos(
        saldos_mensuales_usd=[1_000] * 12,
        tipo_cambio_cierre_actual=20.0,
        tipo_cambio_cierre_anterior=17.0,
        inpc_diciembre_ejercicio=110.0,
        inpc_diciembre_ejercicio_anterior=100.0,
    )
    assert r.saldo_promedio_usd == pytest.approx(1_000)
    assert r.resultado_cambiario_mxn == pytest.approx(1_000 * (20.0 - 17.0))
    assert r.resultado_cambiario_mxn > 0


def test_resultado_cambiario_negativo_cuando_peso_se_aprecia():
    # Este es el caso "superpeso" 2023: TC de cierre BAJA respecto al anterior.
    r = calcular_cap_ix_otros_ingresos(
        saldos_mensuales_usd=[10_000] * 12,
        tipo_cambio_cierre_actual=17.0,
        tipo_cambio_cierre_anterior=20.0,
        inpc_diciembre_ejercicio=110.0,
        inpc_diciembre_ejercicio_anterior=100.0,
    )
    assert r.resultado_cambiario_mxn == pytest.approx(10_000 * (17.0 - 20.0))
    assert r.resultado_cambiario_mxn < 0


def test_ajuste_inflacion_usa_saldo_en_pesos_al_tc_anterior():
    r = calcular_cap_ix_otros_ingresos(
        saldos_mensuales_usd=[1_000] * 12,
        tipo_cambio_cierre_actual=20.0,
        tipo_cambio_cierre_anterior=17.0,
        inpc_diciembre_ejercicio=110.0,
        inpc_diciembre_ejercicio_anterior=100.0,
    )
    # factor = 110/100 - 1 = 0.10; saldo en pesos al TC anterior = 1,000*17=17,000
    assert r.factor_ajuste_anual == pytest.approx(0.10)
    assert r.ajuste_inflacion_mxn == pytest.approx(17_000 * 0.10)


def test_interes_se_convierte_con_tc_propio_si_se_da():
    r = calcular_cap_ix_otros_ingresos(
        saldos_mensuales_usd=[0] * 12,
        tipo_cambio_cierre_actual=20.0,
        tipo_cambio_cierre_anterior=20.0,
        inpc_diciembre_ejercicio=100.0,
        inpc_diciembre_ejercicio_anterior=100.0,
        interes_moneda_extranjera=50.0,
        tipo_cambio_interes=18.0,
    )
    assert r.interes_mxn == pytest.approx(900.0)
    assert r.total_otros_ingresos_cap_ix_mxn == pytest.approx(900.0)


def test_saldos_mensuales_activos_parciales_menos_de_12_meses():
    # Cuenta abierta a mitad de año: solo 6 saldos mensuales.
    r = calcular_cap_ix_otros_ingresos(
        saldos_mensuales_usd=[1_000] * 6,
        tipo_cambio_cierre_actual=18.0,
        tipo_cambio_cierre_anterior=17.0,
        inpc_diciembre_ejercicio=105.0,
        inpc_diciembre_ejercicio_anterior=100.0,
    )
    assert r.saldo_promedio_usd == pytest.approx(1_000)
