# Modelo pandapower del circuito TIM208 armado desde tim208.xlsx
import os, openpyxl, math, collections
import pandapower as pp
XLSX=os.environ.get('TIM208_XLSX',os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','Circuitos','Timbeque','tim208.xlsx'))
def load_x():
    wb=openpyxl.load_workbook(XLSX,data_only=True,read_only=True)
    return {n:list(wb[n].iter_rows(values_only=True)) for n in wb.sheetnames}
X=load_x()
TAN=math.tan(math.acos(0.96))
PCC='Term_TIM208_302'  # punto de interconexion tentativo del BESS (sobre el alimentador, aguas abajo del interruptor)
def build(open_444=False, scale=0.53064, trafo=False, pbess=0.0, isla=False):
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
    pcc=[b for b in net.bus.index if net.bus.name[b]==PCC][0]
    if isla:
        # interruptor de cabecera abierto: el BESS forma la red desde el PCC
        pp.create_ext_grid(net,pcc,vm_pu=1.0,s_sc_max_mva=10000,rx_max=0.1,x0x_max=1.0,r0x0_max=0.1,name='BESS_GFM')
    elif pbess:
        p=pbess/3  # pbess>0 descarga, pbess<0 carga
        pp.create_asymmetric_sgen(net,pcc,p_a_mw=p,p_b_mw=p,p_c_mw=p,name='BESS')
    return net, head, linfo
