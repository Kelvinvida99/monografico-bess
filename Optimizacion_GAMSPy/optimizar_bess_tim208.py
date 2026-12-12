"""
Optimización del BESS del circuito TIM208 con GAMSPy (monográfico, versión 18: curva medida, eventos de déficit en hora oficial,
caso I1 de isla completa con la demanda medida y modelo entero mixto con contenedores enteros, casos M1 a M6 y N1 a N8).

Función objetivo: mínimo costo total anualizado (CTA) de abastecer la punta del circuito,
    CTA = (FRC + O&M) · I + C_pot + C_DC + C_E + C_ENS,
con la alternativa sin BESS como referencia (ΔCTA = −VPN · FRC).

Variables de decisión: potencia P (MW), energía nominal E (MWh), inversor S (MVA),
potencia firme en la hora de punta P_f (MW) y el despacho horario de 9,672 horas
(carga, descarga y estado de carga). En los casos M, además, el número entero de contenedores n,
con E = 5.64 · n: el problema es entonces entero mixto (MILP) y el propio modelo elige n.

Uso (con la licencia de GAMSPy instalada):
    pip install gamspy pandas openpyxl
    gamspy install solver highs                   # una sola vez
    python optimizar_bess_tim208.py               # todos los casos (HiGHS)
    python optimizar_bess_tim208.py --solver CPLEX # si la licencia incluye CPLEX
    python optimizar_bess_tim208.py --dias 15     # prueba corta (cabe en la licencia de demostración)

Entradas (carpeta «datos»): horario.csv, eventos.csv y parametros.json, exportados del libro
Calculos_respaldo_Monografico_v16.xlsx y del caso I1 (curva horaria medida en la cabecera, medidor TIM II-MS08; los seis eventos de déficit
en hora oficial, con la energía igual a la potencia media del registro por la duración oficial). Salida: Resultados_GAMSPy_BESS_TIM208.xlsx y .csv.
"""
import argparse
import json
import math
import os
import sys
import time

import pandas as pd
import gamspy as gp

AQUI = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(AQUI, "datos")


def leer_datos(n_dias=None):
    hr = pd.read_csv(os.path.join(DATOS, "horario.csv"))
    ev = pd.read_csv(os.path.join(DATOS, "eventos.csv"))
    par = json.load(open(os.path.join(DATOS, "parametros.json"), encoding="utf-8"))
    if n_dias:
        hr = hr[hr["dia"] <= n_dias].copy()
    return hr, ev, par


def construir(hr, par):
    """Crea el contenedor, los datos y las ecuaciones. Devuelve un diccionario con todo."""
    eta = par["eta_ida_vuelta"]
    etad = par["eta_descarga"]           # = sqrt(0.83)
    etac = eta / etad                    # carga: etac · etad = eta
    dod = par["dod"]
    r, N = par["r"], par["N"]
    FRC = r * (1 + r) ** N / ((1 + r) ** N - 1)
    FA = (1 - (1 + r) ** -N) / r
    fx = par["tasa_cambio"]
    dias_serie = hr["dia"].nunique()
    anual = par["dias_ano"] / dias_serie
    # potencia de carga que admite el troncal en cada hora (v14): la calculada con las corrientes y tensiones de fase medidas
    # en la cabecera (columna pc_adm_mw, 590 A por fase), con tope de 6 MW; si falta la columna, se usa la relación lineal
    # entre los casos 2 y 3 del flujo de potencia aplicada a la demanda horaria
    pend = (par["pc_caso3_mw"] - par["pc_caso2_mw"]) / (par["s_caso2_mva"] - par["s_caso3_mva"])
    hr = hr.copy()
    if "pc_adm_mw" in hr.columns:
        hr["pc_adm"] = hr["pc_adm_mw"].clip(lower=0, upper=par.get("pc_tope_mw", 6.0))
    else:
        hr["pc_adm"] = (par["pc_caso3_mw"] + pend * (par["s_caso3_mva"] - hr["s_tim208_mva"])).clip(lower=0, upper=par.get("pc_tope_mw", 6.0))

    m = gp.Container()
    hs = [f"h{k}" for k in hr["h"]]
    ds = [f"d{k}" for k in sorted(hr["dia"].unique())]
    h = gp.Set(m, "h", records=hs, description="hora de la serie")
    d = gp.Set(m, "d", records=ds, description="día")
    dh = gp.Set(m, "dh", domain=[d, h], records=[(f"d{a}", f"h{b}") for a, b in zip(hr["dia"], hr["h"])])
    hc = gp.Set(m, "hc", domain=h, records=[f"h{k}" for k, p in zip(hr["h"], hr["periodo"]) if p <= 19], description="horas de carga 00:00-19:00")
    hdsc = gp.Set(m, "hdsc", domain=h, records=[f"h{k}" for k, p in zip(hr["h"], hr["periodo"]) if p >= 20], description="horas de descarga 19:00-24:00")
    hfin = gp.Set(m, "hfin", domain=h, records=[f"h{k}" for k, p in zip(hr["h"], hr["periodo"]) if p == 24], description="última hora de cada día")
    hf = gp.Set(m, "hf", domain=h, description="horas de descarga firme")

    cmg = gp.Parameter(m, "cmg", domain=h, records=list(zip(hs, hr["cmg_rd_mwh"])))
    pcadm = gp.Parameter(m, "pcadm", domain=h, records=list(zip(hs, hr["pc_adm"])))
    tie = gp.Parameter(m, "tie", domain=h, records=list(zip(hs, (25 - hr["periodo"]) * 1e-6)))

    # parámetros de cada caso (se cambian antes de resolver)
    Preq = gp.Parameter(m, "Preq", records=0.0)
    Sreq = gp.Parameter(m, "Sreq", records=0.0)
    Ereq = gp.Parameter(m, "Ereq", records=0.0)
    kcost = gp.Parameter(m, "kcost", records=1.0)
    hmin = gp.Parameter(m, "hmin", records=0.0, description="autonomía mínima E/P (casos con el rango de H1)")
    hmax = gp.Parameter(m, "hmax", records=1000.0, description="autonomía máxima E/P (casos con el rango de H1)")

    P = gp.Variable(m, "P", type="positive")
    E = gp.Variable(m, "E", type="positive")
    S = gp.Variable(m, "S", type="positive")
    Pf = gp.Variable(m, "Pf", type="positive")
    n = gp.Variable(m, "n", type="integer")
    ch = gp.Variable(m, "ch", domain=h, type="positive")
    dis = gp.Variable(m, "dis", domain=h, type="positive")
    soc = gp.Variable(m, "soc", domain=h, type="positive")
    cta = gp.Variable(m, "cta")

    eqs = {}
    e = gp.Equation(m, "bal", domain=h, description="balance del estado de carga")
    e[h] = soc[h] == soc[h.lag(1)] + (etac * ch[h]).where[hc[h]] - (dis[h] / etad).where[hdsc[h]]
    eqs["bal"] = e
    e = gp.Equation(m, "socmax", domain=h); e[h] = soc[h] <= dod * E; eqs["socmax"] = e
    e = gp.Equation(m, "chP", domain=h); e[hc] = ch[hc] <= P; eqs["chP"] = e
    e = gp.Equation(m, "chT", domain=h); e[hc] = ch[hc] <= pcadm[hc]; eqs["chT"] = e
    e = gp.Equation(m, "disP", domain=h); e[hdsc] = dis[hdsc] <= P; eqs["disP"] = e
    e = gp.Equation(m, "ciclo", domain=d, description="a lo sumo un ciclo equivalente por día")
    e[d] = gp.Sum(dh[d, h].where[hdsc[h]], dis[h]) <= etad * dod * E; eqs["ciclo"] = e
    e = gp.Equation(m, "cicloEq", domain=d, description="ciclo completo diario (regla de la v10)")
    e[d] = gp.Sum(dh[d, h].where[hdsc[h]], dis[h]) == etad * dod * E; eqs["cicloEq"] = e
    e = gp.Equation(m, "vacio", domain=h, description="la batería termina vacía cada día (regla de la v10)")
    e[hfin] = soc[hfin] == 0; eqs["vacio"] = e
    e = gp.Equation(m, "firme", domain=h); e[hf] = dis[hf] >= Pf; eqs["firme"] = e
    e = gp.Equation(m, "PfP"); e[...] = Pf <= P; eqs["PfP"] = e
    e = gp.Equation(m, "SP"); e[...] = S >= P; eqs["SP"] = e
    e = gp.Equation(m, "Sminimo"); e[...] = S >= Sreq; eqs["Smin"] = e
    e = gp.Equation(m, "Pminimo"); e[...] = P >= Preq; eqs["Pmin"] = e
    e = gp.Equation(m, "Eminimo"); e[...] = etad * dod * E >= Ereq; eqs["Emin"] = e
    e = gp.Equation(m, "cont"); e[...] = E == par["contenedor_mwh"] * n; eqs["cont"] = e
    e = gp.Equation(m, "autmin", description="autonomía de al menos hmin horas"); e[...] = E >= hmin * P; eqs["autmin"] = e
    e = gp.Equation(m, "autmax", description="autonomía de a lo sumo hmax horas"); e[...] = E <= hmax * P; eqs["autmax"] = e

    c_inv = (FRC + par["om"]) * kcost * (par["costo_potencia_usd_kw"] * S * 1000 + par["costo_energia_usd_kwh"] * E * 1000) * fx
    c_pd = (par["cmpp_rd_kw_mes"] + par["dcu_rd_kw_mes"]) * par["meses"] * 1000 * (par["dpp_tim208_mw"] - Pf)
    margen = anual * (gp.Sum(hdsc, cmg[hdsc] * dis[hdsc]) - gp.Sum(hc, cmg[hc] * ch[hc]))
    c_ens = par["valor_ens_13_meses_rd"] * par["meses"] / 13
    desempate = gp.Sum(hdsc, tie[hdsc] * dis[hdsc])
    e = gp.Equation(m, "fobj")
    e[...] = cta == (c_inv + c_pd + par["costo_energia_circuito_rd_ano"] - margen + c_ens) / 1e6 - desempate
    eqs["fobj"] = e

    base = ["bal", "socmax", "chP", "chT", "disP", "PfP", "SP", "Smin", "Pmin", "Emin", "fobj"]
    modelos = {
        "regla": gp.Model(m, "m_regla", equations=[eqs[k] for k in base + ["cicloEq", "vacio"]], problem="LP", sense="MIN", objective=cta),
        "libre": gp.Model(m, "m_libre", equations=[eqs[k] for k in base + ["ciclo"]], problem="LP", sense="MIN", objective=cta),
        "firme": gp.Model(m, "m_firme", equations=[eqs[k] for k in base + ["ciclo", "firme"]], problem="LP", sense="MIN", objective=cta),
        "entero": gp.Model(m, "m_entero", equations=[eqs[k] for k in base + ["ciclo", "firme", "cont"]], problem="MIP", sense="MIN", objective=cta),
        # rango de H1 (3 a 6 MW y 4 a 5 horas): con contenedores enteros (MILP) y con tamaños continuos (LP)
        "rango": gp.Model(m, "m_rango", equations=[eqs[k] for k in base + ["ciclo", "firme", "cont", "autmin", "autmax"]], problem="MIP", sense="MIN", objective=cta),
        "rango_lp": gp.Model(m, "m_rango_lp", equations=[eqs[k] for k in base + ["ciclo", "firme", "autmin", "autmax"]], problem="LP", sense="MIN", objective=cta),
    }
    cta_sin = (par["cmpp_rd_kw_mes"] + par["dcu_rd_kw_mes"]) * par["meses"] * 1000 * par["dpp_tim208_mw"] + par["costo_energia_circuito_rd_ano"] + c_ens
    return dict(m=m, hr=hr, par=par, h=h, hf=hf, P=P, E=E, S=S, Pf=Pf, n=n, ch=ch, dis=dis, soc=soc, cta=cta,
                Preq=Preq, Sreq=Sreq, Ereq=Ereq, kcost=kcost, hmin=hmin, hmax=hmax, modelos=modelos, FRC=FRC, FA=FA, anual=anual,
                etad=etad, etac=etac, dod=dod, cta_sin=cta_sin, c_ens=c_ens, pend=pend)


def horas_firmes(hr, dur):
    """Las `dur` horas de mayor retiro de Edeeste entre las 19:00 y las 24:00 de cada día."""
    out = []
    for _, g in hr[hr["periodo"] >= 20].groupby("dia"):
        g = g.sort_values(["retiro_edeeste_mw", "periodo"], ascending=[False, True])
        out += [f"h{k}" for k in g["h"].head(dur)]
    return out


def fijar(var, lo=None, up=None, fx=None):
    if fx is not None:
        var.fx = fx
    else:
        var.lo = 0 if lo is None else lo
        var.up = math.inf if up is None else up


def cobertura(M, ev, S_val):
    hr, par = M["hr"], M["par"]
    soc = M["soc"].records.set_index("h")["level"] if M["soc"].records is not None else pd.Series(dtype=float)
    dis = M["dis"].records.set_index("h")["level"] if M["dis"].records is not None else pd.Series(dtype=float)
    p_isla = (S_val / 3) / par["f_fase_a"] * par["fp_isla"]
    dia_de = dict(zip(hr["fecha"], hr["dia"]))
    tot = cub = 0.0
    det = []
    for _, e in ev.iterrows():
        tot += e["ens_mwh"]
        if e["fecha"] not in dia_de:
            continue
        h0 = int((dia_de[e["fecha"]] - 1) * 24 + e["periodo_inicio"])
        disp = M["etad"] * float(soc.get(f"h{h0 - 1}", 0.0)) - e["fraccion"] * float(dis.get(f"h{h0}", 0.0))
        c = min(e["ens_mwh"], max(0.0, disp)) if e["p_media_mw"] <= p_isla + 1e-9 else 0.0
        cub += c
        det.append((int(e["evento"]), round(disp, 3), round(c, 3)))
    return cub, (cub / tot if tot else 0.0), p_isla, det


def resolver(M, caso, ev, solver, log):
    par = M["par"]
    t0 = time.time()
    mod = M["modelos"][caso["modelo"]]
    M["hf"].setRecords(horas_firmes(M["hr"], caso.get("dur_firme", 1)) if caso["modelo"] in ("firme", "entero", "rango", "rango_lp") else [])
    M["Preq"].setRecords(caso.get("Preq", 0.0)); M["Sreq"].setRecords(caso.get("Sreq", 0.0))
    M["Ereq"].setRecords(caso.get("Ereq", 0.0)); M["kcost"].setRecords(caso.get("k", 1.0))
    fijar(M["P"], fx=caso.get("P")) if caso.get("P") is not None else fijar(M["P"], up=par["dpp_tim208_mw"])
    if caso.get("rango"):
        p0, p1, h0, h1 = caso["rango"]
        fijar(M["P"], lo=p0, up=min(p1, par["dpp_tim208_mw"]))
        M["hmin"].setRecords(h0); M["hmax"].setRecords(h1)
    else:
        M["hmin"].setRecords(0.0); M["hmax"].setRecords(1000.0)
    fijar(M["E"], fx=caso.get("E")) if caso.get("E") is not None else fijar(M["E"])
    fijar(M["S"], fx=caso.get("S")) if caso.get("S") is not None else fijar(M["S"])
    if caso["modelo"] == "regla":
        # la Tabla 3.13 acredita la potencia nominal sin exigir la hora, hasta la demanda coincidente del circuito (DPP)
        M["Pf"].fx = min(caso["P"], par["dpp_tim208_mw"])
    else:
        fijar(M["Pf"], up=par["dpp_tim208_mw"])
    M["n"].lo = 0; M["n"].up = 20
    mod.solve(solver=solver, options=gp.Options(time_limit=600, relative_optimality_gap=1e-6), output=log)
    st = str(mod.status)
    Pv, Ev, Sv, Pfv = (float(M[k].toValue()) for k in ("P", "E", "S", "Pf"))
    dis_r, ch_r = M["dis"].records, M["ch"].records
    hr = M["hr"].set_index("h")
    cm = {f"h{k}": v for k, v in hr["cmg_rd_mwh"].items()}
    ingreso = sum(cm[a] * b for a, b in zip(dis_r["h"], dis_r["level"])) * M["anual"]
    costo = sum(cm[a] * b for a, b in zip(ch_r["h"], ch_r["level"])) * M["anual"]
    b_desp = ingreso - costo
    I = M["kcost"].toValue() * (par["costo_potencia_usd_kw"] * Sv * 1000 + par["costo_energia_usd_kwh"] * Ev * 1000) * par["tasa_cambio"]
    b_pd = (par["cmpp_rd_kw_mes"] + par["dcu_rd_kw_mes"]) * par["meses"] * 1000 * Pfv
    cta = (M["FRC"] + par["om"]) * I + (par["cmpp_rd_kw_mes"] + par["dcu_rd_kw_mes"]) * par["meses"] * 1000 * (par["dpp_tim208_mw"] - Pfv) \
        + par["costo_energia_circuito_rd_ano"] - b_desp + M["c_ens"]
    dcta = cta - M["cta_sin"]
    bruto = b_pd + b_desp
    k_eq = bruto / ((M["FRC"] + par["om"]) * I / M["kcost"].toValue()) if I > 0 else float("nan")
    e_util = M["etad"] * M["dod"] * Ev
    desc_anual = dis_r["level"].sum() * M["anual"]
    cub, cubp, p_isla, det = cobertura(M, ev, Sv)
    horas_carga = (ch_r["level"] > 1e-6).sum() / M["hr"]["dia"].nunique()
    return dict(caso=caso["id"], descripcion=caso["desc"], modelo=caso["modelo"], estado=st, solver=solver,
                P_MW=Pv, E_MWh=Ev, S_MVA=Sv, Pfirme_MW=Pfv, E_util_MWh=e_util, contenedores=(float(M["n"].toValue()) if caso["modelo"] in ("entero", "rango") else (round(Ev / par["contenedor_mwh"], 6) if caso.get("n_fijo") else None)),
                inversion_RD=I, B_pot_DC_RD=b_pd, B_desp_RD=b_desp, beneficio_bruto_RD=bruto,
                CTA_RD=cta, CTA_sin_BESS_RD=M["cta_sin"], dCTA_RD=dcta, VPN_RD=-dcta * M["FA"],
                costo_equilibrio_USD_kWh=k_eq * par["costo_4h_usd_kwh"], energia_descargada_MWh_ano=desc_anual,
                ciclos_ano=(desc_anual / e_util if e_util > 0 else 0.0), horas_carga_dia=horas_carga,
                anualidad_mas_OM_RD=(M["FRC"] + par["om"]) * I,
                C_pot_DC_RD=(par["cmpp_rd_kw_mes"] + par["dcu_rd_kw_mes"]) * par["meses"] * 1000 * (par["dpp_tim208_mw"] - Pfv),
                C_E_RD=par["costo_energia_circuito_rd_ano"] - b_desp, C_ENS_RD=M["c_ens"],
                P_isla_MW=p_isla, cobertura_MWh=cub, cobertura_pct=cubp, detalle_eventos=str(det),
                objetivo_solver=float(M["cta"].toValue()), segundos=round(time.time() - t0, 1),
                _ch=dict(zip(ch_r["h"], ch_r["level"])), _dis=dict(zip(dis_r["h"], dis_r["level"])),
                _soc=dict(zip(M["soc"].records["h"], M["soc"].records["level"])))


def casos(par):
    Pv10, Ev10, Sv10 = 6.0, 30.0, par["s_inv_especificado_mva"]
    eC = par["eta_descarga"] * par["dod"] * 30.0
    resp = dict(Preq=par["p_evento_max_mw"], Sreq=par["s_inv_especificado_mva"])
    L = [
        dict(id="V1", modelo="regla", P=Pv10, E=Ev10, S=Sv10, desc="Validación: escenario C con la regla de despacho de la sección 3.3.3"),
        dict(id="V2", modelo="regla", P=Pv10, E=40.0, S=Sv10, desc="Validación: escenario D con la regla de despacho de la sección 3.3.3"),
        dict(id="I1", modelo="regla", P=par["p_isla_medida_mw"], E=par["e_isla_medida_mwh"], S=par["s_isla_medida_mva"],
             desc=f"Isla completa con la demanda medida antes de los cortes: {par['p_isla_medida_mw']:.2f} MW, {par['s_isla_medida_mva']:.2f} MVA y "
                  f"{par['e_isla_medida_mwh']:.2f} MWh, con la regla de despacho"),
        dict(id="D1", modelo="libre", P=Pv10, E=Ev10, S=Sv10, desc="Escenario C con despacho óptimo (hasta un ciclo diario)"),
        dict(id="D2", modelo="firme", P=Pv10, E=Ev10, S=Sv10, dur_firme=1, desc="Escenario C con despacho óptimo y 6 MW firmes en la hora de mayor retiro diario de Edeeste"),
        dict(id="O1", modelo="firme", Ereq=eC, dur_firme=1, desc=f"Tamaño óptimo con el respaldo del escenario C (R1, R3 y {eC:.2f} MWh utilizables)", **resp),
        dict(id="O2", modelo="firme", Ereq=par["energia_evento_mayor_ventana_mwh"], dur_firme=1, desc=f"Tamaño óptimo con respaldo del evento mayor dentro de la ventana ({par['energia_evento_mayor_ventana_mwh']:.2f} MWh)", **resp),
        dict(id="O3", modelo="firme", Ereq=par["energia_evento_mayor_mwh"], dur_firme=1, desc=f"Tamaño óptimo con respaldo del evento mayor completo ({par['energia_evento_mayor_mwh']:.2f} MWh)", **resp),
        dict(id="O4", modelo="firme", Ereq=0.0, dur_firme=1, desc="Tamaño óptimo sin requisito de respaldo (sin R1 ni R3)"),
        dict(id="M1", modelo="entero", Ereq=eC, dur_firme=1, desc="Como O1, con contenedores enteros de 5.64 MWh", **resp),
        # v18: modelo entero mixto (MILP) que elige el número de contenedores para cada requisito de respaldo
        dict(id="M2", modelo="entero", Ereq=par["energia_evento_mayor_ventana_mwh"], dur_firme=1, desc="Como O2, con contenedores enteros de 5.64 MWh", **resp),
        dict(id="M3", modelo="entero", Ereq=par["energia_evento_mayor_mwh"], dur_firme=1, desc="Como O3, con contenedores enteros de 5.64 MWh", **resp),
        dict(id="M4", modelo="entero", Ereq=0.0, dur_firme=1, desc="Como O4, con contenedores enteros de 5.64 MWh"),
        # v18: rango de la hipótesis H1 (3 a 6 MW y 4 a 5 horas de autonomía)
        dict(id="M5", modelo="rango", Ereq=0.0, dur_firme=1, rango=(3.0, 6.0, 4.0, 5.0),
             desc="Rango de H1 (3 a 6 MW, 4 a 5 h) con contenedores enteros y la potencia del respaldo (R1 y R3)", **resp),
        dict(id="M6", modelo="rango", Ereq=0.0, dur_firme=1, rango=(3.0, 6.0, 4.0, 5.0),
             desc="Rango de H1 (3 a 6 MW, 4 a 5 h) con contenedores enteros, sin requisito de respaldo"),
        dict(id="O5", modelo="rango_lp", Ereq=0.0, dur_firme=1, rango=(3.0, 6.0, 4.0, 5.0),
             desc="Rango de H1 (3 a 6 MW, 4 a 5 h) con tamaños continuos, sin requisito de respaldo"),
    ]
    # v18: un LP por cada número de contenedores (comprobación de la elección del MILP), con R1 y R3
    for k in range(1, 9):
        L.append(dict(id=f"N{k}", modelo="firme", E=par["contenedor_mwh"] * k, n_fijo=k, Ereq=0.0, dur_firme=1,
                      desc=f"{k} contenedores fijos ({par['contenedor_mwh'] * k:.2f} MWh), con R1 y R3 y el tamaño de P óptimo", **resp))
    for dur in (2, 3, 4):
        L.append(dict(id=f"F{dur}", modelo="firme", Ereq=eC, dur_firme=dur, desc=f"Como O1, con potencia firme durante las {dur} horas de mayor retiro diario", **resp))
        L.append(dict(id=f"G{dur}", modelo="firme", Ereq=0.0, dur_firme=dur, desc=f"Como O4, con potencia firme durante las {dur} horas de mayor retiro diario"))
    return L


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--solver", default="HIGHS")
    ap.add_argument("--dias", type=int, default=None)
    ap.add_argument("--casos", default=None, help="lista separada por comas, p. ej. V1,D1,O1")
    ap.add_argument("--salida", default=os.path.join(AQUI, "Resultados_GAMSPy_BESS_TIM208"))
    a = ap.parse_args()
    hr, ev, par = leer_datos(a.dias)
    M = construir(hr, par)
    log = open(a.salida + "_registro.txt", "w", encoding="utf-8")
    res = []
    lista = casos(par)
    if a.casos:
        lista = [c for c in lista if c["id"] in a.casos.split(",")]
    for c in lista:
        print(f"Resolviendo {c['id']}: {c['desc']} ...", flush=True)
        r = resolver(M, c, ev, a.solver, log)
        res.append(r)
        print(f"   {r['estado']}; P = {r['P_MW']:.3f} MW, E = {r['E_MWh']:.2f} MWh, B_desp = {r['B_desp_RD'] / 1e6:.2f} M RD$, "
              f"ΔCTA = {r['dCTA_RD'] / 1e6:.2f} M RD$/año ({r['segundos']} s)", flush=True)
    # umbral de costo del tamaño óptimo con respaldo (O1): se re-optimiza con el costo escalado
    if not a.casos or "U1" in a.casos.split(","):
        base = [c for c in casos(par) if c["id"] == "O1"][0]
        lo, hi = 0.3, 1.0
        for _ in range(20):
            k = (lo + hi) / 2
            r = resolver(M, dict(base, id="U1", k=k, desc="Umbral"), ev, a.solver, log)
            if r["dCTA_RD"] > 0:
                hi = k
            else:
                lo = k
        k = (lo + hi) / 2
        r = resolver(M, dict(base, id="U1", k=k, desc=f"Tamaño óptimo con respaldo C re-optimizado con el costo que anula el ΔCTA (factor {k:.4f})"), ev, a.solver, log)
        r["factor_costo"] = k; r["costo_4h_umbral_USD_kWh"] = k * par["costo_4h_usd_kwh"]
        res.append(r)
        print(f"   Umbral del óptimo con respaldo C: factor {k:.4f} → {k * par['costo_4h_usd_kwh']:.1f} USD/kWh; ΔCTA = {r['dCTA_RD'] / 1e6:.3f}", flush=True)
    # despacho horario de los casos principales
    desp = M["hr"][["h", "dia", "fecha", "periodo", "cmg_rd_mwh", "s_tim208_mva", "pc_adm"]].copy()
    for r in res:
        if r["caso"] in ("V1", "D1", "O1", "O4"):
            for k, nom in (("_ch", "carga"), ("_dis", "descarga"), ("_soc", "estado_carga")):
                desp[f"{r['caso']}_{nom}_MW"] = [r[k].get(f"h{x}", 0.0) for x in desp["h"]]
    for r in res:
        for k in ("_ch", "_dis", "_soc"):
            r.pop(k, None)
    df = pd.DataFrame(res)
    df.to_csv(a.salida + ".csv", index=False, encoding="utf-8-sig")
    ref = pd.DataFrame([par.get("ref_tabla313", par.get("ref_v10", {}))])
    with pd.ExcelWriter(a.salida + ".xlsx") as xw:
        df.to_excel(xw, sheet_name="Casos", index=False)
        ref.to_excel(xw, sheet_name="Referencia Tabla 3.13", index=False)
        desp.to_excel(xw, sheet_name="Despacho horario", index=False)
        pd.DataFrame([dict(gamspy=gp.__version__, solver=a.solver, dias=hr["dia"].nunique(), horas=len(hr),
                           FRC=M["FRC"], FA=M["FA"], pendiente_MW_MVA=M["pend"])]).to_excel(xw, sheet_name="Ejecución", index=False)
    log.close()
    print("Listo:", a.salida + ".xlsx")


if __name__ == "__main__":
    main()
