"""
App interna: ingresos de fuente extranjera y REFIPRES (LISR).

Ejecutar con:  streamlit run app.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
import streamlit as st

from db import get_conn, init_db
from engine.calculator import calcular_todo
from engine.cap_ix_fisica import ADVERTENCIA_FUNDAMENTO_LEGAL, calcular_cap_ix_otros_ingresos
from engine.dividendos_cap_ix import DividendoExtranjero, TASA_ADICIONAL_ART_140, calcular_dividendos_cap_ix
from engine.inflation import calcular_ajuste_anual_inflacion
from engine.lotes_extranjeros import (
    LoteVentaExtranjero,
    construir_ganancias_capital_desde_lotes,
    resumen_lotes_en_dolares,
)
from engine.models import (
    Contribuyente,
    EntidadExtranjera,
    GananciaCapitalExtranjera,
    GastoEntidadExtranjera,
    IngresoFuenteExtranjera,
    TipoContribuyente,
    TipoIngreso,
)
from engine.tipo_cambio import TablaTipoCambio
from extractor import (
    COLUMNAS_ESPERADAS,
    COLUMNAS_GANANCIA_CAPITAL,
    extraer_de_excel,
    extraer_ganancias_capital_de_pdf,
    extraer_ingresos_de_estado_cuenta_pdf,
    plantilla_vacia,
    plantilla_vacia_ganancia_capital,
)
from movimientos import parsear_estado_cuenta_csv, parsear_estado_cuenta_pdf
from clasificacion import (
    ETIQUETA_DESTINO,
    cargar_reglas_usuario,
    clasificar,
    guardar_regla,
    resumir,
)
from report import generar_reporte_excel

MESES_ES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]

st.set_page_config(page_title="Rentia — Ingresos extranjeros y REFIPRES", page_icon="🌐", layout="wide")
init_db()

# ---------------------------------------------------------------------
# Estilo visual — marca Rentia (tema + CSS)
# ---------------------------------------------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Sora:wght@600;700;800&family=Public+Sans:wght@400;500;600&display=swap');

    html, body, [class*="css"] {
        font-family: 'Public Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    }

    .block-container {
        padding-top: 1.6rem;
        padding-bottom: 3rem;
        max-width: 1250px;
    }

    /* Oculta el pie "Made with Streamlit" pero conserva el menú superior */
    footer {visibility: hidden;}

    /* ---- Encabezado tipo "hero" ---- */
    .app-hero {
        display: flex;
        align-items: center;
        gap: 0.9rem;
        padding: 1.1rem 1.4rem;
        margin-bottom: 0.9rem;
        border-radius: 14px;
        background: linear-gradient(135deg, #0E6B57 0%, #12A587 100%);
        box-shadow: 0 2px 10px rgba(14, 107, 87, 0.2);
    }
    .app-hero-icon {
        width: 46px;
        height: 46px;
        border-radius: 50%;
        background: rgba(255, 255, 255, 0.16);
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
    }
    .app-hero-title {
        color: #FFFFFF;
        font-family: 'Sora', sans-serif;
        font-size: 1.5rem;
        font-weight: 800;
        letter-spacing: -0.01em;
        margin: 0;
    }
    .app-hero-title span { color: #BEF0DF; }
    .app-hero-subtitle {
        color: #D7F2EA;
        font-size: 0.85rem;
        font-weight: 500;
        margin-top: 0.15rem;
    }

    /* ---- Banner de cliente activo ---- */
    .client-banner {
        display: flex;
        align-items: center;
        gap: 0.6rem;
        flex-wrap: wrap;
        padding: 0.7rem 1.1rem;
        margin-bottom: 1.1rem;
        border-radius: 10px;
        background: #E9F7F3;
        border: 1px solid #CFEBE2;
    }
    .client-banner-name {
        font-family: 'Sora', sans-serif;
        font-weight: 700;
        font-size: 1.05rem;
        color: #0E2A24;
    }
    .client-banner-sep { color: #94A3B8; }
    .client-banner-ejercicio { color: #33463F; font-weight: 500; }
    .client-badge {
        margin-left: auto;
        padding: 0.2rem 0.7rem;
        border-radius: 999px;
        color: #FFFFFF;
        font-size: 0.78rem;
        font-weight: 700;
        letter-spacing: 0.02em;
        text-transform: uppercase;
    }

    /* ---- Encabezados de sección (####) dentro de cada pestaña ---- */
    h4 {
        margin-top: 1.6rem !important;
        padding-bottom: 0.35rem;
        border-bottom: 2px solid #DCEBE6;
        color: #0E2A24 !important;
        font-family: 'Sora', sans-serif !important;
        font-weight: 700 !important;
    }
    h3 { color: #0E2A24 !important; font-family: 'Sora', sans-serif !important; font-weight: 700 !important; }

    /* ---- Tarjetas de métricas (st.metric) ---- */
    div[data-testid="stMetric"] {
        background: #FFFFFF;
        border: 1px solid #DCEBE6;
        border-radius: 12px;
        padding: 0.9rem 1.1rem 0.7rem 1.1rem;
        box-shadow: 0 1px 3px rgba(14, 42, 36, 0.05);
    }
    div[data-testid="stMetricLabel"] { color: #64748B; font-weight: 600; font-size: 0.82rem; }
    div[data-testid="stMetricValue"] { color: #0E2A24; font-family: 'Sora', sans-serif; font-weight: 700; }

    /* ---- Pestañas ---- */
    div[data-baseweb="tab-list"] {
        gap: 2px;
        border-bottom: 2px solid #DCEBE6;
    }
    button[data-baseweb="tab"] {
        font-weight: 600;
        font-size: 0.92rem;
        padding: 0.55rem 1rem;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        color: #0E6B57;
    }
    div[data-baseweb="tab-highlight"] {
        background-color: #12A587 !important;
        height: 3px;
    }

    /* ---- Botones ---- */
    .stButton > button, .stDownloadButton > button {
        border-radius: 8px;
        font-weight: 600;
        border: 1px solid #CBD5E1;
    }
    .stButton > button[kind="primary"], .stDownloadButton > button {
        background: #0E6B57;
        border-color: #0E6B57;
    }
    .stButton > button[kind="primary"]:hover, .stDownloadButton > button:hover {
        background: #0A5646;
        border-color: #0A5646;
    }

    /* ---- Barra lateral ---- */
    section[data-testid="stSidebar"] {
        background: #F6FBF9;
        border-right: 1px solid #DCEBE6;
    }
    .sidebar-brand {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        padding-bottom: 0.6rem;
        margin-bottom: 0.6rem;
        border-bottom: 1px solid #DCEBE6;
    }
    .sidebar-brand-icon {
        width: 30px;
        height: 30px;
        border-radius: 50%;
        background: #0E6B57;
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
    }
    .sidebar-brand-title { font-family: 'Sora', sans-serif; font-weight: 800; font-size: 1.02rem; color: #0E2A24; }
    .sidebar-brand-sub { font-size: 0.72rem; color: #64748B; }

    .progreso-item {
        font-size: 0.85rem;
        padding: 0.18rem 0;
        color: #334155;
    }
    .progreso-count { color: #94A3B8; font-weight: 500; }
    </style>
    """,
    unsafe_allow_html=True,
)

def _rentia_icon_svg(size: int) -> str:
    return (
        f'<svg viewBox="0 0 48 48" width="{size}" height="{size}" fill="none">'
        '<circle cx="24" cy="24" r="15" stroke="white" stroke-width="2.4"/>'
        '<path d="M14 30 L30 14" stroke="white" stroke-width="2.6" stroke-linecap="round"/>'
        '<path d="M21 14 H30 V23" stroke="white" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
        "</svg>"
    )


_RENTIA_ICON_SVG = _rentia_icon_svg(22)
_RENTIA_ICON_SVG_SM = _rentia_icon_svg(16)

DISCLAIMER = (
    "⚠️ **Aviso importante**: esta herramienta es un apoyo de cálculo interno. "
    "No sustituye el análisis de un contador o abogado fiscalista, especialmente "
    "en la calificación de actividad empresarial, sustancia económica, y la "
    "determinación de participación efectiva. Verifica siempre contra el texto "
    "vigente de la LISR y las reglas misceláneas del ejercicio antes de usar "
    "estos resultados en una declaración."
)

st.markdown(
    f"""
    <div class="app-hero">
        <div class="app-hero-icon">{_RENTIA_ICON_SVG}</div>
        <div>
            <div class="app-hero-title">Rentia<span>.</span></div>
            <div class="app-hero-subtitle">Ingresos de fuente extranjera y REFIPRES · Título II / Título IV (Art. 5) y Título VI Cap. I (Arts. 176-178) LISR</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)
st.warning(DISCLAIMER)


# ---------------------------------------------------------------------
# Selección / alta de contribuyente (cliente)
# ---------------------------------------------------------------------
conn = get_conn()
clientes_df = pd.read_sql_query("SELECT * FROM contribuyentes ORDER BY id DESC", conn)

with st.sidebar:
    st.markdown(
        f"""
        <div class="sidebar-brand">
            <div class="sidebar-brand-icon">{_RENTIA_ICON_SVG_SM}</div>
            <div>
                <div class="sidebar-brand-title">Rentia</div>
                <div class="sidebar-brand-sub">Ingresos extranjeros · LISR</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("##### 👤 Cliente")
    opciones = ["➕ Nuevo cliente / ejercicio"] + [
        f"{r.nombre} — {r.ejercicio_fiscal} (id {r.id})" for r in clientes_df.itertuples()
    ]
    seleccion = st.selectbox("Selecciona cliente y ejercicio fiscal", opciones)

    if seleccion == opciones[0]:
        nombre = st.text_input("Nombre / razón social")
        rfc = st.text_input("RFC")
        tipo = st.radio("Tipo de contribuyente", ["Persona física", "Persona moral"])
        ejercicio = st.number_input("Ejercicio fiscal", min_value=2015, max_value=2100, value=2026)
        tasa_default = 0.35 if tipo == "Persona física" else 0.30
        tasa = st.number_input(
            "Tasa ISR de referencia", min_value=0.0, max_value=1.0, value=tasa_default, step=0.01,
            help=(
                "30% para personas morales (Art. 9 LISR, tasa fija). Para personas físicas, la "
                "declaración anual se calcula con la tarifa progresiva del Art. 152 LISR (no una "
                "tasa fija) — aquí se usa 35% por default, la tasa marginal máxima de esa tarifa, "
                "como aproximación conservadora; ajústala si el ingreso gravable total del "
                "contribuyente cae en un tramo distinto de la tarifa."
            ),
        )
        if st.button("Crear cliente / ejercicio"):
            tipo_val = (
                TipoContribuyente.PERSONA_FISICA.value
                if tipo == "Persona física"
                else TipoContribuyente.PERSONA_MORAL.value
            )
            conn.execute(
                "INSERT INTO contribuyentes (nombre, rfc, tipo, ejercicio_fiscal, tasa_isr_aplicable) "
                "VALUES (?, ?, ?, ?, ?)",
                (nombre, rfc, tipo_val, int(ejercicio), float(tasa)),
            )
            conn.commit()
            st.success("Cliente creado. Selecciónalo en la lista de arriba.")
            st.rerun()
        st.stop()
    else:
        idx = opciones.index(seleccion) - 1
        contrib_row = clientes_df.iloc[idx]

contribuyente_id = int(contrib_row["id"])
_tipo_es_fisica = contrib_row["tipo"] == TipoContribuyente.PERSONA_FISICA.value
_tipo_label = "Persona física" if _tipo_es_fisica else "Persona moral"
_tipo_color = "#0E6B57" if _tipo_es_fisica else "#1E3A8A"
st.markdown(
    f"""
    <div class="client-banner">
        <span class="client-banner-name">{contrib_row['nombre']}</span>
        <span class="client-banner-sep">·</span>
        <span class="client-banner-ejercicio">Ejercicio {contrib_row['ejercicio_fiscal']}</span>
        <span class="client-badge" style="background:{_tipo_color}">{_tipo_label}</span>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown("---")
    st.markdown("##### 📋 Progreso de captura")

    def _contar(tabla: str) -> int:
        return conn.execute(
            f"SELECT COUNT(*) FROM {tabla} WHERE contribuyente_id = ?", (contribuyente_id,)
        ).fetchone()[0]

    _progreso = [
        ("1) Ingresos directos", _contar("ingresos_extranjeros")),
        ("2) Entidades extranjeras", _contar("entidades_extranjeras")),
        ("3) Ganancias de capital", _contar("ganancias_capital")),
    ]
    if not _tipo_es_fisica:
        _progreso.append(("4) Ajuste por inflación", _contar("ajuste_inflacion")))
    _progreso += [
        ("7) Cap. IX Otros ingresos", _contar("cap_ix_cuentas")),
        ("8) Cap. IX Dividendos", _contar("dividendos_cap_ix")),
        ("9) Cap. IV — lotes", _contar("lotes_venta_extranjeros")),
    ]
    for _label, _n in _progreso:
        _icono = "✅" if _n else "⬜"
        _detalle = f"({_n})" if _n else ""
        st.markdown(
            f"<div class='progreso-item'>{_icono} {_label} "
            f"<span class='progreso-count'>{_detalle}</span></div>",
            unsafe_allow_html=True,
        )
    st.caption("Cuando tengas al menos un módulo listo, ve a la pestaña 5) para ver el cálculo.")

tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8, tab9 = st.tabs(
    [
        "🌐 1) Ingresos directos",
        "🏢 2) Entidades extranjeras",
        "📈 3) Ganancias de capital",
        "🧮 4) Ajuste inflación",
        "✅ 5) Cálculo y resultado",
        "📂 6) Cargar archivo",
        "💵 7) Cap. IX otros ing.",
        "💰 8) Cap. IX dividendos",
        "📊 9) Cap. IV lotes",
    ]
)

# ---------------------------------------------------------------------
# Tab 1: ingresos directos (captura manual tipo hoja de cálculo)
# ---------------------------------------------------------------------
with tab1:
    st.markdown(
        "Ingresos obtenidos **directamente** del extranjero (sin entidad intermedia): "
        "intereses, dividendos, regalías, ganancias de capital, servicios, arrendamiento, "
        "actividad empresarial, etc. — Título II (personas morales) / Título IV (personas físicas)."
    )
    ingresos_df = pd.read_sql_query(
        "SELECT * FROM ingresos_extranjeros WHERE contribuyente_id = ?",
        conn, params=(contribuyente_id,),
    )
    tipos_ingreso = [t.value for t in TipoIngreso]
    edited = st.data_editor(
        ingresos_df.drop(columns=["id", "contribuyente_id"]) if not ingresos_df.empty else pd.DataFrame(
            columns=[
                "pais_fuente", "tipo_ingreso", "monto_moneda_extranjera", "moneda",
                "tipo_cambio_dof", "impuesto_pagado_extranjero_moneda_extranjera", "descripcion",
            ]
        ),
        num_rows="dynamic",
        column_config={
            "tipo_ingreso": st.column_config.SelectboxColumn(options=tipos_ingreso),
        },
        key="editor_ingresos",
        use_container_width=True,
    )
    if st.button("Guardar ingresos directos"):
        conn.execute("DELETE FROM ingresos_extranjeros WHERE contribuyente_id = ?", (contribuyente_id,))
        for _, r in edited.iterrows():
            if pd.isna(r.get("pais_fuente")):
                continue
            conn.execute(
                "INSERT INTO ingresos_extranjeros "
                "(contribuyente_id, pais_fuente, tipo_ingreso, monto_moneda_extranjera, moneda, "
                "tipo_cambio_dof, impuesto_pagado_extranjero_moneda_extranjera, descripcion) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    contribuyente_id, r["pais_fuente"], r["tipo_ingreso"],
                    float(r["monto_moneda_extranjera"] or 0), r["moneda"] or "MXN",
                    float(r["tipo_cambio_dof"] or 1), float(r["impuesto_pagado_extranjero_moneda_extranjera"] or 0),
                    r.get("descripcion", ""),
                ),
            )
        conn.commit()
        st.success("Ingresos directos guardados.")
        st.rerun()

# ---------------------------------------------------------------------
# Tab 2: entidades extranjeras (REFIPRES / transparencia)
# ---------------------------------------------------------------------
with tab2:
    st.markdown(
        "Entidades o figuras jurídicas extranjeras en las que el contribuyente participa "
        "(fondos, holdings, fideicomisos, etc.) — para el análisis de transparencia "
        "(Art. 4-A/4-B) y REFIPRES (Art. 176-178)."
    )
    entidades_df = pd.read_sql_query(
        "SELECT * FROM entidades_extranjeras WHERE contribuyente_id = ?",
        conn, params=(contribuyente_id,),
    )
    cols_entidad = [
        "nombre", "pais_residencia", "es_transparente_fiscal",
        "tiene_sede_direccion_efectiva_en_mexico", "porcentaje_participacion",
        "ingresos_totales_entidad_mxn", "ingresos_pasivos_entidad_mxn",
        "deducciones_autorizadas_entidad_mxn", "ingresos_fuente_mexicana_entidad_mxn",
        "impuesto_pagado_extranjero_entidad_mxn", "tasa_efectiva_extranjera",
    ]
    st.caption(
        "Deja 'tasa_efectiva_extranjera' vacío para que se aproxime como impuesto pagado / utilidad fiscal."
    )
    edited_ent = st.data_editor(
        entidades_df[cols_entidad] if not entidades_df.empty else pd.DataFrame(columns=cols_entidad),
        num_rows="dynamic",
        key="editor_entidades",
        use_container_width=True,
    )
    if st.button("Guardar entidades extranjeras"):
        conn.execute("DELETE FROM entidades_extranjeras WHERE contribuyente_id = ?", (contribuyente_id,))
        for _, r in edited_ent.iterrows():
            if pd.isna(r.get("nombre")):
                continue
            conn.execute(
                "INSERT INTO entidades_extranjeras "
                "(contribuyente_id, nombre, pais_residencia, es_transparente_fiscal, "
                "tiene_sede_direccion_efectiva_en_mexico, porcentaje_participacion, "
                "ingresos_totales_entidad_mxn, ingresos_pasivos_entidad_mxn, "
                "deducciones_autorizadas_entidad_mxn, ingresos_fuente_mexicana_entidad_mxn, "
                "impuesto_pagado_extranjero_entidad_mxn, tasa_efectiva_extranjera) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    contribuyente_id, r["nombre"], r["pais_residencia"],
                    bool(r.get("es_transparente_fiscal") or False),
                    bool(r.get("tiene_sede_direccion_efectiva_en_mexico") or False),
                    float(r.get("porcentaje_participacion") or 0),
                    float(r.get("ingresos_totales_entidad_mxn") or 0),
                    float(r.get("ingresos_pasivos_entidad_mxn") or 0),
                    float(r.get("deducciones_autorizadas_entidad_mxn") or 0),
                    float(r.get("ingresos_fuente_mexicana_entidad_mxn") or 0),
                    float(r.get("impuesto_pagado_extranjero_entidad_mxn") or 0),
                    None if pd.isna(r.get("tasa_efectiva_extranjera")) else float(r.get("tasa_efectiva_extranjera")),
                ),
            )
        conn.commit()
        st.success("Entidades guardadas.")
        st.rerun()

    st.markdown("---")
    st.markdown("#### Gastos itemizados por entidad (opcional)")
    st.caption(
        "Captura aquí el detalle de gastos/deducciones de una entidad ya guardada (sueldos, renta, "
        "honorarios, depreciación, intereses pagados, etc.). Al guardar, el total sustituye "
        "automáticamente el campo 'deducciones_autorizadas_entidad_mxn' de esa entidad."
    )
    entidades_actuales = pd.read_sql_query(
        "SELECT id, nombre FROM entidades_extranjeras WHERE contribuyente_id = ? ORDER BY id",
        conn, params=(contribuyente_id,),
    )
    if entidades_actuales.empty:
        st.info("Guarda al menos una entidad arriba para poder itemizar sus gastos.")
    else:
        entidad_sel_nombre = st.selectbox(
            "Entidad", entidades_actuales["nombre"].tolist(), key="sel_entidad_gastos"
        )
        entidad_sel_id = int(
            entidades_actuales.loc[entidades_actuales["nombre"] == entidad_sel_nombre, "id"].iloc[0]
        )
        gastos_df = pd.read_sql_query(
            "SELECT categoria, monto_mxn, descripcion FROM gastos_entidad WHERE entidad_id = ?",
            conn, params=(entidad_sel_id,),
        )
        edited_gastos = st.data_editor(
            gastos_df if not gastos_df.empty else pd.DataFrame(columns=["categoria", "monto_mxn", "descripcion"]),
            num_rows="dynamic",
            key=f"editor_gastos_{entidad_sel_id}",
            use_container_width=True,
        )
        if st.button("Guardar gastos de esta entidad"):
            conn.execute("DELETE FROM gastos_entidad WHERE entidad_id = ?", (entidad_sel_id,))
            total_gastos = 0.0
            for _, r in edited_gastos.iterrows():
                if pd.isna(r.get("categoria")):
                    continue
                monto = float(r.get("monto_mxn") or 0)
                conn.execute(
                    "INSERT INTO gastos_entidad (entidad_id, categoria, monto_mxn, descripcion) VALUES (?, ?, ?, ?)",
                    (entidad_sel_id, r["categoria"], monto, r.get("descripcion", "")),
                )
                total_gastos += monto
            conn.execute(
                "UPDATE entidades_extranjeras SET deducciones_autorizadas_entidad_mxn = ? WHERE id = ?",
                (round(total_gastos, 2), entidad_sel_id),
            )
            conn.commit()
            st.success(f"Gastos guardados. Deducciones autorizadas actualizadas a ${total_gastos:,.2f} MXN.")
            st.rerun()

# ---------------------------------------------------------------------
# Tab 3: ganancias de capital
# ---------------------------------------------------------------------
with tab3:
    st.markdown(
        "Ganancias (o pérdidas) por enajenación de bienes en el extranjero (acciones, títulos "
        "valor, etc.). El costo de adquisición se actualiza con el factor INPC enajenación / "
        "INPC adquisición (Art. 6 LISR). El INPC se consulta en inegi.org.mx."
    )
    gc_df = pd.read_sql_query(
        "SELECT * FROM ganancias_capital WHERE contribuyente_id = ?",
        conn, params=(contribuyente_id,),
    )
    edited_gc = st.data_editor(
        gc_df[COLUMNAS_GANANCIA_CAPITAL] if not gc_df.empty else plantilla_vacia_ganancia_capital(),
        num_rows="dynamic",
        key="editor_ganancias_capital",
        use_container_width=True,
    )
    if st.button("Guardar ganancias de capital"):
        conn.execute("DELETE FROM ganancias_capital WHERE contribuyente_id = ?", (contribuyente_id,))
        for _, r in edited_gc.iterrows():
            if pd.isna(r.get("descripcion")) and pd.isna(r.get("pais_fuente")):
                continue
            conn.execute(
                "INSERT INTO ganancias_capital "
                "(contribuyente_id, pais_fuente, descripcion, costo_adquisicion_moneda_extranjera, "
                "ingreso_enajenacion_moneda_extranjera, gastos_venta_moneda_extranjera, moneda, "
                "tipo_cambio_adquisicion, tipo_cambio_enajenacion, inpc_adquisicion, inpc_enajenacion, "
                "impuesto_pagado_extranjero_moneda_extranjera, fecha_adquisicion, fecha_enajenacion) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    contribuyente_id, r.get("pais_fuente") or "", r.get("descripcion") or "",
                    float(r.get("costo_adquisicion_moneda_extranjera") or 0),
                    float(r.get("ingreso_enajenacion_moneda_extranjera") or 0),
                    float(r.get("gastos_venta_moneda_extranjera") or 0),
                    r.get("moneda") or "USD",
                    float(r.get("tipo_cambio_adquisicion") or 1),
                    float(r.get("tipo_cambio_enajenacion") or 1),
                    float(r.get("inpc_adquisicion") or 0),
                    float(r.get("inpc_enajenacion") or 0),
                    float(r.get("impuesto_pagado_extranjero_moneda_extranjera") or 0),
                    r.get("fecha_adquisicion") or "", r.get("fecha_enajenacion") or "",
                ),
            )
        conn.commit()
        st.success("Ganancias de capital guardadas.")
        st.rerun()

# ---------------------------------------------------------------------
# Tab 4: ajuste anual por inflación (Arts. 44-46, solo personas morales)
# ---------------------------------------------------------------------
with tab4:
    st.markdown(
        "Ajuste Anual por Inflación (Arts. 44-46 LISR) — aplica solo a **personas morales** "
        "(Título II); las personas físicas no lo determinan sobre sus ingresos."
    )
    if contrib_row["tipo"] != TipoContribuyente.PERSONA_MORAL.value:
        st.info(
            "Este contribuyente está dado de alta como persona física: el ajuste anual por "
            "inflación del Art. 44 LISR no le aplica."
        )
    else:
        ai_row = conn.execute(
            "SELECT * FROM ajuste_inflacion WHERE contribuyente_id = ?", (contribuyente_id,)
        ).fetchone()
        saldos_creditos_prev = json.loads(ai_row["saldos_mensuales_creditos"]) if ai_row else [0.0] * 12
        saldos_deudas_prev = json.loads(ai_row["saldos_mensuales_deudas"]) if ai_row else [0.0] * 12
        saldos_creditos_prev = (list(saldos_creditos_prev) + [0.0] * 12)[:12]
        saldos_deudas_prev = (list(saldos_deudas_prev) + [0.0] * 12)[:12]

        st.caption(
            "Créditos: efectivo, cuentas por cobrar, inversiones (excluye acciones, divisas "
            "extranjeras, créditos con partes relacionadas residentes en el extranjero). "
            "Deudas: cuentas por pagar y pasivos (excluye anticipos de clientes y pasivos ligados "
            "a partidas no deducibles). Captura el saldo al último día de cada mes del ejercicio."
        )
        df_saldos = pd.DataFrame(
            {"mes": MESES_ES, "saldo_creditos_mxn": saldos_creditos_prev, "saldo_deudas_mxn": saldos_deudas_prev}
        )
        edited_saldos = st.data_editor(
            df_saldos, hide_index=True, disabled=["mes"], key="editor_ai_saldos", use_container_width=True
        )

        col_a, col_b = st.columns(2)
        inpc_dic_ejercicio = col_a.number_input(
            "INPC diciembre del ejercicio", min_value=0.0,
            value=float(ai_row["inpc_diciembre_ejercicio"]) if ai_row else 0.0, step=0.01,
        )
        inpc_dic_anterior = col_b.number_input(
            "INPC diciembre del ejercicio anterior", min_value=0.0,
            value=float(ai_row["inpc_diciembre_ejercicio_anterior"]) if ai_row else 0.0, step=0.01,
        )
        if st.button("Guardar ajuste por inflación"):
            creditos_list = [float(x) for x in edited_saldos["saldo_creditos_mxn"].fillna(0).tolist()]
            deudas_list = [float(x) for x in edited_saldos["saldo_deudas_mxn"].fillna(0).tolist()]
            conn.execute("DELETE FROM ajuste_inflacion WHERE contribuyente_id = ?", (contribuyente_id,))
            conn.execute(
                "INSERT INTO ajuste_inflacion (contribuyente_id, saldos_mensuales_creditos, "
                "saldos_mensuales_deudas, inpc_diciembre_ejercicio, inpc_diciembre_ejercicio_anterior) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    contribuyente_id, json.dumps(creditos_list), json.dumps(deudas_list),
                    float(inpc_dic_ejercicio), float(inpc_dic_anterior),
                ),
            )
            conn.commit()
            st.success("Ajuste por inflación guardado. Revisa el resultado en la pestaña 5.")
            st.rerun()

# ---------------------------------------------------------------------
# Tab 5: cálculo y resultado
# ---------------------------------------------------------------------
with tab5:
    ingresos_rows = conn.execute(
        "SELECT * FROM ingresos_extranjeros WHERE contribuyente_id = ?", (contribuyente_id,)
    ).fetchall()
    entidades_rows = conn.execute(
        "SELECT * FROM entidades_extranjeras WHERE contribuyente_id = ?", (contribuyente_id,)
    ).fetchall()

    contribuyente = Contribuyente(
        id=contribuyente_id, nombre=contrib_row["nombre"], rfc=contrib_row["rfc"],
        tipo=TipoContribuyente(contrib_row["tipo"]), ejercicio_fiscal=int(contrib_row["ejercicio_fiscal"]),
        tasa_isr_aplicable=float(contrib_row["tasa_isr_aplicable"]),
    )
    ingresos = [
        IngresoFuenteExtranjera(
            id=row["id"], contribuyente_id=contribuyente_id, pais_fuente=row["pais_fuente"],
            tipo_ingreso=TipoIngreso(row["tipo_ingreso"]), monto_moneda_extranjera=row["monto_moneda_extranjera"],
            moneda=row["moneda"], tipo_cambio_dof=row["tipo_cambio_dof"],
            impuesto_pagado_extranjero_moneda_extranjera=row["impuesto_pagado_extranjero_moneda_extranjera"],
            descripcion=row["descripcion"] or "",
        )
        for row in ingresos_rows
    ]
    entidades = [
        EntidadExtranjera(
            id=row["id"], contribuyente_id=contribuyente_id, nombre=row["nombre"],
            pais_residencia=row["pais_residencia"], es_transparente_fiscal=bool(row["es_transparente_fiscal"]),
            tiene_sede_direccion_efectiva_en_mexico=bool(row["tiene_sede_direccion_efectiva_en_mexico"]),
            porcentaje_participacion=row["porcentaje_participacion"],
            ingresos_totales_entidad_mxn=row["ingresos_totales_entidad_mxn"],
            ingresos_pasivos_entidad_mxn=row["ingresos_pasivos_entidad_mxn"],
            deducciones_autorizadas_entidad_mxn=row["deducciones_autorizadas_entidad_mxn"],
            ingresos_fuente_mexicana_entidad_mxn=row["ingresos_fuente_mexicana_entidad_mxn"],
            impuesto_pagado_extranjero_entidad_mxn=row["impuesto_pagado_extranjero_entidad_mxn"],
            tasa_efectiva_extranjera=row["tasa_efectiva_extranjera"],
        )
        for row in entidades_rows
    ]

    gc_rows = conn.execute(
        "SELECT * FROM ganancias_capital WHERE contribuyente_id = ?", (contribuyente_id,)
    ).fetchall()
    ganancias_capital = [
        GananciaCapitalExtranjera(
            id=row["id"], contribuyente_id=contribuyente_id, pais_fuente=row["pais_fuente"],
            descripcion=row["descripcion"] or "",
            costo_adquisicion_moneda_extranjera=row["costo_adquisicion_moneda_extranjera"],
            ingreso_enajenacion_moneda_extranjera=row["ingreso_enajenacion_moneda_extranjera"],
            gastos_venta_moneda_extranjera=row["gastos_venta_moneda_extranjera"],
            moneda=row["moneda"],
            tipo_cambio_adquisicion=row["tipo_cambio_adquisicion"],
            tipo_cambio_enajenacion=row["tipo_cambio_enajenacion"],
            inpc_adquisicion=row["inpc_adquisicion"],
            inpc_enajenacion=row["inpc_enajenacion"],
            impuesto_pagado_extranjero_moneda_extranjera=row["impuesto_pagado_extranjero_moneda_extranjera"],
            fecha_adquisicion=row["fecha_adquisicion"] or "",
            fecha_enajenacion=row["fecha_enajenacion"] or "",
        )
        for row in gc_rows
    ]

    ajuste_inflacion_resultado = None
    if contrib_row["tipo"] == TipoContribuyente.PERSONA_MORAL.value:
        ai_row = conn.execute(
            "SELECT * FROM ajuste_inflacion WHERE contribuyente_id = ?", (contribuyente_id,)
        ).fetchone()
        if ai_row is not None:
            ajuste_inflacion_resultado = calcular_ajuste_anual_inflacion(
                saldos_mensuales_creditos=json.loads(ai_row["saldos_mensuales_creditos"]),
                saldos_mensuales_deudas=json.loads(ai_row["saldos_mensuales_deudas"]),
                inpc_diciembre_ejercicio=ai_row["inpc_diciembre_ejercicio"],
                inpc_diciembre_ejercicio_anterior=ai_row["inpc_diciembre_ejercicio_anterior"],
            ) if ai_row["inpc_diciembre_ejercicio_anterior"] else None

    # Cap. IX Otros ingresos (pestaña 7) — una cuenta a la vez, ya calculadas
    cap_ix_cuentas_rows = conn.execute(
        "SELECT * FROM cap_ix_cuentas WHERE contribuyente_id = ?", (contribuyente_id,)
    ).fetchall()
    cap_ix_otros_ingresos_resultados = []
    for crow in cap_ix_cuentas_rows:
        if not crow["tipo_cambio_cierre_actual"] and not crow["tipo_cambio_cierre_anterior"]:
            continue
        try:
            cap_ix_otros_ingresos_resultados.append(
                calcular_cap_ix_otros_ingresos(
                    saldos_mensuales_usd=json.loads(crow["saldos_mensuales_usd"]),
                    tipo_cambio_cierre_actual=crow["tipo_cambio_cierre_actual"],
                    tipo_cambio_cierre_anterior=crow["tipo_cambio_cierre_anterior"],
                    inpc_diciembre_ejercicio=crow["inpc_diciembre_ejercicio"],
                    inpc_diciembre_ejercicio_anterior=crow["inpc_diciembre_ejercicio_anterior"],
                    interes_moneda_extranjera=crow["interes_moneda_extranjera"],
                    tipo_cambio_interes=crow["tipo_cambio_interes"],
                )
            )
        except ValueError:
            continue

    # Cap. IX Dividendos (pestaña 8)
    dividendos_rows = conn.execute(
        "SELECT * FROM dividendos_cap_ix WHERE contribuyente_id = ?", (contribuyente_id,)
    ).fetchall()
    dividendos_cap_ix_resultado = None
    if dividendos_rows:
        dividendos_objs = [
            DividendoExtranjero(
                descripcion=row["descripcion"] or "",
                fecha_pago=row["fecha_pago"] or "",
                monto_moneda_extranjera=row["monto_moneda_extranjera"],
                tipo_cambio=row["tipo_cambio"],
                moneda=row["moneda"],
                pais_fuente=row["pais_fuente"],
                impuesto_extranjero_retenido_moneda_extranjera=row["impuesto_extranjero_retenido_moneda_extranjera"],
            )
            for row in dividendos_rows
        ]
        dividendos_cap_ix_resultado = calcular_dividendos_cap_ix(dividendos_objs)

    if not ingresos and not entidades and not ganancias_capital and not cap_ix_otros_ingresos_resultados and not dividendos_cap_ix_resultado:
        st.info(
            "Captura ingresos directos, entidades extranjeras, ganancias de capital y/o los "
            "capítulos IX (pestañas 1-3, 7-8) primero."
        )
    else:
        resultado = calcular_todo(
            contribuyente, ingresos, entidades,
            ganancias_capital=ganancias_capital, ajuste_inflacion=ajuste_inflacion_resultado,
            cap_ix_otros_ingresos=cap_ix_otros_ingresos_resultados,
            dividendos_cap_ix=dividendos_cap_ix_resultado,
        )

        c1, c2, c3 = st.columns(3)
        c1.metric("Ingreso gravable de fuente extranjera (MXN)", f"${resultado.total_ingreso_gravable_extranjero_mxn:,.2f}")
        c2.metric("Impuesto extranjero acreditable (MXN)", f"${resultado.total_impuesto_extranjero_acreditable_mxn:,.2f}")
        c3.metric("De lo cual, ganancias de capital (MXN)", f"${resultado.total_ganancia_capital_mxn:,.2f}")

        if resultado.cap_ix_otros_ingresos or resultado.dividendos_cap_ix is not None:
            st.markdown("#### Cap. IX Otros ingresos y Dividendos (criterio separado por capítulo)")
            d1, d2, d3 = st.columns(3)
            d1.metric("Cap. IX Otros ingresos (MXN)", f"${resultado.total_cap_ix_otros_ingresos_mxn:,.2f}")
            d2.metric("Cap. IX Dividendos (MXN)", f"${resultado.total_dividendos_cap_ix_mxn:,.2f}")
            d3.metric(
                "Impuesto adicional 10% Art. 140 (MXN)",
                f"${resultado.total_impuesto_adicional_dividendos_mxn:,.2f}",
            )
            st.caption(
                "El impuesto adicional del 10% sobre dividendos (Art. 140) no está incluido en el "
                "ingreso gravable de arriba: se suma directamente al impuesto a cargo, aparte de la "
                "tarifa del Art. 152. Ver pestañas 7 y 8 para el detalle por cuenta/dividendo."
            )

        if resultado.ajuste_inflacion is not None:
            ai = resultado.ajuste_inflacion
            st.markdown("#### Ajuste anual por inflación (Art. 44 LISR)")
            a1, a2, a3 = st.columns(3)
            a1.metric("Factor de ajuste anual", f"{ai.factor:.4%}")
            a2.metric("Tipo", ai.tipo.capitalize())
            a3.metric("Monto del ajuste (MXN)", f"${ai.monto:,.2f}")
            st.caption(ai.explicacion)
        elif contrib_row["tipo"] == TipoContribuyente.PERSONA_MORAL.value:
            st.caption(
                "Sin ajuste anual por inflación calculado: captura los saldos mensuales y el INPC "
                "de diciembre (ejercicio y anterior) en la pestaña 4."
            )

        if resultado.ganancias_capital:
            st.markdown("#### Ganancias de capital — detalle")
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "país": item.pais_fuente,
                            "descripción": item.descripcion,
                            "factor_actualización": item.resultado.factor_actualizacion,
                            "costo_actualizado_mxn": item.resultado.costo_adquisicion_actualizado_mxn,
                            "ingreso_enajenación_mxn": item.resultado.ingreso_enajenacion_mxn,
                            "ganancia_gravable_mxn": item.resultado.ganancia_gravable_mxn,
                        }
                        for item in resultado.ganancias_capital
                    ]
                ),
                use_container_width=True,
            )

        st.markdown("#### Ingresos directos por tipo")
        if resultado.ingresos_directos.por_tipo_ingreso:
            st.dataframe(
                pd.DataFrame(
                    [{"tipo_ingreso": k, "monto_mxn": v} for k, v in resultado.ingresos_directos.por_tipo_ingreso.items()]
                ),
                use_container_width=True,
            )
        else:
            st.caption("Sin ingresos directos capturados.")

        st.markdown("#### Entidades extranjeras — resultado por entidad")
        via_labels = {
            "4A_residente_mx": "Art. 4-A (residente en México)",
            "4B_transparente": "Art. 4-B (transparente)",
            "refipre": "🔴 REFIPRE (Art. 176-178)",
            "no_refipre_opaca": "🟢 Opaca, NO REFIPRE",
        }
        for ent in resultado.entidades:
            with st.expander(f"{ent.nombre} — {via_labels.get(ent.via, ent.via)}"):
                st.write(f"**Ingreso gravable:** ${ent.ingreso_gravable_mxn:,.2f} MXN")
                st.write(f"**Impuesto extranjero acreditable:** ${ent.impuesto_extranjero_acreditable_mxn:,.2f} MXN")
                explicacion = getattr(ent.detalle, "explicacion", None) or [getattr(ent.detalle, "razon", "")]
                for linea in explicacion:
                    st.markdown(f"- {linea}")

        gastos_por_entidad = {}
        for row in entidades_rows:
            gastos_rows = conn.execute(
                "SELECT * FROM gastos_entidad WHERE entidad_id = ?", (row["id"],)
            ).fetchall()
            if gastos_rows:
                gastos_por_entidad[row["nombre"]] = [
                    GastoEntidadExtranjera(
                        id=g["id"], entidad_id=row["id"], categoria=g["categoria"],
                        monto_mxn=g["monto_mxn"], descripcion=g["descripcion"] or "",
                    )
                    for g in gastos_rows
                ]

        excel_bytes = generar_reporte_excel(resultado, gastos_por_entidad=gastos_por_entidad or None)
        st.download_button(
            "⬇️ Descargar reporte en Excel",
            data=excel_bytes,
            file_name=f"reporte_refipres_{contrib_row['nombre'].replace(' ', '_')}_{contrib_row['ejercicio_fiscal']}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

# ---------------------------------------------------------------------
# Tab 6: carga de archivo con revisión manual obligatoria
# ---------------------------------------------------------------------
with tab6:
    st.markdown(
        "Sube un archivo para extraer datos automáticamente. **La extracción siempre se muestra "
        "para tu revisión y edición antes de guardarse** — nunca se guarda automáticamente, "
        "sin importar el tipo de archivo o el método de extracción."
    )
    tipo_carga = st.radio(
        "¿Qué quieres extraer?",
        [
            "Estado de cuenta completo (banco o tarjeta) — movimiento por movimiento",
            "Ingresos directos — Excel (formato de plantilla)",
            "Ingresos directos — Estado de cuenta bancario/broker (PDF)",
            "Ganancias de capital — Estado de cuenta de broker (PDF, tabla de ganancias realizadas)",
        ],
    )

    if tipo_carga == "Estado de cuenta completo (banco o tarjeta) — movimiento por movimiento":
        st.caption(
            "Lee **todos** los movimientos del documento —no sólo los que traen una palabra "
            "clave— y los concilia contra los totales que declara el propio estado de cuenta. "
            "Sirve para la cuenta de cheques o la tarjeta de una entidad extranjera, donde los "
            "renglones son cobros a clientes y gastos de operación, no intereses ni dividendos."
        )
        st.info(
            "**Dos cosas que conviene tener presentes antes de cargar.** "
            "El pago de la tarjeta de crédito que aparece en la cuenta de cheques **no es un "
            "gasto**: es la liquidación de un saldo cuyos gastos reales están en el estado de "
            "cuenta de esa tarjeta. Si cargas los dos documentos y lo tratas como gasto, el "
            "mismo dinero se deduce dos veces — por eso se clasifica como *Ignorar*. "
            "Del otro lado, un depósito no es automáticamente ingreso acumulable: puede ser un "
            "préstamo, una aportación de capital o un traspaso entre cuentas propias."
        )

        archivo_ec = st.file_uploader(
            "Estado de cuenta (PDF o CSV)", type=["pdf", "csv"], key="uploader_estado_cuenta"
        )

        col_a, col_b, col_c = st.columns(3)
        with col_a:
            moneda_ec = st.text_input("Moneda del documento", value="USD", key="ec_moneda")
        with col_b:
            tc_ec = st.number_input(
                "Tipo de cambio a MXN", min_value=0.0, value=0.0, step=0.01, format="%.4f",
                key="ec_tc",
                help=(
                    "Se usa para convertir a pesos los ingresos y gastos de la entidad, que el "
                    "modelo guarda en MXN. Usa el tipo de cambio que corresponda conforme al "
                    "Art. 20 CFF; si necesitas el TC de la fecha de cada movimiento, captura "
                    "esas partidas en la pestaña 3 o 9 en vez de aquí."
                ),
            )
        with col_c:
            dia_mes = st.checkbox(
                "Fechas en formato día/mes", value=False, key="ec_diames",
                help=(
                    "Márcalo si el banco escribe 04/05 como 4 de mayo. Sin marcar se lee como "
                    "5 de abril (convención de EE.UU.)."
                ),
            )

        if archivo_ec is not None:
            resultado_ec = None
            try:
                datos_ec = archivo_ec.read()
                if archivo_ec.name.lower().endswith(".csv"):
                    resultado_ec = parsear_estado_cuenta_csv(
                        datos_ec, anio_default=int(contrib_row["ejercicio_fiscal"])
                    )
                else:
                    resultado_ec = parsear_estado_cuenta_pdf(
                        datos_ec,
                        anio_default=int(contrib_row["ejercicio_fiscal"]),
                        dia_mes_primero=dia_mes,
                    )
            except Exception as e:
                st.error(f"No se pudo leer el archivo: {e}")

            if resultado_ec is not None and not resultado_ec.movimientos:
                st.error(
                    "No se reconoció ningún movimiento. Si el PDF es una imagen escaneada no "
                    "tiene texto que leer y haría falta OCR, que no está incluido. Comprueba si "
                    "puedes seleccionar el texto dentro del PDF; si no puedes, pide el estado de "
                    "cuenta en CSV, que casi todos los bancos ofrecen."
                )
                resultado_ec = None

            if resultado_ec is not None:
                reglas_ec = cargar_reglas_usuario(conn, contribuyente_id)
                clasificar(resultado_ec.movimientos, reglas_usuario=reglas_ec)

                # --- Conciliación contra los totales del propio documento ----
                conc = resultado_ec.conciliacion
                if conc.cuadra:
                    st.success("✅ " + " ".join(conc.mensajes))
                elif conc.verificable:
                    st.error(
                        "⚠️ **La lectura no cuadra con los totales del documento.** "
                        + " ".join(conc.mensajes)
                        + " Revisa la lista antes de guardar: puede faltar un movimiento o "
                        "haberse leído de más un renglón de resumen."
                    )
                else:
                    st.warning("ℹ️ " + " ".join(conc.mensajes))

                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Movimientos", len(resultado_ec.movimientos))
                m2.metric(f"Entradas ({moneda_ec})", f"{resultado_ec.total_entradas:,.2f}")
                m3.metric(f"Salidas ({moneda_ec})", f"{abs(resultado_ec.total_salidas):,.2f}")
                m4.metric("Páginas leídas", resultado_ec.paginas or "—")

                # --- Revisión movimiento por movimiento ----------------------
                st.markdown("#### Revisa y corrige cada movimiento")
                st.caption(
                    "La columna **Destino** decide a dónde va cada renglón. Lo que quedó como "
                    "*sin_clasificar* hay que resolverlo: no se puede guardar mientras quede "
                    "alguno, porque un movimiento sin destino es un ingreso o un gasto que se "
                    "quedaría fuera del cálculo sin que nadie lo note."
                )

                df_ec = pd.DataFrame(
                    [
                        {
                            "fecha": m.fecha_iso or m.fecha_texto,
                            "descripcion": m.descripcion,
                            "monto": m.monto,
                            "destino": m.destino,
                            "categoria": m.categoria,
                            "tipo_ingreso": m.tipo_ingreso,
                            "regla": m.regla_aplicada or "—",
                        }
                        for m in resultado_ec.movimientos
                    ]
                )

                editado_ec = st.data_editor(
                    df_ec,
                    key="editor_estado_cuenta",
                    width="stretch",
                    hide_index=True,
                    column_config={
                        "monto": st.column_config.NumberColumn(
                            "Monto", format="%.2f",
                            help="Positivo = entrada de dinero. Negativo = salida.",
                        ),
                        "destino": st.column_config.SelectboxColumn(
                            "Destino", options=list(ETIQUETA_DESTINO.keys()), required=True,
                        ),
                        "categoria": st.column_config.TextColumn("Categoría"),
                        "tipo_ingreso": st.column_config.SelectboxColumn(
                            "Tipo (sólo si es ingreso directo)",
                            options=[""] + [t.value for t in TipoIngreso],
                        ),
                        "regla": st.column_config.TextColumn("Regla aplicada", disabled=True),
                    },
                )

                pendientes_ec = int((editado_ec["destino"] == "sin_clasificar").sum())
                if pendientes_ec:
                    monto_pend = abs(
                        editado_ec.loc[editado_ec["destino"] == "sin_clasificar", "monto"]
                    ).sum()
                    st.warning(
                        f"Faltan **{pendientes_ec}** movimientos por clasificar "
                        f"({monto_pend:,.2f} {moneda_ec}). Asígnales un destino para poder guardar."
                    )

                # --- Entidad extranjera a la que pertenece la cuenta ---------
                st.markdown("#### ¿A qué entidad extranjera pertenece esta cuenta?")
                entidades_ec_df = pd.read_sql_query(
                    "SELECT id, nombre, pais_residencia FROM entidades_extranjeras "
                    "WHERE contribuyente_id = ?",
                    conn, params=(contribuyente_id,),
                )
                opciones_ent = ["➕ Crear entidad nueva"] + [
                    f"{r.nombre} (id {r.id})" for r in entidades_ec_df.itertuples()
                ]
                sel_ent = st.selectbox("Entidad", opciones_ent, key="ec_entidad")
                nombre_ent_nueva = ""
                pais_ent_nueva = ""
                if sel_ent == opciones_ent[0]:
                    ce1, ce2 = st.columns(2)
                    nombre_ent_nueva = ce1.text_input("Nombre de la entidad", key="ec_ent_nombre")
                    pais_ent_nueva = ce2.text_input("País de residencia", key="ec_ent_pais")

                aprender_ec = st.checkbox(
                    "Recordar estas clasificaciones para los próximos estados de cuenta",
                    value=True, key="ec_aprender",
                    help=(
                        "Guarda cada decisión como regla, para que el mismo comercio se "
                        "clasifique solo la próxima vez."
                    ),
                )

                if tc_ec <= 0:
                    st.caption("⬆️ Captura el tipo de cambio a MXN para poder guardar.")

                puede_guardar_ec = (
                    pendientes_ec == 0
                    and tc_ec > 0
                    and (sel_ent != opciones_ent[0] or (nombre_ent_nueva and pais_ent_nueva))
                )

                if st.button(
                    "Confirmar y guardar", key="btn_guardar_ec", disabled=not puede_guardar_ec
                ):
                    if sel_ent == opciones_ent[0]:
                        cur = conn.execute(
                            "INSERT INTO entidades_extranjeras "
                            "(contribuyente_id, nombre, pais_residencia, es_transparente_fiscal) "
                            "VALUES (?, ?, ?, 0)",
                            (contribuyente_id, nombre_ent_nueva, pais_ent_nueva),
                        )
                        entidad_id_ec = cur.lastrowid
                        pais_ec = pais_ent_nueva
                    else:
                        fila_ent = entidades_ec_df.iloc[opciones_ent.index(sel_ent) - 1]
                        entidad_id_ec = int(fila_ent["id"])
                        pais_ec = fila_ent["pais_residencia"]

                    ingresos_ent_mxn = 0.0
                    gastos_por_cat: dict = {}
                    n_directos = 0
                    n_reglas = 0

                    for _, fila in editado_ec.iterrows():
                        destino = fila["destino"]
                        monto = float(fila["monto"] or 0)
                        monto_mxn = round(abs(monto) * tc_ec, 2)

                        if destino == "ingreso_entidad":
                            ingresos_ent_mxn += monto_mxn
                        elif destino == "gasto_entidad":
                            cat = (fila["categoria"] or "Otros gastos").strip()
                            gastos_por_cat[cat] = round(
                                gastos_por_cat.get(cat, 0.0) + monto_mxn, 2
                            )
                        elif destino == "ingreso_directo":
                            conn.execute(
                                "INSERT INTO ingresos_extranjeros "
                                "(contribuyente_id, pais_fuente, tipo_ingreso, "
                                "monto_moneda_extranjera, moneda, tipo_cambio_dof, "
                                "impuesto_pagado_extranjero_moneda_extranjera, descripcion) "
                                "VALUES (?, ?, ?, ?, ?, ?, 0, ?)",
                                (
                                    contribuyente_id, pais_ec or "",
                                    fila["tipo_ingreso"] or "otro",
                                    abs(monto), moneda_ec, tc_ec,
                                    f"{fila['fecha']} - {fila['descripcion']}"[:200],
                                ),
                            )
                            n_directos += 1

                        if aprender_ec and destino != "sin_clasificar":
                            if guardar_regla(
                                conn, fila["descripcion"], destino,
                                categoria=fila["categoria"] or "",
                                tipo_ingreso=fila["tipo_ingreso"] or "",
                                contribuyente_id=contribuyente_id,
                            ):
                                n_reglas += 1

                    for cat, monto_cat in gastos_por_cat.items():
                        conn.execute(
                            "INSERT INTO gastos_entidad "
                            "(entidad_id, categoria, monto_mxn, descripcion) VALUES (?, ?, ?, ?)",
                            (entidad_id_ec, cat, monto_cat,
                             f"Cargado de {archivo_ec.name}"[:200]),
                        )

                    total_gastos_mxn = round(sum(gastos_por_cat.values()), 2)
                    conn.execute(
                        "UPDATE entidades_extranjeras SET "
                        "  ingresos_totales_entidad_mxn = ingresos_totales_entidad_mxn + ?, "
                        "  deducciones_autorizadas_entidad_mxn = "
                        "      deducciones_autorizadas_entidad_mxn + ? "
                        "WHERE id = ?",
                        (round(ingresos_ent_mxn, 2), total_gastos_mxn, entidad_id_ec),
                    )
                    conn.commit()

                    st.success(
                        f"Guardado. Ingresos de la entidad +{ingresos_ent_mxn:,.2f} MXN · "
                        f"{len(gastos_por_cat)} categorías de gasto por {total_gastos_mxn:,.2f} MXN · "
                        f"{n_directos} ingresos directos · {n_reglas} reglas aprendidas."
                    )
                    st.info(
                        "Falta lo que un estado de cuenta no puede decir: el porcentaje de "
                        "participación, si la entidad es transparente en su país de "
                        "constitución, y el impuesto que pagó en el extranjero. Captúralos en "
                        "la pestaña 2 antes de calcular, o el análisis de REFIPRES saldrá "
                        "sobre datos incompletos."
                    )
                    st.rerun()

    elif tipo_carga == "Ingresos directos — Excel (formato de plantilla)":
        archivo = st.file_uploader("Archivo Excel (.xlsx)", type=["xlsx"], key="uploader_excel_ingresos")
        if archivo is not None:
            try:
                propuesta = extraer_de_excel(archivo.read())
            except Exception as e:
                st.error(f"No se pudo leer el archivo: {e}")
                propuesta = plantilla_vacia()
            st.markdown("**Revisa y corrige antes de guardar:**")
            revisado = st.data_editor(propuesta, num_rows="dynamic", key="editor_carga_excel", use_container_width=True)
            if st.button("Confirmar y guardar en Ingresos directos", key="btn_guardar_excel"):
                for _, r in revisado.iterrows():
                    if pd.isna(r.get("pais_fuente")):
                        continue
                    conn.execute(
                        "INSERT INTO ingresos_extranjeros "
                        "(contribuyente_id, pais_fuente, tipo_ingreso, monto_moneda_extranjera, moneda, "
                        "tipo_cambio_dof, impuesto_pagado_extranjero_moneda_extranjera, descripcion) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            contribuyente_id, r["pais_fuente"], r["tipo_ingreso"],
                            float(r["monto_moneda_extranjera"] or 0), r["moneda"] or "MXN",
                            float(r["tipo_cambio_dof"] or 1),
                            float(r["impuesto_pagado_extranjero_moneda_extranjera"] or 0),
                            r.get("descripcion", ""),
                        ),
                    )
                conn.commit()
                st.success("Datos confirmados y guardados. Ve a la pestaña 1 o 5 para verlos/calcular.")
                st.rerun()

    elif tipo_carga == "Ingresos directos — Estado de cuenta bancario/broker (PDF)":
        st.caption(
            "Detección heurística por palabras clave (intereses/interest, dividendos/dividend, "
            "regalías/royalty, renta/rent, comisiones/commission, servicios/fee) sobre el texto del "
            "PDF. País de origen, tipo de cambio y clasificación deben confirmarse manualmente: "
            "el estado de cuenta rara vez trae esos datos explícitos."
        )
        archivo_pdf = st.file_uploader("Estado de cuenta (PDF)", type=["pdf"], key="uploader_pdf_ingresos")
        if archivo_pdf is not None:
            try:
                propuesta = extraer_ingresos_de_estado_cuenta_pdf(archivo_pdf.read())
            except Exception as e:
                st.error(f"No se pudo leer el archivo: {e}")
                propuesta = plantilla_vacia()
            if propuesta.empty:
                st.warning(
                    "No se reconocieron renglones de ingreso automáticamente. Puedes capturarlos "
                    "manualmente en la tabla de abajo, o revisar el PDF — el formato puede no "
                    "coincidir con los patrones reconocidos."
                )
            st.markdown("**Revisa, corrige y completa (país, tipo de cambio) antes de guardar:**")
            revisado_pdf = st.data_editor(
                propuesta, num_rows="dynamic", key="editor_carga_pdf_ingresos", use_container_width=True,
                column_config={"tipo_ingreso": st.column_config.SelectboxColumn(options=[t.value for t in TipoIngreso])},
            )
            if st.button("Confirmar y guardar en Ingresos directos", key="btn_guardar_pdf_ingresos"):
                for _, r in revisado_pdf.iterrows():
                    if pd.isna(r.get("pais_fuente")) and pd.isna(r.get("tipo_ingreso")):
                        continue
                    conn.execute(
                        "INSERT INTO ingresos_extranjeros "
                        "(contribuyente_id, pais_fuente, tipo_ingreso, monto_moneda_extranjera, moneda, "
                        "tipo_cambio_dof, impuesto_pagado_extranjero_moneda_extranjera, descripcion) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            contribuyente_id, r.get("pais_fuente") or "", r.get("tipo_ingreso"),
                            float(r.get("monto_moneda_extranjera") or 0), r.get("moneda") or "USD",
                            float(r.get("tipo_cambio_dof") or 1),
                            float(r.get("impuesto_pagado_extranjero_moneda_extranjera") or 0),
                            r.get("descripcion", ""),
                        ),
                    )
                conn.commit()
                st.success("Datos confirmados y guardados. Ve a la pestaña 1 o 5 para verlos/calcular.")
                st.rerun()

    else:
        st.caption(
            "Detección heurística de tablas con encabezados típicos de 'ganancias/pérdidas "
            "realizadas' de un broker (Proceeds/Cost Basis/Gain or Loss). País, moneda, tipo de "
            "cambio e INPC deben completarse/confirmarse manualmente."
        )
        archivo_gc = st.file_uploader("Estado de cuenta de broker (PDF)", type=["pdf"], key="uploader_pdf_gc")
        if archivo_gc is not None:
            try:
                propuesta_gc = extraer_ganancias_capital_de_pdf(archivo_gc.read())
            except Exception as e:
                st.error(f"No se pudo leer el archivo: {e}")
                propuesta_gc = plantilla_vacia_ganancia_capital()
            if propuesta_gc.empty:
                st.warning(
                    "No se reconocieron tablas de ganancias/pérdidas realizadas automáticamente. "
                    "Puedes capturar los datos manualmente en la pestaña 3."
                )
            st.markdown("**Revisa, corrige y completa (país, tipo de cambio, INPC) antes de guardar:**")
            revisado_gc = st.data_editor(
                propuesta_gc, num_rows="dynamic", key="editor_carga_pdf_gc", use_container_width=True
            )
            if st.button("Confirmar y guardar en Ganancias de capital", key="btn_guardar_pdf_gc"):
                for _, r in revisado_gc.iterrows():
                    if pd.isna(r.get("descripcion")) and pd.isna(r.get("pais_fuente")):
                        continue
                    conn.execute(
                        "INSERT INTO ganancias_capital "
                        "(contribuyente_id, pais_fuente, descripcion, costo_adquisicion_moneda_extranjera, "
                        "ingreso_enajenacion_moneda_extranjera, gastos_venta_moneda_extranjera, moneda, "
                        "tipo_cambio_adquisicion, tipo_cambio_enajenacion, inpc_adquisicion, inpc_enajenacion, "
                        "impuesto_pagado_extranjero_moneda_extranjera, fecha_adquisicion, fecha_enajenacion) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            contribuyente_id, r.get("pais_fuente") or "", r.get("descripcion") or "",
                            float(r.get("costo_adquisicion_moneda_extranjera") or 0),
                            float(r.get("ingreso_enajenacion_moneda_extranjera") or 0),
                            float(r.get("gastos_venta_moneda_extranjera") or 0),
                            r.get("moneda") or "USD",
                            float(r.get("tipo_cambio_adquisicion") or 1),
                            float(r.get("tipo_cambio_enajenacion") or 1),
                            float(r.get("inpc_adquisicion") or 0),
                            float(r.get("inpc_enajenacion") or 0),
                            float(r.get("impuesto_pagado_extranjero_moneda_extranjera") or 0),
                            r.get("fecha_adquisicion") or "", r.get("fecha_enajenacion") or "",
                        ),
                    )
                conn.commit()
                st.success("Datos confirmados y guardados. Ve a la pestaña 3 o 5 para verlos/calcular.")
                st.rerun()

# ---------------------------------------------------------------------
# Tab 7: Cap. IX Otros ingresos (personas físicas) — interés + cambiario + inflación
# ---------------------------------------------------------------------
with tab7:
    st.markdown(
        "Cap. IX del Título IV LISR (\"De los demás ingresos\") para **personas físicas** con "
        "cuentas/inversiones denominadas en moneda extranjera: interés + resultado cambiario + "
        "ajuste anual por inflación del saldo promedio mensual, bajo la opción simplificada que "
        "en distintos papeles de trabajo se cita como Art. 221 o Art. 239 RLISR."
    )
    st.warning(ADVERTENCIA_FUNDAMENTO_LEGAL)
    if contrib_row["tipo"] == TipoContribuyente.PERSONA_MORAL.value:
        st.caption(
            "Este contribuyente está dado de alta como persona moral: este capítulo modela un "
            "tratamiento específico de personas físicas — úsalo solo si estás seguro de que aplica "
            "a este caso."
        )

    st.markdown("#### Cuentas / inversiones en moneda extranjera")
    st.caption(
        "Da de alta aquí cada cuenta o inversión (una fila por cuenta: BofA, Merrill, Wealthfront, "
        "USAA, Morgan Stanley, Chase, etc.). Después selecciona cada una abajo para capturar sus "
        "12 saldos mensuales y los datos de tipo de cambio / INPC."
    )
    cap_ix_cuentas_df = pd.read_sql_query(
        "SELECT id, descripcion FROM cap_ix_cuentas WHERE contribuyente_id = ? ORDER BY id",
        conn, params=(contribuyente_id,),
    )
    edited_cap_ix_cuentas = st.data_editor(
        cap_ix_cuentas_df if not cap_ix_cuentas_df.empty else pd.DataFrame(columns=["id", "descripcion"]),
        num_rows="dynamic",
        disabled=["id"],
        key="editor_cap_ix_cuentas_lista",
        use_container_width=True,
    )
    if st.button("Guardar lista de cuentas", key="btn_guardar_cap_ix_cuentas"):
        existentes = set(cap_ix_cuentas_df["id"].tolist()) if not cap_ix_cuentas_df.empty else set()
        vistos = set()
        for _, r in edited_cap_ix_cuentas.iterrows():
            desc = r.get("descripcion")
            if pd.isna(desc) or not str(desc).strip():
                continue
            if not pd.isna(r.get("id")):
                rid = int(r["id"])
                conn.execute("UPDATE cap_ix_cuentas SET descripcion = ? WHERE id = ?", (desc, rid))
                vistos.add(rid)
            else:
                cur = conn.execute(
                    "INSERT INTO cap_ix_cuentas (contribuyente_id, descripcion) VALUES (?, ?)",
                    (contribuyente_id, desc),
                )
                vistos.add(cur.lastrowid)
        for rid in existentes - vistos:
            conn.execute("DELETE FROM cap_ix_cuentas WHERE id = ?", (rid,))
        conn.commit()
        st.success("Lista de cuentas guardada.")
        st.rerun()

    cuentas_actuales = pd.read_sql_query(
        "SELECT id, descripcion FROM cap_ix_cuentas WHERE contribuyente_id = ? ORDER BY id",
        conn, params=(contribuyente_id,),
    )
    if cuentas_actuales.empty:
        st.info("Agrega al menos una cuenta arriba (columna 'descripcion') para capturar sus saldos mensuales.")
    else:
        cuenta_sel_desc = st.selectbox(
            "Cuenta a editar", cuentas_actuales["descripcion"].tolist(), key="sel_cap_ix_cuenta"
        )
        cuenta_sel_id = int(
            cuentas_actuales.loc[cuentas_actuales["descripcion"] == cuenta_sel_desc, "id"].iloc[0]
        )
        cuenta_row = conn.execute("SELECT * FROM cap_ix_cuentas WHERE id = ?", (cuenta_sel_id,)).fetchone()
        saldos_prev = (json.loads(cuenta_row["saldos_mensuales_usd"]) + [0.0] * 12)[:12]

        st.caption("Saldo en USD (u otra moneda) al último día de cada mes del ejercicio.")
        df_saldos_cix = pd.DataFrame({"mes": MESES_ES, "saldo_usd": saldos_prev})
        edited_saldos_cix = st.data_editor(
            df_saldos_cix, hide_index=True, disabled=["mes"],
            key=f"editor_cap_ix_saldos_{cuenta_sel_id}", use_container_width=True,
        )

        col1, col2 = st.columns(2)
        tc_actual = col1.number_input(
            "Tipo de cambio de cierre del ejercicio", min_value=0.0,
            value=float(cuenta_row["tipo_cambio_cierre_actual"]), step=0.0001, format="%.4f",
            key=f"tc_actual_{cuenta_sel_id}",
        )
        tc_anterior = col2.number_input(
            "Tipo de cambio de cierre del ejercicio anterior", min_value=0.0,
            value=float(cuenta_row["tipo_cambio_cierre_anterior"]), step=0.0001, format="%.4f",
            key=f"tc_anterior_{cuenta_sel_id}",
        )
        col3, col4 = st.columns(2)
        inpc_actual = col3.number_input(
            "INPC diciembre del ejercicio", min_value=0.0,
            value=float(cuenta_row["inpc_diciembre_ejercicio"]), step=0.01,
            key=f"inpc_actual_{cuenta_sel_id}",
        )
        inpc_anterior = col4.number_input(
            "INPC diciembre del ejercicio anterior", min_value=0.0,
            value=float(cuenta_row["inpc_diciembre_ejercicio_anterior"]), step=0.01,
            key=f"inpc_anterior_{cuenta_sel_id}",
        )
        col5, col6 = st.columns(2)
        interes_me = col5.number_input(
            "Interés devengado en el ejercicio (moneda de la cuenta)", min_value=0.0,
            value=float(cuenta_row["interes_moneda_extranjera"]), step=0.01,
            key=f"interes_me_{cuenta_sel_id}",
        )
        tc_interes_prev = cuenta_row["tipo_cambio_interes"]
        tc_interes = col6.number_input(
            "Tipo de cambio del interés (0 = usa el de cierre actual)", min_value=0.0,
            value=float(tc_interes_prev) if tc_interes_prev is not None else 0.0, step=0.0001, format="%.4f",
            key=f"tc_interes_{cuenta_sel_id}",
        )

        if st.button("Calcular y guardar esta cuenta", key=f"btn_calc_cap_ix_{cuenta_sel_id}"):
            saldos_list = [float(x) for x in edited_saldos_cix["saldo_usd"].fillna(0).tolist()]
            conn.execute(
                "UPDATE cap_ix_cuentas SET saldos_mensuales_usd = ?, tipo_cambio_cierre_actual = ?, "
                "tipo_cambio_cierre_anterior = ?, inpc_diciembre_ejercicio = ?, "
                "inpc_diciembre_ejercicio_anterior = ?, interes_moneda_extranjera = ?, "
                "tipo_cambio_interes = ? WHERE id = ?",
                (
                    json.dumps(saldos_list), float(tc_actual), float(tc_anterior),
                    float(inpc_actual), float(inpc_anterior), float(interes_me),
                    float(tc_interes) if tc_interes else None, cuenta_sel_id,
                ),
            )
            conn.commit()
            try:
                r_preview = calcular_cap_ix_otros_ingresos(
                    saldos_mensuales_usd=saldos_list,
                    tipo_cambio_cierre_actual=tc_actual,
                    tipo_cambio_cierre_anterior=tc_anterior,
                    inpc_diciembre_ejercicio=inpc_actual,
                    inpc_diciembre_ejercicio_anterior=inpc_anterior,
                    interes_moneda_extranjera=interes_me,
                    tipo_cambio_interes=tc_interes or None,
                )
                st.success(f"Cuenta guardada. Total Cap. IX Otros ingresos de esta cuenta: ${r_preview.total_otros_ingresos_cap_ix_mxn:,.2f} MXN.")
                st.caption(r_preview.explicacion)
            except ValueError as e:
                st.warning(f"Cuenta guardada, pero no se pudo calcular el resultado todavía: {e}")
            st.rerun()

    st.markdown("#### Resumen — todas las cuentas")
    resumen_filas = []
    for row in cuentas_actuales.itertuples():
        crow = conn.execute("SELECT * FROM cap_ix_cuentas WHERE id = ?", (row.id,)).fetchone()
        if not crow["tipo_cambio_cierre_actual"] and not crow["tipo_cambio_cierre_anterior"]:
            continue
        try:
            r = calcular_cap_ix_otros_ingresos(
                saldos_mensuales_usd=json.loads(crow["saldos_mensuales_usd"]),
                tipo_cambio_cierre_actual=crow["tipo_cambio_cierre_actual"],
                tipo_cambio_cierre_anterior=crow["tipo_cambio_cierre_anterior"],
                inpc_diciembre_ejercicio=crow["inpc_diciembre_ejercicio"],
                inpc_diciembre_ejercicio_anterior=crow["inpc_diciembre_ejercicio_anterior"],
                interes_moneda_extranjera=crow["interes_moneda_extranjera"],
                tipo_cambio_interes=crow["tipo_cambio_interes"],
            )
        except ValueError:
            continue
        resumen_filas.append(
            {
                "cuenta": row.descripcion,
                "saldo_promedio_usd": r.saldo_promedio_usd,
                "resultado_cambiario_mxn": r.resultado_cambiario_mxn,
                "ajuste_inflacion_mxn": r.ajuste_inflacion_mxn,
                "interes_mxn": r.interes_mxn,
                "total_mxn": r.total_otros_ingresos_cap_ix_mxn,
            }
        )
    if resumen_filas:
        df_resumen_cix = pd.DataFrame(resumen_filas)
        st.dataframe(df_resumen_cix, use_container_width=True)
        st.metric(
            "Total Cap. IX Otros ingresos, todas las cuentas (MXN)",
            f"${df_resumen_cix['total_mxn'].sum():,.2f}",
        )
    else:
        st.caption("Aún no hay cuentas con tipo de cambio de cierre e INPC capturados.")

# ---------------------------------------------------------------------
# Tab 8: Cap. IX Dividendos (Art. 140 LISR + 10% adicional)
# ---------------------------------------------------------------------
with tab8:
    st.markdown(
        "Cap. VIII / Art. 140 LISR — dividendos de fuente extranjera. Cada dividendo se convierte "
        f"a pesos al tipo de cambio de su propia fecha de pago (Art. 20 CFF) y se le aplica, además "
        f"de la tarifa del Art. 152, un **impuesto adicional del {TASA_ADICIONAL_ART_140:.0%}** "
        "(Art. 140, penúltimo párrafo)."
    )
    st.caption(
        "El impuesto extranjero retenido sobre estos dividendos se captura aparte (columna "
        "correspondiente) para el acreditamiento del Art. 5 — no se resta aquí del monto acumulable."
    )
    dividendos_df = pd.read_sql_query(
        "SELECT * FROM dividendos_cap_ix WHERE contribuyente_id = ?",
        conn, params=(contribuyente_id,),
    )
    cols_dividendos = [
        "descripcion", "fecha_pago", "monto_moneda_extranjera", "tipo_cambio", "moneda",
        "pais_fuente", "impuesto_extranjero_retenido_moneda_extranjera",
    ]
    edited_dividendos = st.data_editor(
        dividendos_df[cols_dividendos] if not dividendos_df.empty else pd.DataFrame(columns=cols_dividendos),
        num_rows="dynamic",
        key="editor_dividendos_cap_ix",
        use_container_width=True,
    )
    if st.button("Guardar dividendos", key="btn_guardar_dividendos_cap_ix"):
        conn.execute("DELETE FROM dividendos_cap_ix WHERE contribuyente_id = ?", (contribuyente_id,))
        for _, r in edited_dividendos.iterrows():
            if pd.isna(r.get("monto_moneda_extranjera")):
                continue
            conn.execute(
                "INSERT INTO dividendos_cap_ix "
                "(contribuyente_id, descripcion, fecha_pago, monto_moneda_extranjera, tipo_cambio, "
                "moneda, pais_fuente, impuesto_extranjero_retenido_moneda_extranjera) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    contribuyente_id, r.get("descripcion") or "", r.get("fecha_pago") or "",
                    float(r.get("monto_moneda_extranjera") or 0), float(r.get("tipo_cambio") or 1),
                    r.get("moneda") or "USD", r.get("pais_fuente") or "Estados Unidos",
                    float(r.get("impuesto_extranjero_retenido_moneda_extranjera") or 0),
                ),
            )
        conn.commit()
        st.success("Dividendos guardados. Revisa el total en la pestaña 5.")
        st.rerun()

    if not dividendos_df.empty:
        dividendos_objs_preview = [
            DividendoExtranjero(
                descripcion=row["descripcion"] or "", fecha_pago=row["fecha_pago"] or "",
                monto_moneda_extranjera=row["monto_moneda_extranjera"], tipo_cambio=row["tipo_cambio"],
                moneda=row["moneda"], pais_fuente=row["pais_fuente"],
                impuesto_extranjero_retenido_moneda_extranjera=row["impuesto_extranjero_retenido_moneda_extranjera"],
            )
            for _, row in dividendos_df.iterrows()
        ]
        r_div = calcular_dividendos_cap_ix(dividendos_objs_preview)
        e1, e2, e3 = st.columns(3)
        e1.metric("Total dividendos (MXN)", f"${r_div.total_dividendos_mxn:,.2f}")
        e2.metric("Impuesto adicional 10% (MXN)", f"${r_div.impuesto_adicional_10_mxn:,.2f}")
        e3.metric("Impuesto extranjero retenido (MXN)", f"${r_div.total_impuesto_extranjero_retenido_mxn:,.2f}")
        st.caption(r_div.explicacion)

# ---------------------------------------------------------------------
# Tab 9: Cap. IV por lotes — enajenación de acciones (1099-B lote a lote)
# ---------------------------------------------------------------------
with tab9:
    st.markdown(
        "Cap. IV LISR — enajenación de acciones/valores extranjeros, **lote por lote** "
        "(fecha de adquisición, fecha de venta, costo y producto en moneda extranjera), tal como "
        "vienen en el detalle de un 1099-B. **El neto en dólares que reporta el 1099-B (columna "
        "'Gain/Loss') NO se usa** — cada lote se convierte a pesos con el tipo de cambio de SU "
        "PROPIA fecha (Art. 20 CFF), y el resultado que se guarda es en pesos, no el neto en USD."
    )

    st.markdown("#### 1. Tipo de cambio por fecha")
    st.caption(
        "Una fila por cada fecha de adquisición/venta que aparezca en tus lotes. Fuente: Banxico "
        "SIE, cuadro CF102, serie 'Fecha de liquidación' (ya corresponde al día hábil anterior, no "
        "hay que desfasarla otra vez). También puedes subir un CSV con columnas 'fecha,tipo_cambio'."
    )
    tc_csv = st.file_uploader("Cargar CSV de tipo de cambio (fecha,tipo_cambio)", type=["csv"], key="uploader_tc_csv")
    if tc_csv is not None:
        try:
            tc_df_nueva = pd.read_csv(tc_csv)
            tc_df_nueva.columns = [c.strip().lower() for c in tc_df_nueva.columns]
            n_ins = 0
            for _, r in tc_df_nueva.iterrows():
                conn.execute(
                    "INSERT INTO tipo_cambio_tabla (contribuyente_id, fecha, tipo_cambio) VALUES (?, ?, ?) "
                    "ON CONFLICT(contribuyente_id, fecha) DO UPDATE SET tipo_cambio = excluded.tipo_cambio",
                    (contribuyente_id, str(r["fecha"]).strip(), float(r["tipo_cambio"])),
                )
                n_ins += 1
            conn.commit()
            st.success(f"{n_ins} fechas de tipo de cambio cargadas/actualizadas.")
            st.rerun()
        except Exception as e:
            st.error(f"No se pudo leer el CSV: {e}")

    tc_tabla_df = pd.read_sql_query(
        "SELECT fecha, tipo_cambio FROM tipo_cambio_tabla WHERE contribuyente_id = ? ORDER BY fecha",
        conn, params=(contribuyente_id,),
    )
    edited_tc_tabla = st.data_editor(
        tc_tabla_df if not tc_tabla_df.empty else pd.DataFrame(columns=["fecha", "tipo_cambio"]),
        num_rows="dynamic", key="editor_tc_tabla", use_container_width=True,
    )
    if st.button("Guardar tipo de cambio", key="btn_guardar_tc_tabla"):
        conn.execute("DELETE FROM tipo_cambio_tabla WHERE contribuyente_id = ?", (contribuyente_id,))
        for _, r in edited_tc_tabla.iterrows():
            if pd.isna(r.get("fecha")):
                continue
            conn.execute(
                "INSERT INTO tipo_cambio_tabla (contribuyente_id, fecha, tipo_cambio) VALUES (?, ?, ?)",
                (contribuyente_id, str(r["fecha"]).strip(), float(r.get("tipo_cambio") or 0)),
            )
        conn.commit()
        st.success("Tabla de tipo de cambio guardada.")
        st.rerun()

    st.markdown("#### 2. INPC mensual")
    st.caption("Una fila por cada mes ('AAAA-MM') que aparezca en tus fechas de adquisición/venta. Fuente: inegi.org.mx.")
    inpc_tabla_df = pd.read_sql_query(
        "SELECT mes, inpc FROM inpc_mensual_tabla WHERE contribuyente_id = ? ORDER BY mes",
        conn, params=(contribuyente_id,),
    )
    edited_inpc_tabla = st.data_editor(
        inpc_tabla_df if not inpc_tabla_df.empty else pd.DataFrame(columns=["mes", "inpc"]),
        num_rows="dynamic", key="editor_inpc_tabla", use_container_width=True,
    )
    if st.button("Guardar INPC mensual", key="btn_guardar_inpc_tabla"):
        conn.execute("DELETE FROM inpc_mensual_tabla WHERE contribuyente_id = ?", (contribuyente_id,))
        for _, r in edited_inpc_tabla.iterrows():
            if pd.isna(r.get("mes")):
                continue
            conn.execute(
                "INSERT INTO inpc_mensual_tabla (contribuyente_id, mes, inpc) VALUES (?, ?, ?)",
                (contribuyente_id, str(r["mes"]).strip(), float(r.get("inpc") or 0)),
            )
        conn.commit()
        st.success("Tabla de INPC guardada.")
        st.rerun()

    st.markdown("#### 3. Lotes (detalle del 1099-B)")
    lotes_df = pd.read_sql_query(
        "SELECT * FROM lotes_venta_extranjeros WHERE contribuyente_id = ?",
        conn, params=(contribuyente_id,),
    )
    cols_lotes = [
        "descripcion", "fecha_adquisicion", "fecha_venta", "producto_moneda_extranjera",
        "costo_moneda_extranjera", "cantidad", "gastos_venta_moneda_extranjera", "moneda",
        "pais_fuente", "impuesto_pagado_extranjero_moneda_extranjera",
    ]
    edited_lotes = st.data_editor(
        lotes_df[cols_lotes] if not lotes_df.empty else pd.DataFrame(columns=cols_lotes),
        num_rows="dynamic", key="editor_lotes", use_container_width=True,
    )
    if st.button("Guardar lotes", key="btn_guardar_lotes"):
        conn.execute("DELETE FROM lotes_venta_extranjeros WHERE contribuyente_id = ?", (contribuyente_id,))
        for _, r in edited_lotes.iterrows():
            if pd.isna(r.get("fecha_adquisicion")) and pd.isna(r.get("fecha_venta")):
                continue
            conn.execute(
                "INSERT INTO lotes_venta_extranjeros "
                "(contribuyente_id, descripcion, fecha_adquisicion, fecha_venta, "
                "producto_moneda_extranjera, costo_moneda_extranjera, cantidad, "
                "gastos_venta_moneda_extranjera, moneda, pais_fuente, "
                "impuesto_pagado_extranjero_moneda_extranjera) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    contribuyente_id, r.get("descripcion") or "", str(r.get("fecha_adquisicion") or ""),
                    str(r.get("fecha_venta") or ""), float(r.get("producto_moneda_extranjera") or 0),
                    float(r.get("costo_moneda_extranjera") or 0),
                    None if pd.isna(r.get("cantidad")) else float(r.get("cantidad")),
                    float(r.get("gastos_venta_moneda_extranjera") or 0), r.get("moneda") or "USD",
                    r.get("pais_fuente") or "Estados Unidos",
                    float(r.get("impuesto_pagado_extranjero_moneda_extranjera") or 0),
                ),
            )
        conn.commit()
        st.success("Lotes guardados.")
        st.rerun()

    st.markdown("#### 4. Calcular y agregar a Ganancias de capital (pestaña 3)")
    st.caption(
        "Convierte cada lote a pesos con el tipo de cambio y el INPC de sus propias fechas, y agrega "
        "el resultado a la pestaña 3 (Ganancias de capital) — de ahí ya se toma en la pestaña 5. "
        "Puedes correr esto varias veces; cada corrida agrega los lotes de nuevo (borra antes desde "
        "la pestaña 3 filas con el mismo sufijo '— lote #N' si necesitas recalcular sin duplicar)."
    )
    if st.button("Calcular ganancias de capital desde los lotes", key="btn_calcular_lotes"):
        lotes_actuales = conn.execute(
            "SELECT * FROM lotes_venta_extranjeros WHERE contribuyente_id = ?", (contribuyente_id,)
        ).fetchall()
        tc_actuales = conn.execute(
            "SELECT fecha, tipo_cambio FROM tipo_cambio_tabla WHERE contribuyente_id = ?", (contribuyente_id,)
        ).fetchall()
        inpc_actuales = conn.execute(
            "SELECT mes, inpc FROM inpc_mensual_tabla WHERE contribuyente_id = ?", (contribuyente_id,)
        ).fetchall()
        if not lotes_actuales:
            st.warning("No hay lotes guardados todavía.")
        else:
            tabla_tc = TablaTipoCambio()
            tabla_tc.agregar_muchos([(row["fecha"], row["tipo_cambio"]) for row in tc_actuales])
            tabla_inpc = {row["mes"]: row["inpc"] for row in inpc_actuales}
            lotes_objs = [
                LoteVentaExtranjero(
                    descripcion=row["descripcion"] or "", fecha_adquisicion=row["fecha_adquisicion"],
                    fecha_venta=row["fecha_venta"], producto_moneda_extranjera=row["producto_moneda_extranjera"],
                    costo_moneda_extranjera=row["costo_moneda_extranjera"], cantidad=row["cantidad"],
                    gastos_venta_moneda_extranjera=row["gastos_venta_moneda_extranjera"], moneda=row["moneda"],
                    pais_fuente=row["pais_fuente"],
                    impuesto_pagado_extranjero_moneda_extranjera=row["impuesto_pagado_extranjero_moneda_extranjera"],
                )
                for row in lotes_actuales
            ]
            try:
                ganancias_desde_lotes = construir_ganancias_capital_desde_lotes(
                    contribuyente_id, lotes_objs, tabla_tc, tabla_inpc
                )
            except KeyError as e:
                st.error(f"Falta un dato en las tablas de tipo de cambio o INPC: {e}")
            else:
                for gc in ganancias_desde_lotes:
                    conn.execute(
                        "INSERT INTO ganancias_capital "
                        "(contribuyente_id, pais_fuente, descripcion, costo_adquisicion_moneda_extranjera, "
                        "ingreso_enajenacion_moneda_extranjera, gastos_venta_moneda_extranjera, moneda, "
                        "tipo_cambio_adquisicion, tipo_cambio_enajenacion, inpc_adquisicion, inpc_enajenacion, "
                        "impuesto_pagado_extranjero_moneda_extranjera, fecha_adquisicion, fecha_enajenacion) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            contribuyente_id, gc.pais_fuente, gc.descripcion,
                            gc.costo_adquisicion_moneda_extranjera, gc.ingreso_enajenacion_moneda_extranjera,
                            gc.gastos_venta_moneda_extranjera, gc.moneda, gc.tipo_cambio_adquisicion,
                            gc.tipo_cambio_enajenacion, gc.inpc_adquisicion, gc.inpc_enajenacion,
                            gc.impuesto_pagado_extranjero_moneda_extranjera, gc.fecha_adquisicion,
                            gc.fecha_enajenacion,
                        ),
                    )
                conn.commit()
                resumen_usd = resumen_lotes_en_dolares(lotes_objs)
                st.success(
                    f"{len(ganancias_desde_lotes)} lotes agregados a Ganancias de capital (pestaña 3). "
                    f"Revisa el resultado consolidado en la pestaña 5."
                )
                st.caption(
                    f"Cruce de referencia en USD (NO es la cifra a declarar): proceeds "
                    f"{resumen_usd['total_proceeds_usd']:,.2f}, costo {resumen_usd['total_cost_usd']:,.2f}, "
                    f"neto sin FX {resumen_usd['resultado_neto_usd_sin_fx']:,.2f}."
                )
                st.rerun()
