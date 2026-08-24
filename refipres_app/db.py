"""
Persistencia ligera en SQLite para uso multi-cliente. Cada contribuyente
(cliente del despacho) puede tener varios ejercicios fiscales, cada uno
con sus ingresos de fuente extranjera directos y sus entidades
extranjeras (para REFIPRES / transparencia).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "data" / "refipres.db"


def get_conn() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    conn = get_conn()
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS contribuyentes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            rfc TEXT NOT NULL,
            tipo TEXT NOT NULL,
            ejercicio_fiscal INTEGER NOT NULL,
            tasa_isr_aplicable REAL NOT NULL DEFAULT 0.30
        );

        CREATE TABLE IF NOT EXISTS ingresos_extranjeros (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contribuyente_id INTEGER NOT NULL REFERENCES contribuyentes(id) ON DELETE CASCADE,
            pais_fuente TEXT NOT NULL,
            tipo_ingreso TEXT NOT NULL,
            monto_moneda_extranjera REAL NOT NULL,
            moneda TEXT NOT NULL,
            tipo_cambio_dof REAL NOT NULL,
            impuesto_pagado_extranjero_moneda_extranjera REAL NOT NULL DEFAULT 0,
            descripcion TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS entidades_extranjeras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contribuyente_id INTEGER NOT NULL REFERENCES contribuyentes(id) ON DELETE CASCADE,
            nombre TEXT NOT NULL,
            pais_residencia TEXT NOT NULL,
            es_transparente_fiscal INTEGER NOT NULL DEFAULT 0,
            tiene_sede_direccion_efectiva_en_mexico INTEGER NOT NULL DEFAULT 0,
            porcentaje_participacion REAL NOT NULL DEFAULT 0,
            ingresos_totales_entidad_mxn REAL NOT NULL DEFAULT 0,
            ingresos_pasivos_entidad_mxn REAL NOT NULL DEFAULT 0,
            deducciones_autorizadas_entidad_mxn REAL NOT NULL DEFAULT 0,
            ingresos_fuente_mexicana_entidad_mxn REAL NOT NULL DEFAULT 0,
            impuesto_pagado_extranjero_entidad_mxn REAL NOT NULL DEFAULT 0,
            tasa_efectiva_extranjera REAL
        );

        CREATE TABLE IF NOT EXISTS gastos_entidad (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entidad_id INTEGER NOT NULL REFERENCES entidades_extranjeras(id) ON DELETE CASCADE,
            categoria TEXT NOT NULL,
            monto_mxn REAL NOT NULL DEFAULT 0,
            descripcion TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS ganancias_capital (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contribuyente_id INTEGER NOT NULL REFERENCES contribuyentes(id) ON DELETE CASCADE,
            pais_fuente TEXT NOT NULL,
            descripcion TEXT DEFAULT '',
            costo_adquisicion_moneda_extranjera REAL NOT NULL DEFAULT 0,
            ingreso_enajenacion_moneda_extranjera REAL NOT NULL DEFAULT 0,
            gastos_venta_moneda_extranjera REAL NOT NULL DEFAULT 0,
            moneda TEXT NOT NULL DEFAULT 'USD',
            tipo_cambio_adquisicion REAL NOT NULL DEFAULT 1,
            tipo_cambio_enajenacion REAL NOT NULL DEFAULT 1,
            inpc_adquisicion REAL NOT NULL DEFAULT 0,
            inpc_enajenacion REAL NOT NULL DEFAULT 0,
            impuesto_pagado_extranjero_moneda_extranjera REAL NOT NULL DEFAULT 0,
            fecha_adquisicion TEXT DEFAULT '',
            fecha_enajenacion TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS ajuste_inflacion (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contribuyente_id INTEGER NOT NULL REFERENCES contribuyentes(id) ON DELETE CASCADE,
            saldos_mensuales_creditos TEXT NOT NULL DEFAULT '[]',
            saldos_mensuales_deudas TEXT NOT NULL DEFAULT '[]',
            inpc_diciembre_ejercicio REAL NOT NULL DEFAULT 0,
            inpc_diciembre_ejercicio_anterior REAL NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS cap_ix_cuentas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contribuyente_id INTEGER NOT NULL REFERENCES contribuyentes(id) ON DELETE CASCADE,
            descripcion TEXT NOT NULL DEFAULT '',
            saldos_mensuales_usd TEXT NOT NULL DEFAULT '[0,0,0,0,0,0,0,0,0,0,0,0]',
            tipo_cambio_cierre_actual REAL NOT NULL DEFAULT 0,
            tipo_cambio_cierre_anterior REAL NOT NULL DEFAULT 0,
            inpc_diciembre_ejercicio REAL NOT NULL DEFAULT 0,
            inpc_diciembre_ejercicio_anterior REAL NOT NULL DEFAULT 0,
            interes_moneda_extranjera REAL NOT NULL DEFAULT 0,
            tipo_cambio_interes REAL
        );

        CREATE TABLE IF NOT EXISTS dividendos_cap_ix (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contribuyente_id INTEGER NOT NULL REFERENCES contribuyentes(id) ON DELETE CASCADE,
            descripcion TEXT DEFAULT '',
            fecha_pago TEXT DEFAULT '',
            monto_moneda_extranjera REAL NOT NULL DEFAULT 0,
            tipo_cambio REAL NOT NULL DEFAULT 1,
            moneda TEXT NOT NULL DEFAULT 'USD',
            pais_fuente TEXT NOT NULL DEFAULT 'Estados Unidos',
            impuesto_extranjero_retenido_moneda_extranjera REAL NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS lotes_venta_extranjeros (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contribuyente_id INTEGER NOT NULL REFERENCES contribuyentes(id) ON DELETE CASCADE,
            descripcion TEXT DEFAULT '',
            fecha_adquisicion TEXT DEFAULT '',
            fecha_venta TEXT DEFAULT '',
            producto_moneda_extranjera REAL NOT NULL DEFAULT 0,
            costo_moneda_extranjera REAL NOT NULL DEFAULT 0,
            cantidad REAL,
            gastos_venta_moneda_extranjera REAL NOT NULL DEFAULT 0,
            moneda TEXT NOT NULL DEFAULT 'USD',
            pais_fuente TEXT NOT NULL DEFAULT 'Estados Unidos',
            impuesto_pagado_extranjero_moneda_extranjera REAL NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS tipo_cambio_tabla (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contribuyente_id INTEGER NOT NULL REFERENCES contribuyentes(id) ON DELETE CASCADE,
            fecha TEXT NOT NULL,
            tipo_cambio REAL NOT NULL,
            UNIQUE(contribuyente_id, fecha)
        );

        -- Reglas de clasificación aprendidas: cuando el usuario clasifica a
        -- mano un movimiento que el catálogo base no reconoció, la decisión se
        -- guarda aquí y se aplica sola en el siguiente estado de cuenta.
        -- `contribuyente_id` NULL = regla global del despacho (un comercio como
        -- "Microsoft" se categoriza igual para todos los clientes).
        CREATE TABLE IF NOT EXISTS reglas_clasificacion (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contribuyente_id INTEGER REFERENCES contribuyentes(id) ON DELETE CASCADE,
            patron TEXT NOT NULL,
            clave_comercio TEXT NOT NULL DEFAULT '',
            destino TEXT NOT NULL,
            categoria TEXT DEFAULT '',
            tipo_ingreso TEXT DEFAULT '',
            creada TEXT DEFAULT (datetime('now')),
            UNIQUE(contribuyente_id, clave_comercio)
        );

        CREATE TABLE IF NOT EXISTS inpc_mensual_tabla (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            contribuyente_id INTEGER NOT NULL REFERENCES contribuyentes(id) ON DELETE CASCADE,
            mes TEXT NOT NULL,
            inpc REAL NOT NULL,
            UNIQUE(contribuyente_id, mes)
        );
        """
    )
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print(f"Base de datos inicializada en {DB_PATH}")
