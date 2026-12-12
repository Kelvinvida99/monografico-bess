# Registros horarios de energia de un agente del MEM (OC, ServiceExtended, GetTEERegistrosHorarioskWhJSon)
#
# Descarga mes por mes, guarda cada mes en JSON y consolida todo en un CSV y un Excel.
# El usuario y la clave se piden al ejecutar y no se guardan en ningun archivo.
#
#   python descargar_registros_horarios.py                      -> Edeeste, 2024 a 2026
#   python descargar_registros_horarios.py --desde 2025-10 --hasta 2026-10
#   python descargar_registros_horarios.py --agente 19 --rehacer   (vuelve a bajar los meses ya guardados)
#   python descargar_registros_horarios.py --solo-consolidar       (no consulta el servicio)
import argparse, csv, datetime, getpass, html, json, os, re, sys, time

URL = 'https://apps.oc.org.do/wsoc/serviceextended.asmx/GetTEERegistrosHorarioskWhJSon'
CLAVE_JSON = 'GetTEERegistrosHorarioskWh'
CAMPOS = ['INYECCIONES_FISICAS', 'RETIROS_FISICOS', 'INYECCIONES_CONTRATOS', 'RETIROS_CONTRATOS', 'UNR', 'EXCEDENTE_DEFICIT']
AQUI = os.path.dirname(os.path.abspath(__file__))


def meses(desde, hasta):
    a, m = desde; a2, m2 = hasta
    while (a, m) <= (a2, m2):
        yield a, m
        m += 1
        if m == 13: a, m = a + 1, 1


def leer_mes(texto):
    t = [int(x) for x in texto.split('-')]
    return t[0], t[1]


def extraer(texto):
    """Devuelve la lista de registros. El servicio puede envolver el JSON en una etiqueta XML <string>."""
    m = re.search(r'<string[^>]*>(.*)</string>', texto, re.S)
    cuerpo = html.unescape(m.group(1)) if m else texto
    datos = json.loads(cuerpo)
    if isinstance(datos, dict):
        for k, v in datos.items():
            if isinstance(v, list): return v
        return []
    return datos if isinstance(datos, list) else []


def descargar(sesion, cred, ano, mes, agente):
    import requests
    aviso = ''
    for intento in range(3):
        try:
            r = sesion.post(URL, data=dict(Ano=ano, Mes=mes, IDAgente=agente, **cred), timeout=300)
            if r.status_code == 200:
                return extraer(r.text)
            aviso = 'HTTP %s: %s' % (r.status_code, r.text[:160].replace('\n', ' '))
        except (requests.RequestException, ValueError) as e:
            aviso = str(e)[:160]
        time.sleep(4)
    print('   %d-%02d: no se pudo descargar (%s)' % (ano, mes, aviso))
    return None


def consolidar(carpeta, agente):
    filas = []
    for nombre in sorted(os.listdir(carpeta)):
        if not re.match(r'registros_horarios_%d_\d{4}-\d{2}\.json$' % agente, nombre): continue
        for r in json.load(open(os.path.join(carpeta, nombre), encoding='utf-8')):
            f = str(r.get('FECHA', ''))[:10]
            try:
                d = datetime.date.fromisoformat(f)
            except ValueError:
                continue
            filas.append([f, d.year, d.month, int(r.get('HORA') or 0)] + [float(r.get(c) or 0) for c in CAMPOS])
    filas.sort(key=lambda x: (x[0], x[3]))
    if not filas:
        print('No hay meses descargados para consolidar.'); return
    enc = ['FECHA', 'ANO', 'MES', 'HORA'] + [c + '_KWH' for c in CAMPOS]
    base = os.path.join(carpeta, 'Registros_horarios_agente_%d_%s_a_%s' % (agente, filas[0][0][:7], filas[-1][0][:7]))
    with open(base + '.csv', 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f); w.writerow(enc); w.writerows(filas)
    print('CSV:', base + '.csv', '(%d horas)' % len(filas))
    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        print('Sin openpyxl no se genera el Excel (pip install openpyxl).'); return
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Horario'
    F = Font(name='Arial', size=10); B = Font(name='Arial', size=10, bold=True); H = PatternFill('solid', fgColor='D9E1F2')
    ws.append(enc + ['FRACCION_CONTRATADA'])
    for i, fila in enumerate(filas, 2):
        ws.append(fila + ['=IF(F%d>0,G%d/F%d,"")' % (i, i, i)])
    n = len(filas) + 1
    for c in ws[1]:
        c.font = B; c.fill = H; c.alignment = Alignment(wrap_text=True, horizontal='center', vertical='center')
    ws.row_dimensions[1].height = 32; ws.freeze_panes = 'E2'
    for col, ancho in zip('ABCDEFGHIJK', [12, 7, 6, 6, 16, 16, 18, 16, 14, 16, 14]):
        ws.column_dimensions[col].width = ancho
    for fila in ws.iter_rows(min_row=2, max_row=n, min_col=5, max_col=10):
        for c in fila: c.number_format = '#,##0'
    for fila in ws.iter_rows(min_row=2, max_row=n, min_col=11, max_col=11):
        for c in fila: c.number_format = '0.000'
    # resumen mensual con formulas
    rs = wb.create_sheet('Resumen mensual')
    rs.append(['Año', 'Mes', 'Horas', 'Retiros físicos (MWh)', 'Contratos (MWh)', 'Retiros por contratos y UNR (MWh)', 'Saldo spot (MWh)',
               'Fracción contratada', 'Demanda horaria máxima (MW)', 'Demanda horaria media (MW)'])
    R = lambda col: 'Horario!$%s$2:$%s$%d' % (col, col, n)
    pares = sorted({(f[1], f[2]) for f in filas})
    for i, (a, m) in enumerate(pares, 2):
        cr = '%s,$A%d,%s,$B%d' % (R('B'), i, R('C'), i)
        rs.append([a, m, '=COUNTIFS(%s)' % cr, '=SUMIFS(%s,%s)/1000' % (R('F'), cr), '=SUMIFS(%s,%s)/1000' % (R('G'), cr),
                   '=SUMIFS(%s,%s)/1000' % (R('H'), cr), '=SUMIFS(%s,%s)/1000' % (R('J'), cr), '=IF(D%d>0,E%d/D%d,"")' % (i, i, i),
                   '=SUMPRODUCT(MAX((%s=$A%d)*(%s=$B%d)*%s))/1000' % (R('B'), i, R('C'), i, R('F')), '=IF(C%d>0,D%d/C%d,"")' % (i, i, i)])
    # perfil por hora del dia
    ph = wb.create_sheet('Perfil por hora')
    ph.append(['Hora', 'Retiros físicos medios (MW)', 'Contratos medios (MW)', 'Fracción contratada', 'Saldo spot medio (MW)'])
    for h in range(1, 25):
        i = h + 1
        ph.append([h, '=AVERAGEIFS(%s,%s,A%d)/1000' % (R('F'), R('D'), i), '=AVERAGEIFS(%s,%s,A%d)/1000' % (R('G'), R('D'), i),
                   '=IF(B%d>0,C%d/B%d,"")' % (i, i, i), '=AVERAGEIFS(%s,%s,A%d)/1000' % (R('J'), R('D'), i)])
    for hoja, fmt in ((rs, {3: '0', 8: '0.000'}), (ph, {4: '0.000'})):
        for c in hoja[1]:
            c.font = B; c.fill = H; c.alignment = Alignment(wrap_text=True, horizontal='center', vertical='center')
        hoja.row_dimensions[1].height = 44
        for col in range(1, hoja.max_column + 1):
            hoja.column_dimensions[openpyxl.utils.get_column_letter(col)].width = 8 if col < 3 else 18
        for fila in hoja.iter_rows(min_row=2):
            for c in fila:
                c.font = F
                if c.column > (2 if hoja is rs else 1): c.number_format = fmt.get(c.column, '#,##0.0')
    nt = wb.create_sheet('Notas')
    for linea in ['Fuente: Organismo Coordinador del SENI, servicio web ServiceExtended, GetTEERegistrosHorarioskWhJSon.',
                  'Agente: IDAgente = %d. Fecha de descarga: %s.' % (agente, datetime.date.today().isoformat()),
                  'Hoja Horario: datos del OC sin modificar, en kWh por hora. HORA 1 = 00:00 a 01:00.',
                  'FRACCION_CONTRATADA = INYECCIONES_CONTRATOS / RETIROS_FISICOS.',
                  'EXCEDENTE_DEFICIT = INYECCIONES_CONTRATOS - RETIROS_FISICOS - RETIROS_CONTRATOS; negativo = compra en el mercado spot.',
                  'Las hojas Resumen mensual y Perfil por hora son formulas sobre la hoja Horario.']:
        nt.append([linea])
    nt.column_dimensions['A'].width = 120
    wb.save(base + '.xlsx')
    print('Excel:', base + '.xlsx')


def main():
    hoy = datetime.date.today()
    p = argparse.ArgumentParser(description='Registros horarios de energia de un agente (OC)')
    p.add_argument('--desde', default='2024-01'); p.add_argument('--hasta', default='%d-%02d' % (min(hoy.year, 2026), hoy.month if hoy.year <= 2026 else 12))
    p.add_argument('--agente', type=int, default=19, help='IDAgente (Edeeste = 19)')
    p.add_argument('--salida', default=os.path.join(AQUI, 'Registros_horarios'))
    p.add_argument('--rehacer', action='store_true'); p.add_argument('--solo-consolidar', action='store_true')
    a = p.parse_args()
    os.makedirs(a.salida, exist_ok=True)
    if not a.solo_consolidar:
        try:
            import requests
        except ImportError:
            print('Falta la libreria requests: pip install requests'); return 1
        usuario = os.environ.get('OC_USUARIO') or input('Usuario del OC: ').strip()
        clave = os.environ.get('OC_CLAVE') or getpass.getpass('Clave del OC (no se muestra al escribir): ')
        cred = dict(Usuario=usuario, Clave=clave)
        s = requests.Session(); s.headers['User-Agent'] = 'descarga-registros-horarios-oc/1.0'
        vacios = 0
        for ano, mes in meses(leer_mes(a.desde), leer_mes(a.hasta)):
            ruta = os.path.join(a.salida, 'registros_horarios_%d_%d-%02d.json' % (a.agente, ano, mes))
            if os.path.exists(ruta) and not a.rehacer:
                print('%d-%02d: ya descargado' % (ano, mes)); continue
            reg = descargar(s, cred, ano, mes, a.agente)
            if reg is None: continue
            if not reg:
                vacios += 1
                print('%d-%02d: sin registros (mes no publicado o credenciales no válidas)' % (ano, mes))
                if vacios >= 3 and not any(n.endswith('.json') for n in os.listdir(a.salida)):
                    print('Tres meses seguidos sin datos: revise el usuario y la clave.'); return 1
                continue
            json.dump(reg, open(ruta, 'w', encoding='utf-8'), ensure_ascii=False)
            print('%d-%02d: %d horas' % (ano, mes, len(reg)))
            time.sleep(1)
    consolidar(a.salida, a.agente)
    return 0


if __name__ == '__main__':
    sys.exit(main())
