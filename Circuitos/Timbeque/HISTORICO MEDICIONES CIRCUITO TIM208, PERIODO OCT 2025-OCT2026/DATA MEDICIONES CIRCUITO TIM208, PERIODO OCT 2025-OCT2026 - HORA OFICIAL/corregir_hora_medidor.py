"""Copia de las mediciones horarias del medidor TIM II-MS08 (cabecera del circuito TIM208) con la hora corregida
como en el monográfico «BESS en la ventana de punta del SENI, circuito TIM208».

Corrección (Anexo E del monográfico): hora oficial = hora del medidor + 23 minutos. En los dos apagones generales del
período (11-nov-2025 y 23-feb-2026), el reloj del medidor marca la pérdida de tensión entre 20 y 25 minutos antes de
la hora oficial publicada por el OC y el IEUASD; se suma el punto medio, 23 minutos. FECHA es el fin del intervalo
horario. Los valores medidos (energías, tensiones y corrientes) no se modifican.

Columnas añadidas a cada archivo:
  FECHA MEDIDOR      FECHA original, en la hora del reloj del medidor.
  FECHA DEL PERÍODO  Fecha del período horario al que el monográfico asigna el registro en la valorización.
  PERÍODO            Período horario de esa fecha (1 = 00:00–01:00 ... 24 = 23:00–24:00). Es el período de la hora
                     oficial que contiene 37 de los 60 minutos del registro, el mismo que asigna la hora del medidor.

Escribe además Serie_horaria_TIM208_9672h.xlsx: las 9,672 horas de la valorización (1-oct-2025, período 1, a
7-nov-2026, período 24), con los mismos valores y redondeos de la hoja «Curva medida» del libro de cálculo.

Uso: python corregir_hora_medidor.py [archivos | serie | todo]   (por defecto, todo)
Lee la carpeta original, que debe estar junto a esta, y escribe aquí. Requiere Python 3, xlrd, xlwt (para guardar
los archivos en .xls, como los originales) y openpyxl (para la serie y la comparación con el libro de cálculo).
"""
import os, sys, glob, datetime as dt, json
import xlrd, xlwt, openpyxl
from openpyxl.styles import Font, Alignment, PatternFill

AQUI = os.path.dirname(os.path.abspath(__file__))
ORIG = os.path.join(os.path.dirname(AQUI), 'DATA MEDICIONES CIRCUITO TIM208, PERIODO OCT 2025-OCT2026')
RAIZ = os.path.normpath(os.path.join(AQUI, '..', '..', '..', '..'))          # carpeta Monografico_v2
AJUSTE = dt.timedelta(minutes=23)
ENC = ['FECHA', 'kWhD', 'kWhR', 'kVarhD', 'kVarhR', 'kVAhD', 'Vln_A', 'Vln_B', 'Vln_C', 'Ia', 'Ib', 'Ic']
NUEVAS = ['FECHA MEDIDOR', 'FECHA DEL PERÍODO', 'PERÍODO']
FMT_F = 'dd/mm/yyyy  hh:mm'
NOTA = 'FECHA en hora oficial = hora del medidor + 23 min (fin del intervalo horario; Anexo E del monográfico)'
INICIO, DIAS, FIN_MED = dt.date(2025, 10, 1), 403, dt.date(2026, 10, 31)
# Seis eventos de déficit: inicio y fin según el medidor (ajuste de la energía horaria; hoja «Eventos medidos»)
EVENTOS = [(dt.datetime(2025, 10, 11, 20, 40), dt.datetime(2025, 10, 12, 0, 23)),
           (dt.datetime(2026, 1, 31, 20, 28), dt.datetime(2026, 1, 31, 21, 15)),
           (dt.datetime(2026, 5, 4, 19, 46), dt.datetime(2026, 5, 4, 20, 44)),
           (dt.datetime(2026, 8, 26, 20, 35), dt.datetime(2026, 8, 27, 0, 37)),
           (dt.datetime(2026, 8, 27, 22, 2), dt.datetime(2026, 8, 28, 1, 4)),
           (dt.datetime(2026, 9, 20, 21, 5), dt.datetime(2026, 9, 20, 23, 21))]


def periodo(t_oficial):
    """Fecha y período (1 a 24) del registro que termina en t_oficial."""
    t0 = t_oficial - dt.timedelta(hours=1)
    return t0.date(), t0.hour + 1


def leer(fn, encabezado=ENC):
    """Registros de un archivo: FECHA (y, en la copia, FECHA MEDIDOR y FECHA DEL PERÍODO) como fecha y hora."""
    b = xlrd.open_workbook(fn)
    s = b.sheet_by_index(0)
    assert s.row_values(1)[:len(encabezado)] == encabezado, (fn, s.row_values(1))
    filas = []
    for i in range(2, s.nrows):
        v = s.row_values(i)[:len(encabezado)]
        if v[0] == '':
            continue
        r = [xlrd.xldate_as_datetime(v[0], b.datemode)] + [float(x) for x in v[1:12]]
        if len(encabezado) > 12:
            r += [xlrd.xldate_as_datetime(v[12], b.datemode), xlrd.xldate_as_datetime(v[13], b.datemode).date(), int(v[14])]
        filas.append(r)
    return (s.cell_value(0, 0), s.cell_value(0, 8)), filas


def archivos():
    fuentes = sorted(glob.glob(os.path.join(ORIG, '*.xls')))
    assert len(fuentes) == 13, len(fuentes)
    est_f = xlwt.easyxf(num_format_str=FMT_F)
    est_d = xlwt.easyxf(num_format_str='dd/mm/yyyy')
    est_n = xlwt.easyxf(num_format_str='0.000')
    est_p = xlwt.easyxf(num_format_str='0')
    est_e = xlwt.easyxf('font: bold on')
    est_nota = xlwt.easyxf('font: italic on')
    for fn in fuentes:
        cab, filas = leer(fn)
        wb = xlwt.Workbook(encoding='utf-8')
        ws = wb.add_sheet('Sheet1')
        ws.write_merge(0, 0, 0, 1, cab[0])
        ws.write_merge(0, 0, 8, 10, cab[1])
        ws.write(0, 2, NOTA, est_nota)
        for j, h in enumerate(ENC + NUEVAS):
            ws.write(1, j, h, est_e)
        for i, r in enumerate(filas, 2):
            t_med = r[0]
            t_of = t_med + AJUSTE
            f_p, p = periodo(t_of)
            ws.write(i, 0, t_of, est_f)
            for j, x in enumerate(r[1:12], 1):
                ws.write(i, j, x, est_n)
            ws.write(i, 12, t_med, est_f)
            ws.write(i, 13, f_p, est_d)
            ws.write(i, 14, p, est_p)
        for j, w in enumerate((18, 11, 9, 11, 9, 11, 10, 10, 10, 9, 9, 9, 18, 13, 9)):
            ws.col(j).width = 256 * w
        ws.set_panes_frozen(True)
        ws.set_horz_split_pos(2)
        wb.save(os.path.join(AQUI, os.path.basename(fn)))
    # comprobación: misma cantidad de registros, mismos valores y FECHA = FECHA del medidor + 23 min
    n = 0
    for fn in fuentes:
        _, fo = leer(fn)
        _, fc = leer(os.path.join(AQUI, os.path.basename(fn)), ENC + NUEVAS)
        assert len(fo) == len(fc), fn
        for a, b in zip(fo, fc):
            assert b[0] == a[0] + AJUSTE and b[12] == a[0], (fn, a[0], b[0], b[12])
            assert all(x == y for x, y in zip(a[1:12], b[1:12])), (fn, a[0])
            assert (b[13], b[14]) == periodo(b[0]), (fn, a[0])
        n += len(fo)
    print(json.dumps({'archivos': len(fuentes), 'registros': n}, ensure_ascii=False))


def serie():
    med = {}
    primero = ultimo = None
    for fn in sorted(glob.glob(os.path.join(AQUI, 'TIM2MS08-*.xls'))):
        _, filas = leer(fn, ENC + NUEVAS)
        for r in filas:
            clave = (r[13], r[14])
            assert clave not in med, clave
            med[clave] = r
            primero = r[0] if primero is None or r[0] < primero else primero
            ultimo = r[0] if ultimo is None or r[0] > ultimo else ultimo
    assert len(med) == 9504, len(med)
    filas = []
    for d in range(DIAS):
        f = INICIO + dt.timedelta(days=d)
        fmed = f if f <= FIN_MED else f - dt.timedelta(days=364)
        for p in range(1, 25):
            r = med[(fmed, p)]
            filas.append(dict(fecha=f, periodo=p, fmed=fmed, t_of=r[0], t_med=r[12], kwh=round(float(r[1]), 4), kvarh=round(float(r[3]), 4),
                              kvah=round(float(r[5]), 4), va=round(float(r[6]), 2), vb=round(float(r[7]), 2), vc=round(float(r[8]), 2),
                              ia=round(float(r[9]), 2), ib=round(float(r[10]), 2), ic=round(float(r[11]), 2), relleno=int(f != fmed)))
    assert len(filas) == 9672
    # comparación con la hoja «Curva medida» del libro de cálculo, si está en la carpeta del monográfico
    comp = None
    libros = sorted(glob.glob(os.path.join(RAIZ, 'Calculos_respaldo_Monografico*.xlsx')), key=os.path.getmtime)
    if libros:
        wb = openpyxl.load_workbook(libros[-1], data_only=True, read_only=True)
        cv = wb['Curva medida']
        dif = 0
        for x, r in zip(filas, cv.iter_rows(min_row=82, max_row=82 + 9671, max_col=26, values_only=True)):
            ok = (r[0].date() == x['fecha'] and r[1] == x['periodo'] and r[2].date() == x['fmed'] and abs(r[5] - x['kwh']) < 1e-6
                  and abs(r[6] - x['kvah']) < 1e-6 and all(abs(r[12 + k] - x[c]) < 1e-6 for k, c in enumerate(('ia', 'ib', 'ic')))
                  and all(abs(r[15 + k] - x[c]) < 1e-6 for k, c in enumerate(('va', 'vb', 'vc'))) and int(r[25]) == x['relleno'])
            dif += not ok
        comp = dict(libro=os.path.basename(libros[-1]), horas_comparadas=9672, diferencias=dif)
    # libro de la serie
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Serie horaria'
    enc = ['Fecha', 'Período', 'Fecha de la medición', 'FECHA del registro (hora oficial)', 'FECHA del registro (medidor)', 'kWhD', 'kVarhD', 'kVAhD',
           'P (MW)', 'S (MVA)', 'Vln_A (V)', 'Vln_B (V)', 'Vln_C (V)', 'Ia (A)', 'Ib (A)', 'Ic (A)', 'Relleno (1 = sí)']
    for j, h in enumerate(enc, 1):
        c = ws.cell(1, j, h); c.font = Font(bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='1F4E79')
        c.alignment = Alignment(wrap_text=True, horizontal='center', vertical='center')
    ws.row_dimensions[1].height = 45
    for i, x in enumerate(filas, 2):
        vals = [x['fecha'], x['periodo'], x['fmed'], x['t_of'], x['t_med'], x['kwh'], x['kvarh'], x['kvah'], round(x['kwh'] / 1000, 7), round(x['kvah'] / 1000, 7),
                x['va'], x['vb'], x['vc'], x['ia'], x['ib'], x['ic'], x['relleno']]
        fmts = ['dd/mm/yyyy', '0', 'dd/mm/yyyy', FMT_F, FMT_F, '0.0000', '0.0000', '0.0000', '0.000', '0.000', '0.00', '0.00', '0.00', '0.00', '0.00', '0.00', '0']
        for j, (v, fm) in enumerate(zip(vals, fmts), 1):
            ws.cell(i, j, v).number_format = fm
    for c, w in zip('ABCDEFGHIJKLMNOPQ', (12, 9, 13, 19, 19, 11, 11, 11, 9, 9, 10, 10, 10, 9, 9, 9, 10)):
        ws.column_dimensions[c].width = w
    ws.freeze_panes = 'A2'
    ev = wb.create_sheet('Eventos de déficit')
    enc2 = ['Evento', 'Inicio (medidor)', 'Fin (medidor)', 'Inicio (hora oficial)', 'Fin (hora oficial)', 'Duración (h)']
    for j, h in enumerate(enc2, 1):
        c = ev.cell(1, j, h); c.font = Font(bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='1F4E79')
    for i, (a, b) in enumerate(EVENTOS, 2):
        ev.cell(i, 1, i - 1)
        for j, v in enumerate((a, b, a + AJUSTE, b + AJUSTE), 2):
            ev.cell(i, j, v).number_format = FMT_F
        ev.cell(i, 6, round((b - a).total_seconds() / 3600, 2)).number_format = '0.00'
    for c, w in zip('ABCDEF', (8, 19, 19, 19, 19, 12)):
        ev.column_dimensions[c].width = w
    ev.cell(9, 1, 'Inicio y fin según el medidor: ajuste por mínimos cuadrados de la energía horaria medida (hoja «Eventos medidos» del libro). '
                  'Hora oficial = hora del medidor + 23 min (Anexo E).').font = Font(italic=True)
    nt = wb.create_sheet('Notas')
    notas = [
        'Serie horaria de TIM208 con que el monográfico valoriza el BESS (secciones 3.2.1, 3.3.3 a 3.3.5 y Anexo D).',
        'Cada fila es un período del costo marginal del OC: 1-oct-2025, período 1, a 7-nov-2026, período 24 (403 días, 9,672 horas).',
        'Período h = de (h − 1):00 a h:00. Cada registro del medidor se asigna al período de la hora oficial que contiene 37 de sus 60 minutos, el mismo que indica la hora del medidor.',
        'La valorización no interpola la curva a la hora oficial: hacerlo aumentaría el ΔCTA del escenario C en 0.12 millones de RD$ por año, el 0.5 % (Anexo E).',
        'Del 1 al 7 de noviembre de 2026, sin mediciones, se usan las del mismo día de la semana de noviembre de 2025 (364 días antes); Relleno = 1.',
        'Valores redondeados como en la hoja «Curva medida»: energías a 4 decimales; tensiones y corrientes a 2. Los archivos mensuales conservan la precisión original.',
        'Los eventos de déficit se fechan en hora oficial: hora del medidor + 23 min (hoja «Eventos de déficit»).',
    ]
    for i, t in enumerate(notas, 1):
        nt.cell(i, 1, t)
    nt.column_dimensions['A'].width = 150
    wb.save(os.path.join(AQUI, 'Serie_horaria_TIM208_9672h.xlsx'))
    tot = sum(x['kwh'] for x in filas if not x['relleno']) / 1e6
    pmax = max((x for x in filas if not x['relleno']), key=lambda x: x['kwh'])
    print(json.dumps({'horas': len(filas), 'horas_relleno': sum(x['relleno'] for x in filas), 'primer_registro_oficial': str(primero),
                      'ultimo_registro_oficial': str(ultimo), 'energia_medida_9504h_GWh': round(tot, 4),
                      'P_max_MW': round(pmax['kwh'] / 1000, 4), 'P_max': f"{pmax['fecha']} P{pmax['periodo']}", 'comparacion': comp}, ensure_ascii=False))


if __name__ == '__main__':
    paso = sys.argv[1] if len(sys.argv) > 1 else 'todo'
    if paso in ('archivos', 'todo'):
        archivos()
    if paso in ('serie', 'todo'):
        serie()
