# Genera Excel y PNG a partir de resultados.json
import json, os
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from openpyxl.utils import get_column_letter
from openpyxl.styles import Font, PatternFill, Alignment

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = r"C:\Users\Curso\OneDrive - Ministerio de Energia y Minas\Escritorio\Monografico_v2\Circuitos\Timbeque\Resultados_PowerFactory"
d = json.load(open(os.path.join(HERE, 'resultados.json'), encoding='utf-8'))
BANDAS = ['Ley125-01 (±7.5 %)', 'ANSI A', 'ANSI B']

def resumen_row(cid, r):
    return {
        'Caso': cid, 'Descripción': r['desc'], 'Factor de escala de cargas': r['escala'],
        'P BESS (MW)': r['P_BESS_MW'], 'S cabecera (MVA)': r['S_cab_MVA'], 'P cabecera (MW)': r['P_cab_MW'],
        'Q cabecera (Mvar)': r['Q_cab_Mvar'], 'FP cabecera': r['fp_cab'],
        'V cabecera A/B/C (p.u.)': ' / '.join('%.4f' % v for v in r['Vcab_pu']),
        'Vmin (kV, L-L eq.)': r['Vmin_kV'], 'Vmin (p.u.)': r['Vmin_pu'], 'Barra Vmin': r['Vmin_barra'],
        'Vmax (kV, L-L eq.)': r['Vmax_kV'], 'Vmax (p.u.)': r['Vmax_pu'], 'Barra Vmax': r['Vmax_barra'],
        'Barras fuera Ley 125-01 (11535-13405 V)': r['fuera'][BANDAS[0]],
        'Barras fuera ANSI A (12160-13090 V)': r['fuera']['ANSI A'],
        'Barras fuera ANSI B (11850-13200 V)': r['fuera']['ANSI B'],
        'I salida A/B/C (A)': ' / '.join('%.1f' % v for v in r['Icab_A']), 'I salida máx. (A)': r['Icab_max_A'],
        'Cargabilidad troncal vs 590 A (%)': r['carga_troncal_590'],
        'Tramo de mayor cargabilidad': r['linea_max'] + ' (' + r['linea_max_tipo'] + ')', 'Cargabilidad máx. tramo (%)': r['linea_max_pct'],
        'S TIM2-T01 atribuible al TIM208 (MVA)': r['S_trafo_MVA'],
        'Carga TIM2-T01 vs 50 MVA ONAF (%)': r['carga_T01_ONAF_50'], 'Carga TIM2-T01 vs 40 MVA ONAN (%)': r['carga_T01_ONAN_40'],
        'Pérdidas alimentador (kW)': r['perd_kW'], 'Pérdidas alimentador (kvar)': r['perd_kvar'],
        'P red externa (MW)': r['P_ext_MW'], 'Q red externa (Mvar)': r['Q_ext_Mvar'], 'S red externa (MVA)': r['S_ext_MVA'],
    }

orden = ['0A', '0B', '1', '2', '3', '4', '4b']
sens = ['T0A', 'T0B', 'T1', 'T2', 'T3']
filas = [resumen_row(c, d['casos'][c]['res']) for c in orden]
filas_s = [resumen_row(c, d['sens'][c]['res']) for c in sens]

def hoja_caso(c):
    b = pd.DataFrame(c['barras'])
    b = pd.DataFrame({'Barra': b['bus'], 'Fase': b['fase'], 'Distancia (km)': b['dist'], 'V fase-neutro (kV)': b['kVln'],
                      'V L-L equivalente (kV)': b['kVll_eq'], 'V (p.u.)': b['pu'], 'Ángulo (°)': b['ang'],
                      'Cumple Ley 125-01': b[BANDAS[0]].map({True: 'Sí', False: 'No'}),
                      'Cumple ANSI A': b['ANSI A'].map({True: 'Sí', False: 'No'}),
                      'Cumple ANSI B': b['ANSI B'].map({True: 'Sí', False: 'No'})})
    l = pd.DataFrame(c['lineas'])
    l = pd.DataFrame({'Tramo': l['linea'], 'Desde': l['desde'], 'Hasta': l['hasta'], 'Tipo': l['tipo'], 'Fases': l['fases'],
                      'Longitud (km)': l['long_km'], 'I fase A (A)': l['IA'], 'I fase B (A)': l['IB'], 'I fase C (A)': l['IC'],
                      'I máx. (A)': l['Imax'], 'I nominal (A)': l['Inom'], 'Cargabilidad (%)': l['carga_pct'],
                      'Pérdidas (kW)': l['Pp_kW'], 'Pérdidas (kvar)': l['Pq_kvar'], 'Troncal': l['troncal'].map({True: 'Sí', False: ''})})
    return b, l.sort_values('Cargabilidad (%)', ascending=False)

def fmt(ws):
    for col in ws.columns:
        w = max(len(str(c.value)) if c.value is not None else 0 for c in col[:60])
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(max(10, w + 2), 48)

xlsx = os.path.join(OUT, 'Resultados_flujo_TIM208_v1.xlsx')
inv = d['inv']
with pd.ExcelWriter(xlsx, engine='openpyxl') as xw:
    df = pd.DataFrame(filas).set_index('Caso').T
    df.to_excel(xw, sheet_name='Resumen', startrow=1)
    ws = xw.sheets['Resumen']
    ws['A1'] = 'Modelo TIM208 tal como fue exportado (red externa en la barra de 12.47 kV)'; ws['A1'].font = Font(bold=True)
    r0 = len(df) + 5
    df2 = pd.DataFrame(filas_s).set_index('Caso').T
    ws.cell(row=r0, column=1, value='Sensibilidad: TIM2-T01 aguas arriba de la barra de cabecera (Z = 11.38 % base 40 MVA, toma fija)').font = Font(bold=True)
    df2.to_excel(xw, sheet_name='Resumen', startrow=r0)
    fmt(ws); ws.column_dimensions['A'].width = 44
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, float): c.number_format = '0.000'
    # Inventario
    rows = [('Barra de cabecera', inv['head']), ('Tramo de salida del alimentador', inv['feeder_line']),
            ('Barras totales / energizadas', '%d / %d' % (inv['n_barras'], inv['n_barras_energ'])),
            ('Tramos de línea totales / energizados', '%d / %d' % (inv['n_lineas'], inv['n_lineas_energ'])),
            ('Cargas totales / energizadas', '%d / %d' % (inv['n_cargas'], inv['n_cargas_energ'])),
            ('Σ P cargas, todas (MW)', inv['P_tot']), ('Σ Q cargas, todas (Mvar)', inv['Q_tot']),
            ('Σ P cargas energizadas (MW)', inv['P_energ']), ('Σ Q cargas energizadas (Mvar)', inv['Q_energ']),
            ('Longitud total de líneas (km)', inv['L_tot']), ('Longitud energizada (km)', inv['L_energ']),
            ('Longitud del troncal (km)', inv['troncal_km']), ('Fin del troncal', inv['troncal_fin'])]
    rows += [('Troncal: ' + k + ' (km)', v) for k, v in inv['troncal_tipos'].items()]
    rows += [('Factor de escala demanda máxima (7.449 MVA)', d['escala']['max']), ('Factor de escala demanda mínima (5.418 MVA)', d['escala']['min']),
             ('Isla: factor máx. por P ≤ 6 MW', d['isla']['lim_P']), ('Isla: factor máx. por S ≤ 6.6 MVA', d['isla']['lim_S']),
             ('Isla: factor máx. por S de fase ≤ 2.2 MVA', d['isla']['lim_Sph']),
             ('Sensibilidad: reactancia TIM2-T01 referida a 12.5 kV (Ω)', d['trafo']['Z_ohm']),
             ('Sensibilidad: tensión de fuente equivalente (p.u.)', d['trafo']['Vsrc_pu'])]
    pd.DataFrame(rows, columns=['Dato', 'Valor']).to_excel(xw, sheet_name='Inventario', index=False)
    fmt(xw.sheets['Inventario'])
    nombres = {'0A': 'Caso 0A', '0B': 'Caso 0B', '1': 'Caso 1', '2': 'Caso 2', '3': 'Caso 3', '4': 'Caso 4 (dem. max)', '4b': 'Caso 4 (dem. sostenible)',
               'T0A': 'Sens 0A', 'T0B': 'Sens 0B', 'T1': 'Sens 1', 'T2': 'Sens 2', 'T3': 'Sens 3'}
    for cid in orden + sens:
        c = d['casos'][cid] if cid in d['casos'] else d['sens'][cid]
        b, l = hoja_caso(c)
        sh = nombres[cid]
        pd.DataFrame({'': [c['res']['desc']]}).to_excel(xw, sheet_name=sh, index=False, header=False)
        b.to_excel(xw, sheet_name=sh, index=False, startrow=2)
        l.to_excel(xw, sheet_name=sh, index=False, startrow=2, startcol=11)
        ws = xw.sheets[sh]; ws['A1'].font = Font(bold=True)
        fmt(ws)
        red = PatternFill('solid', fgColor='F4CCCC')
        for row in ws.iter_rows(min_row=4, max_col=10):
            for cc in row[7:10]:
                if cc.value == 'No': cc.fill = red
        for row in ws.iter_rows(min_row=4, min_col=12):
            for cc in row:
                if isinstance(cc.value, float): cc.number_format = '0.000'
            if isinstance(row[11].value, (int, float)) and row[11].value > 100: row[11].fill = red
        for row in ws.iter_rows(min_row=4, max_col=7):
            for cc in row:
                if isinstance(cc.value, float): cc.number_format = '0.0000'

# Perfiles de tensión
def plot(casos, src, titulo, fn):
    fig, ax = plt.subplots(figsize=(10, 5.5))
    estilos = {'0A': '-', '1': '--', '2': ':', 'T0A': '-', 'T1': '--', 'T2': ':'}
    colores = {'A': '#c0392b', 'B': '#2471a3', 'C': '#1e8449'}
    for cid in casos:
        p = pd.DataFrame(src[cid]['perfil'])
        for f in 'ABC':
            ax.plot(p['dist'], p['V' + f] * 12.47, estilos[cid], color=colores[f], lw=1.6,
                    label='Caso %s, fase %s' % (cid.lstrip('T'), f))
    for v, lab, col in [(12.16, 'ANSI A mín. 12.16 kV', '#7f8c8d'), (11.85, 'ANSI B mín. 11.85 kV', '#a04000'), (11.535, 'Ley 125-01 mín. 11.535 kV', '#000000')]:
        ax.axhline(v, color=col, lw=0.9, ls='-.'); ax.text(0.01, v + 0.01, lab, fontsize=8, color=col, transform=ax.get_yaxis_transform())
    ax.set_xlabel('Distancia desde la cabecera (km)'); ax.set_ylabel('Tensión L-L equivalente (kV)')
    ax.set_title(titulo, fontsize=11); ax.grid(alpha=0.3); ax.legend(fontsize=7, ncol=3, loc='upper right')
    fig.tight_layout(); fig.savefig(os.path.join(OUT, fn), dpi=150); plt.close(fig)

plot(['0A', '1', '2'], d['casos'], 'TIM208 - Perfil de tensión a lo largo del troncal (demanda máxima 7.449 MVA)\nModelo con red externa en la barra de 12.47 kV (los casos 1 y 2 coinciden con 0A)',
     'Perfil_tension_troncal_TIM208_casos_0A_1_2.png')
plot(['T0A', 'T1', 'T2'], d['sens'], 'TIM208 - Perfil de tensión a lo largo del troncal (demanda máxima 7.449 MVA)\nSensibilidad con TIM2-T01 aguas arriba (toma fija)',
     'Perfil_tension_troncal_TIM208_casos_0A_1_2_con_TIM2-T01.png')
print('ok', xlsx)
