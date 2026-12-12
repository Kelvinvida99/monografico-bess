import pandas as pd, numpy as np, sys
from red import Red
D=r"C:\Users\Curso\OneDrive - Ministerio de Energia y Minas\Escritorio\Monografico_v2\Circuitos\Timbeque"
L=pd.read_excel(D+r"\Validacion_lineas_PF.xlsx",header=None,skiprows=2); L.columns=['n','red','lmax','qc','Inom','IA','IB','IC','QA','SA','PA','load']
B=pd.read_excel(D+r"\Validacion_barras_PF.xlsx",header=None,skiprows=2); B.columns=['n','red','Un','UA','UB','UC','uA','uB','uC','aA','aB','aC','P','Q']
mode=sys.argv[1] if len(sys.argv)>1 else 'seq'
R=Red(z1phase=mode).solve(1.0)
mine={}
for r in R.res_l:
    l=R.lines[r['i']]; mine[l['name']]={('ABC'[p]):i for p,i in zip(l['ph'],r['I'])}
dI=[]; worst=[]
for _,x in L.iterrows():
    m=mine.get(x.n,{})
    for f in 'ABC':
        pf=x['I'+f]
        if pd.notna(pf):
            mv=m.get(f,0.0); dI.append(mv-pf*1000); worst.append((abs(mv-pf*1000),x.n,f,mv,pf*1000))
dI=np.array(dI); print("Corriente: n",len(dI),"max|d| A",np.abs(dI).max(),"rms",np.sqrt((dI**2).mean()))
for w in sorted(worst,reverse=True)[:6]: print("  ",w)
# head
h=L[L.n==R.feeder_line].iloc[0]; print("Salida PF A/B/C", h.IA*1000,h.IB*1000,h.IC*1000," mio",R.Ihead)
lp=L.sort_values('load',ascending=False).head(5); print(lp[['n','load','IA','IB','IC']].to_string()); print("PF >100%:",(L.load>100).sum())
dv=[]; wv=[]
inv={v:k for k,v in R.tname.items()}
for _,x in B.iterrows():
    t=inv[x.n]
    if t not in R.energized:
        if max(x.uA,x.uB,x.uC)>0: print("PF energiza",x.n)
        continue
    for p in R.nodeph[t]:
        f='ABC'[p]; mv=abs(R.V[t][p])/R.vln; pf=x['u'+f]; dv.append(mv-pf); wv.append((abs(mv-pf),x.n,f,mv,pf))
dv=np.array(dv); print("Tension p.u.: n",len(dv),"max|d|",np.abs(dv).max(),"medio",dv.mean())
for w in sorted(wv,reverse=True)[:6]: print("  ",w)
print("PF min u:", B[['uA','uB','uC']].replace(0,np.nan).min().to_dict()); 
s=B[['uA','uB','uC']].replace(0,np.nan); i=s.min(axis=1).idxmin(); print(B.loc[i,['n','uA','uB','uC']].to_dict())
print("PF barras energizadas:", (B[['uA','uB','uC']].max(axis=1)>0).sum())
print("Cabecera fila:", B[B.n==R.tname[R.head]][['n','uA','uB','uC','P','Q']].to_string())
