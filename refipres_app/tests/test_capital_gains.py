import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from engine.capital_gains import calcular_ganancia_capital
from engine.models import GananciaCapitalExtranjera, sumar_gastos, GastoEntidadExtranjera


def test_ganancia_capital_basica_con_actualizacion():
    r = calcular_ganancia_capital(
        ingreso_enajenacion_mxn=200_000,
        costo_adquisicion_mxn=100_000,
        inpc_enajenacion=140.0,
        inpc_adquisicion=100.0,
        gastos_venta_mxn=5_000,
    )
    # factor = 140/100 = 1.4 -> costo actualizado = 140,000
    assert r.factor_actualizacion == pytest.approx(1.4)
    assert r.costo_adquisicion_actualizado_mxn == pytest.approx(140_000)
    # ganancia = 200,000 - 140,000 - 5,000 = 55,000
    assert r.ganancia_gravable_mxn == pytest.approx(55_000)


def test_ganancia_capital_puede_ser_negativa_perdida():
    r = calcular_ganancia_capital(
        ingreso_enajenacion_mxn=90_000,
        costo_adquisicion_mxn=100_000,
        inpc_enajenacion=110.0,
        inpc_adquisicion=100.0,
    )
    # costo actualizado = 110,000 > ingreso -> pérdida
    assert r.ganancia_gravable_mxn < 0


def test_ganancia_capital_extranjera_conversion_mxn():
    gc = GananciaCapitalExtranjera(
        id=1, contribuyente_id=1, pais_fuente="US", descripcion="Venta de acciones XYZ",
        costo_adquisicion_moneda_extranjera=10_000, ingreso_enajenacion_moneda_extranjera=15_000,
        gastos_venta_moneda_extranjera=200, moneda="USD",
        tipo_cambio_adquisicion=17.0, tipo_cambio_enajenacion=18.5,
        inpc_adquisicion=100.0, inpc_enajenacion=110.0,
    )
    assert gc.costo_adquisicion_mxn == pytest.approx(170_000)
    assert gc.ingreso_enajenacion_mxn == pytest.approx(277_500)
    assert gc.gastos_venta_mxn == pytest.approx(3_700)


def test_sumar_gastos_entidad():
    gastos = [
        GastoEntidadExtranjera(id=1, entidad_id=1, categoria="Sueldos", monto_mxn=100_000),
        GastoEntidadExtranjera(id=2, entidad_id=1, categoria="Renta", monto_mxn=50_000.5),
    ]
    assert sumar_gastos(gastos) == pytest.approx(150_000.5)


def test_sumar_gastos_lista_vacia():
    assert sumar_gastos([]) == 0.0
