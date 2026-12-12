$title Optimizacion tecnico-economica del dimensionamiento y despacho de un BESS (circuito TIM208)
$onText
Maximiza el VPN de un BESS que acumula servicios: potencia de punta (B_pot), Derecho de Conexion (B_DC),
arbitraje en el spot (B_arb) y respaldo en isla (restricciones de potencia y energia).
  VPN = -I*(1 + O&M*FA) + FA*(B_pot + B_DC + B_arb),   I = (cP*S_inv + cE*E)*FX
Etapa 1: dimensionamiento (P, E, S_inv) con el despacho por orden de merito de la regla del documento
         (una descarga diaria en las 5 horas de punta mas caras, carga en las horas mas baratas de 00-19 h).
         Usa los precios medios ordenados de los 403 dias del CMg horario, por lo que es exacta para esa regla.
Etapa 2: verificacion con el LP diario de los 403 dias: regla del documento, despacho libre (1 ciclo/dia)
         y despacho libre con descarga firme en P22. Cuantifica la mejora por despacho optimo.
Unidades: dinero en millones de RD$ (M RD$), potencia en MW, energia en MWh.
Los datos del CMg estan en datos_cmg.inc (misma carpeta).
$offText
$offListing
option limrow=0, limcol=0, solprint=off, decimals=3;
$include datos_cmg.inc

* ---------------- parametros generales ----------------
Scalars
  FX     'tasa de cambio RD$/USD (media nov-2025 a oct-2026, OC)' /61.4344/
  cP     'componente de potencia del costo instalado USD/kW (Cole et al. 2025)' /372/
  cE     'componente de energia del costo instalado USD/kWh (Cole et al. 2025)' /241/
  c4h    'costo de un sistema de 4 h USD/kWh (referencia)' /334/
  om     'O&M fijo, fraccion de la inversion por ano' /0.04/
  N      'horizonte, anos' /15/
  etaRT  'eficiencia de ida y vuelta' /0.83/
  DoD    'profundidad de descarga' /0.80/
  ncyc   'ciclos equivalentes por dia' /1/
  dcu    'DCU medio oct-2025 a sep-2026, RD$/kW-mes' /116.6156/
  kS     'MVA de inversor por MW sostenido en isla (limite por fase)' /1.434/
  Emax   'energia nominal maxima explorada, MWh' /100/
  ndy    'dias del ano' /365/
  Fv9C   'VPN de la v9 para C, M RD$' /-259.093/
  Fv9D   'VPN de la v9 para D, M RD$' /-467.576/
  Av9C   'B_arb de la v9 para C, M RD$/ano' /19.6826/
  Av9D   'B_arb de la v9 para D, M RD$/ano' /17.6604/;
Scalar eta 'eficiencia de un sentido'; eta=sqrt(etaRT);

* ---------------- precios medios ordenados (orden de merito) ----------------
Set j 'posiciones de descarga (5 horas de punta, periodos 20-24)' /p1*p5/;
Set i 'posiciones de carga (19 horas, periodos 1-19)' /o1*o19/;

Parameter pkd(d,j) 'precios de punta ordenados de mayor a menor, por dia'
          ofd(d,i) 'precios fuera de punta ordenados de menor a mayor, por dia'
          pkp(j)   'precio medio de la posicion j de punta, RD$/MWh'
          ofp(i)   'precio medio de la posicion i fuera de punta, RD$/MWh';
Set av(h); Scalars mx, fi;
loop(d,
  av(h)=yes$(ord(h)>=20);
  loop(j,
    mx=smax(h$av(h),cmg(d,h)); fi=smin(h$(av(h) and cmg(d,h)=mx),ord(h));
    pkd(d,j)=mx; av(h)$(ord(h)=fi)=no;);
  av(h)=yes$(ord(h)<=19);
  loop(i,
    mx=smin(h$av(h),cmg(d,h)); fi=smin(h$(av(h) and cmg(d,h)=mx),ord(h));
    ofd(d,i)=mx; av(h)$(ord(h)=fi)=no;);
);
pkp(j)=sum(d,pkd(d,j))/card(d);
ofp(i)=sum(d,ofd(d,i))/card(d);
display pkp, ofp;

* ---------------- escenarios ----------------
Set s 'escenarios' /
  V_C 'Validacion: diseno C de la v9 fijo (6 MW / 30 MWh / 8.3 MVA)'
  V_D 'Validacion: diseno D de la v9 fijo (6 MW / 40 MWh / 8.3 MVA)'
  gN1 'Optimo, sin requisito de respaldo, duracion firme 1 h'
  gN2 'Optimo, sin requisito de respaldo, duracion firme 2 h'
  gN3 'Optimo, sin requisito de respaldo, duracion firme 3 h'
  gN4 'Optimo, sin requisito de respaldo, duracion firme 4 h'
  gN5 'Optimo, sin requisito de respaldo, duracion firme 5 h'
  gC1 'Optimo, respaldo tipo C: isla 5.79 MW (8.3 MVA) y evento en ventana 16.51 MWh, duracion firme 1 h'
  gC2 'Optimo, respaldo tipo C: isla 5.79 MW (8.3 MVA) y evento en ventana 16.51 MWh, duracion firme 2 h'
  gC3 'Optimo, respaldo tipo C: isla 5.79 MW (8.3 MVA) y evento en ventana 16.51 MWh, duracion firme 3 h'
  gC4 'Optimo, respaldo tipo C: isla 5.79 MW (8.3 MVA) y evento en ventana 16.51 MWh, duracion firme 4 h'
  gC5 'Optimo, respaldo tipo C: isla 5.79 MW (8.3 MVA) y evento en ventana 16.51 MWh, duracion firme 5 h'
  gD1 'Optimo, respaldo tipo D: isla 5.79 MW (8.3 MVA) y evento mayor 29.09 MWh, duracion firme 1 h'
  gD2 'Optimo, respaldo tipo D: isla 5.79 MW (8.3 MVA) y evento mayor 29.09 MWh, duracion firme 2 h'
  gD3 'Optimo, respaldo tipo D: isla 5.79 MW (8.3 MVA) y evento mayor 29.09 MWh, duracion firme 3 h'
  gD4 'Optimo, respaldo tipo D: isla 5.79 MW (8.3 MVA) y evento mayor 29.09 MWh, duracion firme 4 h'
  gD5 'Optimo, respaldo tipo D: isla 5.79 MW (8.3 MVA) y evento mayor 29.09 MWh, duracion firme 5 h'
  sPi46 'Base C con inversor de 6.6 MVA (isla 4.60 MW)'
  sPi52 'Base C con inversor de 7.5 MVA (isla 5.23 MW)'
  sPmax6 'Base C con potencia maxima 6 MW'
  sPc54 'Base C con carga limitada a 5.43 MW (demanda minima)'
  sPc6 'Base C con carga a 6 MW sin limite del troncal'
  sr8 'Base C con tasa de descuento 8 %'
  sr12 'Base C con tasa de descuento 12 %'
  sSIE 'Base C con precio de potencia SIE 616.83'
  sNoPot 'Base C sin flujo de potencia de punta'
  s2021 'Base C con costo instalado de 2021 (410.7/334)'
  kC90 'Base C con costos x 0.9'
  kC80 'Base C con costos x 0.8'
  kC70 'Base C con costos x 0.7'
  kC60 'Base C con costos x 0.6'
  kC50 'Base C con costos x 0.5'
  kC40 'Base C con costos x 0.4'
  kC30 'Base C con costos x 0.3'
  kN90 'Sin respaldo, 4 h, costos x 0.9'
  kN80 'Sin respaldo, 4 h, costos x 0.8'
  kN70 'Sin respaldo, 4 h, costos x 0.7'
  kN60 'Sin respaldo, 4 h, costos x 0.6'
  kN50 'Sin respaldo, 4 h, costos x 0.5'
  kN40 'Sin respaldo, 4 h, costos x 0.4'
  kN30 'Sin respaldo, 4 h, costos x 0.3'
/;
Table sp(s,*) 'parametros por escenario'
        Picov     Ecov      Hf        Pmax      Pc        kc        rr        ppot      fx        Pfx       Efx       Sfx     
V_C     0         0         0         7.105     2.563     1         0.1       646.482   1         6         30        8.3     
V_D     0         0         0         7.105     2.563     1         0.1       646.482   1         6         40        8.3     
gN1     0         0         1         7.105     2.563     1         0.1       646.482   0         0         0         0       
gN2     0         0         2         7.105     2.563     1         0.1       646.482   0         0         0         0       
gN3     0         0         3         7.105     2.563     1         0.1       646.482   0         0         0         0       
gN4     0         0         4         7.105     2.563     1         0.1       646.482   0         0         0         0       
gN5     0         0         5         7.105     2.563     1         0.1       646.482   0         0         0         0       
gC1     5.79      16.51     1         7.105     2.563     1         0.1       646.482   0         0         0         0       
gC2     5.79      16.51     2         7.105     2.563     1         0.1       646.482   0         0         0         0       
gC3     5.79      16.51     3         7.105     2.563     1         0.1       646.482   0         0         0         0       
gC4     5.79      16.51     4         7.105     2.563     1         0.1       646.482   0         0         0         0       
gC5     5.79      16.51     5         7.105     2.563     1         0.1       646.482   0         0         0         0       
gD1     5.79      29.09     1         7.105     2.563     1         0.1       646.482   0         0         0         0       
gD2     5.79      29.09     2         7.105     2.563     1         0.1       646.482   0         0         0         0       
gD3     5.79      29.09     3         7.105     2.563     1         0.1       646.482   0         0         0         0       
gD4     5.79      29.09     4         7.105     2.563     1         0.1       646.482   0         0         0         0       
gD5     5.79      29.09     5         7.105     2.563     1         0.1       646.482   0         0         0         0       
sPi46   4.6       16.51     4         7.105     2.563     1         0.1       646.482   0         0         0         0       
sPi52   5.23      16.51     4         7.105     2.563     1         0.1       646.482   0         0         0         0       
sPmax6  5.79      16.51     4         6         2.563     1         0.1       646.482   0         0         0         0       
sPc54   5.79      16.51     4         7.105     5.434     1         0.1       646.482   0         0         0         0       
sPc6    5.79      16.51     4         7.105     6         1         0.1       646.482   0         0         0         0       
sr8     5.79      16.51     4         7.105     2.563     1         0.08      646.482   0         0         0         0       
sr12    5.79      16.51     4         7.105     2.563     1         0.12      646.482   0         0         0         0       
sSIE    5.79      16.51     4         7.105     2.563     1         0.1       616.83    0         0         0         0       
sNoPot  5.79      16.51     4         7.105     2.563     1         0.1       0         0         0         0         0       
s2021   5.79      16.51     4         7.105     2.563     1.22964   0.1       646.482   0         0         0         0       
kC90    5.79      16.51     4         7.105     2.563     0.9       0.1       646.482   0         0         0         0       
kC80    5.79      16.51     4         7.105     2.563     0.8       0.1       646.482   0         0         0         0       
kC70    5.79      16.51     4         7.105     2.563     0.7       0.1       646.482   0         0         0         0       
kC60    5.79      16.51     4         7.105     2.563     0.6       0.1       646.482   0         0         0         0       
kC50    5.79      16.51     4         7.105     2.563     0.5       0.1       646.482   0         0         0         0       
kC40    5.79      16.51     4         7.105     2.563     0.4       0.1       646.482   0         0         0         0       
kC30    5.79      16.51     4         7.105     2.563     0.3       0.1       646.482   0         0         0         0       
kN90    0         0         4         7.105     2.563     0.9       0.1       646.482   0         0         0         0       
kN80    0         0         4         7.105     2.563     0.8       0.1       646.482   0         0         0         0       
kN70    0         0         4         7.105     2.563     0.7       0.1       646.482   0         0         0         0       
kN60    0         0         4         7.105     2.563     0.6       0.1       646.482   0         0         0         0       
kN50    0         0         4         7.105     2.563     0.5       0.1       646.482   0         0         0         0       
kN40    0         0         4         7.105     2.563     0.4       0.1       646.482   0         0         0         0       
kN30    0         0         4         7.105     2.563     0.3       0.1       646.482   0         0         0         0       
;
Set sel(s) 'disenos que se verifican en la etapa 2' /V_C,V_D,gN2,gN4,gC1,gC4,gD4,sPmax6/;

* ---------------- etapa 1: dimensionamiento ----------------
Scalars Picovs, Ecovs, Hfs, Pmaxs, Pcs, kcs, rrs, ppots, FAs;
Variable vpn;
Positive Variables Pbess 'potencia activa MW', Ebess 'energia nominal MWh', Sinv 'inversor MVA',
                   Pfirm 'potencia firme acreditada MW', dis(j) 'descarga MW', ch(i) 'carga MW';
Equations obj, eSP, eSC, ePf, eDur, eEcov, eDis(j), eCyc, eChg;
obj.. vpn =e= -kcs*(cP*Sinv+cE*Ebess)*1000*FX/1e6*(1+om*FAs)
              + FAs*( Pfirm*1000*12*(ppots+dcu)/1e6
                      + ndy*(sum(j,pkp(j)*dis(j))-sum(i,ofp(i)*ch(i)))/1e6 );
eSP..   Sinv =g= Pbess;
eSC..   Sinv =g= kS*Picovs;
ePf..   Pfirm =l= Pbess;
eDur..  Hfs*Pfirm =l= DoD*eta*Ebess;
eEcov.. DoD*eta*Ebess =g= Ecovs;
eDis(j).. dis(j) =l= Pbess;
eCyc..  sum(j,dis(j)) =e= ncyc*DoD*eta*Ebess;
eChg..  sum(i,ch(i)) =e= sum(j,dis(j))/etaRT;
Model m1 /obj,eSP,eSC,ePf,eDur,eEcov,eDis,eCyc,eChg/;

Parameter res(s,*) 'resultados de la etapa 1';
Scalars Ik, brutok, arbk;
loop(s,
  Picovs=sp(s,'Picov'); Ecovs=sp(s,'Ecov'); Hfs=sp(s,'Hf'); Pmaxs=sp(s,'Pmax'); Pcs=sp(s,'Pc');
  kcs=sp(s,'kc'); rrs=sp(s,'rr'); ppots=sp(s,'ppot');
  FAs=(1-(1+rrs)**(-N))/rrs;
  Pbess.lo=0; Pbess.up=Pmaxs; Ebess.lo=0; Ebess.up=Emax; Sinv.lo=0; Sinv.up=40; Pfirm.lo=0; Pfirm.up=40;
  ch.up(i)=Pcs;
  if(sp(s,'fx')=1, Pbess.fx=sp(s,'Pfx'); Ebess.fx=sp(s,'Efx'); Sinv.fx=sp(s,'Sfx'););
  solve m1 using lp maximizing vpn;
  Ik   = (cP*Sinv.l+cE*Ebess.l)*1000*FX/1e6;
  arbk = ndy*(sum(j,pkp(j)*dis.l(j))-sum(i,ofp(i)*ch.l(i)))/1e6;
  brutok = Pfirm.l*1000*12*(ppots+dcu)/1e6 + arbk;
  res(s,'estado')   = m1.modelstat;
  res(s,'P_MW')     = Pbess.l;   res(s,'E_MWh') = Ebess.l;  res(s,'S_MVA') = Sinv.l;
  res(s,'Pfirme_MW')= Pfirm.l;
  res(s,'Inv_MRD')  = kcs*Ik;
  res(s,'Bpot_MRD') = Pfirm.l*1000*12*ppots/1e6;
  res(s,'Bdc_MRD')  = Pfirm.l*1000*12*dcu/1e6;
  res(s,'Barb_MRD') = arbk;
  res(s,'OM_MRD')   = om*kcs*Ik;
  res(s,'VPN_MRD')  = vpn.l;
  res(s,'VPN_MUSD') = vpn.l/FX;
  if(Ik>1e-6,
    res(s,'kequil')   = FAs*brutok/(Ik*(1+om*FAs));
    res(s,'USDkWh_eq')= res(s,'kequil')*c4h;
    res(s,'payback_a')$(brutok-om*kcs*Ik>0) = kcs*Ik/(brutok-om*kcs*Ik););
  res(s,'dual_Sisla') = eSC.m;
  res(s,'dual_Ecov')  = eEcov.m;
  Pbess.lo=0; Pbess.up=Pmaxs; Ebess.lo=0; Ebess.up=Emax; Sinv.lo=0; Sinv.up=40;
);
display res;

* ---------------- etapa 2: verificacion exacta con los 403 dias ----------------
Set md 'modos de despacho' /m1 'regla del documento (ciclo forzado, carga 00-19 h, descarga 20-24 h)',
                           m2 'despacho libre (hasta 1 ciclo/dia)',
                           m3 'despacho libre con descarga firme en P22'/;
Variables z; Positive Variables chd(h), dd(h), soc(h);
Scalars P2, E2, Pc2, Pf2, rule, firm;
Parameter price(h), ald(h), alc(h);
Equations e2obj, e2soc(h), e2cap, e2min, e2firm;
e2obj..    z =e= sum(h,price(h)*(dd(h)-chd(h)));
e2soc(h).. soc(h) =e= soc(h--1) + eta*chd(h) - dd(h)/eta;
e2cap..    sum(h,dd(h)) =l= ncyc*DoD*eta*E2;
e2min..    sum(h,dd(h)) =g= rule*ncyc*DoD*eta*E2;
e2firm..   dd('h22') =g= firm*Pf2;
Model m2 /e2obj,e2soc,e2cap,e2min,e2firm/;
m2.solveLink=5; m2.optfile=0;
Parameter arbd(s,md,d) 'margen diario RD$/dia', ver(s,md,*) 'resultados de la verificacion';
Scalar nbad /0/;
loop(sel(s),
  P2=res(s,'P_MW'); E2=res(s,'E_MWh'); Pc2=sp(s,'Pc'); Pf2=res(s,'Pfirme_MW');
  if(sp(s,'fx')=1, Pf2=P2;);
  FAs=(1-(1+sp(s,'rr'))**(-N))/sp(s,'rr');
  loop(md,
    rule=1$sameas(md,'m1'); firm=1$sameas(md,'m3');
    ald(h)=1; alc(h)=1;
    if(sameas(md,'m1'), ald(h)=1$(ord(h)>=20); alc(h)=1$(ord(h)<=19););
    dd.up(h)=P2*ald(h); chd.up(h)=Pc2*alc(h); soc.up(h)=DoD*E2;
    loop(d,
      price(h)=cmg(d,h);
      solve m2 using lp maximizing z;
      if(m2.modelstat>2, nbad=nbad+1;);
      arbd(s,md,d)=z.l;
    );
    ver(s,md,'Barb_MRD')=ndy*sum(d,arbd(s,md,d))/card(d)/1e6;
    ver(s,md,'VPN_MRD')=-kcs*0 - sp(s,'kc')*(cP*res(s,'S_MVA')+cE*E2)*1000*FX/1e6*(1+om*FAs)
                        + FAs*(Pf2*1000*12*(sp(s,'ppot')+dcu)/1e6 + ver(s,md,'Barb_MRD'));
    ver(s,md,'mejora_VPN')=ver(s,md,'VPN_MRD')-ver(s,'m1','VPN_MRD');
  );
);
display ver, nbad;

* ---------------- contraste con la v9 ----------------
Parameter chk 'contraste con los valores de la v9';
chk('C','GAMS etapa 1 VPN')=res('V_C','VPN_MRD'); chk('C','v9 VPN')=Fv9C;
chk('C','GAMS etapa 1 Barb')=res('V_C','Barb_MRD'); chk('C','v9 Barb')=Av9C;
chk('C','GAMS etapa 2 regla Barb')=ver('V_C','m1','Barb_MRD');
chk('D','GAMS etapa 1 VPN')=res('V_D','VPN_MRD'); chk('D','v9 VPN')=Fv9D;
chk('D','GAMS etapa 1 Barb')=res('V_D','Barb_MRD'); chk('D','v9 Barb')=Av9D;
chk('D','GAMS etapa 2 regla Barb')=ver('V_D','m1','Barb_MRD');
display chk;

* ---------------- salidas CSV ----------------
file f1 /resultados_etapa1.csv/; f1.pc=5; f1.nd=4; put f1;
put 'escenario','descripcion','estado','P_MW','E_MWh','S_MVA','Pfirme_MW','Inv_MRD','Bpot_MRD','Bdc_MRD','Barb_MRD','OM_MRD','VPN_MRD','VPN_MUSD','kequil','USDkWh_eq','payback_a','dual_Sisla','dual_Ecov'/;
loop(s, put s.tl, s.te(s), res(s,'estado'), res(s,'P_MW'), res(s,'E_MWh'), res(s,'S_MVA'), res(s,'Pfirme_MW'), res(s,'Inv_MRD'), res(s,'Bpot_MRD'), res(s,'Bdc_MRD'), res(s,'Barb_MRD'), res(s,'OM_MRD'), res(s,'VPN_MRD'), res(s,'VPN_MUSD'), res(s,'kequil'), res(s,'USDkWh_eq'), res(s,'payback_a'), res(s,'dual_Sisla'), res(s,'dual_Ecov')/);
putclose f1;
file f2 /resultados_etapa2.csv/; f2.pc=5; f2.nd=4; put f2;
put 'escenario','modo','P_MW','E_MWh','Barb_MRD','VPN_MRD','mejora_VPN_vs_regla_MRD'/;
loop(sel(s), loop(md, put s.tl, md.tl, res(s,'P_MW'), res(s,'E_MWh'), ver(s,md,'Barb_MRD'), ver(s,md,'VPN_MRD'), ver(s,md,'mejora_VPN')/););
putclose f2;
execute_unload 'resultados_BESS_TIM208.gdx', res, ver, chk, pkp, ofp;
