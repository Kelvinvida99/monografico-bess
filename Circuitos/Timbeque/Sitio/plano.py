"""Plano de ubicación (Figura 3.9): OSM + red del modelo TIM208, coordenadas relativas al punto de conexión."""
import xml.etree.ElementTree as ET, math, json, openpyxl
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MPoly, Patch
from matplotlib.lines import Line2D
from pyproj import Transformer
from shapely.geometry import Polygon, Point, LineString
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "hatch.linewidth": 0.6})
tf = Transformer.from_crs(4326, 32619, always_xy=True)
r = ET.parse('osm_entorno_Timbeque.osm').getroot()
N = {n.get('id'): tf.transform(float(n.get('lon')), float(n.get('lat'))) for n in r.iter('node')}
W = {w.get('id'): w for w in r.iter('way')}
tags = lambda e: {t.get('k'): t.get('v') for t in e.iter('tag')}
pts = lambda w: [N[nd.get('ref')] for nd in w.iter('nd') if nd.get('ref') in N]
X0, Y0 = 406694.661, 2044207.612          # Term_TIM208_302 (punto de conexión), UTM 19N
head = (406621.142 - X0, 2044206.555 - Y0)  # Term_TIM208_295 (cabecera)
rel = lambda p: [(x - X0, y - Y0) for x, y in p]
# Patio de materiales: contorno estimado sobre la imagen satelital (Google, 2026), m respecto del punto de conexión
DEP = [(-70.0, 138.0), (-27.0, 129.5), (-22.0, 91.5), (-30.6, 80.0), (-90.0, 81.6), (-86.7, 95.0)]
fig, ax = plt.subplots(figsize=(7.0, 7.4), dpi=220)
XL, YL = (-320, 300), (-200, 290)
# río (anillo exterior del multipolígono)
for rl in r.iter('relation'):
    tg = tags(rl)
    if tg.get('natural') == 'water' and tg.get('name') == 'Río Ozama':
        for m in rl.iter('member'):
            if m.get('role') == 'outer' and m.get('ref') in W:
                ax.add_patch(MPoly(rel(pts(W[m.get('ref')])), closed=True, fc="#DDEBF7", ec="#9DC3E6", lw=0.6, zorder=1))
res = {}
for wid, w in W.items():
    tg = tags(w); p = pts(w)
    if len(p) < 3: continue
    q = rel(p)
    if tg.get('landuse') == 'meadow':
        ax.add_patch(MPoly(q, closed=True, fc="#E2EFDA", ec="#A9D08E", lw=0.6, zorder=2))
    elif tg.get('power') == 'substation':
        ax.add_patch(MPoly(q, closed=True, fc="#FBE5D6", ec="#C55A11", lw=1.2, zorder=3))
    elif 'building' in tg:
        ax.add_patch(MPoly(q, closed=True, fc="#E7E6E6", ec="#BFBFBF", lw=0.3, zorder=2))
    else:
        continue
    pg = Polygon(q[:-1] if q[0] == q[-1] else q)
    res[wid] = dict(tipo=('meadow' if tg.get('landuse') == 'meadow' else ('substation' if tg.get('power') else 'building')),
                    area_m2=round(pg.area, 1), dist_pcc_m=round(pg.distance(Point(0, 0)), 1), centroide=[round(pg.centroid.x, 1), round(pg.centroid.y, 1)])
for wid, w in W.items():
    tg = tags(w)
    if 'highway' not in tg: continue
    hw = tg['highway']
    if hw in ('footway', 'steps', 'path', 'service', 'pedestrian') and not tg.get('bridge'): continue
    q = rel(pts(w))
    lw = 2.0 if hw.split('_')[0] in ('motorway', 'trunk', 'primary') else 1.1
    ax.plot([a for a, b in q], [b for a, b in q], color="#7F7F7F" if tg.get('bridge') else "#A6A6A6", lw=lw, zorder=4, solid_capstyle='round')
# líneas de transmisión de 138 kV
for wid, w in W.items():
    tg = tags(w)
    if tg.get('power') == 'line' and tg.get('voltage') == '138000':
        q = rel(pts(w))
        ax.plot([a for a, b in q], [b for a, b in q], color="#7030A0", lw=1.0, ls=(0, (5, 2.5)), zorder=5)
for n in r.iter('node'):
    if tags(n).get('power') == 'tower':
        x, y = N[n.get('id')]; x -= X0; y -= Y0
        if XL[0] < x < XL[1] and YL[0] < y < YL[1]:
            ax.plot([x], [y], marker="^", color="#7030A0", ms=4.5, zorder=6)
# patio de materiales (B)
ax.add_patch(MPoly(DEP, closed=True, fc="#FFF2CC", ec="#BF8F00", lw=1.1, hatch="////", zorder=3))
# red TIM208 (modelo)
wb = openpyxl.load_workbook('../tim208.xlsx', read_only=True, data_only=True)
for row in list(wb['ElmLne'].iter_rows(values_only=True))[1:]:
    x1, y1, x2, y2 = row[9] - X0, row[10] - Y0, row[11] - X0, row[12] - Y0
    troncal = '465' in str(row[3])
    ax.plot([x1, x2], [y1, y2], color="#1F3864", lw=1.6 if troncal else 0.7, zorder=7)
terms = {t[1]: (t[4] - X0, t[5] - Y0) for t in list(wb['ElmTerm'].iter_rows(values_only=True))[1:] if t[4]}
t325 = terms['Term_TIM208_325']
ax.plot(*head, "s", color="#1F3864", ms=5.5, zorder=8)
ax.plot(*t325, "o", mfc="white", mec="#1F3864", mew=1.2, ms=5, zorder=8)
ax.plot([0], [0], "*", color="#C00000", ms=12, zorder=9)
bb = dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.85)
ax.annotate("Punto de conexión\n(Term_TIM208_302)", (0, 0), (40, -55), fontsize=7.5, color="#C00000", bbox=bb, zorder=10,
            arrowprops=dict(arrowstyle="-", color="#C00000", lw=0.7))
ax.annotate("Salida de TIM208\n(cabecera)", head, (-235, -45), fontsize=7.5, color="#1F3864", bbox=bb, zorder=10,
            arrowprops=dict(arrowstyle="-", color="#1F3864", lw=0.7))
ax.annotate("Term_TIM208_325", t325, (45, 95), fontsize=7.5, color="#1F3864", bbox=bb, zorder=10,
            arrowprops=dict(arrowstyle="-", color="#1F3864", lw=0.7))
sub = [k for k, v in res.items() if v['tipo'] == 'substation'][0]
ax.text(-88, -112, "A", fontsize=13, weight="bold", color="#C55A11", ha="center", zorder=10)
ax.text(-80, -126, "Subestación\nTimbeque II", fontsize=7.5, color="#C55A11", ha="center", va="top", zorder=10, bbox=bb)
ax.text(-56, 103, "B", fontsize=13, weight="bold", color="#7F6000", ha="center", va="center", zorder=10, bbox=dict(boxstyle="circle,pad=0.15", fc="white", ec="none", alpha=0.8))
for k in ('178351757', '178351752'):
    x_, y_ = res[k]['centroide']; ax.text(x_ + 4, y_ - 6, "C", fontsize=13, weight="bold", color="#548235", ha="center", zorder=10)
ax.text(88, -150, "Río Ozama", fontsize=8.5, color="#2E75B6", style="italic", rotation=80, zorder=10)
ax.text(135, 52, "Puentes Juan Pablo Duarte\ny Juan Bosch", fontsize=7, color="#404040", ha="center", bbox=bb, zorder=10)
ax.annotate("", (XL[1] - 22, YL[1] - 12), (XL[1] - 22, YL[1] - 52), arrowprops=dict(arrowstyle="-|>", color="black", lw=1))
ax.text(XL[1] - 22, YL[1] - 66, "N", ha="center", fontsize=9, weight="bold")
ax.set_xlim(*XL); ax.set_ylim(*YL); ax.set_aspect("equal")
ax.set_xlabel("Distancia al este del punto de conexión (m)"); ax.set_ylabel("Distancia al norte del punto de conexión (m)")
ax.grid(color="#F0F0F0", lw=0.5)
for s in ("top", "right"): ax.spines[s].set_visible(False)
leg = [Line2D([], [], color="#1F3864", lw=1.6, label="TIM208: troncal de 465.4 MCM (modelo)"),
       Line2D([], [], color="#1F3864", lw=0.7, label="TIM208: otros tramos (modelo)"),
       Line2D([], [], color="#7030A0", lw=1.0, ls=(0, (5, 2.5)), marker="^", ms=4, label="Línea de transmisión de 138 kV y torres"),
       Patch(fc="#FBE5D6", ec="#C55A11", label="A: recinto de la subestación"),
       Patch(fc="#FFF2CC", ec="#BF8F00", hatch="////", label="B: patio de materiales (estimado)"),
       Patch(fc="#E2EFDA", ec="#A9D08E", label="Áreas verdes; C: distribuidor vial"),
       Patch(fc="#DDEBF7", ec="#9DC3E6", label="Río Ozama")]
ax.legend(handles=leg, loc="upper center", bbox_to_anchor=(0.5, -0.1), fontsize=7.2, frameon=False, ncol=2, columnspacing=1.5, handlelength=2.6)
fig.savefig("fig39_ubicacion.png", bbox_inches="tight", pad_inches=0.06); plt.close(fig)
dep = Polygon(DEP)
tr = [LineString([(row[9] - X0, row[10] - Y0), (row[11] - X0, row[12] - Y0)]) for row in list(wb['ElmLne'].iter_rows(values_only=True))[1:] if '465' in str(row[3])]
out = dict(sitios=res, deposito=dict(vertices=DEP, area_m2=round(dep.area, 1), dist_pcc_m=round(dep.distance(Point(0, 0)), 1),
                                    dist_troncal_m=round(min(l.distance(dep) for l in tr), 1)),
           cabecera_a_pcc_m=round(math.hypot(*head), 1), t325=t325)
json.dump(out, open('sitios.json', 'w'), indent=1)
print(json.dumps({k: v for k, v in out.items() if k != 'sitios'}, indent=0))
for k in ('159306777', '178351754', '178351757', '178351752'):
    print(k, res[k])
