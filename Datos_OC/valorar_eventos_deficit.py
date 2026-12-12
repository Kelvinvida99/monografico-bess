"""Valora la energía no servida por déficit de generación de TIM208 al costo marginal horario.

Cruza:
  - el registro de interrupciones de Edeeste (Circuitos/Timbeque/Datos Timbeque.xlsx,
    hojas "Interrupciones 2025" e "Interrupciones 2026", causa DEFICIT DE GENERACION), y
  - la serie horaria del CMg ponderado del OC (hoja "Horario" del consolidado que
    genera descargar_cmg_ponderado.py).

Cada evento se reparte en los períodos horarios que abarca, con potencia constante
(ENS del evento × minutos en el período / minutos totales). Cada tramo se valora
al CMg con tope y sin tope de su período.

Uso:
    python valorar_eventos_deficit.py
    python valorar_eventos_deficit.py --cmg "CMg_Ponderado/CMg_horario_y_CMET_2025-10-01_a_2026-11-07.xlsx"
"""
import argparse
import sys
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

BASE = Path(__file__).resolve().parent
PROYECTO = BASE.parent
INTERRUPCIONES = PROYECTO / "Circuitos" / "Timbeque" / "Datos Timbeque.xlsx"
SALIDA = PROYECTO / "Circuitos" / "Timbeque" / "Valoracion_ENS_deficit_TIM208_CMg.xlsx"
CARPETA_CMG = BASE / "CMg_Ponderado"
PUNTA = range(20, 25)


def a_fecha(valor):
    return valor.date() if isinstance(valor, datetime) else valor


def a_hora(valor):
    if isinstance(valor, time):
        return valor
    if isinstance(valor, datetime):
        return valor.time()
    partes = [int(p) for p in str(valor).strip().split(":")]
    return time(partes[0] % 24, partes[1] if len(partes) > 1 else 0)


def leer_eventos(ruta):
    libro = load_workbook(ruta, read_only=True, data_only=True)
    eventos = []
    for hoja in ("Interrupciones 2025", "Interrupciones 2026"):
        for fila in libro[hoja].iter_rows(values_only=True):
            if not fila or len(fila) < 16 or not fila[15]:
                continue
            if "DEFICIT" not in str(fila[15]).upper():
                continue
            inicio = datetime.combine(a_fecha(fila[9]), a_hora(fila[10]))
            fin = datetime.combine(a_fecha(fila[11]), a_hora(fila[12]))
            eventos.append({"inicio": inicio, "fin": fin, "ens": float(fila[14]),
                            "causa": str(fila[15]).strip()})
    eventos.sort(key=lambda e: e["inicio"])
    for n, e in enumerate(eventos, 1):
        e["n"] = n
    return eventos


def leer_cmg(ruta):
    ws = load_workbook(ruta, read_only=True).active  # hoja "Horario" (primera)
    encabezados = [c for c in next(ws.iter_rows(max_row=1, values_only=True))]
    col = {nombre: i for i, nombre in enumerate(encabezados)}
    serie = {}
    for fila in ws.iter_rows(min_row=2, values_only=True):
        if fila[col["Fecha"]] is None:
            continue
        clave = (a_fecha(fila[col["Fecha"]]), int(fila[col["Periodo"]]))
        serie[clave] = (fila[col["Central marginal"]], fila[col["Sin tope (RD$/MWh)"]],
                        fila[col["Con tope (RD$/MWh)"]])
    return serie


def tramos(evento):
    """Divide el evento en tramos por período horario (período 1 = 00:00-01:00)."""
    total = (evento["fin"] - evento["inicio"]).total_seconds() / 60
    t = evento["inicio"]
    while t < evento["fin"]:
        siguiente = min(evento["fin"], t.replace(minute=0, second=0) + timedelta(hours=1))
        minutos = (siguiente - t).total_seconds() / 60
        yield t.date(), t.hour + 1, minutos, evento["ens"] * minutos / total
        t = siguiente


def encabezado(ws, alto=40):
    for celda in ws[1]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="1F5597")
        celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = alto
    ws.freeze_panes = "A2"


def formato(ws, anchos, formatos):
    for i, ancho in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(i)].width = ancho
    for columna, fmt in formatos.items():
        for (celda,) in ws.iter_rows(min_row=2, min_col=columna, max_col=columna):
            celda.number_format = fmt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cmg", type=Path, help="consolidado del CMg (hoja Horario)")
    parser.add_argument("--interrupciones", type=Path, default=INTERRUPCIONES)
    parser.add_argument("--salida", type=Path, default=SALIDA)
    args = parser.parse_args(argv)

    ruta_cmg = args.cmg or max(CARPETA_CMG.glob("CMg_horario_y_CMET_*.xlsx"),
                               key=lambda p: p.stat().st_mtime, default=None)
    if ruta_cmg is None:
        sys.exit("No se encontró el consolidado del CMg. Ejecute antes descargar_cmg_ponderado.py")

    eventos = leer_eventos(args.interrupciones)
    serie = leer_cmg(ruta_cmg)

    libro = Workbook()
    det = libro.active
    det.title = "Detalle horario"
    det.append(["Evento", "Fecha", "Periodo", "Hora", "Minutos", "ENS asignada (MWh)",
                "Central marginal", "CMg sin tope (RD$/MWh)", "CMg con tope (RD$/MWh)",
                "Valor con tope (RD$)", "Valor sin tope (RD$)", "Ventana punta (19-24 h)"])
    resumen = defaultdict(lambda: {"ens": 0.0, "con": 0.0, "sin": 0.0, "desab": 0.0,
                                   "punta": 0.0, "faltan": 0})
    for e in eventos:
        for dia, periodo, minutos, ens in tramos(e):
            central, sin_tope, con_tope = serie.get((dia, periodo), (None, None, None))
            r = resumen[e["n"]]
            r["ens"] += ens
            if con_tope is None:
                r["faltan"] += 1
            else:
                r["con"] += ens * con_tope
                r["sin"] += ens * sin_tope
            if str(central).upper() == "DESABASTECIMIENTO":
                r["desab"] += ens
            if periodo in PUNTA:
                r["punta"] += ens
            det.append([e["n"], dia, periodo, f"{periodo - 1:02d}:00-{periodo:02d}:00",
                        round(minutos, 2), ens, central or "SIN DATO", sin_tope, con_tope,
                        ens * con_tope if con_tope is not None else None,
                        ens * sin_tope if sin_tope is not None else None,
                        "Sí" if periodo in PUNTA else "No"])
    encabezado(det)
    formato(det, [8, 12, 9, 13, 9, 14, 30, 16, 16, 16, 16, 12],
            {2: "yyyy-mm-dd", 6: "0.0000", 8: "#,##0.00", 9: "#,##0.00",
             10: "#,##0", 11: "#,##0"})

    res = libro.create_sheet("Resumen por evento")
    res.append(["Evento", "Inicio", "Fin", "Duración (h)", "ENS (MWh)",
                "CMg medio ponderado con tope (RD$/MWh)", "Valor con tope (RD$)",
                "Valor sin tope (RD$)", "% ENS con central marginal DESABASTECIMIENTO",
                "% ENS en ventana 19-24 h", "Tramos sin dato de CMg"])
    for e in eventos:
        r = resumen[e["n"]]
        res.append([e["n"], e["inicio"], e["fin"],
                    (e["fin"] - e["inicio"]).total_seconds() / 3600, r["ens"],
                    r["con"] / r["ens"] if r["ens"] else None, r["con"], r["sin"],
                    r["desab"] / r["ens"] if r["ens"] else None,
                    r["punta"] / r["ens"] if r["ens"] else None, r["faltan"]])
    ultima = res.max_row
    res.append(["Total", None, None, f"=SUM(D2:D{ultima})", f"=SUM(E2:E{ultima})",
                f"=G{ultima + 1}/E{ultima + 1}", f"=SUM(G2:G{ultima})", f"=SUM(H2:H{ultima})",
                None, None, f"=SUM(K2:K{ultima})"])
    for celda in res[ultima + 1]:
        celda.font = Font(bold=True)
    encabezado(res, 55)
    formato(res, [8, 17, 17, 10, 11, 18, 16, 16, 16, 14, 10],
            {2: "yyyy-mm-dd hh:mm", 3: "yyyy-mm-dd hh:mm", 4: "0.00", 5: "0.000",
             6: "#,##0.00", 7: "#,##0", 8: "#,##0", 9: "0.0%", 10: "0.0%"})

    notas = libro.create_sheet("Notas")
    for fila in [
        ["Eventos", f"Registro de interrupciones de Edeeste ({args.interrupciones.name}), causa "
                    "DEFICIT DE GENERACION, circuito TIM208."],
        ["Costo marginal", f"CMg ponderado horario del OC, consolidado {ruta_cmg.name}. "
                           "https://www.oc.do/Servicios/Reporte/CostosMarginales"],
        ["Reparto", "La ENS de cada evento se reparte entre los períodos horarios que abarca, "
                    "proporcional a los minutos (potencia constante). Período 1 = 00:00-01:00."],
        ["Valor con tope", "ENS del tramo × CMg con tope del período: el precio al que se liquida "
                           "en el mercado spot. Con DESABASTECIMIENTO equivale al CMET vigente."],
        ["Moneda", "RD$ corrientes de cada fecha. Para US$ usar la tasa del Banco Central del día."],
        ["Generado", datetime.now().strftime("%Y-%m-%d %H:%M")],
    ]:
        notas.append(fila)
    for celda in notas["A"]:
        celda.font = Font(bold=True)
    notas.column_dimensions["A"].width = 16
    notas.column_dimensions["B"].width = 110
    for (celda,) in notas.iter_rows(min_col=2, max_col=2):
        celda.alignment = Alignment(wrap_text=True, vertical="top")

    args.salida.parent.mkdir(parents=True, exist_ok=True)
    libro.save(args.salida)
    total_ens = sum(r["ens"] for r in resumen.values())
    total_con = sum(r["con"] for r in resumen.values())
    print(f"{len(eventos)} eventos · ENS {total_ens:.2f} MWh · valor con tope RD$ {total_con:,.0f}")
    print(f"Archivo: {args.salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
