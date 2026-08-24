import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest

from engine.tipo_cambio import TablaTipoCambio


def test_consulta_fecha_exacta():
    tabla = TablaTipoCambio()
    tabla.agregar("2023-03-31", 18.1052)
    assert tabla.consultar("2023-03-31") == pytest.approx(18.1052)


def test_consulta_acepta_formato_dd_mm_aaaa():
    tabla = TablaTipoCambio()
    tabla.agregar("31/03/2023", 18.1052)
    assert tabla.consultar("2023-03-31") == pytest.approx(18.1052)


def test_consulta_retrocede_a_dia_habil_anterior():
    tabla = TablaTipoCambio()
    tabla.agregar("2023-06-09", 17.3608)  # viernes
    # 2023-06-10 y 11 son fin de semana, sin dato -> debe usar el del viernes
    assert tabla.consultar("2023-06-11") == pytest.approx(17.3608)


def test_consulta_sin_dato_dentro_del_rango_lanza_error():
    tabla = TablaTipoCambio()
    tabla.agregar("2023-01-01", 19.0)
    with pytest.raises(KeyError):
        tabla.consultar("2023-02-01")


def test_contains_y_len():
    tabla = TablaTipoCambio()
    assert len(tabla) == 0
    tabla.agregar("2023-01-01", 19.0)
    assert len(tabla) == 1
    assert "2023-01-01" in tabla
    assert "2020-01-01" not in tabla


def test_agregar_muchos():
    tabla = TablaTipoCambio()
    tabla.agregar_muchos([("2023-01-01", 19.0), ("2023-01-02", 19.1)])
    assert len(tabla) == 2
    assert tabla.consultar("2023-01-02") == pytest.approx(19.1)
