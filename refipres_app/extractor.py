"""
Extracción SEMI-automática de datos desde archivos Excel/PDF.

Principio de diseño (deliberado): esta capa NUNCA alimenta al motor de
cálculo directamente. Solo propone un DataFrame "candidato" con lo que
pudo reconocer, que el usuario debe revisar, corregir y confirmar en la
interfaz antes de que se use para calcular algo. Los estados financieros
varían demasiado en formato como para confiar en una extracción 100%
automática en un tema de cumplimiento fiscal.
"""

from __future__ import annotations

import io
import re
from typing import List, Optional

import pandas as pd

COLUMNAS_ESPERADAS = [
    "pais_fuente",
    "tipo_ingreso",
    "monto_moneda_extranjera",
    "moneda",
    "tipo_cambio_dof",
    "impuesto_pagado_extranjero_moneda_extranjera",
    "descripcion",
]

COLUMNAS_GANANCIA_CAPITAL = [
    "pais_fuente",
    "descripcion",
    "costo_adquisicion_moneda_extranjera",
    "ingreso_enajenacion_moneda_extranjera",
    "gastos_venta_moneda_extranjera",
    "moneda",
    "tipo_cambio_adquisicion",
    "tipo_cambio_enajenacion",
    "inpc_adquisicion",
    "inpc_enajenacion",
    "impuesto_pagado_extranjero_moneda_extranjera",
    "fecha_adquisicion",
    "fecha_enajenacion",
]

# Palabras clave (ES/EN) -> TipoIngreso, para reconocer renglones de estados de
# cuenta bancarios/de broker. El orden importa: se evalúa de arriba hacia abajo
# y se usa el primer match.
_KEYWORDS_TIPO_INGRESO = [
    (("interest income", "interest paid", "interés", "intereses", "interest"), "intereses"),
    (("dividend", "dividendo"), "dividendos"),
    (("royalt", "regalía", "regalias", "regalías"), "regalias"),
    (("rent", "arrendamiento", "renta recibida", "lease income"), "arrendamiento"),
    (("commission", "comisión", "comision", "mediación", "mediacion"), "comisiones_mediacion"),
    (("management fee", "service fee", "servicios prestados", "consulting fee"), "servicios_fuera_pais"),
    (("realized gain", "realized loss", "capital gain", "ganancia de capital", "ganancia capital"), "ganancia_capital"),
]

# Detecta un monto en moneda extranjera dentro de una línea de texto: acepta
# separadores de miles con coma, decimales con punto, signo opcional y
# paréntesis para negativos (formato contable), p.ej. "$1,234.56" o "(500.00)".
_MONTO_REGEX = re.compile(r"\(?-?\$?\s?([0-9][0-9,]*\.?[0-9]{0,2})\)?")


def _parsear_monto(texto: str) -> Optional[float]:
    matches = _MONTO_REGEX.findall(texto)
    if not matches:
        return None
    crudo = matches[-1].replace(",", "")
    try:
        valor = float(crudo)
    except ValueError:
        return None
    if "(" in texto and ")" in texto:
        valor = -valor
    return valor


def _clasificar_linea(linea_lower: str) -> Optional[str]:
    for keywords, tipo in _KEYWORDS_TIPO_INGRESO:
        if any(kw in linea_lower for kw in keywords):
            return tipo
    return None


def extraer_de_excel(file_bytes: bytes) -> pd.DataFrame:
    """Intenta leer un Excel de ingresos de fuente extranjera. Si las
    columnas no coinciden exactamente con lo esperado, regresa las
    columnas que sí encontró más las que falten en blanco, para que el
    usuario las complete/corrija en pantalla — nunca falla silenciosamente.
    """
    xls = pd.ExcelFile(io.BytesIO(file_bytes))
    df = xls.parse(xls.sheet_names[0])
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]

    for col in COLUMNAS_ESPERADAS:
        if col not in df.columns:
            df[col] = None

    return df[COLUMNAS_ESPERADAS]


def extraer_tablas_de_pdf(file_bytes: bytes) -> List[pd.DataFrame]:
    """Extrae todas las tablas detectadas en un PDF usando pdfplumber.
    Regresa una lista de DataFrames crudos (una por tabla encontrada) para
    que el usuario identifique cuál corresponde a qué y copie/pegue o
    ajuste los datos relevantes en la pantalla de revisión. No intenta
    adivinar la semántica de las columnas de un PDF arbitrario: el riesgo
    de extraer mal un estado financiero es demasiado alto para un tema
    fiscal.
    """
    import pdfplumber

    tablas = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            for tabla in page.extract_tables():
                if not tabla or len(tabla) < 2:
                    continue
                header, *rows = tabla
                header = [str(h) if h is not None else f"col_{i}" for i, h in enumerate(header)]
                df = pd.DataFrame(rows, columns=header)
                tablas.append(df)
    return tablas


def extraer_ingresos_de_estado_cuenta_pdf(file_bytes: bytes) -> pd.DataFrame:
    """Lectura SEMÁNTICA (heurística) de un estado de cuenta bancario o de
    broker en PDF: recorre el texto línea por línea buscando palabras clave
    en español/inglés (interest, dividend, royalty, rent, etc.) y, cuando
    encuentra una, intenta extraer el monto de esa misma línea para proponer
    un renglón de ingreso de fuente extranjera ya clasificado por tipo.

    Esto es un PUNTO DE PARTIDA, no un resultado final: los estados de cuenta
    varían enormemente en formato (banco, broker, país, idioma) y esta
    heurística puede pasar por alto renglones o clasificar mal alguno. El
    resultado se muestra SIEMPRE en un `st.data_editor` para revisión y
    corrección manual antes de guardarse — igual que el resto del flujo de
    carga de archivos — nunca se guarda automáticamente.
    """
    import pdfplumber

    candidatos = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            texto = page.extract_text() or ""
            for linea in texto.splitlines():
                linea_limpia = linea.strip()
                if not linea_limpia:
                    continue
                tipo = _clasificar_linea(linea_limpia.lower())
                if tipo is None:
                    continue
                monto = _parsear_monto(linea_limpia)
                if monto is None or monto == 0:
                    continue
                candidatos.append(
                    {
                        "pais_fuente": "",
                        "tipo_ingreso": tipo,
                        "monto_moneda_extranjera": abs(monto),
                        "moneda": "USD",
                        "tipo_cambio_dof": None,
                        "impuesto_pagado_extranjero_moneda_extranjera": 0.0,
                        "descripcion": linea_limpia[:200],
                    }
                )

    if not candidatos:
        return plantilla_vacia()
    return pd.DataFrame(candidatos)[COLUMNAS_ESPERADAS]


# Encabezados típicos de una tabla de "realized gains/losses" en un estado de
# cuenta de broker (en inglés o español) — se usan para identificar qué
# tablas de un PDF corresponden a ganancias de capital.
_HEADER_KEYWORDS_GANANCIA_CAPITAL = (
    "proceeds", "cost basis", "cost", "gain", "loss", "ganancia", "pérdida",
    "perdida", "realized", "producto", "costo",
)


def extraer_ganancias_capital_de_pdf(file_bytes: bytes) -> pd.DataFrame:
    """Busca, entre todas las tablas de un PDF (estado de cuenta de broker),
    aquellas cuyo encabezado sugiere una tabla de ganancias/pérdidas
    realizadas (columnas tipo "Proceeds"/"Cost Basis"/"Gain or Loss") y
    propone renglones de `GananciaCapitalExtranjera` con los datos que pudo
    reconocer. Igual que el resto de la extracción, esto es un candidato
    para revisión manual, no un resultado final.
    """
    import pdfplumber

    filas = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            for tabla in page.extract_tables():
                if not tabla or len(tabla) < 2:
                    continue
                header_raw = [str(h or "").strip().lower() for h in tabla[0]]
                if not any(any(kw in h for kw in _HEADER_KEYWORDS_GANANCIA_CAPITAL) for h in header_raw):
                    continue

                def _col_idx(*keywords):
                    for i, h in enumerate(header_raw):
                        if any(kw in h for kw in keywords):
                            return i
                    return None

                idx_desc = _col_idx("description", "security", "descripción", "descripcion", "symbol")
                idx_proceeds = _col_idx("proceeds", "producto", "sale", "venta")
                idx_cost = _col_idx("cost basis", "cost", "costo")
                idx_fecha_adq = _col_idx("acquired", "adquisición", "adquisicion", "purchase date")
                idx_fecha_ena = _col_idx("sold", "enajenación", "enajenacion", "sale date")

                for row in tabla[1:]:
                    if not row or all(c is None or str(c).strip() == "" for c in row):
                        continue
                    proceeds = _parsear_monto(str(row[idx_proceeds])) if idx_proceeds is not None and idx_proceeds < len(row) and row[idx_proceeds] else None
                    cost = _parsear_monto(str(row[idx_cost])) if idx_cost is not None and idx_cost < len(row) and row[idx_cost] else None
                    if proceeds is None and cost is None:
                        continue
                    descripcion = str(row[idx_desc]).strip() if idx_desc is not None and idx_desc < len(row) and row[idx_desc] else ""
                    fecha_adq = str(row[idx_fecha_adq]).strip() if idx_fecha_adq is not None and idx_fecha_adq < len(row) and row[idx_fecha_adq] else ""
                    fecha_ena = str(row[idx_fecha_ena]).strip() if idx_fecha_ena is not None and idx_fecha_ena < len(row) and row[idx_fecha_ena] else ""
                    filas.append(
                        {
                            "pais_fuente": "",
                            "descripcion": descripcion,
                            "costo_adquisicion_moneda_extranjera": abs(cost) if cost is not None else 0.0,
                            "ingreso_enajenacion_moneda_extranjera": abs(proceeds) if proceeds is not None else 0.0,
                            "gastos_venta_moneda_extranjera": 0.0,
                            "moneda": "USD",
                            "tipo_cambio_adquisicion": None,
                            "tipo_cambio_enajenacion": None,
                            "inpc_adquisicion": None,
                            "inpc_enajenacion": None,
                            "impuesto_pagado_extranjero_moneda_extranjera": 0.0,
                            "fecha_adquisicion": fecha_adq,
                            "fecha_enajenacion": fecha_ena,
                        }
                    )

    if not filas:
        return pd.DataFrame(columns=COLUMNAS_GANANCIA_CAPITAL)
    return pd.DataFrame(filas)[COLUMNAS_GANANCIA_CAPITAL]


def plantilla_vacia() -> pd.DataFrame:
    """DataFrame vacío con las columnas esperadas, para captura 100% manual."""
    return pd.DataFrame(columns=COLUMNAS_ESPERADAS)


def plantilla_vacia_ganancia_capital() -> pd.DataFrame:
    """DataFrame vacío con las columnas esperadas para ganancias de capital."""
    return pd.DataFrame(columns=COLUMNAS_GANANCIA_CAPITAL)
