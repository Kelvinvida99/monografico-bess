"""Serie horaria de costos marginales del SENI y CMET mensual (fuente: OC).

Fuente: https://www.oc.do/Servicios/Reporte/CostosMarginales (pestaña
"Central Marginal", opción "Ponderada"). Cada día trae 24 períodos horarios;
el período 1 corresponde a 00:00-01:00 y el 24 a 23:00-24:00.

Sin argumentos descarga desde el 1 de enero de 2026 hasta ayer. Ejemplos:
    python descargar_cmg_ponderado.py
    python descargar_cmg_ponderado.py --desde 2025-10-01 --hasta 2026-10-31
    python descargar_cmg_ponderado.py --solo-consolidar
    python descargar_cmg_ponderado.py --csv serie.csv --desde 2025-10-01

Resultado:
    CMg_Ponderado/Diarios/AAAA-MM/CMg Ponderado AAAA-MM-DD.xlsx   (un Excel por día)
    CMg_Ponderado/CMg_Ponderado_<desde>_a_<hasta>.xlsx            (consolidado)

Volver a ejecutar solo descarga lo que falte: lo ya descargado no se toca.
Código de salida: 0 si todo quedó completo, 1 si algo falló o quedó pendiente.
"""
import argparse
import logging
import os
import sys
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

import requests
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

BASE = Path(__file__).resolve().parent
SALIDA = BASE / "CMg_Ponderado"
DIARIOS = SALIDA / "Diarios"
LOG = SALIDA / "descarga_cmg.log"

API = "https://apps.oc.org.do/wsOCWebsiteChart/Service.asmx/GetCentralMarginalPonderadaJSon"
CLAVE_JSON = "GetCentralMarginalPonderada"

DESDE_DEFECTO = date(2026, 1, 1)
HASTA_DEFECTO = None           # None = hasta ayer
PUNTA = range(20, 25)          # períodos 20-24 = 19:00-24:00 (ventana de punta del SENI)
DESABASTECIMIENTO = "DESABASTECIMIENTO"

HILOS = 4
TIMEOUT = 120
INTENTOS = 3
PAUSA = 0.3                    # segundos entre peticiones de un mismo hilo

OK, OMITIDO, PENDIENTE, ERROR = "OK", "YA EXISTE", "PENDIENTE", "ERROR"

ENCABEZADOS_DIA = ["Subsistema", "Fecha", "Periodo", "Hora inicio", "Central marginal",
                   "Sin tope (RD$/MWh)", "Con tope (RD$/MWh)"]

log = logging.getLogger("cmg")
_local = threading.local()


def sesion():
    """Una sesión HTTP por hilo."""
    if not hasattr(_local, "sesion"):
        _local.sesion = requests.Session()
        _local.sesion.headers["User-Agent"] = "descarga-cmg-oc/1.0"
    return _local.sesion


def pedir_json(url):
    for intento in range(1, INTENTOS + 1):
        try:
            respuesta = sesion().get(url, timeout=TIMEOUT)
            respuesta.raise_for_status()
            return respuesta.json()
        except (requests.RequestException, ValueError) as error:
            if intento == INTENTOS:
                raise
            log.debug("Intento %d fallido (%s): %s", intento, url, error)
            time.sleep(3 * intento)


def archivo_del_dia(dia):
    return DIARIOS / f"{dia.year}-{dia.month:02d}" / f"CMg Ponderado {dia.isoformat()}.xlsx"


def estilo_encabezado(ws):
    for celda in ws[1]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="1F5597")
        celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.freeze_panes = "A2"


def ajustar(ws, anchos, formatos):
    for indice, ancho in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(indice)].width = ancho
    for columna, formato in formatos.items():
        for (celda,) in ws.iter_rows(min_row=2, min_col=columna, max_col=columna):
            celda.number_format = formato
    ws.auto_filter.ref = ws.dimensions


def guardar(libro, destino):
    """Guarda primero en .part para no dejar archivos a medias."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + ".part")
    try:
        libro.save(parcial)
        os.replace(parcial, destino)
    finally:
        parcial.unlink(missing_ok=True)


# --- Descarga diaria --------------------------------------------------------

def descargar_dia(dia):
    destino = archivo_del_dia(dia)
    if destino.exists():
        return dia, OMITIDO, destino.name
    try:
        registros = pedir_json(f"{API}?Fecha={dia.isoformat()}").get(CLAVE_JSON) or []
        if not registros:
            return dia, PENDIENTE, "sin datos publicados"
        n = escribir_dia(registros, destino)
        aviso = "" if n == 24 else f" (atención: {n} períodos)"
        time.sleep(PAUSA)
        return dia, OK, f"{destino.name}{aviso}"
    except Exception as error:  # noqa: BLE001
        return dia, ERROR, f"{type(error).__name__}: {error}"


def escribir_dia(registros, destino):
    """Guarda los registros de un día (formato de la API del OC) en un Excel."""
    filas = []
    for r in sorted(registros, key=lambda x: (x["SUBSISTEMA"], int(x["PERIODO"]))):
        periodo = int(r["PERIODO"])
        filas.append([r["SUBSISTEMA"], datetime.fromisoformat(r["FECHA"]).date(), periodo,
                      f"{periodo - 1:02d}:00", r["CENTRAL"], r["VALOR"], r["TOPE"]])
    libro = Workbook()
    ws = libro.active
    ws.title = "CMg Ponderado"
    ws.append(ENCABEZADOS_DIA)
    for fila in filas:
        ws.append(fila)
    estilo_encabezado(ws)
    ajustar(ws, [14, 12, 9, 11, 42, 20, 20],
            {2: "yyyy-mm-dd", 6: "#,##0.0000", 7: "#,##0.0000"})
    guardar(libro, destino)
    return len(filas)


def importar_csv(ruta):
    """Crea los Excel diarios desde un CSV exportado (subsistema,fecha,periodo,central,
    valor_sin_tope,valor_con_tope). No sobrescribe días ya existentes."""
    import csv
    por_dia = defaultdict(list)
    with open(ruta, encoding="utf-8-sig", newline="") as archivo:
        for r in csv.DictReader(archivo):
            por_dia[r["fecha"]].append({
                "SUBSISTEMA": r["subsistema"], "FECHA": r["fecha"] + "T00:00:00",
                "PERIODO": int(r["periodo"]), "CENTRAL": r["central"],
                "VALOR": float(r["valor_sin_tope"]), "TOPE": float(r["valor_con_tope"])})
    nuevos = 0
    for fecha, registros in sorted(por_dia.items()):
        destino = archivo_del_dia(date.fromisoformat(fecha))
        if not destino.exists():
            escribir_dia(registros, destino)
            nuevos += 1
    log.info("Importados desde CSV: %d días nuevos de %d", nuevos, len(por_dia))
    return sorted(date.fromisoformat(f) for f in por_dia)


# --- Consolidado ------------------------------------------------------------

def leer_diarios(dias):
    filas, faltantes = [], []
    for dia in dias:
        ruta = archivo_del_dia(dia)
        if not ruta.exists():
            faltantes.append(dia)
            continue
        ws = load_workbook(ruta, read_only=True).active
        for fila in ws.iter_rows(min_row=2, values_only=True):
            if fila and fila[2] is not None:
                subsistema, fecha, periodo, hora, central, sin_tope, con_tope = fila[:7]
                fecha = fecha.date() if isinstance(fecha, datetime) else fecha
                filas.append((subsistema, fecha, int(periodo), hora, central, sin_tope, con_tope))
    return filas, faltantes


def promedio(valores):
    return sum(valores) / len(valores) if valores else None


CMET_VERIFICADO = {(2026, 2): (9058.770, "SIE-174-2025-MEM")}


def semana_de(fecha):
    """Semana operativa del OC: de sábado a viernes. Devuelve el sábado inicial."""
    return fecha - timedelta(days=(fecha.weekday() + 2) % 7)


def tope_semanal(filas):
    """Tope vigente por semana operativa (RD$/MWh).

    En las horas en que el OC aplica el tope (CMg sin tope > CMg con tope) o en
    que la central marginal es DESABASTECIMIENTO, el valor "con tope" es el
    Costo Marginal Tope de Energía vigente (por SIE-151-2024-MEM y
    SIE-174-2025-MEM el costo de desabastecimiento se fija igual al CMET).
    El OC lo actualiza cada semana (sábado a viernes) en RD$/MWh.
    Devuelve {sábado: (valor, horas que lo confirman, otros valores)}.
    """
    conteo = defaultdict(lambda: defaultdict(int))
    for _, fecha, _, _, central, sin_tope, con_tope in filas:
        if con_tope is None:
            continue
        topado = sin_tope is not None and sin_tope > con_tope + 1e-6
        if topado or str(central).upper() == DESABASTECIMIENTO:
            conteo[semana_de(fecha)][round(con_tope, 4)] += 1
    semanas = {}
    for sabado, valores in conteo.items():
        valor = max(valores, key=valores.get)
        semanas[sabado] = (valor, valores[valor], sorted(v for v in valores if v != valor))
    return semanas


def hoja_cmet(libro, filas, semanas):
    dias = sorted({f[1] for f in filas})

    ws = libro.create_sheet("CMET semanal")
    ws.append(["Semana desde (sábado)", "Semana hasta (viernes)", "CMET vigente (RD$/MWh)",
               "Horas que lo confirman", "Otros valores en la semana (RD$/MWh)"])
    todas = sorted({semana_de(d) for d in dias})
    for sabado in todas:
        valor, horas, otros = semanas.get(sabado, (None, 0, []))
        ws.append([sabado, sabado + timedelta(days=6), valor, horas,
                   " / ".join(f"{v:,.4f}" for v in otros) or "—"])
    estilo_encabezado(ws)
    ajustar(ws, [14, 14, 16, 12, 34], {1: "yyyy-mm-dd", 2: "yyyy-mm-dd", 3: "#,##0.0000"})
    ws.row_dimensions[1].height = 45

    por_mes = defaultdict(list)
    for d in dias:
        por_mes[(d.year, d.month)].append((d, semanas.get(semana_de(d), (None,))[0]))
    wm = libro.create_sheet("CMET mensual")
    wm.append(["Año", "Mes", "CMET medio del mes (RD$/MWh)", "CMET mínimo (RD$/MWh)",
               "CMET máximo (RD$/MWh)", "Días con CMET identificado", "Días con datos",
               "Valor oficial SIE (RD$/MWh)", "Resolución", "Diferencia vs. SIE (RD$/MWh)",
               "Observación"])
    for (anio, mes), lista in sorted(por_mes.items()):
        valores = [v for _, v in lista if v is not None]
        oficial, resolucion = CMET_VERIFICADO.get((anio, mes), (None, None))
        medio = promedio(valores)
        if not valores:
            obs = "Ninguna hora alcanzó el tope: tomar el CMET de la resolución SIE del mes."
        elif len(valores) < len(lista):
            obs = "Media de los días con tope identificado (semanas sin horas topadas quedan fuera)."
        else:
            obs = "Media diaria del tope semanal aplicado por el OC."
        wm.append([anio, mes, medio, min(valores, default=None), max(valores, default=None),
                   len(valores), len(lista), oficial, resolucion,
                   (medio - oficial) if (oficial is not None and medio is not None) else None, obs])
    estilo_encabezado(wm)
    ajustar(wm, [7, 6, 16, 14, 14, 12, 10, 14, 20, 14, 62],
            {c: "#,##0.0000" for c in (3, 4, 5, 8, 10)})
    wm.row_dimensions[1].height = 45


def consolidar(desde, hasta):
    dias = [desde + timedelta(n) for n in range((hasta - desde).days + 1)]
    filas, faltantes = leer_diarios(dias)
    if not filas:
        log.warning("No hay archivos diarios para consolidar.")
        return None

    libro = Workbook()
    semanas = tope_semanal(filas)

    # Hoja 1: serie horaria completa
    ws = libro.active
    ws.title = "Horario"
    ws.append(["Subsistema", "Fecha", "Año", "Mes", "Periodo", "Hora inicio", "Central marginal",
               "Sin tope (RD$/MWh)", "Con tope (RD$/MWh)", "Ventana punta (19-24 h)",
               "Desabastecimiento", "Tope aplicado", "CMET semanal vigente (RD$/MWh)"])
    for subsistema, fecha, periodo, hora, central, sin_tope, con_tope in filas:
        ws.append([subsistema, fecha, fecha.year, fecha.month, periodo, hora, central,
                   sin_tope, con_tope,
                   "Sí" if periodo in PUNTA else "No",
                   "Sí" if str(central).upper() == DESABASTECIMIENTO else "No",
                   "Sí" if sin_tope is not None and con_tope is not None
                   and sin_tope > con_tope + 1e-6 else "No",
                   semanas.get(semana_de(fecha), (None,))[0]])
    estilo_encabezado(ws)
    ajustar(ws, [14, 12, 7, 6, 9, 11, 40, 18, 18, 14, 16, 12, 18],
            {2: "yyyy-mm-dd", 8: "#,##0.00", 9: "#,##0.00", 13: "#,##0.0000"})

    # Hoja 2: resumen mensual (subsistema principal o el que venga)
    grupos = defaultdict(list)
    for fila in filas:
        grupos[(fila[0], fila[1].year, fila[1].month)].append(fila)
    rm = libro.create_sheet("Resumen mensual")
    rm.append(["Subsistema", "Año", "Mes", "Días con datos", "Horas",
               "CMg medio con tope (RD$/MWh)", "CMg medio en punta con tope (RD$/MWh)",
               "CMg medio fuera de punta con tope (RD$/MWh)", "CMg máximo sin tope (RD$/MWh)",
               "Horas en desabastecimiento", "Horas en desabastecimiento en punta",
               "Horas con tope aplicado", "Valores de desabastecimiento observados (RD$/MWh)"])
    for (subsistema, anio, mes), grupo in sorted(grupos.items()):
        con_tope = [f[6] for f in grupo if f[6] is not None]
        punta = [f[6] for f in grupo if f[2] in PUNTA and f[6] is not None]
        fuera = [f[6] for f in grupo if f[2] not in PUNTA and f[6] is not None]
        desab = [f for f in grupo if str(f[4]).upper() == DESABASTECIMIENTO]
        tope = [f for f in grupo if f[5] is not None and f[6] is not None and f[5] > f[6] + 1e-6]
        valores_cd = sorted({round(f[6], 4) for f in desab if f[6] is not None})
        rm.append([subsistema, anio, mes, len({f[1] for f in grupo}), len(grupo),
                   promedio(con_tope), promedio(punta), promedio(fuera),
                   max((f[5] for f in grupo if f[5] is not None), default=None),
                   len(desab), sum(1 for f in desab if f[2] in PUNTA), len(tope),
                   " / ".join(f"{v:,.4f}" for v in valores_cd) or "—"])
    estilo_encabezado(rm)
    ajustar(rm, [14, 7, 6, 10, 8, 18, 18, 18, 18, 16, 16, 14, 26],
            {c: "#,##0.00" for c in (6, 7, 8, 9)})
    rm.row_dimensions[1].height = 45

    # Hojas 3 y 4: CMET semanal y mensual
    hoja_cmet(libro, filas, semanas)

    # Hoja 5: perfil horario promedio
    perfil = defaultdict(list)
    for f in filas:
        if f[6] is not None:
            perfil[f[2]].append(f[6])
    ph = libro.create_sheet("Perfil horario")
    ph.append(["Periodo", "Hora inicio", "CMg medio con tope (RD$/MWh)",
               "CMg mínimo con tope (RD$/MWh)", "CMg máximo con tope (RD$/MWh)", "Ventana punta"])
    for periodo in sorted(perfil):
        v = perfil[periodo]
        ph.append([periodo, f"{periodo - 1:02d}:00", promedio(v), min(v), max(v),
                   "Sí" if periodo in PUNTA else "No"])
    estilo_encabezado(ph)
    ajustar(ph, [9, 11, 20, 20, 20, 12], {c: "#,##0.00" for c in (3, 4, 5)})
    ph.row_dimensions[1].height = 30

    # Hoja 6: notas y días faltantes
    nt = libro.create_sheet("Notas")
    notas = [
        ["Fuente", "Organismo Coordinador del SENI (OC). Reporte Costos Marginales, "
                   "Central Marginal, opción Ponderada. https://www.oc.do/Servicios/Reporte/CostosMarginales"],
        ["Período", f"{desde.isoformat()} a {hasta.isoformat()}"],
        ["Generado", datetime.now().strftime("%Y-%m-%d %H:%M")],
        ["Períodos", "Período 1 = 00:00-01:00; período 24 = 23:00-24:00."],
        ["Ventana de punta", "Períodos 20 a 24 (19:00-24:00)."],
        ["Sin tope", "Costo marginal resultante del despacho, antes de aplicar el tope."],
        ["Con tope", "Costo marginal liquidado, limitado al Costo Marginal Tope (CMET / costo de "
                     "desabastecimiento vigente en el mes)."],
        ["CMET", "Derivado de la serie: valor 'con tope' en las horas en que se aplicó el tope "
                 "o la central marginal fue DESABASTECIMIENTO (SIE-151-2024-MEM y SIE-174-2025-MEM: "
                 "costo de desabastecimiento = CMET). El OC lo aplica en RD$/MWh con valores "
                 "semanales (sábado a viernes); el CMET mensual oficial lo fija la SIE en US$/MWh. "
                 "Contrastar con la resolución SIE antes de citarlo."],
        ["Desabastecimiento", "Horas en que la central marginal reportada es DESABASTECIMIENTO "
                              "(CMg igual al costo de desabastecimiento)."],
        ["Días esperados", len(dias)],
        ["Días con datos", len(dias) - len(faltantes)],
        ["Días faltantes", ", ".join(d.isoformat() for d in faltantes) or "Ninguno"],
    ]
    for fila in notas:
        nt.append(fila)
    for celda in nt["A"]:
        celda.font = Font(bold=True)
    nt.column_dimensions["A"].width = 20
    nt.column_dimensions["B"].width = 110
    for (celda,) in nt.iter_rows(min_col=2, max_col=2):
        celda.alignment = Alignment(wrap_text=True, vertical="top")

    destino = SALIDA / f"CMg_horario_y_CMET_{desde.isoformat()}_a_{hasta.isoformat()}.xlsx"
    guardar(libro, destino)
    log.info("Consolidado: %s (%d horas, %d días faltantes)", destino.name, len(filas), len(faltantes))
    return destino


# --- Ejecución --------------------------------------------------------------

def leer_fecha(texto):
    try:
        return date.fromisoformat(texto)
    except ValueError:
        raise argparse.ArgumentTypeError(f"fecha inválida '{texto}', use AAAA-MM-DD") from None


def configurar_log():
    SALIDA.mkdir(parents=True, exist_ok=True)
    log.setLevel(logging.INFO)
    log.handlers.clear()
    consola = logging.StreamHandler(sys.stdout)
    consola.setFormatter(logging.Formatter("%(message)s"))
    archivo = logging.FileHandler(LOG, encoding="utf-8")
    archivo.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%Y-%m-%d %H:%M:%S"))
    log.addHandler(consola)
    log.addHandler(archivo)


def main(argv=None):
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Descarga el CMg ponderado horario del OC.")
    parser.add_argument("--desde", type=leer_fecha, default=DESDE_DEFECTO,
                        help=f"primer día (AAAA-MM-DD). Por defecto {DESDE_DEFECTO}")
    parser.add_argument("--hasta", type=leer_fecha, default=HASTA_DEFECTO,
                        help="último día (AAAA-MM-DD). Por defecto, ayer")
    parser.add_argument("--csv", type=Path,
                        help="importa la serie desde un CSV exportado en lugar de descargarla")
    parser.add_argument("--solo-consolidar", action="store_true",
                        help="no descarga; solo arma el consolidado con lo que ya existe")
    args = parser.parse_args(argv)

    ayer = date.today() - timedelta(days=1)
    hasta = min(args.hasta or ayer, ayer)
    if args.desde > hasta:
        parser.error("el rango no tiene días cerrados (la fecha final debe ser anterior a hoy)")

    configurar_log()
    dias = [args.desde + timedelta(n) for n in range((hasta - args.desde).days + 1)]
    log.info("CMg ponderado del %s al %s (%d días)", args.desde, hasta, len(dias))

    estados = []
    if args.csv:
        importar_csv(args.csv)
    elif not args.solo_consolidar:
        with ThreadPoolExecutor(max_workers=HILOS) as hilos:
            for dia, estado, detalle in hilos.map(descargar_dia, dias):
                estados.append(estado)
                if estado != OMITIDO:
                    registrar = log.error if estado == ERROR else \
                        log.warning if estado == PENDIENTE else log.info
                    registrar("  %-10s %s  %s", estado, dia.isoformat(), detalle)
        log.info("Descargados: %d · Ya existían: %d · Pendientes: %d · Errores: %d",
                 estados.count(OK), estados.count(OMITIDO),
                 estados.count(PENDIENTE), estados.count(ERROR))

    consolidar(args.desde, hasta)

    if estados.count(PENDIENTE) or estados.count(ERROR):
        log.warning("Incompleto. Vuelva a ejecutar para completar lo que falte.")
        return 1
    log.info("Completo. Archivos en: %s", SALIDA)
    return 0


if __name__ == "__main__":
    sys.exit(main())
