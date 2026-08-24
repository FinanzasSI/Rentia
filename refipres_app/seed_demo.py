# -*- coding: utf-8 -*-
"""
Datos de demostración para la instancia pública.

Todo lo que hay aquí es inventado. Los nombres, RFC, montos y jurisdicciones
no corresponden a ningún contribuyente real: son un escenario armado para que
quien revise la herramienta vea las tres rutas del análisis —Art. 4-A, Art. 4-B
y REFIPRES— sin tener que capturar nada.

Streamlit Community Cloud reinicia el contenedor y borra el disco cada cierto
tiempo, así que la base se vacía sola. Por eso `sembrar_si_esta_vacia` corre al
arrancar la app: si no hay contribuyentes, vuelve a poner el escenario. Nunca
toca una base que ya tenga datos, para que ejecutar esto en local por error no
pise el trabajo del despacho.
"""

from __future__ import annotations

RFC_DEMO = "GED260101AB1"


# (nombre, país, transparente, sede_mx, participación, ingresos, pasivos, deducciones, imp. extranjero)
_ENTIDADES = [
    # Opaca en jurisdicción de baja imposición: el caso típico de REFIPRES.
    ("Bluewater Holdings Ltd", "Islas Caimán", 0, 0, 0.40,
     6_250_000.0, 5_800_000.0, 1_150_000.0, 0.0),
    # Transparente en EE.UU. (una LP): entra por Art. 4-B, no por REFIPRES.
    ("Cedar Ridge Partners LP", "Estados Unidos", 1, 0, 0.25,
     3_400_000.0, 0.0, 1_920_000.0, 510_000.0),
    # Constituida fuera pero administrada desde México: Art. 4-A la saca del análisis.
    ("Consultoría Marbella, S.L.", "España", 0, 1, 0.70,
     0.0, 0.0, 0.0, 0.0),
    # Opaca pero operativa y con impuesto alto: sirve para ver un "no REFIPRE".
    ("Northbridge Trading Pte Ltd", "Singapur", 0, 0, 0.15,
     4_100_000.0, 350_000.0, 2_600_000.0, 380_000.0),
]

_GASTOS = {
    "Bluewater Holdings Ltd": [
        ("Honorarios profesionales", 420_000.0, "Administración y contabilidad"),
        ("Comisiones y servicios bancarios", 130_000.0, ""),
        ("Oficina y servicios", 600_000.0, "Renta de oficina registrada"),
    ],
    "Cedar Ridge Partners LP": [
        ("Sueldos y salarios", 1_240_000.0, ""),
        ("Software y servicios en la nube", 380_000.0, ""),
        ("Viajes y hospedaje", 300_000.0, ""),
    ],
    "Northbridge Trading Pte Ltd": [
        ("Costo de ventas", 1_900_000.0, ""),
        ("Sueldos y salarios", 520_000.0, ""),
        ("Publicidad y marketing", 180_000.0, ""),
    ],
}

# (país, tipo, monto ME, moneda, TC, impuesto retenido ME, descripción)
_INGRESOS_DIRECTOS = [
    ("Estados Unidos", "intereses", 12_400.0, "USD", 18.40, 1_240.0,
     "Intereses de cuenta de inversión"),
    ("Estados Unidos", "dividendos", 8_900.0, "USD", 18.40, 890.0,
     "Dividendos de cartera de acciones"),
    ("Irlanda", "regalias", 21_000.0, "EUR", 19.85, 4_200.0,
     "Regalías por licenciamiento de software"),
]

# (país, descripción, costo ME, ingreso ME, gastos ME, moneda, TC compra, TC venta, INPC compra, INPC venta, fechas)
_GANANCIAS_CAPITAL = [
    ("Estados Unidos", "Enajenación de acciones NDX Corp",
     45_000.0, 68_500.0, 900.0, "USD", 17.20, 18.55, 128.450, 136.720,
     "2023-04-12", "2026-03-18"),
]


def sembrar_si_esta_vacia(conn) -> bool:
    """Siembra el escenario sólo si no hay ningún contribuyente.

    Devuelve True si sembró. Recibe la conexión en vez de abrirla, para poder
    probarlo contra una base temporal.
    """
    ya_hay = conn.execute("SELECT COUNT(*) FROM contribuyentes").fetchone()[0]
    if ya_hay:
        return False

    cur = conn.execute(
        "INSERT INTO contribuyentes (nombre, rfc, tipo, ejercicio_fiscal, tasa_isr_aplicable) "
        "VALUES (?, ?, ?, ?, ?)",
        ("Grupo Ejemplo, S.A. de C.V. (demo)", RFC_DEMO, "persona_moral", 2026, 0.30),
    )
    cid = cur.lastrowid

    ids_entidad = {}
    for (nombre, pais, transp, sede, part, ing, pas, ded, imp) in _ENTIDADES:
        c = conn.execute(
            "INSERT INTO entidades_extranjeras "
            "(contribuyente_id, nombre, pais_residencia, es_transparente_fiscal, "
            "tiene_sede_direccion_efectiva_en_mexico, porcentaje_participacion, "
            "ingresos_totales_entidad_mxn, ingresos_pasivos_entidad_mxn, "
            "deducciones_autorizadas_entidad_mxn, impuesto_pagado_extranjero_entidad_mxn) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (cid, nombre, pais, transp, sede, part, ing, pas, ded, imp),
        )
        ids_entidad[nombre] = c.lastrowid

    for nombre, partidas in _GASTOS.items():
        for categoria, monto, descripcion in partidas:
            conn.execute(
                "INSERT INTO gastos_entidad (entidad_id, categoria, monto_mxn, descripcion) "
                "VALUES (?, ?, ?, ?)",
                (ids_entidad[nombre], categoria, monto, descripcion),
            )

    for (pais, tipo, monto, moneda, tc, imp, desc) in _INGRESOS_DIRECTOS:
        conn.execute(
            "INSERT INTO ingresos_extranjeros "
            "(contribuyente_id, pais_fuente, tipo_ingreso, monto_moneda_extranjera, moneda, "
            "tipo_cambio_dof, impuesto_pagado_extranjero_moneda_extranjera, descripcion) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (cid, pais, tipo, monto, moneda, tc, imp, desc),
        )

    for (pais, desc, costo, ingreso, gastos, moneda, tcc, tcv, inpcc, inpcv, fc, fv) in _GANANCIAS_CAPITAL:
        conn.execute(
            "INSERT INTO ganancias_capital "
            "(contribuyente_id, pais_fuente, descripcion, costo_adquisicion_moneda_extranjera, "
            "ingreso_enajenacion_moneda_extranjera, gastos_venta_moneda_extranjera, moneda, "
            "tipo_cambio_adquisicion, tipo_cambio_enajenacion, inpc_adquisicion, inpc_enajenacion, "
            "impuesto_pagado_extranjero_moneda_extranjera, fecha_adquisicion, fecha_enajenacion) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)",
            (cid, pais, desc, costo, ingreso, gastos, moneda, tcc, tcv, inpcc, inpcv, fc, fv),
        )

    conn.commit()
    return True


if __name__ == "__main__":
    from db import get_conn, init_db

    init_db()
    conn = get_conn()
    if sembrar_si_esta_vacia(conn):
        print("Escenario de demostración sembrado.")
    else:
        print("La base ya tiene datos: no se sembró nada.")
    conn.close()
