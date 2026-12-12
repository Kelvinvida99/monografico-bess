"""Monográfico BESS TIM208, v19: isla parcial con un bloque candidato de ramales (observación 05 del asesor).
Separa las derivaciones Line_TIM208_121 (fase C, sobre todo) y Line_TIM208_492 (fase A) al comenzar el corte y resuelve,
para cada uno de los seis eventos de déficit, el flujo trifásico desbalanceado de la isla que forma el BESS en Term_TIM208_302.
Las cargas del modelo se escalan (bisección) para que la isla completa entregue la demanda medida en la hora previa a cada corte.
Uso: python isla_bloque.py   (lee ..\\tim208.xlsx y build_pp.py de esta carpeta; requiere pandapower 3.x; escribe res_isla_bloque.json;
tarda unos 30 minutos, porque resuelve unos 60 flujos por evento)."""
import os, json, math, collections, warnings; warnings.filterwarnings('ignore')
os.environ.setdefault('TIM208_XLSX', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tim208.xlsx'))   # modelo del circuito exportado de PowerFactory
import numpy as np, pandapower as pp
from build_pp import build, PCC
BLOQUE = ['Line_TIM208_121', 'Line_TIM208_492']
EV = [('11/10/2025', 6.6978261), ('31/01/2026', 5.2108696), ('04/05/2026', 5.4521739), ('26/08/2026', 6.6978261), ('27/08/2026', 7.1021739), ('20/09/2026', 6.7108696)]
VLN = 12.47 / math.sqrt(3)
def solve(scale, sin_bloque):
    net, head, li = build(scale=scale, isla=True)
    if sin_bloque:
        for n in BLOQUE: net.line.loc[net.line.name == n, 'in_service'] = False
    pp.runpp_3ph(net, numba=False, max_iteration=100, tolerance_mva=1e-9)
    return net, head, li
def res(net, li):
    e = net.res_ext_grid_3ph.iloc[0]
    Sph = np.array([complex(e.p_a_mw, e.q_a_mvar), complex(e.p_b_mw, e.q_b_mvar), complex(e.p_c_mw, e.q_c_mvar)])
    rb = net.res_bus_3ph; vals = []
    energ = set()
    for l, r in net.line[net.line.in_service].iterrows(): energ |= {r.from_bus, r.to_bus}
    for b in energ:
        for x in 'abc':
            v = rb.loc[b, f'vm_{x}_pu']
            if v > 0.05: vals.append(v)
    rl = net.res_line_3ph; lmax = 0.0; over = 0
    for l in net.line.index[net.line.in_service]:
        p = li[l]['ph']; ps = [0, 1, 2] if p is None else [p]
        I = max(max(rl.loc[l, f'i_{"abc"[q]}_from_ka'], rl.loc[l, f'i_{"abc"[q]}_to_ka']) for q in ps)
        pct = 100 * I / net.line.max_i_ka[l]; lmax = max(lmax, pct); over += pct > 100
    return dict(P=float(Sph.sum().real), S=float(abs(Sph.sum())), S_fase=[float(abs(z)) for z in Sph], Vmin=float(min(vals)), Vmax=float(max(vals)),
                fuera=int(sum(1 for v in vals if not 0.925 <= v <= 1.075)), carga_max_pct=float(lmax), sobre100=int(over))
out = {'bloque': BLOQUE, 'eventos': {}}
# carga del bloque por fase (escala 1)
net1, head1, li1 = build(scale=1.0, isla=True)
blk = np.zeros(3)
sub_buses = set()
for n in BLOQUE:
    l = net1.line.index[net1.line.name == n][0]
    # barras aguas abajo de la línea (lado opuesto al PCC)
    adj = collections.defaultdict(list)
    for k, r in net1.line.iterrows():
        if k == l: continue
        adj[r.from_bus].append(r.to_bus); adj[r.to_bus].append(r.from_bus)
    pcc = net1.bus.index[net1.bus.name == PCC][0]
    seen = {pcc}; q = [pcc]
    while q:
        u = q.pop()
        for v in adj[u]:
            if v not in seen: seen.add(v); q.append(v)
    a, b = net1.line.from_bus[l], net1.line.to_bus[l]
    down = b if a in seen else a
    seen2 = {down}; q = [down]
    while q:
        u = q.pop()
        for v in adj[u]:
            if v not in seen2 and v not in seen: seen2.add(v); q.append(v)
    sub_buses |= seen2
L = net1.asymmetric_load
m = L.bus.isin(sub_buses)
blk = L.loc[m, ['p_a_mw', 'p_b_mw', 'p_c_mw']].sum().values
out['bloque_P_nominal'] = blk.tolist(); out['bloque_cargas'] = int(m.sum()); out['P_nominal_total'] = float(L[['p_a_mw', 'p_b_mw', 'p_c_mw']].sum().sum())
for fecha, P in EV:
    lo, hi = 0.3, 0.8
    for _ in range(60):          # escala con la que la isla completa entrega la demanda medida antes del corte
        mid = (lo + hi) / 2; net, head, li = solve(mid, False)
        if res(net, li)['P'] < P: lo = mid
        else: hi = mid
    s = (lo + hi) / 2
    net, head, li = solve(s, False); full = res(net, li)
    net, head, li = solve(s, True); part = res(net, li)
    out['eventos'][fecha] = dict(escala=s, completa=full, parcial=part, separada_MW=full['P'] - part['P'])
    print(fecha, 'escala %.4f' % s, 'completa P %.3f Sfase %s' % (full['P'], [round(x, 3) for x in full['S_fase']]),
          '| parcial P %.3f Sfase %s Vmin %.4f Vmax %.4f fuera %d cargamax %.1f%% sep %.3f' % (part['P'], [round(x, 3) for x in part['S_fase']], part['Vmin'], part['Vmax'], part['fuera'], part['carga_max_pct'], full['P'] - part['P']))
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'res_isla_bloque.json'), 'w'), indent=1, default=float)
print('bloque nominal', blk.round(3), 'cargas', int(m.sum()), 'fracción', blk.sum() / out['P_nominal_total'])
