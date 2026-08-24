import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.models import EntidadExtranjera
from engine.refipres import (
    calcular_ingreso_transparente_4b,
    clasificar_entidad,
    determinar_refipre,
    evaluar_excepcion_actividad_empresarial,
    prueba_tasa_75,
)


def _entidad(**overrides) -> EntidadExtranjera:
    base = dict(
        id=1, contribuyente_id=1, nombre="Foreign Co", pais_residencia="KY",
        es_transparente_fiscal=False, tiene_sede_direccion_efectiva_en_mexico=False,
        porcentaje_participacion=1.0, ingresos_totales_entidad_mxn=1_000_000,
        ingresos_pasivos_entidad_mxn=1_000_000, deducciones_autorizadas_entidad_mxn=200_000,
        ingresos_fuente_mexicana_entidad_mxn=0, impuesto_pagado_extranjero_entidad_mxn=0,
        tasa_efectiva_extranjera=0.0,
    )
    base.update(overrides)
    return EntidadExtranjera(**base)


def test_prueba_tasa_75_umbral():
    r = prueba_tasa_75(tasa_efectiva_extranjera=0.20, tasa_isr_mexico=0.30)
    assert r.umbral_75_por_ciento == 0.225
    assert r.es_refipre_por_tasa is True  # 20% < 22.5%

    r2 = prueba_tasa_75(tasa_efectiva_extranjera=0.25, tasa_isr_mexico=0.30)
    assert r2.es_refipre_por_tasa is False  # 25% > 22.5%


def test_clasificar_entidad_4a_residente_mexico():
    e = _entidad(tiene_sede_direccion_efectiva_en_mexico=True)
    r = clasificar_entidad(e)
    assert r.residente_mexico_4a is True
    assert r.aplica_refipres is False


def test_clasificar_entidad_4b_transparente():
    e = _entidad(es_transparente_fiscal=True)
    r = clasificar_entidad(e)
    assert r.transparente_4b is True
    assert r.aplica_refipres is False


def test_clasificar_entidad_opaca_analiza_refipres():
    e = _entidad()
    r = clasificar_entidad(e)
    assert r.aplica_refipres is True


def test_excepcion_actividad_empresarial_aplica_con_pocos_ingresos_pasivos():
    e = _entidad(ingresos_pasivos_entidad_mxn=100_000, ingresos_totales_entidad_mxn=1_000_000)
    r = evaluar_excepcion_actividad_empresarial(e)
    assert r.aplica_excepcion is True  # 10% pasivos, bajo el límite de 20%


def test_excepcion_no_aplica_si_pasivos_exceden_20_por_ciento():
    e = _entidad(ingresos_pasivos_entidad_mxn=300_000, ingresos_totales_entidad_mxn=1_000_000)
    r = evaluar_excepcion_actividad_empresarial(e)
    assert r.aplica_excepcion is False


def test_excepcion_no_aplica_si_mas_de_50_por_ciento_es_fuente_mexicana():
    e = _entidad(
        ingresos_pasivos_entidad_mxn=50_000,
        ingresos_totales_entidad_mxn=1_000_000,
        ingresos_fuente_mexicana_entidad_mxn=600_000,
    )
    r = evaluar_excepcion_actividad_empresarial(e)
    assert r.aplica_excepcion is False


def test_determinar_refipre_completo_es_refipre():
    # Entidad opaca, 100% pasiva (no aplica excepción empresarial),
    # tasa efectiva extranjera de 10% (< 22.5% umbral) -> SÍ es REFIPRE.
    e = _entidad(
        ingresos_totales_entidad_mxn=1_000_000,
        ingresos_pasivos_entidad_mxn=1_000_000,
        deducciones_autorizadas_entidad_mxn=200_000,  # utilidad fiscal = 800,000
        impuesto_pagado_extranjero_entidad_mxn=80_000,  # tasa efectiva = 80,000/800,000=10%
        tasa_efectiva_extranjera=None,
        porcentaje_participacion=0.5,
    )
    r = determinar_refipre(e, tasa_isr_mexico=0.30)
    assert r.es_refipre is True
    # ingreso gravable = utilidad fiscal (800,000) * 50% = 400,000
    assert r.ingreso_gravable_mxn == 400_000
    # impuesto acreditable proporcional = 80,000 * 50% = 40,000; tope MX = 400,000*30%=120,000 -> no topa
    assert r.impuesto_extranjero_acreditable_mxn == 40_000


def test_determinar_refipre_no_aplica_por_tasa_alta():
    e = _entidad(
        ingresos_totales_entidad_mxn=1_000_000,
        ingresos_pasivos_entidad_mxn=1_000_000,
        deducciones_autorizadas_entidad_mxn=200_000,
        impuesto_pagado_extranjero_entidad_mxn=240_000,  # tasa efectiva = 240,000/800,000=30%
        tasa_efectiva_extranjera=None,
        porcentaje_participacion=1.0,
    )
    r = determinar_refipre(e, tasa_isr_mexico=0.30)
    assert r.es_refipre is False
    assert r.ingreso_gravable_mxn == 0.0


def test_calcular_ingreso_transparente_4b():
    e = _entidad(
        es_transparente_fiscal=True,
        ingresos_totales_entidad_mxn=1_000_000,
        deducciones_autorizadas_entidad_mxn=400_000,  # utilidad fiscal = 600,000
        impuesto_pagado_extranjero_entidad_mxn=60_000,
        porcentaje_participacion=0.25,
    )
    r = calcular_ingreso_transparente_4b(e, tasa_isr_mexico=0.30)
    # ingreso gravable = 600,000 * 25% = 150,000
    assert r.ingreso_gravable_mxn == 150_000
    # impuesto proporcional = 60,000*25%=15,000; tope MX=150,000*30%=45,000 -> no topa
    assert r.impuesto_extranjero_acreditable_mxn == 15_000
