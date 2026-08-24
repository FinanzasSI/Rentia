# -*- coding: utf-8 -*-
"""
Catálogos y normalización de captura para el alta de entidades extranjeras.

Dos cosas viven aquí:

1. **Países (ISO 3166-1 alfa-2).** El país de residencia deja de ser texto libre
   y pasa a ser una selección de catálogo. En texto libre, la misma jurisdicción
   se escribe de tres maneras distintas —"USA", "EEUU", "Estados Unidos"— y eso
   estorba después para agrupar, reportar y para cualquier revisión posterior.
   En la base se sigue guardando **sólo el nombre**, igual que antes, para no
   romper los reportes ni los cálculos existentes; el código ISO se usa para
   mostrar y para buscar.

2. **Porcentaje de participación.** El modelo lo guarda como fracción (0 a 1),
   pero nadie piensa "0.35": se dice "35%". Este módulo acepta las dos formas y
   —esto es lo importante— siempre devuelve cómo interpretó lo capturado, para
   que un 35 que quería decir 35% no se guarde silenciosamente como 0.35%. Un
   error de factor 100 en la proporción de participación se arrastra hasta el
   ingreso gravable del Art. 177.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

# ---------------------------------------------------------------------------
# Países — ISO 3166-1 alfa-2, nombre en español
# ---------------------------------------------------------------------------

PAISES: List[Tuple[str, str]] = [
    ("AF", "Afganistán"), ("AL", "Albania"), ("DE", "Alemania"), ("AD", "Andorra"),
    ("AO", "Angola"), ("AI", "Anguila"), ("AG", "Antigua y Barbuda"), ("SA", "Arabia Saudita"),
    ("DZ", "Argelia"), ("AR", "Argentina"), ("AM", "Armenia"), ("AW", "Aruba"),
    ("AU", "Australia"), ("AT", "Austria"), ("AZ", "Azerbaiyán"), ("BS", "Bahamas"),
    ("BD", "Bangladés"), ("BB", "Barbados"), ("BH", "Baréin"), ("BE", "Bélgica"),
    ("BZ", "Belice"), ("BJ", "Benín"), ("BM", "Bermudas"), ("BY", "Bielorrusia"),
    ("BO", "Bolivia"), ("BA", "Bosnia y Herzegovina"), ("BW", "Botsuana"), ("BR", "Brasil"),
    ("BN", "Brunéi"), ("BG", "Bulgaria"), ("BF", "Burkina Faso"), ("BI", "Burundi"),
    ("BT", "Bután"), ("CV", "Cabo Verde"), ("KH", "Camboya"), ("CM", "Camerún"),
    ("CA", "Canadá"), ("QA", "Catar"), ("TD", "Chad"), ("CL", "Chile"),
    ("CN", "China"), ("CY", "Chipre"), ("VA", "Ciudad del Vaticano"), ("CO", "Colombia"),
    ("KM", "Comoras"), ("CG", "Congo"), ("CD", "Congo (Rep. Dem.)"), ("KP", "Corea del Norte"),
    ("KR", "Corea del Sur"), ("CI", "Costa de Marfil"), ("CR", "Costa Rica"), ("HR", "Croacia"),
    ("CU", "Cuba"), ("CW", "Curazao"), ("DK", "Dinamarca"), ("DM", "Dominica"),
    ("EC", "Ecuador"), ("EG", "Egipto"), ("SV", "El Salvador"), ("AE", "Emiratos Árabes Unidos"),
    ("ER", "Eritrea"), ("SK", "Eslovaquia"), ("SI", "Eslovenia"), ("ES", "España"),
    ("US", "Estados Unidos"), ("EE", "Estonia"), ("SZ", "Esuatini"), ("ET", "Etiopía"),
    ("PH", "Filipinas"), ("FI", "Finlandia"), ("FJ", "Fiyi"), ("FR", "Francia"),
    ("GA", "Gabón"), ("GM", "Gambia"), ("GE", "Georgia"), ("GH", "Ghana"),
    ("GI", "Gibraltar"), ("GD", "Granada"), ("GR", "Grecia"), ("GL", "Groenlandia"),
    ("GP", "Guadalupe"), ("GU", "Guam"), ("GT", "Guatemala"), ("GG", "Guernsey"),
    ("GN", "Guinea"), ("GQ", "Guinea Ecuatorial"), ("GW", "Guinea-Bisáu"), ("GY", "Guyana"),
    ("HT", "Haití"), ("HN", "Honduras"), ("HK", "Hong Kong"), ("HU", "Hungría"),
    ("IN", "India"), ("ID", "Indonesia"), ("IQ", "Irak"), ("IR", "Irán"),
    ("IE", "Irlanda"), ("BV", "Isla Bouvet"), ("IM", "Isla de Man"), ("CX", "Isla de Navidad"),
    ("KY", "Islas Caimán"), ("CC", "Islas Cocos"), ("CK", "Islas Cook"), ("FO", "Islas Feroe"),
    ("MH", "Islas Marshall"), ("SB", "Islas Salomón"), ("TC", "Islas Turcas y Caicos"),
    ("VG", "Islas Vírgenes Británicas"), ("VI", "Islas Vírgenes de EE.UU."), ("IS", "Islandia"),
    ("IL", "Israel"), ("IT", "Italia"), ("JM", "Jamaica"), ("JP", "Japón"),
    ("JE", "Jersey"), ("JO", "Jordania"), ("KZ", "Kazajistán"), ("KE", "Kenia"),
    ("KG", "Kirguistán"), ("KI", "Kiribati"), ("KW", "Kuwait"), ("LA", "Laos"),
    ("LS", "Lesoto"), ("LV", "Letonia"), ("LB", "Líbano"), ("LR", "Liberia"),
    ("LY", "Libia"), ("LI", "Liechtenstein"), ("LT", "Lituania"), ("LU", "Luxemburgo"),
    ("MO", "Macao"), ("MK", "Macedonia del Norte"), ("MG", "Madagascar"), ("MY", "Malasia"),
    ("MW", "Malaui"), ("MV", "Maldivas"), ("ML", "Malí"), ("MT", "Malta"),
    ("MA", "Marruecos"), ("MQ", "Martinica"), ("MU", "Mauricio"), ("MR", "Mauritania"),
    ("MX", "México"), ("FM", "Micronesia"), ("MD", "Moldavia"), ("MC", "Mónaco"),
    ("MN", "Mongolia"), ("ME", "Montenegro"), ("MS", "Montserrat"), ("MZ", "Mozambique"),
    ("MM", "Birmania"), ("NA", "Namibia"), ("NR", "Nauru"), ("NP", "Nepal"),
    ("NI", "Nicaragua"), ("NE", "Níger"), ("NG", "Nigeria"), ("NU", "Niue"),
    ("NO", "Noruega"), ("NC", "Nueva Caledonia"), ("NZ", "Nueva Zelanda"), ("OM", "Omán"),
    ("NL", "Países Bajos"), ("PK", "Pakistán"), ("PW", "Palaos"), ("PS", "Palestina"),
    ("PA", "Panamá"), ("PG", "Papúa Nueva Guinea"), ("PY", "Paraguay"), ("PE", "Perú"),
    ("PF", "Polinesia Francesa"), ("PL", "Polonia"), ("PT", "Portugal"), ("PR", "Puerto Rico"),
    ("GB", "Reino Unido"), ("CF", "República Centroafricana"), ("CZ", "República Checa"),
    ("DO", "República Dominicana"), ("RE", "Reunión"), ("RW", "Ruanda"), ("RO", "Rumanía"),
    ("RU", "Rusia"), ("WS", "Samoa"), ("AS", "Samoa Americana"), ("BL", "San Bartolomé"),
    ("KN", "San Cristóbal y Nieves"), ("SM", "San Marino"), ("MF", "San Martín"),
    ("PM", "San Pedro y Miquelón"), ("VC", "San Vicente y las Granadinas"), ("SH", "Santa Elena"),
    ("LC", "Santa Lucía"), ("ST", "Santo Tomé y Príncipe"), ("SN", "Senegal"), ("RS", "Serbia"),
    ("SC", "Seychelles"), ("SL", "Sierra Leona"), ("SG", "Singapur"), ("SX", "Sint Maarten"),
    ("SY", "Siria"), ("SO", "Somalia"), ("LK", "Sri Lanka"), ("ZA", "Sudáfrica"),
    ("SD", "Sudán"), ("SS", "Sudán del Sur"), ("SE", "Suecia"), ("CH", "Suiza"),
    ("SR", "Surinam"), ("TH", "Tailandia"), ("TW", "Taiwán"), ("TZ", "Tanzania"),
    ("TJ", "Tayikistán"), ("TL", "Timor Oriental"), ("TG", "Togo"), ("TO", "Tonga"),
    ("TT", "Trinidad y Tobago"), ("TN", "Túnez"), ("TM", "Turkmenistán"), ("TR", "Turquía"),
    ("TV", "Tuvalu"), ("UA", "Ucrania"), ("UG", "Uganda"), ("UY", "Uruguay"),
    ("UZ", "Uzbekistán"), ("VU", "Vanuatu"), ("VE", "Venezuela"), ("VN", "Vietnam"),
    ("YE", "Yemen"), ("DJ", "Yibuti"), ("ZM", "Zambia"), ("ZW", "Zimbabue"),
]

NOMBRE_POR_CODIGO = {codigo: nombre for codigo, nombre in PAISES}
CODIGO_POR_NOMBRE = {nombre: codigo for codigo, nombre in PAISES}


def etiqueta_pais(nombre: str) -> str:
    """"Estados Unidos" -> "Estados Unidos · US". Si el país no está en el
    catálogo (datos capturados antes con texto libre) se devuelve tal cual,
    para no perder información existente."""
    codigo = CODIGO_POR_NOMBRE.get(nombre)
    return f"{nombre} · {codigo}" if codigo else nombre


def opciones_pais(incluir: Optional[str] = None) -> List[str]:
    """Etiquetas para el selector. `incluir` agrega un valor que ya está
    guardado pero no pertenece al catálogo, para que editar una entidad vieja
    no borre su país en silencio."""
    opciones = [etiqueta_pais(nombre) for _, nombre in PAISES]
    if incluir and incluir not in CODIGO_POR_NOMBRE and incluir.strip():
        opciones = [incluir] + opciones
    return opciones


def pais_desde_etiqueta(etiqueta: str) -> str:
    """Inversa de `etiqueta_pais`: devuelve sólo el nombre, que es lo que se
    guarda en la base."""
    return etiqueta.split(" · ")[0].strip() if etiqueta else ""


def codigo_pais(nombre: str) -> str:
    return CODIGO_POR_NOMBRE.get(nombre, "")


# ---------------------------------------------------------------------------
# Porcentaje de participación
# ---------------------------------------------------------------------------

_NUMERO = re.compile(r"^\s*([0-9]+(?:[.,][0-9]+)?)\s*(%)?\s*$")


@dataclass
class PorcentajeCapturado:
    fraccion: Optional[float]
    """Valor listo para guardar (0 a 1). None si no se pudo interpretar."""
    texto_interpretado: str
    """Cómo se leyó lo capturado, para mostrarlo de vuelta al usuario."""
    ambiguo: bool = False
    """True cuando el número pudo querer decir otra cosa — ver abajo."""
    alternativa_pct: Optional[float] = None
    """La otra lectura posible, en puntos porcentuales, cuando `ambiguo`.
    Si se capturó "0.35", la lectura literal es 0.35% y ésta es 35% —o sea,
    el número leído como fracción. Sirve para que el aviso en pantalla ofrezca
    algo distinto de lo que ya va a guardar."""
    error: str = ""


def parsear_porcentaje(texto: str) -> PorcentajeCapturado:
    """Acepta "35", "35%", "35.5", "0.35" y devuelve la fracción equivalente.

    La regla es una sola: **el campo es un porcentaje**, así que un número
    suelto se lee como porcentaje. "35" y "35%" son ambos 35% = 0.35.

    El caso delicado es un valor entre 0 y 1 sin signo de porcentaje. "0.35"
    literalmente es 0.35%, pero casi siempre quien lo escribe está pensando en
    la fracción 0.35 = 35%. No se adivina: se interpreta al pie de la letra y
    se marca `ambiguo` para que la pantalla pregunte. Resolverlo en silencio,
    en cualquiera de las dos direcciones, deja un error de factor 100 en la
    proporción de participación del Art. 177 y por lo tanto en el ingreso
    gravable.
    """
    if texto is None or not str(texto).strip():
        return PorcentajeCapturado(None, "", error="")

    m = _NUMERO.match(str(texto))
    if not m:
        return PorcentajeCapturado(
            None, "", error="Escribe un número, con o sin signo de porcentaje: 35, 35% o 12.5%."
        )

    valor = float(m.group(1).replace(",", "."))
    tenia_signo = bool(m.group(2))

    if valor > 100:
        return PorcentajeCapturado(
            None, "", error=f"{valor:g}% es mayor que 100%. Revisa la cifra."
        )

    fraccion = round(valor / 100, 6)
    ambiguo = (not tenia_signo) and 0 < valor <= 1

    return PorcentajeCapturado(
        fraccion=fraccion,
        texto_interpretado=f"{valor:g}%",
        ambiguo=ambiguo,
        alternativa_pct=round(valor * 100, 4) if ambiguo else None,
    )


def formatear_porcentaje(fraccion: Optional[float]) -> str:
    """0.35 -> "35%". Para precargar el campo al editar."""
    if fraccion is None:
        return ""
    return f"{round(fraccion * 100, 4):g}%"


# ---------------------------------------------------------------------------
# Régimen aplicable — la cascada de los Arts. 4-A / 4-B / 176
# ---------------------------------------------------------------------------


@dataclass
class Regimen:
    clave: str          # "4A" | "4B" | "opaca"
    titulo: str
    articulo: str
    consecuencia: str


def regimen_aplicable(sede_en_mexico: bool, transparente: bool) -> Regimen:
    """Qué régimen le toca a una entidad según las dos banderas del catálogo.

    El orden no es decorativo, es el de la ley y el que ya aplica
    `engine.refipres.clasificar_entidad`: la sede de dirección efectiva en
    México (4-A) se evalúa primero y, si aplica, la entidad deja de analizarse
    bajo 4-B y bajo REFIPRES. Sólo si no hay sede en México se pregunta por la
    transparencia; y sólo si tampoco es transparente la entidad es "opaca" y
    entra al análisis de los Arts. 176-178.
    """
    if sede_en_mexico:
        return Regimen(
            "4A", "Residente en México",
            "Art. 4-A LISR",
            "Tributa como persona moral residente en México (Títulos II a VI). "
            "Queda fuera del análisis de 4-B y de REFIPRES.",
        )
    if transparente:
        return Regimen(
            "4B", "Transparente fiscal",
            "Art. 4-B LISR",
            "El contribuyente acumula su proporción de la utilidad fiscal en el "
            "ejercicio en que se genera, sin importar la tasa que haya pagado la "
            "entidad ni si hubo distribución.",
        )
    return Regimen(
        "opaca", "Opaca — sujeta a análisis REFIPRES",
        "Arts. 176-178 LISR",
        "Se aplica la prueba del 75% y, en su caso, la excepción de actividad "
        "empresarial. Requiere los datos financieros de la entidad, que llegan "
        "por la carga de archivos.",
    )
