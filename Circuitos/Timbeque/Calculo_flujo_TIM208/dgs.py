# Lector de archivos DGS (ASCII) de PowerFactory
import re, collections

def parse(path):
    tables = collections.OrderedDict()
    cur = None
    with open(path, encoding='utf-8-sig') as fh:
        for line in fh:
            line = line.rstrip('\n').rstrip('\r')
            if line.startswith('$$'):
                parts = line[2:].split(';')
                cls = parts[0]
                cols = [re.sub(r'\(.*\)$', '', c) for c in parts[1:]]
                cur = (cls, cols)
                tables.setdefault(cls, [])
                continue
            if not line.strip() or line.startswith('*'):
                continue
            if cur is None:
                continue
            cls, cols = cur
            vals = line.strip().split(';')
            row = {}
            for c, v in zip(cols, vals):
                row[c] = v
            tables[cls].append(row)
    return tables

def num(v, d=None):
    try:
        return float(v)
    except Exception:
        return d
