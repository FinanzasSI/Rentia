import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from engine.inflation import (
    calcular_ajuste_anual_inflacion,
    factor_actualizacion,
    factor_ajuste_anual,
    saldo_promedio,
)


def test_factor_ajuste_anual_basico():
    # INPC dic ejercicio 140, INPC dic ejercicio anterior 130 -> factor ~7.69%
    factor = factor_ajuste_anual(140.0, 130.0)
    assert factor == pytest.approx(0.076923, abs=1e-5)


def test_factor_ajuste_anual_rechaza_inpc_anterior_cero():
    with pytest.raises(ValueError):
        factor_ajuste_anual(140.0, 0.0)


def test_factor_actualizacion_basico():
    factor = factor_actualizacion(150.0, 120.0)
    assert factor == pytest.approx(1.25, abs=1e-6)


def test_saldo_promedio_ignora_none():
    assert saldo_promedio([100, 200, None, 300]) == pytest.approx(200.0)


def test_saldo_promedio_vacio_es_cero():
    assert saldo_promedio([]) == 0.0


def test_ajuste_acumulable_cuando_deudas_mayores():
    r = calcular_ajuste_anual_inflacion(
        saldos_mensuales_creditos=[100_000] * 12,
        saldos_mensuales_deudas=[300_000] * 12,
        inpc_diciembre_ejercicio=140.0,
        inpc_diciembre_ejercicio_anterior=130.0,
    )
    assert r.tipo == "acumulable"
    assert r.saldo_promedio_creditos == pytest.approx(100_000)
    assert r.saldo_promedio_deudas == pytest.approx(300_000)
    assert r.monto == pytest.approx(round(200_000 * r.factor, 2))
    assert r.monto > 0


def test_ajuste_deducible_cuando_creditos_mayores():
    r = calcular_ajuste_anual_inflacion(
        saldos_mensuales_creditos=[500_000] * 12,
        saldos_mensuales_deudas=[100_000] * 12,
        inpc_diciembre_ejercicio=140.0,
        inpc_diciembre_ejercicio_anterior=130.0,
    )
    assert r.tipo == "deducible"
    assert r.monto > 0


def test_ajuste_neutro_cuando_iguales():
    r = calcular_ajuste_anual_inflacion(
        saldos_mensuales_creditos=[100_000] * 12,
        saldos_mensuales_deudas=[100_000] * 12,
        inpc_diciembre_ejercicio=140.0,
        inpc_diciembre_ejercicio_anterior=130.0,
    )
    assert r.tipo == "neutro"
    assert r.monto == 0.0
