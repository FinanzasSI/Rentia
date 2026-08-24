# -*- coding: utf-8 -*-
"""Pruebas del clasificador de movimientos."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from clasificacion import (  # noqa: E402
    clasificar,
    clasificar_movimiento,
    clave_comercio,
    regla_desde_decision,
    resumir,
)
from movimientos import Movimiento  # noqa: E402


def mov(descripcion, monto):
    return Movimiento(
        fecha_texto="", descripcion=descripcion, monto=monto, linea_original=descripcion
    )


def destino_de(descripcion, monto):
    m = mov(descripcion, monto)
    clasificar_movimiento(m)
    return m.destino


# ---------------------------------------------------------------------------
# El defecto de las subcadenas
# ---------------------------------------------------------------------------

def test_current_balance_no_es_arrendamiento():
    # La heurística anterior buscaba "rent" como subcadena y clasificaba
    # "Current balance" como ingreso por arrendamiento.
    assert destino_de("Current balance", 5000.00) != "ingreso_directo"


def test_parent_company_no_es_arrendamiento():
    assert destino_de("Parent company transfer", 900.00) != "ingreso_directo"


def test_ingreso_por_arrendamiento_si_se_reconoce():
    m = mov("Rental income - Suite 4B", 1500.00)
    clasificar_movimiento(m)
    assert m.destino == "ingreso_directo"
    assert m.tipo_ingreso == "arrendamiento"


# ---------------------------------------------------------------------------
# Ignorar: los movimientos que no son ingreso ni gasto
# ---------------------------------------------------------------------------

def test_pago_de_tarjeta_de_credito_se_ignora():
    # Es la liquidación de un saldo, no un gasto. Tratarlo como gasto y además
    # cargar el estado de cuenta de la tarjeta deduce el mismo dinero dos veces.
    assert destino_de("Mercury Credit Credit Account Payment", -3259.32) == "ignorar"


def test_traspaso_entre_cuentas_propias_se_ignora():
    assert destino_de("Internal transfer to savings", -2000.00) == "ignorar"


def test_aportacion_de_capital_se_ignora():
    assert destino_de("Capital contribution", 50000.00) == "ignorar"


def test_disposicion_de_prestamo_se_ignora():
    assert destino_de("Loan proceeds", 25000.00) == "ignorar"


def test_el_pago_de_tarjeta_gana_sobre_cualquier_categoria_de_gasto():
    # Debe atraparse antes que las reglas de gasto, sin importar el orden.
    m = mov("Credit Card Payment - Microsoft Card", -1000.00)
    clasificar_movimiento(m)
    assert m.destino == "ignorar"


# ---------------------------------------------------------------------------
# Ingresos
# ---------------------------------------------------------------------------

def test_wire_recibido_es_ingreso_de_la_entidad():
    m = mov("ACME CORP Wire", 5000.00)
    clasificar_movimiento(m)
    assert m.destino == "ingreso_entidad"
    assert m.categoria == "Ingresos por servicios / facturación"


def test_intereses_son_ingreso_directo_del_contribuyente():
    m = mov("Interest income", 320.00)
    clasificar_movimiento(m)
    assert m.destino == "ingreso_directo"
    assert m.tipo_ingreso == "intereses"


def test_dividendos_son_ingreso_directo_del_contribuyente():
    m = mov("Dividend payment AAPL", 120.00)
    clasificar_movimiento(m)
    assert m.tipo_ingreso == "dividendos"


def test_cashback_es_ingreso_de_la_entidad():
    assert destino_de("Mercury IO Cashback Credit Cashback Deposit", 47.46) == "ingreso_entidad"


# ---------------------------------------------------------------------------
# Gastos
# ---------------------------------------------------------------------------

def test_software_se_categoriza():
    m = mov("Microsoft", -1788.63)
    clasificar_movimiento(m)
    assert m.destino == "gasto_entidad"
    assert m.categoria == "Software y servicios en la nube"


def test_viajes_se_categoriza():
    m = mov("Airbnb", -463.57)
    clasificar_movimiento(m)
    assert m.categoria == "Viajes y hospedaje"


def test_comision_bancaria_se_categoriza():
    m = mov("Intl. Transaction Fee", -0.52)
    clasificar_movimiento(m)
    assert m.categoria == "Comisiones y servicios bancarios"


# ---------------------------------------------------------------------------
# El signo importa
# ---------------------------------------------------------------------------

def test_un_reembolso_de_aerolinea_no_se_registra_como_gasto():
    # Mismo comercio, signo contrario: una entrada no puede ser un gasto.
    m = mov("United Airlines", 40.00)
    clasificar_movimiento(m)
    assert m.destino != "gasto_entidad"


def test_un_cargo_de_aerolinea_si_es_gasto():
    assert destino_de("United Airlines", -40.00) == "gasto_entidad"


# ---------------------------------------------------------------------------
# Lo desconocido no se adivina
# ---------------------------------------------------------------------------

def test_comercio_desconocido_queda_sin_clasificar():
    assert destino_de("Ant*Wan", -6.50) == "sin_clasificar"


def test_el_resumen_bloquea_el_guardado_si_hay_sin_clasificar():
    movs = clasificar([mov("Ant*Wan", -6.50), mov("Microsoft", -100.00)])
    r = resumir(movs)
    assert r.n_sin_clasificar == 1
    assert not r.listo_para_guardar


def test_el_resumen_permite_guardar_cuando_todo_esta_resuelto():
    movs = clasificar([mov("Airbnb", -100.00), mov("ACME Wire", 500.00)])
    assert resumir(movs).listo_para_guardar


# ---------------------------------------------------------------------------
# Reglas aprendidas
# ---------------------------------------------------------------------------

def test_clave_comercio_quita_folio_y_digitos_de_tarjeta():
    assert clave_comercio("3180 Johnny Rockets Ho ••6358") == "johnny rockets ho"


def test_clave_comercio_quita_sufijos_societarios():
    assert "llc" not in clave_comercio("Northwind Traders LLC")


def test_una_decision_manual_se_vuelve_regla_reutilizable():
    regla = regla_desde_decision("Ant*Wan ••6358", "gasto_entidad", categoria="Alimentos y consumos")
    m = mov("Ant*Wan ••1234", -12.00)          # otro número de tarjeta
    clasificar_movimiento(m, reglas_usuario=[regla])
    assert m.destino == "gasto_entidad"
    assert m.categoria == "Alimentos y consumos"


def test_la_regla_del_usuario_gana_sobre_el_catalogo_base():
    # El catálogo diría "Software y servicios en la nube"; el usuario decidió otra cosa.
    regla = regla_desde_decision("Microsoft", "gasto_entidad", categoria="Licencias de terceros")
    m = mov("Microsoft", -500.00)
    clasificar_movimiento(m, reglas_usuario=[regla])
    assert m.categoria == "Licencias de terceros"
    assert m.regla_aplicada.startswith("usuario")


def test_una_descripcion_demasiado_corta_no_genera_regla():
    # Evita crear una regla basura que luego haga match con todo.
    assert regla_desde_decision("••6358", "gasto_entidad") is None
