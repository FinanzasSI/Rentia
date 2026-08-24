"""
Tabla de tipo de cambio y utilidades de consulta por fecha.

Fundamento (Art. 20, tercer párrafo, del Código Fiscal de la Federación):
para determinar las contribuciones y sus accesorios se considerará el tipo
de cambio que el Banco de México publique en el Diario Oficial de la
Federación (DOF) el día anterior a aquel en que se causen las
contribuciones. En la práctica, esto equivale a usar, para una operación
fechada el día D, el valor de la serie de Banxico "Tipo de cambio para
solventar obligaciones denominadas en dólares" (columna "Fecha de
liquidación" del cuadro CF102 del SIE) correspondiente exactamente al
día D — Banxico ya publica esa serie desfasada un día hábil respecto de
la fecha en que determinó el FIX, así que no debe volver a desfasarse.

Esta tabla NO calcula tipos de cambio: solo los almacena y los consulta.
Los valores deben capturarse de la fuente oficial (Banxico SIE, cuadro
CF102, serie "Fecha de liquidación", o el Diario Oficial de la
Federación) para cada fecha relevante. Si una fecha solicitada no es día
hábil bancario (fin de semana o día festivo), se usa el valor del día
hábil bancario inmediato anterior, que es la convención usual cuando la
fecha de la operación no tiene tipo de cambio publicado ese día.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Dict, Optional


def _parse_fecha(fecha) -> date:
    if isinstance(fecha, date):
        return fecha
    if isinstance(fecha, str):
        # Acepta "AAAA-MM-DD" o "DD/MM/AAAA"
        if "-" in fecha:
            y, m, d = fecha.split("-")
            return date(int(y), int(m), int(d))
        if "/" in fecha:
            d, m, y = fecha.split("/")
            return date(int(y), int(m), int(d))
    raise ValueError(f"Formato de fecha no reconocido: {fecha!r}")


@dataclass
class TablaTipoCambio:
    """Diccionario fecha -> tipo de cambio (pesos por dólar u otra
    moneda), con búsqueda que retrocede al día hábil anterior más
    reciente si la fecha exacta no está capturada.
    """

    valores: Dict[date, float] = field(default_factory=dict)
    nombre_moneda: str = "USD"

    def agregar(self, fecha, tipo_cambio: float) -> None:
        self.valores[_parse_fecha(fecha)] = float(tipo_cambio)

    def agregar_muchos(self, pares) -> None:
        """pares: iterable de (fecha, tipo_cambio)."""
        for fecha, tc in pares:
            self.agregar(fecha, tc)

    @classmethod
    def desde_csv(cls, ruta: str, nombre_moneda: str = "USD") -> "TablaTipoCambio":
        """Carga una tabla desde un CSV con columnas 'fecha,tipo_cambio'
        (fecha en formato AAAA-MM-DD o DD/MM/AAAA)."""
        tabla = cls(nombre_moneda=nombre_moneda)
        with open(ruta, newline="", encoding="utf-8") as fh:
            lector = csv.reader(fh)
            for fila in lector:
                if not fila or fila[0].strip().lower() in ("fecha", ""):
                    continue
                tabla.agregar(fila[0].strip(), float(fila[1]))
        return tabla

    def consultar(self, fecha, max_retroceso_dias: int = 7) -> float:
        """Devuelve el tipo de cambio de la fecha exacta si existe; si no,
        retrocede día por día (hasta `max_retroceso_dias`) buscando el
        valor del día hábil anterior más reciente capturado — esto cubre
        fines de semana/festivos cuando no se capturó explícitamente cada
        día no hábil con el valor del día hábil previo."""
        f = _parse_fecha(fecha)
        for i in range(max_retroceso_dias + 1):
            candidato = f - timedelta(days=i)
            if candidato in self.valores:
                return self.valores[candidato]
        raise KeyError(
            f"No hay tipo de cambio capturado para {f.isoformat()} ni en los "
            f"{max_retroceso_dias} días anteriores. Verifique la tabla de "
            f"tipos de cambio (fuente: Banxico SIE, cuadro CF102, serie "
            f"'Fecha de liquidación')."
        )

    def __contains__(self, fecha) -> bool:
        try:
            self.consultar(fecha)
            return True
        except KeyError:
            return False

    def __len__(self) -> int:
        return len(self.valores)
