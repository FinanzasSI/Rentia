import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from engine.dividendos_cap_ix import DividendoExtranjero, calcular_dividendos_cap_ix


def test_calcula_total_y_10_por_ciento_adicional():
    dividendos = [
        DividendoExtranjero(
            descripcion="ISHARES CORE MSCI EAFE ETF", fecha_pago="2023-06-13",
            monto_moneda_extranjera=968.39, tipo_cambio=17.5,
            impuesto_extranjero_retenido_moneda_extranjera=52.54,
        ),
        DividendoExtranjero(
            descripcion="ISHARES CORE MSCI EAFE ETF", fecha_pago="2023-12-27",
            monto_moneda_extranjera=706.40, tipo_cambio=17.0,
        ),
    ]
    r = calcular_dividendos_cap_ix(dividendos)
    total_esperado = round(968.39 * 17.5 + 706.40 * 17.0, 2)
    assert r.total_dividendos_mxn == pytest.approx(total_esperado)
    assert r.impuesto_adicional_10_mxn == pytest.approx(round(total_esperado * 0.10, 2))
    assert r.total_impuesto_extranjero_retenido_mxn == pytest.approx(round(52.54 * 17.5, 2))
    assert len(r.detalle) == 2


def test_tasa_adicional_personalizable():
    dividendos = [
        DividendoExtranjero(
            descripcion="X", fecha_pago="2023-01-01", monto_moneda_extranjera=100, tipo_cambio=20.0,
        )
    ]
    r = calcular_dividendos_cap_ix(dividendos, tasa_adicional=0.05)
    assert r.tasa_adicional == pytest.approx(0.05)
    assert r.impuesto_adicional_10_mxn == pytest.approx(100.0)  # 2,000 * 0.05


def test_lista_vacia_da_totales_en_cero():
    r = calcular_dividendos_cap_ix([])
    assert r.total_dividendos_mxn == 0.0
    assert r.impuesto_adicional_10_mxn == 0.0
    assert r.detalle == []
