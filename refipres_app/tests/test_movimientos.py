# -*- coding: utf-8 -*-
"""
Pruebas del lector genérico de estados de cuenta.

El texto de prueba imita la estructura de un estado de cuenta real (formato
Mercury) pero con datos inventados: ningún dato de cliente entra al repositorio.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from movimientos import (  # noqa: E402
    conciliar,
    detectar_fecha,
    es_linea_resumen,
    extraer_montos,
    leer_totales_control,
    limpiar_linea,
    parsear_lineas,
)


# Estructura real: la fecha aparece una sola vez y los movimientos del día
# cuelgan de ella; el último renglón de cada día trae además el saldo; el
# signo negativo es EN DASH (U+2013); hay glifos de iconos en el rango de uso
# privado (U+EA01, U+EA04) pegados a la descripción.
ESTADO_DE_CUENTA = """\
March 2026 statement
March 1, 2026-March 31, 2026 (31 days)
Account activity
Beginning Balance $10,000.00
Total withdrawals -$1,530.75
Including intl. transaction fees of $2.50
Total deposits $3,200.00
Statement balance $11,669.25
All Transactions /
Date (UTC) Description Type Amount End of Day Balance
Mar 03 ACME CORP  Wire $3,000.00 $13,000.00
Mar 07 Northwind Ltd  Wire $200.00
Cloudsoft  ••6358 –$1,200.00 $12,000.00
Mar 12 Skyline Air  ••6358 –$328.25
Intl. Transaction Fee  Intl. Transaction Fee –$2.50 $11,669.25
Total $11,669.25
"""


def _lineas():
    return ESTADO_DE_CUENTA.splitlines()


# ---------------------------------------------------------------------------
# Normalización
# ---------------------------------------------------------------------------

def test_limpiar_linea_convierte_en_dash_a_guion_ascii():
    # Este era el defecto que hacía que un retiro se leyera como depósito.
    assert limpiar_linea("Pago –$3,259.32") == "Pago -$3,259.32"


def test_limpiar_linea_elimina_glifos_de_iconos():
    assert "" not in limpiar_linea("Cloudsoft  ••6358")


def test_limpiar_linea_normaliza_espacios_no_rompibles():
    assert limpiar_linea("ACME  CORP") == "ACME CORP"


# ---------------------------------------------------------------------------
# Montos
# ---------------------------------------------------------------------------

def test_extraer_montos_respeta_el_orden_de_aparicion():
    assert extraer_montos("ACME CORP Wire $650.00 $18,922.25") == [650.00, 18922.25]


def test_extraer_montos_lee_el_signo_negativo():
    assert extraer_montos(limpiar_linea("Cargo –$1,200.00")) == [-1200.00]


def test_extraer_montos_interpreta_parentesis_como_negativo():
    assert extraer_montos("Ajuste (500.00)") == [-500.00]


def test_extraer_montos_ignora_digitos_que_no_son_importes():
    # "••6358" son los últimos dígitos de la tarjeta, no un monto; exigir los
    # dos decimales es lo que evita confundirlos.
    assert extraer_montos("Cloudsoft ••6358") == []


def test_extraer_montos_acepta_importes_sin_separador_de_miles():
    assert extraer_montos("Comision 47.46") == [47.46]


# ---------------------------------------------------------------------------
# Fechas
# ---------------------------------------------------------------------------

def test_detectar_fecha_con_mes_en_ingles():
    f = detectar_fecha("Mar 03 ACME CORP Wire $3,000.00")
    assert (f.mes, f.dia) == (3, 3)
    assert f.resto.startswith("ACME CORP")


def test_detectar_fecha_con_mes_en_espanol():
    f = detectar_fecha("15 Abr Pago de servicios 200.00")
    assert (f.mes, f.dia) == (4, 15)


def test_detectar_fecha_iso_usa_el_anio_del_documento():
    f = detectar_fecha("Mar 03 ACME CORP")
    assert f.iso(2026) == "2026-03-03"


def test_formato_numerico_ambiguo_se_lee_como_mes_dia_por_defecto():
    # 04/05 en un banco de EE.UU. es 5 de abril, no 4 de mayo.
    f = detectar_fecha("04/05/2026 Cargo 10.00")
    assert (f.mes, f.dia, f.anio) == (4, 5, 2026)


def test_formato_numerico_ambiguo_respeta_la_convencion_dia_mes():
    f = detectar_fecha("04/05/2026 Cargo 10.00", dia_mes_primero=True)
    assert (f.mes, f.dia) == (5, 4)


def test_dia_mayor_a_doce_resuelve_la_ambiguedad_solo():
    f = detectar_fecha("17/04/2026 Cargo 10.00")
    assert (f.mes, f.dia) == (4, 17)


# ---------------------------------------------------------------------------
# Líneas de resumen
# ---------------------------------------------------------------------------

def test_reconoce_lineas_de_resumen():
    assert es_linea_resumen("Beginning Balance $10,000.00")
    assert es_linea_resumen("Total deposits $3,200.00")
    assert es_linea_resumen("Statement balance $11,669.25")


def test_la_nota_de_comisiones_incluidas_no_es_un_movimiento():
    # Es informativa: esas comisiones YA están dentro de los retiros. Contarla
    # otra vez descuadra la conciliación.
    assert es_linea_resumen("Including intl. transaction fees of $2.50")


def test_una_linea_de_movimiento_no_se_confunde_con_resumen():
    assert not es_linea_resumen("Mar 03 ACME CORP Wire $3,000.00")


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------

def test_extrae_todos_los_movimientos_y_ninguno_de_resumen():
    movs = parsear_lineas(_lineas(), anio_default=2026)
    assert len(movs) == 5


def test_hereda_la_fecha_en_los_movimientos_que_no_la_traen():
    movs = parsear_lineas(_lineas(), anio_default=2026)
    northwind = next(m for m in movs if "Northwind" in m.descripcion)
    cloudsoft = next(m for m in movs if "Cloudsoft" in m.descripcion)
    assert northwind.fecha_iso == "2026-03-07"
    assert cloudsoft.fecha_iso == "2026-03-07"  # cuelga del mismo día


def test_toma_el_monto_del_movimiento_y_no_el_saldo_del_dia():
    # "ACME CORP Wire $3,000.00 $13,000.00" -> el movimiento son 3,000.00.
    movs = parsear_lineas(_lineas(), anio_default=2026)
    acme = next(m for m in movs if "ACME" in m.descripcion)
    assert acme.monto == 3000.00


def test_los_retiros_quedan_con_signo_negativo():
    movs = parsear_lineas(_lineas(), anio_default=2026)
    cloudsoft = next(m for m in movs if "Cloudsoft" in m.descripcion)
    assert cloudsoft.monto == -1200.00
    assert not cloudsoft.es_entrada


def test_la_descripcion_queda_limpia_de_montos_y_glifos():
    movs = parsear_lineas(_lineas(), anio_default=2026)
    acme = next(m for m in movs if "ACME" in m.descripcion)
    assert "$" not in acme.descripcion
    assert "" not in acme.descripcion


# ---------------------------------------------------------------------------
# Totales de control y conciliación
# ---------------------------------------------------------------------------

def test_lee_los_totales_de_control_del_documento():
    t = leer_totales_control(_lineas())
    assert t.saldo_inicial == 10000.00
    assert t.total_entradas == 3200.00
    assert t.total_salidas == -1530.75
    assert t.saldo_final == 11669.25


def test_la_conciliacion_cuadra_con_el_documento():
    movs = parsear_lineas(_lineas(), anio_default=2026)
    c = conciliar(movs, leer_totales_control(_lineas()))
    assert c.verificable
    assert c.cuadra, c.mensajes
    assert c.entradas_extraidas == 3200.00
    assert c.salidas_extraidas == -1530.75


def test_la_conciliacion_detecta_un_movimiento_faltante():
    movs = parsear_lineas(_lineas(), anio_default=2026)
    movs = [m for m in movs if "Skyline" not in m.descripcion]  # se "pierde" uno
    c = conciliar(movs, leer_totales_control(_lineas()))
    assert not c.cuadra
    # Negativa: se extrajo MENOS de lo que declara el documento — falta un cargo.
    assert c.diferencia_salidas == -328.25
    assert any("no cuadran" in m for m in c.mensajes)


def test_sin_totales_en_el_documento_la_lectura_se_marca_no_verificable():
    lineas = [l for l in _lineas() if not es_linea_resumen(l)]
    movs = parsear_lineas(lineas, anio_default=2026)
    c = conciliar(movs, leer_totales_control(lineas))
    assert not c.verificable
    assert not c.cuadra
    assert any("no declara totales" in m for m in c.mensajes)
