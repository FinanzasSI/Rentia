# -*- coding: utf-8 -*-
"""Pruebas de los catálogos de captura de entidades extranjeras."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from catalogos import (  # noqa: E402
    CODIGO_POR_NOMBRE,
    PAISES,
    codigo_pais,
    etiqueta_pais,
    formatear_porcentaje,
    opciones_pais,
    pais_desde_etiqueta,
    parsear_porcentaje,
    regimen_aplicable,
)


# ---------------------------------------------------------------------------
# Países
# ---------------------------------------------------------------------------

def test_los_codigos_de_pais_son_unicos():
    codigos = [c for c, _ in PAISES]
    assert len(codigos) == len(set(codigos))


def test_los_nombres_de_pais_son_unicos():
    nombres = [n for _, n in PAISES]
    assert len(nombres) == len(set(nombres))


def test_los_codigos_son_iso_de_dos_letras():
    assert all(len(c) == 2 and c.isupper() for c, _ in PAISES)


def test_estan_las_jurisdicciones_habituales_del_analisis():
    for codigo in ("US", "KY", "VG", "PA", "LU", "NL", "CH", "SG", "HK", "IE", "BM", "MX"):
        assert codigo in {c for c, _ in PAISES}, codigo


def test_la_etiqueta_muestra_el_codigo_de_pais():
    assert etiqueta_pais("Estados Unidos") == "Estados Unidos · US"


def test_la_etiqueta_respeta_un_pais_fuera_del_catalogo():
    # Datos viejos capturados como texto libre no deben perderse.
    assert etiqueta_pais("Kryptonia") == "Kryptonia"


def test_de_la_etiqueta_se_recupera_solo_el_nombre():
    # Es lo que se guarda en la base, para no romper reportes ni cálculos.
    assert pais_desde_etiqueta("Islas Caimán · KY") == "Islas Caimán"


def test_un_pais_guardado_fuera_del_catalogo_sigue_disponible_al_editar():
    opciones = opciones_pais(incluir="Kryptonia")
    assert opciones[0] == "Kryptonia"


def test_un_pais_del_catalogo_no_se_duplica_en_las_opciones():
    opciones = opciones_pais(incluir="Panamá")
    assert opciones.count("Panamá · PA") == 1
    assert "Panamá" not in opciones


def test_codigo_pais_devuelve_vacio_si_no_esta_en_catalogo():
    assert codigo_pais("Kryptonia") == ""


# ---------------------------------------------------------------------------
# Porcentaje de participación
# ---------------------------------------------------------------------------

def test_un_numero_suelto_se_lee_como_porcentaje():
    r = parsear_porcentaje("35")
    assert r.fraccion == 0.35
    assert r.texto_interpretado == "35%"


def test_con_signo_de_porcentaje_da_lo_mismo():
    assert parsear_porcentaje("35%").fraccion == 0.35


def test_acepta_decimales_con_punto_y_con_coma():
    assert parsear_porcentaje("12.5%").fraccion == 0.125
    assert parsear_porcentaje("12,5%").fraccion == 0.125


def test_acepta_espacios_alrededor():
    assert parsear_porcentaje("  40 % ").fraccion == 0.40


def test_un_valor_entre_cero_y_uno_sin_signo_se_marca_ambiguo():
    # "0.35" literalmente es 0.35%, pero casi siempre se quiso decir 35%.
    # Se interpreta al pie de la letra y se avisa, en vez de adivinar.
    r = parsear_porcentaje("0.35")
    assert r.fraccion == 0.0035
    assert r.ambiguo


def test_el_mismo_valor_con_signo_ya_no_es_ambiguo():
    r = parsear_porcentaje("0.35%")
    assert r.fraccion == 0.0035
    assert not r.ambiguo


def test_un_valor_normal_no_se_marca_ambiguo():
    assert not parsear_porcentaje("35").ambiguo


def test_cien_por_ciento_es_valido():
    assert parsear_porcentaje("100").fraccion == 1.0


def test_mas_de_cien_por_ciento_se_rechaza():
    r = parsear_porcentaje("150")
    assert r.fraccion is None
    assert "mayor que 100" in r.error


def test_texto_que_no_es_numero_se_rechaza_con_instruccion():
    r = parsear_porcentaje("mayoría")
    assert r.fraccion is None
    assert r.error


def test_vacio_no_es_error_solo_es_vacio():
    r = parsear_porcentaje("")
    assert r.fraccion is None
    assert not r.error


def test_formatear_para_precargar_el_campo_al_editar():
    assert formatear_porcentaje(0.35) == "35%"
    assert formatear_porcentaje(0.125) == "12.5%"
    assert formatear_porcentaje(None) == ""


def test_ida_y_vuelta_del_porcentaje():
    for original in ("35%", "12.5%", "100%", "0.5%"):
        assert formatear_porcentaje(parsear_porcentaje(original).fraccion) == original


# ---------------------------------------------------------------------------
# Cascada de régimen — el orden es el de la ley
# ---------------------------------------------------------------------------

def test_sede_en_mexico_manda_sobre_todo_lo_demas():
    # 4-A se evalúa primero: aunque la entidad sea transparente, si tiene sede
    # de dirección efectiva en México deja de analizarse bajo 4-B.
    r = regimen_aplicable(sede_en_mexico=True, transparente=True)
    assert r.clave == "4A"
    assert "4-A" in r.articulo


def test_transparente_sin_sede_en_mexico_cae_en_4b():
    r = regimen_aplicable(sede_en_mexico=False, transparente=True)
    assert r.clave == "4B"
    assert "4-B" in r.articulo


def test_opaca_sin_sede_en_mexico_va_a_refipres():
    r = regimen_aplicable(sede_en_mexico=False, transparente=False)
    assert r.clave == "opaca"
    assert "176" in r.articulo


def test_cada_regimen_explica_su_consecuencia():
    for sede in (True, False):
        for transp in (True, False):
            r = regimen_aplicable(sede, transp)
            assert r.titulo and r.articulo and r.consecuencia


def test_la_cascada_coincide_con_el_motor_de_calculo():
    # El catálogo no debe contradecir a engine.refipres.clasificar_entidad.
    from engine.models import EntidadExtranjera
    from engine.refipres import clasificar_entidad

    for sede in (True, False):
        for transp in (True, False):
            entidad = EntidadExtranjera(
                id=None, contribuyente_id=1, nombre="X", pais_residencia="Y",
                es_transparente_fiscal=transp,
                tiene_sede_direccion_efectiva_en_mexico=sede,
            )
            motor = clasificar_entidad(entidad)
            catalogo = regimen_aplicable(sede, transp)
            assert catalogo.clave == "4A" if motor.residente_mexico_4a else True
            if motor.residente_mexico_4a:
                assert catalogo.clave == "4A"
            elif motor.transparente_4b:
                assert catalogo.clave == "4B"
            else:
                assert catalogo.clave == "opaca"


def test_el_aviso_de_ambiguedad_ofrece_la_otra_lectura():
    # Quien escribe "0.35" casi siempre quiere decir 35%, no 0.35%. El aviso
    # tiene que ofrecer esa otra lectura; si repitiera el mismo valor que va a
    # guardar, no ayudaría a decidir nada.
    r = parsear_porcentaje("0.35")
    assert r.texto_interpretado == "0.35%"
    assert r.alternativa_pct == 35
    assert r.alternativa_pct != r.fraccion * 100


def test_sin_ambiguedad_no_hay_lectura_alternativa():
    assert parsear_porcentaje("35").alternativa_pct is None
    assert parsear_porcentaje("0.35%").alternativa_pct is None
