# Casos de flujo de carga TIM208 + BESS
import json, math, cmath, os
import numpy as np
from red import Red, A

OUTDIR = r"C:\Users\Curso\OneDrive - Ministerio de Energia y Minas\Escritorio\Monografico_v2\Circuitos\Timbeque\Resultados_PowerFactory"
os.makedirs(OUTDIR, exist_ok=True)
SMAX, SMIN = 7.449, 5.418
PBESS, SBESS = 6.0, 6.6
I_TRONCAL = 590.0
BANDAS = {'Ley125-01 (±7.5 %)': (11535, 13405), 'ANSI A': (12160, 13090), 'ANSI B': (11850, 13200)}

R = Red()
VLN = R.vln
Vh0 = np.array([VLN, VLN * A ** 2, VLN * A], dtype=complex)

# --- troncal: camino trifásico de mayor corriente desde la cabecera (caso de referencia: escala 1)
def path_to(n):
    p = [n]
    while R.parent[p[-1]]: p.append(R.parent[p[-1]][0])
    return p[::-1]
R.solve(1.0)
TRONCAL = [R.head]
while True:
    ch = [(c, i) for c, i in R.children[TRONCAL[-1]] if len(R.lines[i]['ph']) == 3]
    if not ch: break
    c, i = max(ch, key=lambda ci: float(np.max(np.abs(R.Isub[ci[0]]))))
    TRONCAL.append(c)
TRONCAL_LINES = [R.parent[n][1] for n in TRONCAL[1:]]

def head_S(scale, **kw):
    R.solve(scale, **kw); return abs(R.Shead)

def find_scale(target, **kw):
    s0, s1 = 0.5, 1.0
    f0, f1 = head_S(s0, **kw) - target, head_S(s1, **kw) - target
    for _ in range(50):
        s2 = s1 - f1 * (s1 - s0) / (f1 - f0)
        s0, f0 = s1, f1; s1 = s2; f1 = head_S(s1, **kw) - target
        if abs(f1) < 1e-7: break
    return s1

def bess_inj(P):
    return (complex(P / 3, 0),) * 3

def evaluar(nombre, scale, pbess=0.0, isla=False, trafo=None):
    kw = {}
    if trafo:
        kw = dict(Zsrc=trafo['Z'], Vsrc=trafo['Vsrc'], Sinj=bess_inj(pbess))
    R.solve(scale, **kw)
    bt = R.bus_table()
    # por barra: peor fase
    barras = {}
    for b in bt:
        b['V'] = b['kVll_eq'] * 1000
        for k, (lo, hi) in BANDAS.items(): b[k] = lo <= b['V'] <= hi
        barras.setdefault(b['bus'], []).append(b)
    fuera = {k: sum(1 for bus, L in barras.items() if not all(x[k] for x in L)) for k in BANDAS}
    vmin = min(bt, key=lambda b: b['pu']); vmax = max(bt, key=lambda b: b['pu'])
    lines = []
    for r in R.res_l:
        l = R.lines[r['i']]
        I = {('ABC'[p]): float(i) for p, i in zip(l['ph'], r['I'])}
        Imax = max(r['I'])
        lines.append(dict(linea=l['name'], desde=R.tname[l['t0']], hasta=R.tname[l['t1']], tipo=l['typ'], fases=''.join('ABC'[p] for p in l['ph']),
                          long_km=l['len'], IA=I.get('A'), IB=I.get('B'), IC=I.get('C'), Imax=float(Imax), Inom=l['Inom'],
                          carga_pct=100 * Imax / (l['Inom'] * l['nlnum']), Pp_kW=1000 * r['loss'].real, Pq_kvar=1000 * r['loss'].imag,
                          troncal=r['i'] in TRONCAL_LINES))
    lmax = max(lines, key=lambda x: x['carga_pct'])
    Sh = R.Shead  # potencia que sale de la barra de cabecera hacia el alimentador
    Ihmax = float(np.max(R.Ihead))
    Pb = complex(pbess, 0)
    if isla:
        Sext = 0j; Sbess = Sh
    else:
        Sext = Sh - Pb; Sbess = Pb
    Vh = R.V[R.head]
    res = dict(caso=nombre, escala=scale, P_BESS_MW=Sbess.real, Q_BESS_Mvar=Sbess.imag,
               P_cab_MW=Sh.real, Q_cab_Mvar=Sh.imag, S_cab_MVA=abs(Sh), fp_cab=Sh.real / abs(Sh),
               Vcab_pu=[float(abs(v) / VLN) for v in Vh],
               Vmin_kV=vmin['kVll_eq'], Vmin_pu=vmin['pu'], Vmin_barra=vmin['bus'] + ' (fase ' + vmin['fase'] + ')', Vmin_dist_km=vmin['dist'],
               Vmax_kV=vmax['kVll_eq'], Vmax_pu=vmax['pu'], Vmax_barra=vmax['bus'] + ' (fase ' + vmax['fase'] + ')',
               fuera=fuera, Icab_A=[float(x) for x in R.Ihead], Icab_max_A=Ihmax, carga_troncal_590=100 * Ihmax / I_TRONCAL,
               linea_max=lmax['linea'], linea_max_tipo=lmax['tipo'], linea_max_pct=lmax['carga_pct'],
               perd_kW=1000 * R.loss.real, perd_kvar=1000 * R.loss.imag,
               P_ext_MW=Sext.real, Q_ext_Mvar=Sext.imag, S_ext_MVA=abs(Sext),
               it=R.it, err=float(R.err), S_ph_cab=[[float(s.real), float(s.imag)] for s in R.Shead_ph])
    if trafo:
        Ssrc = np.sum(trafo['Vsrc'] * np.conj(R.Isub[R.head] - np.conj(np.array(bess_inj(pbess)) / R.V[R.head])))
        res['S_trafo_MVA'] = float(abs(Ssrc))
    else:
        res['S_trafo_MVA'] = abs(Sext)
    res['carga_T01_ONAF_50'] = 100 * res['S_trafo_MVA'] / 50
    res['carga_T01_ONAN_40'] = 100 * res['S_trafo_MVA'] / 40
    perfil = [dict(dist=R.dist[n], bus=R.tname[n], **{('V' + 'ABC'[p]): float(abs(R.V[n][p]) / VLN) for p in R.nodeph[n]}) for n in TRONCAL]
    return res, bt, lines, perfil

if __name__ == '__main__':
    out = {}
    s_max = find_scale(SMAX); s_min = find_scale(SMIN)
    out['escala'] = dict(max=s_max, min=s_min)
    casos = [('0A', 'Base sin BESS, demanda máxima', s_max, 0.0, False),
             ('0B', 'Base sin BESS, demanda mínima', s_min, 0.0, False),
             ('1', 'BESS descargando 6 MW, demanda máxima', s_max, 6.0, False),
             ('2', 'BESS cargando 6 MW, demanda máxima', s_max, -6.0, False),
             ('3', 'BESS cargando 6 MW, demanda mínima', s_min, -6.0, False),
             ('4', 'Isla intencional, BESS formador de red, demanda máxima', s_max, 0.0, True)]
    out['casos'] = {}
    for cid, desc, s, p, isla in casos:
        res, bt, lines, perfil = evaluar(cid, s, p, isla)
        res['desc'] = desc
        out['casos'][cid] = dict(res=res, barras=bt, lineas=lines, perfil=perfil)
    # Caso 4: factor de escala máximo que sostiene el BESS
    def s_lim(fn, lim):
        lo, hi = 0.0, 2.0
        for _ in range(60):
            mid = (lo + hi) / 2; R.solve(mid)
            if fn() <= lim: lo = mid
            else: hi = mid
        return lo
    lim_P = s_lim(lambda: R.Shead.real, PBESS)
    lim_S = s_lim(lambda: abs(R.Shead), SBESS)
    lim_Sph = s_lim(lambda: max(abs(R.Shead_ph)), SBESS / 3)
    s4 = min(lim_P, lim_S, lim_Sph)
    res4, bt4, l4, p4 = evaluar('4b', s4, 0.0, True)
    res4['desc'] = 'Isla intencional, demanda máxima sostenible por el BESS'
    out['casos']['4b'] = dict(res=res4, barras=bt4, lineas=l4, perfil=p4)
    out['isla'] = dict(lim_P=lim_P, lim_S=lim_S, lim_Sph=lim_Sph, s4=s4)
    # Sensibilidad con TIM2-T01 aguas arriba (Z = 11.38 % base 40 MVA, 12.5 kV, R despreciada)
    Zt = 1j * 0.1138 * 12.5 ** 2 / 40
    # tensión de fuente fija tal que la barra de cabecera = 1.00 p.u. (secuencia positiva) en el caso 0A
    Vs = Vh0.copy()
    for _ in range(50):
        R.solve(s_max, Zsrc=Zt, Vsrc=Vs, Sinj=bess_inj(0.0))
        v1 = np.mean(R.V[R.head] * np.array([1, A, A ** 2])) / VLN
        Vs = Vs / v1
        if abs(abs(v1) - 1) < 1e-10 and abs(cmath.phase(v1)) < 1e-10: break
    trafo = dict(Z=Zt, Vsrc=Vs)
    out['trafo'] = dict(Z_ohm=Zt.imag, Vsrc_pu=float(abs(Vs[0]) / VLN))
    out['sens'] = {}
    for cid, desc, s, p, isla in casos[:5]:
        res, bt, lines, perfil = evaluar('T' + cid, s, p, False, trafo)
        res['desc'] = desc + ' (con TIM2-T01 aguas arriba)'
        out['sens']['T' + cid] = dict(res=res, barras=bt, lineas=lines, perfil=perfil)
    # inventario
    E = R.energized
    out['inv'] = dict(
        n_barras=len(R.terms), n_barras_energ=len(E), n_lineas=len(R.lines), n_lineas_energ=len(R.res_l), n_cargas=len(R.loads),
        n_cargas_energ=sum(1 for l in R.loads if l['term'] in E),
        P_tot=sum(l['P'] for l in R.loads), Q_tot=sum(l['Q'] for l in R.loads),
        P_energ=sum(l['P'] for l in R.loads if l['term'] in E), Q_energ=sum(l['Q'] for l in R.loads if l['term'] in E),
        L_tot=sum(l['len'] for l in R.lines), L_energ=sum(R.lines[r['i']]['len'] for r in R.res_l),
        troncal_km=R.dist[TRONCAL[-1]], troncal_fin=R.tname[TRONCAL[-1]],
        troncal_tipos={}, head=R.tname[R.head], feeder_line=R.feeder_line)
    for i in TRONCAL_LINES:
        l = R.lines[i]; out['inv']['troncal_tipos'][l['typ']] = out['inv']['troncal_tipos'].get(l['typ'], 0) + l['len']
    with open(os.path.join(os.path.dirname(__file__), 'resultados.json'), 'w', encoding='utf-8') as fh:
        json.dump(out, fh, ensure_ascii=False, default=float)
    for k, c in list(out['casos'].items()) + list(out['sens'].items()):
        r = c['res']
        print(k, "esc %.4f S %.3f P %.3f Q %.3f | Vmin %.4f %s | Vmax %.4f | fuera %s | Icab %.0f (%.1f%%) | lmax %s %.1f%% | perd %.1f kW %.1f kvar | ext %.3f/%.3f | T %.2f MVA | it %d" % (
            r['escala'], r['S_cab_MVA'], r['P_cab_MW'], r['Q_cab_Mvar'], r['Vmin_pu'], r['Vmin_barra'], r['Vmax_pu'], r['fuera'], r['Icab_max_A'], r['carga_troncal_590'],
            r['linea_max'], r['linea_max_pct'], r['perd_kW'], r['perd_kvar'], r['P_ext_MW'], r['Q_ext_Mvar'], r['S_trafo_MVA'], r['it']))
    print(out['isla'], out['trafo']); print(out['inv'])
