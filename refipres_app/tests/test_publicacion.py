# -*- coding: utf-8 -*-
"""
Pruebas de lo que hace falta para publicar la instancia de demostración:
la comparación de la contraseña y el sembrado del escenario.
"""

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from acceso import password_correcta  # noqa: E402
from seed_demo import RFC_DEMO, sembrar_si_esta_vacia  # noqa: E402


# ---------------------------------------------------------------------------
# Contraseña
# ---------------------------------------------------------------------------

def test_la_contrasena_correcta_pasa():
    assert password_correcta("abre-sesamo", "abre-sesamo")


def test_una_contrasena_distinta_no_pasa():
    assert not password_correcta("abre-sesam", "abre-sesamo")
    assert not password_correcta("Abre-Sesamo", "abre-sesamo")


def test_la_cadena_vacia_no_pasa_contra_una_contrasena_real():
    assert not password_correcta("", "abre-sesamo")


def test_nada_pasa_cuando_no_hay_contrasena_esperada():
    # Si por algún motivo el secreto llega vacío o ausente, la puerta no se
    # abre sola: `verificar_acceso` decide aparte si la puerta se pone o no.
    assert not password_correcta("lo-que-sea", None)
    assert not password_correcta(None, "abre-sesamo")


# ---------------------------------------------------------------------------
# Escenario de demostración
# ---------------------------------------------------------------------------

def _base_temporal(tmp_path):
    """Una base con el esquema real, en un archivo temporal."""
    import db as db_mod

    original = db_mod.DB_PATH
    db_mod.DB_PATH = tmp_path / "prueba.db"
    try:
        db_mod.init_db()
        conn = sqlite3.connect(db_mod.DB_PATH)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn
    finally:
        db_mod.DB_PATH = original


def test_siembra_el_escenario_en_una_base_vacia(tmp_path):
    conn = _base_temporal(tmp_path)
    assert sembrar_si_esta_vacia(conn)
    assert conn.execute("SELECT COUNT(*) FROM contribuyentes").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM entidades_extranjeras").fetchone()[0] == 4
    conn.close()


def test_no_pisa_una_base_que_ya_tiene_datos(tmp_path):
    # Correr esto por error en local no debe tocar el trabajo del despacho.
    conn = _base_temporal(tmp_path)
    conn.execute(
        "INSERT INTO contribuyentes (nombre, rfc, tipo, ejercicio_fiscal, tasa_isr_aplicable) "
        "VALUES ('Cliente real', 'REAL010101XXX', 'persona_moral', 2026, 0.30)"
    )
    conn.commit()

    assert not sembrar_si_esta_vacia(conn)
    nombres = [f[0] for f in conn.execute("SELECT nombre FROM contribuyentes")]
    assert nombres == ["Cliente real"]
    conn.close()


def test_sembrar_dos_veces_no_duplica(tmp_path):
    conn = _base_temporal(tmp_path)
    sembrar_si_esta_vacia(conn)
    sembrar_si_esta_vacia(conn)
    assert conn.execute("SELECT COUNT(*) FROM contribuyentes").fetchone()[0] == 1
    conn.close()


def test_el_escenario_cubre_los_tres_regimenes(tmp_path):
    # El valor de la demo está en que se vean las tres rutas del análisis.
    from catalogos import regimen_aplicable

    conn = _base_temporal(tmp_path)
    sembrar_si_esta_vacia(conn)
    claves = {
        regimen_aplicable(
            bool(f["tiene_sede_direccion_efectiva_en_mexico"]),
            bool(f["es_transparente_fiscal"]),
        ).clave
        for f in conn.execute("SELECT * FROM entidades_extranjeras")
    }
    assert claves == {"4A", "4B", "opaca"}
    conn.close()


def test_el_escenario_trae_gastos_ingresos_y_ganancias(tmp_path):
    conn = _base_temporal(tmp_path)
    sembrar_si_esta_vacia(conn)
    assert conn.execute("SELECT COUNT(*) FROM gastos_entidad").fetchone()[0] > 0
    assert conn.execute("SELECT COUNT(*) FROM ingresos_extranjeros").fetchone()[0] > 0
    assert conn.execute("SELECT COUNT(*) FROM ganancias_capital").fetchone()[0] > 0
    conn.close()


def test_el_contribuyente_de_demo_se_identifica_como_tal(tmp_path):
    # Quien revise no debe poder confundirlo con un cliente real.
    conn = _base_temporal(tmp_path)
    sembrar_si_esta_vacia(conn)
    fila = conn.execute("SELECT nombre, rfc FROM contribuyentes").fetchone()
    assert "demo" in fila["nombre"].lower()
    assert fila["rfc"] == RFC_DEMO
    conn.close()


def test_el_escenario_calcula_de_punta_a_punta(tmp_path):
    # Si el escenario no llega hasta un resultado, la demo no sirve para opinar.
    from engine.calculator import calcular_todo
    from engine.models import Contribuyente, EntidadExtranjera, TipoContribuyente

    conn = _base_temporal(tmp_path)
    sembrar_si_esta_vacia(conn)
    fila = conn.execute("SELECT * FROM contribuyentes").fetchone()
    contribuyente = Contribuyente(
        id=fila["id"], nombre=fila["nombre"], rfc=fila["rfc"],
        tipo=TipoContribuyente.PERSONA_MORAL,
        ejercicio_fiscal=fila["ejercicio_fiscal"],
        tasa_isr_aplicable=fila["tasa_isr_aplicable"],
    )
    entidades = [
        EntidadExtranjera(
            id=f["id"], contribuyente_id=f["contribuyente_id"], nombre=f["nombre"],
            pais_residencia=f["pais_residencia"],
            es_transparente_fiscal=bool(f["es_transparente_fiscal"]),
            tiene_sede_direccion_efectiva_en_mexico=bool(f["tiene_sede_direccion_efectiva_en_mexico"]),
            porcentaje_participacion=f["porcentaje_participacion"],
            ingresos_totales_entidad_mxn=f["ingresos_totales_entidad_mxn"],
            ingresos_pasivos_entidad_mxn=f["ingresos_pasivos_entidad_mxn"],
            deducciones_autorizadas_entidad_mxn=f["deducciones_autorizadas_entidad_mxn"],
            impuesto_pagado_extranjero_entidad_mxn=f["impuesto_pagado_extranjero_entidad_mxn"],
        )
        for f in conn.execute("SELECT * FROM entidades_extranjeras")
    ]
    resultado = calcular_todo(contribuyente, [], entidades)
    assert resultado.total_ingreso_gravable_extranjero_mxn > 0
    assert len(resultado.entidades) == 4
    conn.close()
