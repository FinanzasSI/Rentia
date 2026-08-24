"""
Generación de reporte en Excel con el desglose del cálculo y las citas a
los artículos de la LISR aplicados en cada sección, para que sea
auditable por un fiscalista antes de usarse en una declaración real.
"""

from __future__ import annotations

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from engine.calculator import ResultadoConsolidado

HEADER_FILL = PatternFill(start_color="1F2937", end_color="1F2937", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True)
TITLE_FONT = Font(bold=True, size=14)
NOTE_FONT = Font(italic=True, size=9, color="666666")


def _write_header(ws, row, headers):
    for col, h in enumerate(headers, start=1):
        c = ws.cell(row=row, column=col, value=h)
        c.fill = HEADER_FILL
        c.font = HEADER_FONT


def generar_reporte_excel(resultado: ResultadoConsolidado, gastos_por_entidad: dict | None = None) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Resumen"

    ws["A1"] = f"Ingresos de fuente extranjera y REFIPRES — {resultado.contribuyente}"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = f"Ejercicio fiscal: {resultado.ejercicio_fiscal}"
    ws["A4"] = "Total ingreso gravable de fuente extranjera (MXN, incluye ganancias de capital):"
    ws["B4"] = resultado.total_ingreso_gravable_extranjero_mxn
    ws["A5"] = "Total impuesto extranjero acreditable (MXN):"
    ws["B5"] = resultado.total_impuesto_extranjero_acreditable_mxn
    ws["A6"] = "  de lo cual, ganancias de capital gravables (MXN):"
    ws["B6"] = resultado.total_ganancia_capital_mxn
    if resultado.ajuste_inflacion is not None:
        ai = resultado.ajuste_inflacion
        ws["A7"] = f"Ajuste anual por inflación ({ai.tipo}, factor {ai.factor:.4%}):"
        ws["B7"] = ai.monto
    ws["A9"] = (
        "AVISO: cálculo de apoyo, no sustituye la revisión de un contador o abogado "
        "fiscalista. Verificar tasas, umbrales y clasificaciones contra el texto "
        "vigente de la LISR y las reglas misceláneas aplicables al ejercicio."
    )
    ws["A9"].font = NOTE_FONT
    ws.merge_cells("A9:F9")
    ws["A9"].alignment = Alignment(wrap_text=True)

    # --- Ingresos directos ---
    ws2 = wb.create_sheet("Ingresos directos")
    ws2["A1"] = "Ingresos de fuente extranjera obtenidos directamente (Título II / Título IV)"
    ws2["A1"].font = TITLE_FONT
    _write_header(ws2, 3, ["País", "Tipo de ingreso", "Monto MXN", "Impuesto extranjero MXN", "Descripción"])
    row = 4
    for item in resultado.ingresos_directos.detalle:
        ws2.cell(row=row, column=1, value=item["pais_fuente"])
        ws2.cell(row=row, column=2, value=item["tipo_ingreso"])
        ws2.cell(row=row, column=3, value=item["monto_mxn"])
        ws2.cell(row=row, column=4, value=item["impuesto_extranjero_mxn"])
        ws2.cell(row=row, column=5, value=item["descripcion"])
        row += 1
    ws2.cell(row=row + 1, column=1, value="Total").font = Font(bold=True)
    ws2.cell(row=row + 1, column=3, value=resultado.ingresos_directos.total_acumulable_mxn).font = Font(bold=True)
    ws2.cell(row=row + 1, column=4, value=resultado.ingresos_directos.total_impuesto_extranjero_mxn).font = Font(bold=True)

    # --- Entidades / REFIPRES ---
    ws3 = wb.create_sheet("Entidades y REFIPRES")
    ws3["A1"] = "Entidades extranjeras: transparencia (Art. 4-A/4-B) y REFIPRES (Art. 176-178)"
    ws3["A1"].font = TITLE_FONT
    _write_header(
        ws3, 3,
        ["Entidad", "Vía aplicada", "Ingreso gravable MXN", "Impuesto extranjero acreditable MXN", "Explicación"],
    )
    row = 4
    via_labels = {
        "4A_residente_mx": "Art. 4-A (residente en México)",
        "4B_transparente": "Art. 4-B (transparente)",
        "refipre": "REFIPRE (Art. 176-178)",
        "no_refipre_opaca": "Opaca, NO REFIPRE",
    }
    for ent in resultado.entidades:
        ws3.cell(row=row, column=1, value=ent.nombre)
        ws3.cell(row=row, column=2, value=via_labels.get(ent.via, ent.via))
        ws3.cell(row=row, column=3, value=ent.ingreso_gravable_mxn)
        ws3.cell(row=row, column=4, value=ent.impuesto_extranjero_acreditable_mxn)
        explicacion = getattr(ent.detalle, "razon", None) or "\n".join(
            getattr(ent.detalle, "explicacion", []) or []
        )
        cell = ws3.cell(row=row, column=5, value=explicacion)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws3.row_dimensions[row].height = 60
        row += 1

    hojas_auto_ancho = [ws2, ws3]

    # --- Ganancias de capital ---
    if resultado.ganancias_capital:
        ws4 = wb.create_sheet("Ganancias de capital")
        ws4["A1"] = "Ganancias de capital por enajenación de bienes en el extranjero (costo actualizado por INPC)"
        ws4["A1"].font = TITLE_FONT
        _write_header(
            ws4, 3,
            ["País", "Descripción", "Factor de actualización", "Costo actualizado MXN",
             "Ingreso de enajenación MXN", "Gastos de la operación MXN", "Ganancia gravable MXN"],
        )
        row = 4
        for item in resultado.ganancias_capital:
            r = item.resultado
            ws4.cell(row=row, column=1, value=item.pais_fuente)
            ws4.cell(row=row, column=2, value=item.descripcion)
            ws4.cell(row=row, column=3, value=r.factor_actualizacion)
            ws4.cell(row=row, column=4, value=r.costo_adquisicion_actualizado_mxn)
            ws4.cell(row=row, column=5, value=r.ingreso_enajenacion_mxn)
            ws4.cell(row=row, column=6, value=r.gastos_venta_mxn)
            ws4.cell(row=row, column=7, value=r.ganancia_gravable_mxn)
            row += 1
        ws4.cell(row=row + 1, column=1, value="Total").font = Font(bold=True)
        ws4.cell(row=row + 1, column=7, value=resultado.total_ganancia_capital_mxn).font = Font(bold=True)
        ws4["A" + str(row + 3)] = (
            "No incluye ajustes de Art. 124 (CUFIN, pérdidas fiscales de la emisora) — aplicables "
            "únicamente a acciones de emisoras mexicanas, no a bienes/acciones extranjeras."
        )
        ws4["A" + str(row + 3)].font = NOTE_FONT
        hojas_auto_ancho.append(ws4)

    # --- Ajuste anual por inflación ---
    if resultado.ajuste_inflacion is not None:
        ai = resultado.ajuste_inflacion
        ws5 = wb.create_sheet("Ajuste anual inflación")
        ws5["A1"] = "Ajuste Anual por Inflación (Arts. 44-46 LISR, personas morales)"
        ws5["A1"].font = TITLE_FONT
        ws5["A3"] = "Factor de ajuste anual:"
        ws5["B3"] = ai.factor
        ws5["A4"] = "Saldo promedio anual de créditos (MXN):"
        ws5["B4"] = ai.saldo_promedio_creditos
        ws5["A5"] = "Saldo promedio anual de deudas (MXN):"
        ws5["B5"] = ai.saldo_promedio_deudas
        ws5["A6"] = "Resultado:"
        ws5["B6"] = ai.tipo.capitalize()
        ws5["A7"] = "Monto del ajuste (MXN):"
        ws5["B7"] = ai.monto
        ws5["A9"] = ai.explicacion
        ws5.merge_cells("A9:F9")
        ws5["A9"].alignment = Alignment(wrap_text=True)
        ws5.row_dimensions[9].height = 45
        hojas_auto_ancho.append(ws5)

    # --- Gastos por entidad ---
    if gastos_por_entidad:
        ws6 = wb.create_sheet("Gastos por entidad")
        ws6["A1"] = "Gastos/deducciones itemizados por entidad extranjera"
        ws6["A1"].font = TITLE_FONT
        _write_header(ws6, 3, ["Entidad", "Categoría", "Monto MXN", "Descripción"])
        row = 4
        for nombre_entidad, gastos in gastos_por_entidad.items():
            for g in gastos:
                ws6.cell(row=row, column=1, value=nombre_entidad)
                ws6.cell(row=row, column=2, value=g.categoria)
                ws6.cell(row=row, column=3, value=g.monto_mxn)
                ws6.cell(row=row, column=4, value=g.descripcion)
                row += 1
        hojas_auto_ancho.append(ws6)

    for ws_ in hojas_auto_ancho:
        for col_cells in ws_.columns:
            length = max((len(str(c.value)) for c in col_cells if c.value is not None), default=10)
            ws_.column_dimensions[col_cells[0].column_letter].width = min(max(length + 2, 12), 60)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
