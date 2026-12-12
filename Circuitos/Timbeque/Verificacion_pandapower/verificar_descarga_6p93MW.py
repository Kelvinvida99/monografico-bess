"""Monográfico BESS TIM208, versión 14: verificación de la descarga de 6.93 MW del caso O1 (Anexo D), igual a la demanda
coincidente de punta medida en la cabecera (28-jul-2026, 21:00–22:00).
Red completa (Line_TIM208_444 cerrada) y BESS en Term_TIM208_302, como en la Tabla 3.9. Requiere pandapower 3.x.
Uso: python verificar_descarga_6p93MW.py   (lee ..\\tim208.xlsx y escribe res_descarga_6p93MW.json)"""
import openpyxl, math, collections, os
import pandapower as pp
import os
AQUI=os.path.dirname(os.path.abspath(__file__))
XLSX=os.path.join(AQUI,'..','tim208.xlsx')   # modelo del circuito exportado de PowerFactory
def load_x():
    wb=openpyxl.load_workbook(XLSX,data_only=True,read_only=True)
    return {n:list(wb[n].iter_rows(values_only=True)) for n in wb.sheetnames}
X=load_x()
TAN=math.tan(math.acos(0.96))
def build_base(open_444=True, scale=1.0, trafo=False, pbess=0.0, isla=False):
    net=pp.create_empty_network(f_hz=60)
    term={}
    for r in X['ElmTerm'][1:]:
        term[r[0]]=pp.create_bus(net,vn_kv=12.47,name=r[1])
    typ={r[0]:r for r in X['TypLne'][1:]}
    cub=collections.defaultdict(list)
    for r in X['StaCubic'][1:]: cub[r[3]].append(r)
    sw={r[2]:r[3] for r in X['StaSwitch'][1:]}
    head=[b for b in net.bus.index if net.bus.name[b]=='Term_TIM208_295'][0]
    linfo={}
    for r in X['ElmLne'][1:]:
        t=typ[r[4]]; cs=cub[r[0]]
        b0,b1=term[cs[0][4]],term[cs[1][4]]
        ph=(cs[0][5] if cs[0][5]!='' else None)
        li=pp.create_line_from_parameters(net,b0,b1,length_km=max(r[5],1e-6),r_ohm_per_km=t[8],x_ohm_per_km=t[13],c_nf_per_km=0.0,
             max_i_ka=t[11],r0_ohm_per_km=t[9],x0_ohm_per_km=t[14],c0_nf_per_km=0.0,name=r[1],
             in_service=not (open_444 and r[1]=='Line_TIM208_444'))
        linfo[li]=dict(nph=t[6],ph=ph,typ=t[1])
    for r in X['ElmLod'][1:]:
        c=cub[r[0]][0]; b=term[c[4]]; P=r[5]*scale; Q=P*TAN
        if r[3]=='80003':
            pp.create_asymmetric_load(net,b,p_a_mw=P/3,p_b_mw=P/3,p_c_mw=P/3,q_a_mvar=Q/3,q_b_mvar=Q/3,q_c_mvar=Q/3,name=r[1],type='wye')
        else:
            ph=c[5]; kw={f'p_{"abc"[ph]}_mw':P, f'q_{"abc"[ph]}_mvar':Q}
            pp.create_asymmetric_load(net,b,name=r[1],type='wye',**kw)
    if trafo:
        hv=pp.create_bus(net,vn_kv=138,name='TIM2_138kV')
        pp.create_ext_grid(net,hv,vm_pu=1.0,s_sc_max_mva=10000,rx_max=0.1,x0x_max=1.0,r0x0_max=0.1)
        pp.create_transformer_from_parameters(net,hv,head,sn_mva=40,vn_hv_kv=138,vn_lv_kv=12.5,vk_percent=11.38,vkr_percent=0.0,
             pfe_kw=0,i0_percent=0,vector_group='YNyn',vk0_percent=11.38,vkr0_percent=0,mag0_percent=100,mag0_rx=0,si0_hv_partial=0.9,name='TIM2-T01')
    elif not isla:
        pp.create_ext_grid(net,head,vm_pu=1.0,s_sc_max_mva=10000,rx_max=0.1,x0x_max=1.0,r0x0_max=0.1)
    if pbess and not isla:
        p=pbess/3
        pp.create_asymmetric_sgen(net,head,p_a_mw=p,p_b_mw=p,p_c_mw=p,name='BESS')
    return net, head, linfo


# ---------------------------------------------------------------- verificación

import sys, json, math, collections, warnings, os
warnings.filterwarnings('ignore')
import numpy as np, pandapower as pp
VLN = 12.47 / math.sqrt(3)
BANDAS = {'Reglamento': (11535, 13405)}   # banda de ±7.5 % del Reglamento (V L-L)

def build(scale, pbess, bus_bess='Term_TIM208_302'):
    net, head, linfo = build_base(open_444=False, scale=scale, pbess=0.0)
    if pbess:
        b = [x for x in net.bus.index if net.bus.name[x] == bus_bess][0]
        p = pbess / 3
        pp.create_asymmetric_sgen(net, b, p_a_mw=p, p_b_mw=p, p_c_mw=p, name='BESS')
    pp.runpp_3ph(net, numba=False, max_iteration=100, tolerance_mva=1e-9)
    return net, head, linfo

def tree(net, head):
    adj = collections.defaultdict(list)
    for li, l in net.line.iterrows():
        if l.in_service: adj[l.from_bus].append((l.to_bus, li)); adj[l.to_bus].append((l.from_bus, li))
    seen = {head}; q = collections.deque([head]); order = [head]; parent = {head: None}
    while q:
        u = q.popleft()
        for v, li in adj[u]:
            if v in seen: continue
            seen.add(v); parent[v] = (u, li); order.append(v); q.append(v)
    return order, parent

def metrics(net, head, linfo):
    order, parent = tree(net, head)
    rb = net.res_bus_3ph; vals = []
    for b in order:
        for k, x in enumerate('abc'):
            v = rb.loc[b, f'vm_{x}_pu']
            if v > 0.05: vals.append((b, k, v))
    fuera = {k: len({b for b, p, v in vals if not lo <= v * 12470 <= hi}) for k, (lo, hi) in BANDAS.items()}
    vmin = min(vals, key=lambda x: x[2]); vmax = max(vals, key=lambda x: x[2])
    e = net.res_ext_grid_3ph.iloc[0]
    Sph = np.array([complex(e.p_a_mw, e.q_a_mvar), complex(e.p_b_mw, e.q_b_mvar), complex(e.p_c_mw, e.q_c_mvar)])
    Vh = np.array([rb.loc[head, f'vm_{x}_pu'] for x in 'abc']) * VLN
    Ih = np.abs(Sph) / Vh * 1000
    rl = net.res_line_3ph; over = 0; lmax = (None, 0)
    for li in net.line.index[net.line.in_service]:
        p = linfo[li]['ph']; ps = [0, 1, 2] if p is None else [p]
        I = max(max(rl.loc[li, f'i_{"abc"[q]}_from_ka'], rl.loc[li, f'i_{"abc"[q]}_to_ka']) for q in ps)
        pct = 100 * I / net.line.max_i_ka[li]
        if pct > 100: over += 1
        if pct > lmax[1]: lmax = (net.line.name[li], pct)
    # corriente del tramo que llega al punto de conexión (camino cabecera → Term_TIM208_302)
    pcc = [x for x in net.bus.index if net.bus.name[x] == 'Term_TIM208_302'][0]
    path = []; u = pcc
    while parent[u] is not None:
        a, li = parent[u]; path.append(li); u = a
    Ipath = max(max(rl.loc[li, f'i_{x}_from_ka'] for x in 'abc') for li in path) * 1000
    Ipath_ph = [max(rl.loc[li, f'i_{x}_from_ka'] for li in path) * 1000 for x in 'abc']
    return dict(P_red=float(sum(z.real for z in Sph)), Q_red=float(sum(z.imag for z in Sph)), I_cab=[float(x) for x in Ih],
                Vmin=float(vmin[2]), Vmax=float(vmax[2]), Vmin_bus=net.bus.name[vmin[0]], fuera=fuera, sobre100=over,
                lmax=float(lmax[1]), lmax_name=lmax[0], I_camino_max=float(Ipath), I_camino_fases=[float(x) for x in Ipath_ph],
                flujo_inverso_fases=[float(z.real) for z in Sph])

# factores de escala de las cargas con demanda máxima (7.449 MVA) y mínima (5.418 MVA), red completa (hoja «Flujo de potencia»)
smax, smin = 0.53064, 0.3888278790228927
out = {'escalas': [smax, smin]}
for cid, s, pb in (('1', smax, 6.0), ('0A', smax, 0.0), ('0B', smin, 0.0), ('1_693', smax, 6.9326087), ('1b_693', smin, 6.9326087), ('1b_6', smin, 6.0)):
    net, head, li = build(s, pb); out[cid] = metrics(net, head, li)
    m = out[cid]
    print(cid, 'P_red %.3f' % m['P_red'], 'Icab', [round(x, 1) for x in m['I_cab']], 'Vmin %.4f Vmax %.4f' % (m['Vmin'], m['Vmax']), m['fuera'], 'sobre100', m['sobre100'], 'Ipath', [round(x, 1) for x in m['I_camino_fases']], flush=True)
print('Referencia, caso 1 de la Tabla 3.9: I cabecera = [228.3, 84.3, 94.4] A; Vmin = 0.933 p.u.')
json.dump(out, open(os.path.join(AQUI, 'res_descarga_6p93MW.json'), 'w'), indent=1, default=float)
