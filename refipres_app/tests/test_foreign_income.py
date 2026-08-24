import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.foreign_income import acumular_ingresos_extranjeros
from engine.models import IngresoFuenteExtranjera, TipoIngreso


def test_acumula_varios_ingresos_por_tipo_y_pais():
    ingresos = [
        IngresoFuenteExtranjera(
            id=1, contribuyente_id=1, pais_fuente="US", tipo_ingreso=TipoIngreso.INTERESES,
            monto_moneda_extranjera=1000, moneda="USD", tipo_cambio_dof=18.0,
            impuesto_pagado_extranjero_moneda_extranjera=100,
        ),
        IngresoFuenteExtranjera(
            id=2, contribuyente_id=1, pais_fuente="US", tipo_ingreso=TipoIngreso.DIVIDENDOS,
            monto_moneda_extranjera=500, moneda="USD", tipo_cambio_dof=18.0,
            impuesto_pagado_extranjero_moneda_extranjera=50,
        ),
        IngresoFuenteExtranjera(
            id=3, contribuyente_id=1, pais_fuente="ES", tipo_ingreso=TipoIngreso.INTERESES,
            monto_moneda_extranjera=200, moneda="EUR", tipo_cambio_dof=19.5,
            impuesto_pagado_extranjero_moneda_extranjera=10,
        ),
    ]
    resumen = acumular_ingresos_extranjeros(ingresos)

    assert resumen.total_acumulable_mxn == (1000 * 18.0) + (500 * 18.0) + (200 * 19.5)
    assert resumen.total_impuesto_extranjero_mxn == (100 * 18.0) + (50 * 18.0) + (10 * 19.5)
    assert resumen.por_tipo_ingreso["intereses"] == (1000 * 18.0) + (200 * 19.5)
    assert resumen.por_tipo_ingreso["dividendos"] == 500 * 18.0
    assert resumen.por_pais["US"] == (1000 * 18.0) + (500 * 18.0)
    assert resumen.por_pais["ES"] == 200 * 19.5
    assert len(resumen.detalle) == 3


def test_lista_vacia_da_ceros():
    resumen = acumular_ingresos_extranjeros([])
    assert resumen.total_acumulable_mxn == 0.0
    assert resumen.total_impuesto_extranjero_mxn == 0.0
    assert resumen.por_tipo_ingreso == {}
    assert resumen.detalle == []
