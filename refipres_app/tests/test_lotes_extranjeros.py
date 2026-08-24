import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from engine.lotes_extranjeros import (
    LoteVentaExtranjero,
    construir_ganancias_capital_desde_lotes,
    resumen_lotes_en_dolares,
)
from engine.tipo_cambio import TablaTipoCambio


def _tabla_tc():
    tabla = TablaTipoCambio()
    tabla.agregar("2021-06-07", 20.0605)
    tabla.agregar("2023-06-09", 17.3608)
    return tabla


def _inpc():
    return {"2021-06": 100.0, "2023-06": 110.0}


def test_construir_ganancia_capital_convierte_por_fecha():
    lotes = [
        LoteVentaExtranjero(
            descripcion="GQG PARTNERS EMRG MKTS EQ INS",
            fecha_adquisicion="2021-06-07",
            fecha_venta="2023-06-09",
            producto_moneda_extranjera=1613.93,
            costo_moneda_extranjera=2143.94,
            cantidad=113.737,
        )
    ]
    resultados = construir_ganancias_capital_desde_lotes(
        contribuyente_id=1, lotes=lotes, tabla_tc=_tabla_tc(), tabla_inpc_mensual=_inpc()
    )
    assert len(resultados) == 1
    gc = resultados[0]
    assert gc.tipo_cambio_adquisicion == pytest.approx(20.0605)
    assert gc.tipo_cambio_enajenacion == pytest.approx(17.3608)
    # El costo en pesos (a la fecha de compra) debe ser MAYOR que el ingreso
    # en pesos (a la fecha de venta) porque el peso se apreció -> pérdida,
    # aunque en dólares el resultado también fuera negativo en este caso.
    assert gc.costo_adquisicion_mxn > gc.ingreso_enajenacion_mxn
    assert "lote #1" in gc.descripcion


def test_construir_ganancia_capital_varios_lotes_mantiene_orden():
    lotes = [
        LoteVentaExtranjero(
            descripcion="A", fecha_adquisicion="2021-06-07", fecha_venta="2023-06-09",
            producto_moneda_extranjera=100, costo_moneda_extranjera=90,
        ),
        LoteVentaExtranjero(
            descripcion="B", fecha_adquisicion="2021-06-07", fecha_venta="2023-06-09",
            producto_moneda_extranjera=200, costo_moneda_extranjera=210,
        ),
    ]
    resultados = construir_ganancias_capital_desde_lotes(
        contribuyente_id=1, lotes=lotes, tabla_tc=_tabla_tc(), tabla_inpc_mensual=_inpc()
    )
    assert [r.descripcion.split(" — ")[0] for r in resultados] == ["A", "B"]


def test_falta_inpc_del_mes_lanza_error_claro():
    lotes = [
        LoteVentaExtranjero(
            descripcion="A", fecha_adquisicion="2021-06-07", fecha_venta="2023-06-09",
            producto_moneda_extranjera=100, costo_moneda_extranjera=90,
        ),
    ]
    with pytest.raises(KeyError):
        construir_ganancias_capital_desde_lotes(
            contribuyente_id=1, lotes=lotes, tabla_tc=_tabla_tc(), tabla_inpc_mensual={}
        )


def test_resumen_lotes_en_dolares_solo_para_cruce():
    lotes = [
        LoteVentaExtranjero(
            descripcion="A", fecha_adquisicion="2021-06-07", fecha_venta="2023-06-09",
            producto_moneda_extranjera=100, costo_moneda_extranjera=90,
        ),
        LoteVentaExtranjero(
            descripcion="B", fecha_adquisicion="2021-06-07", fecha_venta="2023-06-09",
            producto_moneda_extranjera=200, costo_moneda_extranjera=210,
        ),
    ]
    r = resumen_lotes_en_dolares(lotes)
    assert r["total_proceeds_usd"] == pytest.approx(300)
    assert r["total_cost_usd"] == pytest.approx(300)
    assert r["resultado_neto_usd_sin_fx"] == pytest.approx(0)
