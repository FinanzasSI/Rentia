# -*- coding: utf-8 -*-
"""
Clasificación de movimientos de un estado de cuenta.

Cada movimiento se manda a uno de cuatro destinos:

  `ingreso_entidad`  Depósito que es ingreso de la entidad extranjera —
                     alimenta `ingresos_totales_entidad_mxn` (pestaña 2).
  `gasto_entidad`    Retiro que es un gasto de la entidad — alimenta
                     `gastos_entidad` itemizados (Art. 4-B último párrafo /
                     Art. 177: la utilidad fiscal se determina conforme a
                     Título II, que reconoce deducciones autorizadas).
  `ingreso_directo`  Ingreso de fuente extranjera obtenido directamente por
                     el contribuyente (intereses, dividendos, regalías) —
                     pestaña 1, con su `tipo_ingreso`.
  `ignorar`          Movimiento que NO es ni ingreso ni gasto: pago de
                     tarjeta de crédito, traspaso entre cuentas propias,
                     aportación de capital, disposición de un préstamo.

El destino `ignorar` es el más importante de los cuatro y por eso está
explícito en vez de resolverse borrando renglones. Ejemplo real: el pago
mensual de la tarjeta corporativa aparece en la cuenta de cheques como una
salida grande. No es un gasto — es la liquidación de un saldo cuyos gastos
reales están en el estado de cuenta de la tarjeta. Si se cargan los dos
documentos y ese renglón se trata como gasto, el mismo dinero se deduce dos
veces. Lo mismo del otro lado: un depósito puede ser un préstamo o una
aportación de capital, que no son ingreso acumulable.

Reglas base y reglas aprendidas
-------------------------------
El catálogo de abajo cubre los comercios y conceptos más comunes. Cuando el
usuario clasifica a mano un movimiento que el catálogo no reconoció, esa
decisión se guarda como regla en la base y se aplica sola en el siguiente
estado de cuenta. Las reglas del usuario ganan sobre las base, para que una
corrección nunca sea revertida por el catálogo.

Nada de esto decide por el usuario: la pantalla de revisión muestra siempre
qué regla se aplicó a cada renglón y permite cambiarla antes de guardar.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence

DESTINOS = ("ingreso_entidad", "gasto_entidad", "ingreso_directo", "ignorar", "sin_clasificar")

ETIQUETA_DESTINO = {
    "ingreso_entidad": "Ingreso de la entidad",
    "gasto_entidad": "Gasto de la entidad",
    "ingreso_directo": "Ingreso directo del contribuyente",
    "ignorar": "Ignorar (no es ingreso ni gasto)",
    "sin_clasificar": "⚠️ Sin clasificar",
}


@dataclass
class Regla:
    patron: str
    destino: str
    categoria: str = ""
    tipo_ingreso: str = ""
    nota: str = ""
    origen: str = "base"  # "base" | "usuario"
    solo_signo: Optional[str] = None
    """Restringe la regla al signo del movimiento: "entrada", "salida" o None.
    Evita, por ejemplo, que un reembolso de una aerolínea (entrada) se
    clasifique como gasto de viaje sólo porque el comercio coincide."""
    sobre_clave: bool = False
    """Si es True, el patrón se compara contra la CLAVE normalizada del
    comercio (ver `clave_comercio`) en vez de contra la descripción cruda.

    Las reglas aprendidas del usuario usan esto: se generan a partir de
    "Ant*Wan ••6358" -> "ant wan", así que tienen que compararse contra la
    clave del siguiente movimiento —"Ant*Wan ••1234" -> "ant wan"— y no
    contra su texto original, donde el asterisco y los dígitos de la tarjeta
    impedirían la coincidencia."""

    def aplica(self, descripcion: str, monto: float, clave: str = "") -> bool:
        if self.solo_signo == "entrada" and monto <= 0:
            return False
        if self.solo_signo == "salida" and monto >= 0:
            return False
        objetivo = clave if self.sobre_clave else descripcion
        return bool(re.search(self.patron, objetivo, re.IGNORECASE))


# ---------------------------------------------------------------------------
# Catálogo base
# ---------------------------------------------------------------------------
# El orden importa: gana la primera regla que coincida. Por eso los conceptos
# que deben ignorarse van ANTES que las categorías de gasto — el pago de la
# tarjeta debe atraparse antes de que algo lo confunda con un gasto.
#
# Nota sobre `\b`: las palabras que son subcadena de otras palabras comunes
# (rent, tax, wire) van con delimitador de palabra. Sin él, "rent" hace match
# dentro de "Current balance" y "Parent company" y las clasifica como
# arrendamiento — ese era un defecto real de la heurística anterior.

REGLAS_BASE: List[Regla] = [
    # --- Ignorar: no son ingreso ni gasto -----------------------------------
    Regla(r"\b(credit card payment|card payment|autopay|payment thank you)\b", "ignorar",
          nota="Pago de tarjeta de crédito: los gastos reales están en el estado de cuenta de la tarjeta."),
    Regla(r"\bcredit\s+account\s+payment\b", "ignorar",
          nota="Pago de tarjeta de crédito: los gastos reales están en el estado de cuenta de la tarjeta."),
    Regla(r"\b(pago (de )?tarjeta|pago tdc)\b", "ignorar",
          nota="Pago de tarjeta de crédito."),
    Regla(r"\b(internal transfer|transfer (to|from) (own|savings|checking)|traspaso|transferencia entre cuentas)\b",
          "ignorar", nota="Traspaso entre cuentas propias: no genera ingreso ni gasto."),
    Regla(r"\b(capital contribution|owner('s)? (draw|contribution)|member (draw|contribution)|aportaci(o|ó)n de capital)\b",
          "ignorar", nota="Movimiento de capital, no de resultados."),
    Regla(r"\b(loan (proceeds|disbursement|payment)|pr(e|é)stamo|disposici(o|ó)n de cr(e|é)dito)\b",
          "ignorar", nota="Financiamiento: revisar aparte; el principal no es ingreso ni gasto deducible."),

    # --- Ingreso directo del contribuyente (pasivo, Título IV / Art. 176) ----
    Regla(r"\b(interest (income|earned|paid)|intereses?|int(e|é)res ganado)\b", "ingreso_directo",
          tipo_ingreso="intereses", solo_signo="entrada"),
    Regla(r"\b(dividend|dividendos?)\b", "ingreso_directo",
          tipo_ingreso="dividendos", solo_signo="entrada"),
    Regla(r"\b(royalt(y|ies)|regal(i|í)as?)\b", "ingreso_directo",
          tipo_ingreso="regalias", solo_signo="entrada"),
    Regla(r"\b(rent(al)? income|ingreso por (renta|arrendamiento)|arrendamiento)\b", "ingreso_directo",
          tipo_ingreso="arrendamiento", solo_signo="entrada"),

    # --- Ingresos de la entidad ---------------------------------------------
    Regla(r"\b(wire|ach credit|incoming (wire|transfer)|transferencia recibida|dep(o|ó)sito)\b",
          "ingreso_entidad", categoria="Ingresos por servicios / facturación",
          solo_signo="entrada",
          nota="Cobro a cliente. Confirma que corresponda a facturación del ejercicio."),
    Regla(r"\b(cashback|cash back|rebate|reward|bonificaci(o|ó)n)\b", "ingreso_entidad",
          categoria="Otros ingresos (bonificaciones)", solo_signo="entrada"),
    Regla(r"\b(refund|reembolso|devoluci(o|ó)n)\b", "ingreso_entidad",
          categoria="Devoluciones y reembolsos", solo_signo="entrada",
          nota="Si es la devolución de un gasto ya registrado, conviene netearlo contra ese gasto."),

    # --- Gastos de la entidad, por categoría --------------------------------
    Regla(r"\b(intl\.? transaction fee|foreign transaction fee|wire fee|service charge|"
          r"monthly fee|overdraft|comisi(o|ó)n bancaria|comisi(o|ó)n)\b",
          "gasto_entidad", categoria="Comisiones y servicios bancarios", solo_signo="salida"),
    Regla(r"\b(microsoft|github|ollama|openai|anthropic|claude|aws|amazon web|google cloud|"
          r"gcp|azure|adobe|slack|notion|zoom|atlassian|jira|digitalocean|vercel|netlify|"
          r"cloudflare|heroku|mongodb|databricks|snowflake|figma|canva|dropbox|ultramsg|"
          r"twilio|sendgrid|mailchimp|hubspot|salesforce|linear|supabase)\b",
          "gasto_entidad", categoria="Software y servicios en la nube", solo_signo="salida"),
    Regla(r"\b(airbnb|united airlines|american airlines|delta|aeromexico|aeroméxico|volaris|"
          r"viva aerobus|copa airlines|avianca|latam|iberia|lufthansa|edreams|expedia|"
          r"booking\.com|hotels?\.com|marriott|hilton|hyatt|sheraton|uber|lyft|didi|"
          r"hertz|avis|enterprise rent|hotel)\b",
          "gasto_entidad", categoria="Viajes y hospedaje", solo_signo="salida"),
    Regla(r"\b(restaurant|restaurante|cafe|caf(e|é)|starbucks|johnny rockets|barrica|"
          r"pizza|sushi|bar\b|grill|bistro|deli)\b",
          "gasto_entidad", categoria="Alimentos y consumos", solo_signo="salida"),
    Regla(r"\b(payroll|salary|salaries|gusto|rippling|deel|n(o|ó)mina|sueldos?)\b",
          "gasto_entidad", categoria="Sueldos y salarios", solo_signo="salida"),
    Regla(r"\b(legal|attorney|law (firm|office)|accounting|bookkeeping|consulting|"
          r"contador|despacho|honorarios|notar(i|í)a)\b",
          "gasto_entidad", categoria="Honorarios profesionales", solo_signo="salida"),
    Regla(r"\b(google ads|facebook|meta platforms|linkedin|twitter|x corp|tiktok ads|"
          r"publicidad|advertising|marketing)\b",
          "gasto_entidad", categoria="Publicidad y marketing", solo_signo="salida"),
    Regla(r"\b(irs\b|franchise tax|tax payment|sat\b|impuesto)\b",
          "gasto_entidad", categoria="Impuestos y derechos", solo_signo="salida",
          nota="Verificar deducibilidad: no todo impuesto pagado es deducible."),
    Regla(r"\b(insurance|seguro|policy premium)\b",
          "gasto_entidad", categoria="Seguros y fianzas", solo_signo="salida"),
    Regla(r"\b(office|rent payment|renta de oficina|coworking|wework|regus|"
          r"utilities|electric|internet|telmex|at&t|verizon)\b",
          "gasto_entidad", categoria="Oficina y servicios", solo_signo="salida"),
]


# ---------------------------------------------------------------------------
# Clave de comercio (para las reglas aprendidas)
# ---------------------------------------------------------------------------

_RUIDO_COMERCIO = re.compile(
    r"(•+\d+|\bx{2,}\d+|\b\d{4,}\b|#\d+|\*+|\b(inc|llc|ltd|sa de cv|s\.a\.|corp|co)\b\.?)",
    re.IGNORECASE,
)


def clave_comercio(descripcion: str) -> str:
    """Reduce la descripción de un movimiento al nombre del comercio, quitando
    los últimos dígitos de la tarjeta, folios y sufijos societarios.

    "3180 Johnny Rockets Ho ••6358" -> "johnny rockets ho"

    Sirve para que, cuando el usuario clasifique un comercio una vez, la regla
    aprendida reconozca al mismo comercio en cargos posteriores aunque cambien
    el folio o el número de tarjeta.
    """
    texto = _RUIDO_COMERCIO.sub(" ", descripcion or "")
    texto = re.sub(r"[^\w\s&.\-]", " ", texto, flags=re.UNICODE)
    texto = re.sub(r"^\s*\d+\s+", "", texto)          # folio al inicio: "3180 Johnny..."
    texto = re.sub(r"\s+", " ", texto).strip().lower()
    return texto[:60]


def regla_desde_decision(
    descripcion: str, destino: str, categoria: str = "", tipo_ingreso: str = ""
) -> Optional[Regla]:
    """Convierte una clasificación manual del usuario en una regla reutilizable."""
    clave = clave_comercio(descripcion)
    if len(clave) < 3:
        return None
    return Regla(
        patron=r"\b" + re.escape(clave) + r"\b",
        destino=destino,
        categoria=categoria,
        tipo_ingreso=tipo_ingreso,
        origen="usuario",
        sobre_clave=True,
    )


# ---------------------------------------------------------------------------
# Clasificador
# ---------------------------------------------------------------------------


def clasificar_movimiento(
    movimiento, reglas_usuario: Sequence[Regla] = (), reglas_base: Sequence[Regla] = None
) -> None:
    """Asigna destino/categoría a UN movimiento, en sitio.

    Las reglas del usuario se evalúan primero: una corrección manual nunca
    debe ser pisada por el catálogo base.
    """
    reglas_base = REGLAS_BASE if reglas_base is None else reglas_base
    texto = movimiento.descripcion or ""
    clave = clave_comercio(texto)

    for regla in list(reglas_usuario) + list(reglas_base):
        if regla.aplica(texto, movimiento.monto, clave):
            movimiento.destino = regla.destino
            movimiento.categoria = regla.categoria
            movimiento.tipo_ingreso = regla.tipo_ingreso
            movimiento.regla_aplicada = f"{regla.origen}: {regla.patron[:40]}"
            return

    # Sin coincidencia: no se adivina. Se marca para que el usuario decida,
    # con una propuesta de destino según el signo, que él puede cambiar.
    movimiento.destino = "sin_clasificar"
    movimiento.categoria = ""
    movimiento.tipo_ingreso = ""
    movimiento.regla_aplicada = ""


def clasificar(movimientos: Iterable, reglas_usuario: Sequence[Regla] = ()) -> List:
    movs = list(movimientos)
    for m in movs:
        clasificar_movimiento(m, reglas_usuario=reglas_usuario)
    return movs


# ---------------------------------------------------------------------------
# Persistencia de las reglas aprendidas
# ---------------------------------------------------------------------------
# Reciben la conexión como parámetro en vez de importar `db`, para que este
# módulo se pueda probar sin base de datos.


def cargar_reglas_usuario(conn, contribuyente_id: Optional[int] = None) -> List[Regla]:
    """Reglas guardadas aplicables al contribuyente: las suyas y las globales
    del despacho. Las específicas del cliente van primero, para que ganen."""
    filas = conn.execute(
        "SELECT patron, destino, categoria, tipo_ingreso, contribuyente_id "
        "FROM reglas_clasificacion "
        "WHERE contribuyente_id IS NULL OR contribuyente_id = ? "
        "ORDER BY (contribuyente_id IS NULL), id DESC",
        (contribuyente_id,),
    ).fetchall()
    return [
        Regla(
            patron=f["patron"],
            destino=f["destino"],
            categoria=f["categoria"] or "",
            tipo_ingreso=f["tipo_ingreso"] or "",
            origen="usuario",
            sobre_clave=True,
        )
        for f in filas
    ]


def guardar_regla(
    conn,
    descripcion: str,
    destino: str,
    categoria: str = "",
    tipo_ingreso: str = "",
    contribuyente_id: Optional[int] = None,
) -> bool:
    """Convierte una clasificación manual en regla persistente. Devuelve True
    si se guardó. Si ya existía una regla para ese comercio, la actualiza: la
    última decisión del usuario es la que vale."""
    regla = regla_desde_decision(descripcion, destino, categoria, tipo_ingreso)
    if regla is None or destino == "sin_clasificar":
        return False
    conn.execute(
        "INSERT INTO reglas_clasificacion "
        "(contribuyente_id, patron, clave_comercio, destino, categoria, tipo_ingreso) "
        "VALUES (?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(contribuyente_id, clave_comercio) DO UPDATE SET "
        "  patron=excluded.patron, destino=excluded.destino, "
        "  categoria=excluded.categoria, tipo_ingreso=excluded.tipo_ingreso",
        (contribuyente_id, regla.patron, clave_comercio(descripcion),
         destino, categoria, tipo_ingreso),
    )
    return True


@dataclass
class ResumenClasificacion:
    ingresos_entidad: float = 0.0
    gastos_entidad: float = 0.0
    ingresos_directos: float = 0.0
    ignorados: float = 0.0
    sin_clasificar: float = 0.0
    n_sin_clasificar: int = 0
    total_movimientos: int = 0

    @property
    def listo_para_guardar(self) -> bool:
        """No se debe guardar mientras queden renglones sin resolver: un
        movimiento sin clasificar es un ingreso o un gasto que se quedaría
        fuera del cálculo sin que nadie lo note."""
        return self.n_sin_clasificar == 0


def resumir(movimientos: Iterable) -> ResumenClasificacion:
    r = ResumenClasificacion()
    for m in movimientos:
        r.total_movimientos += 1
        if m.destino == "ingreso_entidad":
            r.ingresos_entidad += abs(m.monto)
        elif m.destino == "gasto_entidad":
            r.gastos_entidad += abs(m.monto)
        elif m.destino == "ingreso_directo":
            r.ingresos_directos += abs(m.monto)
        elif m.destino == "ignorar":
            r.ignorados += abs(m.monto)
        else:
            r.sin_clasificar += abs(m.monto)
            r.n_sin_clasificar += 1
    for campo in ("ingresos_entidad", "gastos_entidad", "ingresos_directos", "ignorados", "sin_clasificar"):
        setattr(r, campo, round(getattr(r, campo), 2))
    return r
