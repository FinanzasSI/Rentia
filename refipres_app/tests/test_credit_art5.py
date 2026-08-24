import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.credit_art5 import (
    calcular_acreditamiento_directo,
    calcular_acreditamiento_indirecto,
    calcular_limite_global,
)


def test_acreditamiento_directo_sin_exceder_tope():
    # Ingreso de 100,000 MXN, tasa MX 30% -> tope de 30,000. Impuesto pagado en el
    # extranjero de 20,000 -> todo acreditable, sin excedente.
    r = calcular_acreditamiento_directo(
        ingreso_mxn=100_000, impuesto_extranjero_pagado_mxn=20_000, tasa_isr_mexico=0.30
    )
    assert r.isr_mexicano_atribuible_ingreso == 30_000
    assert r.monto_acreditable == 20_000
    assert r.excedente_no_acreditable == 0.0
    assert r.limitado_por_tope is False


def test_acreditamiento_directo_topado():
    # Impuesto extranjero pagado (40,000) excede el tope mexicano (30,000):
    # solo se acredita hasta el tope, el resto no es acreditable (aunque puede
    # en algunos casos llevarse a ejercicios futuros, no modelado aquí).
    r = calcular_acreditamiento_directo(
        ingreso_mxn=100_000, impuesto_extranjero_pagado_mxn=40_000, tasa_isr_mexico=0.30
    )
    assert r.isr_mexicano_atribuible_ingreso == 30_000
    assert r.monto_acreditable == 30_000
    assert r.excedente_no_acreditable == 10_000
    assert r.limitado_por_tope is True


def test_acreditamiento_indirecto_rechaza_tenencia_insuficiente():
    r = calcular_acreditamiento_indirecto(
        dividendo_percibido_mxn=50_000,
        utilidad_fiscal_sociedad_extranjera_mxn=500_000,
        isr_pagado_sociedad_extranjera_mxn=100_000,
        porcentaje_tenencia_accionaria=0.05,
        tasa_isr_mexico=0.30,
    )
    assert r.cumple_requisito_tenencia is False
    assert r.monto_acreditable == 0.0


def test_acreditamiento_indirecto_calcula_proporcional():
    # Dividendo de 50,000 sobre utilidad fiscal de 500,000 => 10% de la utilidad.
    # ISR corporativo pagado 100,000 => proporcional = 10,000.
    # Tope mexicano = 50,000 * 30% = 15,000 -> no topa, se acredita 10,000.
    r = calcular_acreditamiento_indirecto(
        dividendo_percibido_mxn=50_000,
        utilidad_fiscal_sociedad_extranjera_mxn=500_000,
        isr_pagado_sociedad_extranjera_mxn=100_000,
        porcentaje_tenencia_accionaria=0.20,
        tasa_isr_mexico=0.30,
    )
    assert r.cumple_requisito_tenencia is True
    assert r.isr_corporativo_extranjero_proporcional == 10_000
    assert r.monto_acreditable == 10_000


def test_limite_global():
    limite = calcular_limite_global(
        isr_mexicano_total_del_ejercicio=300_000,
        total_ingresos_gravables_mxn=1_000_000,
        total_ingresos_fuente_extranjera_mxn=200_000,
        suma_acreditamientos_por_bolsa=100_000,
    )
    # ISR atribuible a extranjero = 300,000 * (200,000/1,000,000) = 60,000
    # La suma de acreditamientos por bolsa (100,000) excede ese tope -> se limita a 60,000.
    assert limite == 60_000
