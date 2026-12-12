# Modelo de red radial trifasica desbalanceada a partir del DGS de PowerFactory
import sys, collections, math, cmath
import numpy as np
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dgs import parse, num

DGS = r"C:\Users\Curso\OneDrive - Ministerio de Energia y Minas\Escritorio\Monografico_v2\Circuitos\Timbeque\TIM208_an.dgs"
A = cmath.exp(2j * math.pi / 3)

class Red:
    def __init__(self, path=DGS, z1phase='seq'):
        T = parse(path); self.T = T
        by = {}
        for cls, rows in T.items():
            for r in rows: by[r['FID']] = (cls, r)
        self.by = by
        sw = {r['fold_id']: r['on_off'] for r in T['StaSwitch']}
        self.terms = {r['FID']: r for r in T['ElmTerm']}
        self.tname = {k: v['loc_name'] for k, v in self.terms.items()}
        self.unom = 12.47
        self.vln = self.unom / math.sqrt(3)
        conn = collections.defaultdict(dict)
        for c in T['StaCubic']:
            ph = [int(c['it2p1']), int(c['it2p2']), int(c['it2p3'])]
            conn[c['obj_id']][int(c['obj_bus'])] = dict(term=c['fold_id'], ph=ph, on=sw.get(c['FID'], '1') == '1')
        typ = {r['FID']: r for r in T['TypLne']}
        ltyp = {r['FID']: r for r in T['TypLod']}
        self.lines = []
        for l in T['ElmLne']:
            t = typ[l['typ_id']]; n = int(t['nlnph']); d = num(l['dline'])
            c0, c1 = conn[l['FID']][0], conn[l['FID']][1]
            ph0 = c0['ph'][:n]; ph1 = c1['ph'][:n]
            assert ph0 == ph1, (l['loc_name'], ph0, ph1)
            Z1 = complex(num(t['rline']), num(t['xline'])); Z0 = complex(num(t['rline0']), num(t['xline0']))
            Zs = (2 * Z1 + Z0) / 3; Zm = (Z0 - Z1) / 3
            if n == 1 and z1phase == 'z1': Zs = Z1
            Z = np.full((n, n), Zm, dtype=complex); np.fill_diagonal(Z, Zs)
            self.lines.append(dict(name=l['loc_name'], fid=l['FID'], t0=c0['term'], t1=c1['term'], ph=ph0, n=n,
                                   Z=Z * d, len=d, typ=t['loc_name'], Inom=num(t['sline']) * 1000.0,
                                   on=c0['on'] and c1['on'], nlnum=int(l['nlnum'])))
        self.loads = []
        for l in T['ElmLod']:
            c = conn[l['FID']][0]
            tn = ltyp[l['typ_id']]
            nph = 1 if tn['loc_name'].startswith('1') else (2 if tn['loc_name'].startswith('2') else 3)
            self.loads.append(dict(name=l['loc_name'], term=c['term'], ph=c['ph'][:nph], nph=nph,
                                   P=num(l['plini']), Q=num(l['qlini']), on=c['on'] and l['outserv'] != '1'))
        x = T['ElmXnet'][0]
        self.head = conn[x['FID']][0]['term']
        fd = T['ElmFeeder'][0]
        fc = [c for c in T['StaCubic'] if c['FID'] == fd['obj_id']][0]
        self.feeder_line = by[fc['obj_id']][1]['loc_name']
        self.feeder_term = fc['fold_id']
        self._tree()

    def _tree(self):
        adj = collections.defaultdict(list)
        for i, l in enumerate(self.lines):
            if l['on']:
                adj[l['t0']].append((l['t1'], i)); adj[l['t1']].append((l['t0'], i))
        self.order = [self.head]; self.parent = {self.head: None}; self.dist = {self.head: 0.0}
        self.nodeph = {self.head: [0, 1, 2]}
        q = collections.deque([self.head])
        while q:
            u = q.popleft()
            for v, i in adj[u]:
                if v in self.parent: continue
                self.parent[v] = (u, i); self.dist[v] = self.dist[u] + self.lines[i]['len']
                self.nodeph[v] = self.lines[i]['ph']
                self.order.append(v); q.append(v)
        self.energized = set(self.order)
        self.children = collections.defaultdict(list)
        for v, pi in self.parent.items():
            if pi: self.children[pi[0]].append((v, pi[1]))

    def solve(self, scale=1.0, Vhead=None, Zsrc=None, Vsrc=None, Sinj=(0j, 0j, 0j), tol=1e-9, itmax=200):
        """Barrido iterativo (backward/forward) por fase.
        Vhead: tensiones fase-tierra de la barra de cabecera (kV) si es barra fija.
        Zsrc, Vsrc: si se dan, fuente ideal Vsrc detrás de impedancia Zsrc (ohm por fase) aguas arriba de la cabecera.
        Sinj: potencia inyectada por fase en la barra de cabecera (MVA) (BESS)."""
        if Vhead is None:
            Vhead = np.array([self.vln, self.vln * A ** 2, self.vln * A], dtype=complex)
        V = {n: Vhead.copy() for n in self.order}
        Sl = collections.defaultdict(lambda: np.zeros(3, dtype=complex))
        for ld in self.loads:
            if not ld['on'] or ld['term'] not in self.energized: continue
            s = complex(ld['P'], ld['Q']) * scale / ld['nph']
            for p in ld['ph']: Sl[ld['term']][p] += s
        self.Sl = Sl
        for it in range(itmax):
            # backward: corrientes (kA) por nodo, MVA/kV = kA
            Inode = {n: np.conj(Sl[n] / V[n]) if n in Sl else np.zeros(3, dtype=complex) for n in self.order}
            Ibr = {}
            Isub = {}
            for n in reversed(self.order):
                tot = Inode[n].copy()
                for c, i in self.children[n]: tot += Isub[c]
                Isub[n] = tot
            # forward
            Vold = V
            V = {}
            Ih = Isub[self.head].copy()
            if Zsrc is not None:
                Iinj = np.conj(np.array(Sinj) / Vold[self.head])
                V[self.head] = Vsrc - Zsrc * (Ih - Iinj)
            else:
                V[self.head] = Vhead.copy()
            for n in self.order[1:]:
                u, i = self.parent[n]; l = self.lines[i]; ph = l['ph']
                Vn = V[u].copy()
                Vn_ph = V[u][ph] - l['Z'] @ Isub[n][ph]
                Vn = np.full(3, np.nan + 0j); Vn[ph] = Vn_ph
                # fases no presentes: se arrastran para cálculo pero no se reportan
                for p in range(3):
                    if p not in ph: Vn[p] = V[u][p]
                V[n] = Vn
            err = max(np.max(np.abs(V[n] - Vold[n])) for n in self.order)
            if err < tol: break
        self.it = it + 1; self.err = err
        self.V = V; self.Isub = Isub
        # corrientes por línea (kA) en fases propias
        res_l = []
        for n in self.order[1:]:
            u, i = self.parent[n]; l = self.lines[i]
            I = Isub[n][l['ph']]
            Sin = V[u][l['ph']] * np.conj(I); Sout = V[n][l['ph']] * np.conj(I)
            res_l.append(dict(i=i, I=np.abs(I) * 1000, loss=np.sum(Sin - Sout), Sin=np.sum(Sin)))
        self.res_l = res_l
        Ih = Isub[self.head]
        Sh_ph = V[self.head] * np.conj(Ih)
        self.Shead_ph = Sh_ph
        self.Shead = np.sum(Sh_ph)
        self.Ihead = np.abs(Ih) * 1000
        self.Sload = sum(np.sum(Sl[n] * 1) for n in Sl)
        self.loss = sum(r['loss'] for r in res_l)
        return self

    def bus_table(self):
        out = []
        for n in sorted(self.order, key=lambda k: self.tname[k]):
            ph = self.nodeph[n]
            for p in ph:
                v = self.V[n][p]
                out.append(dict(bus=self.tname[n], fase='ABC'[p], kVln=abs(v), pu=abs(v) / self.vln,
                                kVll_eq=abs(v) * math.sqrt(3), ang=math.degrees(cmath.phase(v)), dist=self.dist[n]))
        return out
