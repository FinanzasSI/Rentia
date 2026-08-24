# -*- coding: utf-8 -*-
"""
Lectura genérica de estados de cuenta (banco, tarjeta, broker) a nivel de
MOVIMIENTO, en vez de a nivel de "ingreso ya clasificado".

Por qué existe este módulo aparte de `extractor.py`
---------------------------------------------------
`extractor.py` intenta reconocer directamente renglones de ingreso de fuente
extranjera buscando palabras como "interest" o "dividend". Eso funciona en un
estado de cuenta de broker, pero falla por completo en la cuenta de cheques de
una empresa operativa, donde los renglones dicen "ACME CORP · Wire" o
"Airbnb ••6358" — que no son ni intereses ni dividendos, pero sí son ingresos
y gastos de una entidad extranjera relevantes para los Arts. 4-B / 176-178.

Este módulo hace lo contrario y por eso es más general: primero extrae TODOS
los movimientos tal como están en el documento (fecha, descripción, monto con
su signo), y sólo después los clasifica con reglas. Lo que no reconoce no lo
descarta: lo marca `sin_clasificar` para que el usuario lo resuelva en
pantalla. Nunca se pierde un renglón en silencio.

Conciliación — la parte que hace esto confiable
-----------------------------------------------
Un estado de cuenta trae sus propias sumas de control (saldo inicial, total de
depósitos, total de retiros, saldo final). Este módulo las lee y las compara
contra lo que extrajo. Si no cuadra, lo dice con la diferencia exacta. Esa es
la diferencia entre "creo que leí bien el PDF" y "leí 29 de 29 movimientos y
la suma coincide al centavo con lo que declara el banco".

Sigue aplicando el principio de diseño de `extractor.py`: esta capa NUNCA
alimenta al motor de cálculo directamente. Propone; el usuario revisa,
corrige y confirma en pantalla.
"""

from __future__ import annotations

import io
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Sequence

# ---------------------------------------------------------------------------
# Normalización de texto
# ---------------------------------------------------------------------------

# Caracteres que distintos bancos usan como signo negativo. Mercury, por
# ejemplo, usa EN DASH (U+2013) y no el guion ASCII — por eso una heurística
# que sólo busca "-" lee los retiros como si fueran depósitos.
_SIGNOS_MENOS = "-‐‑‒–—―−"

# Rango de uso privado de Unicode: los bancos meten ahí los glifos de sus
# iconos (Mercury usa - para las flechitas de cada movimiento).
# Si no se limpian, contaminan la descripción.
_GLIFOS_PRIVADOS = re.compile("[-]")

_ESPACIOS = re.compile("[ \t   ]+")


def limpiar_linea(linea: str) -> str:
    """Deja una línea de texto de PDF en forma canónica: sin glifos de iconos,
    con los guiones tipográficos convertidos a guion ASCII y sin espacios
    duplicados."""
    texto = unicodedata.normalize("NFKC", linea)
    texto = _GLIFOS_PRIVADOS.sub("", texto)
    for signo in _SIGNOS_MENOS[1:]:
        texto = texto.replace(signo, "-")
    return _ESPACIOS.sub(" ", texto).strip()


# ---------------------------------------------------------------------------
# Montos
# ---------------------------------------------------------------------------

# Acepta: "-$3,259.32", "$650.00", "(500.00)", "1234.56", "USD 1,200.00".
# Exige los dos decimales para no confundir un monto con un número de cuenta,
# un año o los últimos dígitos de una tarjeta ("••6358").
_MONTO = re.compile(
    r"(?P<abre>\()?"
    r"(?P<signo>-)?"
    r"\s*(?:US\$|USD|MXN|EUR|MX\$|\$|€)?\s*"
    r"(?P<num>\d{1,3}(?:,\d{3})+\.\d{2}|\d+\.\d{2})"
    r"(?P<cierra>\))?"
)


def extraer_montos(linea: str) -> List[float]:
    """Todos los montos de una línea, en orden de aparición y con signo.

    El formato contable de paréntesis —"(500.00)"— se interpreta como
    negativo, igual que el guion.
    """
    montos: List[float] = []
    for m in _MONTO.finditer(linea):
        valor = float(m.group("num").replace(",", ""))
        negativo = bool(m.group("signo")) or bool(m.group("abre") and m.group("cierra"))
        montos.append(-valor if negativo else valor)
    return montos


def _sin_montos(linea: str) -> str:
    """La línea sin sus montos — se usa para quedarse con la descripción."""
    return _ESPACIOS.sub(" ", _MONTO.sub(" ", linea)).strip(" .,;:$-")


# ---------------------------------------------------------------------------
# Fechas
# ---------------------------------------------------------------------------

_MESES = {
    "jan": 1, "ene": 1, "feb": 2, "mar": 3, "apr": 4, "abr": 4,
    "may": 5, "jun": 6, "jul": 7, "aug": 8, "ago": 8, "sep": 9, "set": 9,
    "oct": 10, "nov": 11, "dec": 12, "dic": 12,
}

_MES_NOMBRE = "|".join(sorted(_MESES, key=len, reverse=True))

# "Apr 05", "Abr 5", "5 Abr", "04/17/2026", "17-04-2026", "2026-04-17"
_FECHA = re.compile(
    rf"^(?:"
    rf"(?P<mes_txt>{_MES_NOMBRE})[a-zé]*\.?\s+(?P<dia_txt>\d{{1,2}})"
    rf"|(?P<dia_txt2>\d{{1,2}})\s+(?P<mes_txt2>{_MES_NOMBRE})[a-zé]*\.?"
    rf"|(?P<a>\d{{4}})-(?P<m>\d{{1,2}})-(?P<d>\d{{1,2}})"
    rf"|(?P<p1>\d{{1,2}})[/-](?P<p2>\d{{1,2}})(?:[/-](?P<p3>\d{{2,4}}))?"
    rf")\b",
    re.IGNORECASE,
)


@dataclass
class FechaDetectada:
    texto: str
    resto: str
    mes: Optional[int] = None
    dia: Optional[int] = None
    anio: Optional[int] = None

    def iso(self, anio_default: Optional[int] = None) -> str:
        anio = self.anio or anio_default
        if not (anio and self.mes and self.dia):
            return ""
        return f"{anio:04d}-{self.mes:02d}-{self.dia:02d}"


def detectar_fecha(linea: str, dia_mes_primero: bool = False) -> Optional[FechaDetectada]:
    """Reconoce la fecha al inicio de una línea y devuelve también el resto.

    `dia_mes_primero` decide cómo leer un formato numérico ambiguo como
    "04/05/2026": False lo lee como mes/día (convención de EE.UU., que es la
    de los bancos donde suele estar la cuenta extranjera) y True como día/mes.
    Cuando uno de los dos números es mayor que 12 la ambigüedad se resuelve
    sola y este parámetro se ignora.
    """
    m = _FECHA.match(linea)
    if not m:
        return None

    mes = dia = anio = None
    if m.group("mes_txt"):
        mes = _MESES[m.group("mes_txt").lower()[:3]]
        dia = int(m.group("dia_txt"))
    elif m.group("mes_txt2"):
        mes = _MESES[m.group("mes_txt2").lower()[:3]]
        dia = int(m.group("dia_txt2"))
    elif m.group("a"):
        anio, mes, dia = int(m.group("a")), int(m.group("m")), int(m.group("d"))
    else:
        p1, p2 = int(m.group("p1")), int(m.group("p2"))
        p3 = m.group("p3")
        if p1 > 12:
            dia, mes = p1, p2
        elif p2 > 12:
            mes, dia = p1, p2
        else:
            dia, mes = (p1, p2) if dia_mes_primero else (p2, p1)
        if p3:
            anio = int(p3) if len(p3) == 4 else 2000 + int(p3)

    if not (1 <= (mes or 0) <= 12 and 1 <= (dia or 0) <= 31):
        return None

    return FechaDetectada(
        texto=m.group(0).strip(), resto=linea[m.end():].strip(), mes=mes, dia=dia, anio=anio
    )


# ---------------------------------------------------------------------------
# Líneas que NO son movimientos
# ---------------------------------------------------------------------------

# Renglones de resumen, encabezado o pie que traen un monto pero no son un
# movimiento. Si no se filtran, inflan los totales: el estado de cuenta de
# Mercury, por ejemplo, trae "Including intl. transaction fees of $4.18" en la
# carátula, que es una nota informativa sobre comisiones YA incluidas en los
# retiros — contarla otra vez descuadra la conciliación por esos $4.18.
_LINEAS_RESUMEN = re.compile(
    r"\b("
    r"beginning balance|ending balance|statement balance|previous balance|"
    r"total (deposits|withdrawals|credits|debits)|total$|subtotal|"
    r"including .* fees of|"
    r"available balance|current balance|end of day balance|"
    r"account number|routing number|"
    r"saldo (inicial|final|anterior|promedio|disponible)|"
    r"total de (dep(o|ó)sitos|retiros|cargos|abonos)|"
    r"suma de (cargos|abonos)|"
    r"suma total"
    r")\b",
    re.IGNORECASE,
)


# Renglón de cierre de una sección: "Total $11,669.25", "Suma 1,200.00".
# Va anclado al inicio de la línea porque "total" suelto puede aparecer dentro
# de la descripción legítima de un movimiento.
_LINEA_TOTAL = re.compile(r"^\s*(total|subtotal|suma|gran total)\b", re.IGNORECASE)


def es_linea_resumen(linea: str) -> bool:
    return bool(_LINEA_TOTAL.match(linea) or _LINEAS_RESUMEN.search(linea))


# ---------------------------------------------------------------------------
# Movimiento
# ---------------------------------------------------------------------------


@dataclass
class Movimiento:
    fecha_texto: str
    descripcion: str
    monto: float
    """Positivo = entrada de dinero (depósito/abono).
    Negativo = salida (retiro/cargo)."""
    linea_original: str
    pagina: int = 0
    fecha_iso: str = ""
    moneda: str = "USD"
    destino: str = "sin_clasificar"
    categoria: str = ""
    tipo_ingreso: str = ""
    regla_aplicada: str = ""

    @property
    def es_entrada(self) -> bool:
        return self.monto > 0

    @property
    def monto_abs(self) -> float:
        return abs(self.monto)


@dataclass
class TotalesControl:
    """Las sumas que el propio documento declara. Cualquiera puede faltar."""

    saldo_inicial: Optional[float] = None
    total_entradas: Optional[float] = None
    total_salidas: Optional[float] = None
    saldo_final: Optional[float] = None


@dataclass
class Conciliacion:
    entradas_extraidas: float = 0.0
    salidas_extraidas: float = 0.0
    entradas_documento: Optional[float] = None
    salidas_documento: Optional[float] = None
    diferencia_entradas: Optional[float] = None
    diferencia_salidas: Optional[float] = None
    verificable: bool = False
    cuadra: bool = False
    mensajes: List[str] = field(default_factory=list)


@dataclass
class ResultadoExtraccion:
    movimientos: List[Movimiento] = field(default_factory=list)
    totales: TotalesControl = field(default_factory=TotalesControl)
    conciliacion: Conciliacion = field(default_factory=Conciliacion)
    paginas: int = 0

    @property
    def total_entradas(self) -> float:
        return round(sum(m.monto for m in self.movimientos if m.monto > 0), 2)

    @property
    def total_salidas(self) -> float:
        return round(sum(m.monto for m in self.movimientos if m.monto < 0), 2)

    @property
    def sin_clasificar(self) -> List[Movimiento]:
        return [m for m in self.movimientos if m.destino == "sin_clasificar"]


# ---------------------------------------------------------------------------
# Lectura de los totales de control
# ---------------------------------------------------------------------------

_PATRONES_TOTALES = [
    ("saldo_inicial", re.compile(r"(beginning balance|previous balance|saldo (inicial|anterior))", re.I)),
    ("total_entradas", re.compile(r"(total deposits|total credits|dep(o|ó)sitos|abonos)", re.I)),
    ("total_salidas", re.compile(r"(total withdrawals|total debits|retiros|cargos)", re.I)),
    ("saldo_final", re.compile(r"(statement balance|ending balance|saldo final)", re.I)),
]


def leer_totales_control(lineas: Iterable[str]) -> TotalesControl:
    totales = TotalesControl()
    for cruda in lineas:
        linea = limpiar_linea(cruda)
        if not linea:
            continue
        montos = extraer_montos(linea)
        if not montos:
            continue
        for campo, patron in _PATRONES_TOTALES:
            if getattr(totales, campo) is None and patron.search(linea):
                setattr(totales, campo, montos[-1])
                break
    return totales


def conciliar(movimientos: Sequence[Movimiento], totales: TotalesControl) -> Conciliacion:
    """Compara lo extraído contra lo que declara el documento.

    Tolerancia de 1 centavo por redondeo. Si el documento no declara totales,
    `verificable` queda en False: no se puede afirmar que la lectura esté
    completa, y eso hay que decirlo en vez de asumir que salió bien.
    """
    c = Conciliacion(
        entradas_extraidas=round(sum(m.monto for m in movimientos if m.monto > 0), 2),
        salidas_extraidas=round(sum(m.monto for m in movimientos if m.monto < 0), 2),
        entradas_documento=totales.total_entradas,
        salidas_documento=totales.total_salidas,
    )

    if c.entradas_documento is None and c.salidas_documento is None:
        c.mensajes.append(
            "El documento no declara totales de control, así que no se puede "
            "verificar automáticamente que se hayan leído todos los movimientos. "
            "Revisa la lista completa contra el PDF."
        )
        return c

    c.verificable = True
    cuadra = True

    if c.entradas_documento is not None:
        c.diferencia_entradas = round(c.entradas_extraidas - abs(c.entradas_documento), 2)
        if abs(c.diferencia_entradas) > 0.01:
            cuadra = False
            c.mensajes.append(
                f"Las entradas no cuadran: extraje {c.entradas_extraidas:,.2f} y el "
                f"documento declara {abs(c.entradas_documento):,.2f} "
                f"(diferencia {c.diferencia_entradas:+,.2f})."
            )

    if c.salidas_documento is not None:
        c.diferencia_salidas = round(abs(c.salidas_extraidas) - abs(c.salidas_documento), 2)
        if abs(c.diferencia_salidas) > 0.01:
            cuadra = False
            c.mensajes.append(
                f"Las salidas no cuadran: extraje {abs(c.salidas_extraidas):,.2f} y el "
                f"documento declara {abs(c.salidas_documento):,.2f} "
                f"(diferencia {c.diferencia_salidas:+,.2f})."
            )

    c.cuadra = cuadra
    if cuadra:
        c.mensajes.append(
            f"Conciliado: {len(movimientos)} movimientos suman exactamente los "
            f"totales declarados por el documento."
        )
    return c


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------


def parsear_lineas(
    lineas: Iterable[str],
    anio_default: Optional[int] = None,
    dia_mes_primero: bool = False,
    pagina: int = 0,
) -> List[Movimiento]:
    """Convierte líneas de texto de un estado de cuenta en movimientos.

    Dos comportamientos que hacen la diferencia frente a una lectura ingenua:

    1. **Herencia de fecha.** Muchos estados de cuenta escriben la fecha una
       sola vez y debajo listan todos los movimientos de ese día. Aquí la
       última fecha vista se arrastra a las líneas que no traen una.

    2. **El primer monto es el movimiento.** Cuando una línea trae dos montos
       —"ACME Wire $650.00 $18,922.25"— el segundo es el saldo del día, no un
       segundo movimiento. Tomar el último (que es lo que hacía la heurística
       anterior) captura el saldo y arruina la cifra.
    """
    movimientos: List[Movimiento] = []
    fecha_actual: Optional[FechaDetectada] = None

    for cruda in lineas:
        linea = limpiar_linea(cruda)
        if not linea:
            continue

        fecha = detectar_fecha(linea, dia_mes_primero=dia_mes_primero)
        resto = linea
        if fecha:
            fecha_actual = fecha
            resto = fecha.resto

        if es_linea_resumen(linea):
            continue

        montos = extraer_montos(resto)
        if not montos:
            continue

        monto = montos[0]
        if monto == 0:
            continue

        descripcion = _sin_montos(resto)
        if not descripcion:
            continue

        movimientos.append(
            Movimiento(
                fecha_texto=fecha_actual.texto if fecha_actual else "",
                fecha_iso=fecha_actual.iso(anio_default) if fecha_actual else "",
                descripcion=descripcion[:200],
                monto=monto,
                linea_original=linea[:300],
                pagina=pagina,
            )
        )

    return movimientos


def parsear_estado_cuenta_pdf(
    file_bytes: bytes,
    anio_default: Optional[int] = None,
    dia_mes_primero: bool = False,
) -> ResultadoExtraccion:
    """Lee un estado de cuenta en PDF completo: movimientos + totales de
    control + conciliación."""
    import pdfplumber

    movimientos: List[Movimiento] = []
    todas_las_lineas: List[str] = []
    paginas = 0

    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        paginas = len(pdf.pages)
        for i, page in enumerate(pdf.pages, start=1):
            lineas = (page.extract_text() or "").splitlines()
            todas_las_lineas.extend(lineas)
            movimientos.extend(
                parsear_lineas(
                    lineas, anio_default=anio_default,
                    dia_mes_primero=dia_mes_primero, pagina=i,
                )
            )

    totales = leer_totales_control(todas_las_lineas)
    return ResultadoExtraccion(
        movimientos=movimientos,
        totales=totales,
        conciliacion=conciliar(movimientos, totales),
        paginas=paginas,
    )


def parsear_estado_cuenta_csv(
    file_bytes: bytes, anio_default: Optional[int] = None
) -> ResultadoExtraccion:
    """Variante para estados de cuenta exportados a CSV (lo que dan casi todos
    los bancos y las tarjetas). Busca por nombre las columnas de fecha,
    descripción y monto; si el banco separa cargos y abonos en dos columnas,
    las combina en un solo monto con signo."""
    import pandas as pd

    df = pd.read_csv(io.BytesIO(file_bytes))
    cols = {str(c).strip().lower(): c for c in df.columns}

    def buscar(*claves):
        for clave in claves:
            for low, orig in cols.items():
                if clave in low:
                    return orig
        return None

    col_fecha = buscar("fecha", "date")
    col_desc = buscar("descripci", "description", "concepto", "memo", "detalle", "merchant")
    col_monto = buscar("amount", "monto", "importe")
    col_cargo = buscar("cargo", "debit", "withdrawal", "retiro")
    col_abono = buscar("abono", "credit", "deposit", "dep(o|ó)sito")

    movimientos: List[Movimiento] = []
    for _, fila in df.iterrows():
        if col_monto is not None:
            montos = extraer_montos(limpiar_linea(str(fila[col_monto])))
            monto = montos[0] if montos else 0.0
        else:
            cargo = extraer_montos(limpiar_linea(str(fila.get(col_cargo, "")))) if col_cargo else []
            abono = extraer_montos(limpiar_linea(str(fila.get(col_abono, "")))) if col_abono else []
            monto = (abono[0] if abono else 0.0) - (abs(cargo[0]) if cargo else 0.0)

        if not monto:
            continue

        desc = limpiar_linea(str(fila[col_desc])) if col_desc else ""
        fecha_txt = limpiar_linea(str(fila[col_fecha])) if col_fecha else ""
        fecha = detectar_fecha(fecha_txt) if fecha_txt else None

        movimientos.append(
            Movimiento(
                fecha_texto=fecha_txt,
                fecha_iso=fecha.iso(anio_default) if fecha else "",
                descripcion=desc[:200],
                monto=monto,
                linea_original=f"{fecha_txt} | {desc} | {monto}"[:300],
            )
        )

    totales = TotalesControl()
    return ResultadoExtraccion(
        movimientos=movimientos, totales=totales,
        conciliacion=conciliar(movimientos, totales), paginas=0,
    )
