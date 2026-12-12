import sys, json, math, collections, warnings
warnings.filterwarnings('ignore')
import os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandapower as pp
from build_pp import build
VLN=12.47/math.sqrt(3)
BANDAS={'Reglamento':(11535,13405),'ANSI A':(12160,13090),'ANSI B':(11850,13200)}
def phases_and_dist(net,head,linfo):
    adj=collections.defaultdict(list)
    for li,l in net.line.iterrows():
        if l.in_service: adj[l.from_bus].append((l.to_bus,li)); adj[l.to_bus].append((l.from_bus,li))
    ph={head:[0,1,2]}; dist={head:0.0}; parent={head:None}; q=collections.deque([head]); order=[head]
    while q:
        u=q.popleft()
        for v,li in adj[u]:
            if v in ph: continue
            p=linfo[li]['ph']; ph[v]=[0,1,2] if p is None else [p]; dist[v]=dist[u]+net.line.length_km[li]; parent[v]=(u,li)
            order.append(v); q.append(v)
    return ph,dist,parent,order
def run(scale, **kw):
    net,head,linfo=build(scale=scale, **kw)
    pp.runpp_3ph(net, numba=False, max_iteration=100, tolerance_mva=1e-9)
    return net,head,linfo
def head_S(net):
    if len(net.res_ext_grid_3ph) and not len(net.trafo):
        e=net.res_ext_grid_3ph.iloc[0]
        Sph=np.array([complex(e.p_a_mw,e.q_a_mvar),complex(e.p_b_mw,e.q_b_mvar),complex(e.p_c_mw,e.q_c_mvar)])
    else:
        t=net.res_trafo_3ph.iloc[0]
        Sph=-np.array([complex(t.p_a_lv_mw,t.q_a_lv_mvar),complex(t.p_b_lv_mw,t.q_b_lv_mvar),complex(t.p_c_lv_mw,t.q_c_lv_mvar)])
    if 'BESS' in list(net.asymmetric_sgen.name):
        g=net.res_asymmetric_sgen_3ph.iloc[0]
        Sph=Sph+np.array([complex(g.p_a_mw,g.q_a_mvar),complex(g.p_b_mw,g.q_b_mvar),complex(g.p_c_mw,g.q_c_mvar)])
    return Sph
def find_scale(target, **kw):
    s0,s1=0.5,1.0
    f=lambda s: abs(head_S(run(s,**kw)[0]).sum())-target
    f0,f1=f(s0),f(s1)
    for _ in range(40):
        s2=s1-f1*(s1-s0)/(f1-f0); s0,f0=s1,f1; s1=s2; f1=f(s1)
        if abs(f1)<1e-7: break
    return s1
def metrics(net,head,linfo):
    ph,dist,parent,order=phases_and_dist(net,head,linfo)
    rb=net.res_bus_3ph
    vals=[]
    for b in order:
        for p in ph[b]:
            v=rb.loc[b,f'vm_{"abc"[p]}_pu']; vals.append((b,p,v))
    fuera={k:len({b for b,p,v in vals if not lo<=v*12470<=hi}) for k,(lo,hi) in BANDAS.items()}
    bmin=min(vals,key=lambda x:x[2])
    rl=net.res_line_3ph; over=0; lmax=(None,0)
    for li in net.line.index[net.line.in_service]:
        p=linfo[li]['ph']; ps=[0,1,2] if p is None else [p]
        I=max(max(rl.loc[li,f'i_{"abc"[q]}_from_ka'],rl.loc[li,f'i_{"abc"[q]}_to_ka']) for q in ps)
        pct=100*I/net.line.max_i_ka[li]
        if pct>100: over+=1
        if pct>lmax[1]: lmax=(net.line.name[li],pct)
    Sph=head_S(net); S=Sph.sum()
    Vh=np.array([rb.loc[head,f'vm_{x}_pu'] for x in 'abc'])*VLN
    Ih=np.abs(Sph)/Vh*1000
    loss=complex(rl[[f'pl_{x}_mw' for x in 'abc']].sum().sum(), rl[[f'ql_{x}_mvar' for x in 'abc']].sum().sum())
    return dict(P=S.real,Q=S.imag,S=abs(S),Ih=Ih.round(1).tolist(),carga_C=100*Ih.max()/590,Vmin=bmin[2],Vmin_bus=net.bus.name[bmin[0]],
                Vmin_fase='ABC'[bmin[1]],Vmin_dist=dist[bmin[0]],Vmin_kV=bmin[2]*12.47,fuera=fuera,sobre100=over,lmax=lmax,
                perd_kW=1000*loss.real,perd_kvar=1000*loss.imag,n_barras=len(order),Sph=[abs(x) for x in Sph],
                f_C=abs(Sph).max()/abs(S),fp=S.real/abs(S))
if __name__=='__main__':
    out={}
    smax=find_scale(7.449); smin=find_scale(5.418)
    out['escala']=(smax,smin)
    for cid,s,pb in (('0A',smax,0),('0B',smin,0),('1',smax,6.0),('2',smax,-6.0),('3',smin,-6.0)):
        net,head,li=run(s,pbess=pb); m=metrics(net,head,li)
        e=net.res_ext_grid_3ph.iloc[0]; m['P_ext']=e.p_a_mw+e.p_b_mw+e.p_c_mw; m['Q_ext']=e.q_a_mvar+e.q_b_mvar+e.q_c_mvar
        m['S_ext']=abs(complex(m['P_ext'],m['Q_ext'])); out[cid]=m
    # isla: escala máxima con |S| de la fase más cargada <= 2.2 MVA
    lo,hi=0.0,1.2
    for _ in range(40):
        mid=(lo+hi)/2; net,head,li=run(mid)
        if abs(head_S(net)).max()<=2.2: lo=mid
        else: hi=mid
    net,head,li=run(lo); m=metrics(net,head,li); m['escala']=lo; out['4b']=m
    # con TIM2-T01
    for cid,s,pb in (('T0A',smax,0),('T2',smax,-6.0)):
        net,head,li=run(s,trafo=True,pbess=pb); m=metrics(net,head,li)
        m['Vcab']=[net.res_bus_3ph.loc[head,f'vm_{x}_pu'] for x in 'abc']; out[cid]=m
    # red completa sin el interruptor abierto
    net,head,li=run(1.0,open_444=False); m=metrics(net,head,li); out['completa_esc1']=m
    json.dump(out,open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'res_pp.json'),'w'),default=float,indent=1)
    for k,v in out.items(): print(k,v)
