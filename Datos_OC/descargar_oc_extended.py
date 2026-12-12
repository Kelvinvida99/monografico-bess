# Descarga datos del servicio ServiceExtended del Organismo Coordinador (OC).
# El usuario y la clave se piden al ejecutar y no se guardan en ningun archivo.
#
#   python descargar_oc_extended.py                 -> maestras de entidades y registros horarios de Edeeste
#   python descargar_oc_extended.py --punto CODIGO  -> medidas comerciales (medidor principal) de un punto
#
# Opciones: --desde 2025-10  --hasta 2026-10  --agente 19
import argparse, getpass, html, json, os, re, sys, time
import requests

BASE = 'https://apps.oc.org.do/wsoc/serviceextended.asmx/'
AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(AQUI, 'ServiceExtended')


def meses(desde, hasta):
    a, m = map(int, desde.split('-')); a2, m2 = map(int, hasta.split('-'))
    while (a, m) <= (a2, m2):
        yield a, m
        m += 1
        if m == 13: a, m = a + 1, 1


def llamar(sesion, metodo, cred, **params):
    datos = dict(params); datos.update(cred)
    for intento in range(3):
        try:
            r = sesion.post(BASE + metodo, data=datos, timeout=180)
            if r.status_code == 200:
                return r.text
            aviso = 'HTTP %s: %s' % (r.status_code, r.text[:200].replace('\n', ' '))
        except requests.RequestException as e:
            aviso = str(e)
        time.sleep(3)
    print('   no se pudo obtener', metodo, params, '->', aviso)
    return None


def a_json(texto):
    """El servicio devuelve el JSON dentro de una etiqueta XML <string>."""
    if texto is None: return None
    m = re.search(r'<string[^>]*>(.*)</string>', texto, re.S)
    cuerpo = html.unescape(m.group(1)) if m else texto
    try:
        return json.loads(cuerpo)
    except ValueError:
        return None


def guardar(nombre, texto):
    os.makedirs(SALIDA, exist_ok=True)
    datos = a_json(texto)
    ruta = os.path.join(SALIDA, nombre + ('.json' if datos is not None else '.txt'))
    with open(ruta, 'w', encoding='utf-8') as f:
        if datos is not None: json.dump(datos, f, ensure_ascii=False)
        else: f.write(texto or '')
    return datos, ruta


def contar(datos):
    if isinstance(datos, list): return len(datos)
    if isinstance(datos, dict):
        return sum(len(v) for v in datos.values() if isinstance(v, list)) or len(datos)
    return 0


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--desde', default='2025-10'); p.add_argument('--hasta', default='2026-10')
    p.add_argument('--agente', type=int, default=19, help='IDAgente (Edeeste = 19)')
    p.add_argument('--punto', help='codigo del punto de medida comercial')
    a = p.parse_args()
    cred = dict(Usuario=input('Usuario del OC: ').strip(), Clave=getpass.getpass('Clave del OC (no se muestra): '))
    s = requests.Session(); s.headers['User-Agent'] = 'descarga-oc-extended/1.0'

    if a.punto:
        for ano, mes in meses(a.desde, a.hasta):
            t = llamar(s, 'GetMedidasComercialesMedidorPrincipalJSon', cred, Ano=ano, Mes=mes, Punto=a.punto)
            d, ruta = guardar('medidas_%s_%d-%02d' % (re.sub(r'\W+', '_', a.punto), ano, mes), t)
            print('medidas', a.punto, ano, mes, '->', contar(d), 'registros')
        return

    t = llamar(s, 'GetMaestrasEntidadesJSon', cred)
    d, ruta = guardar('maestras_entidades', t)
    print('Maestras de entidades ->', contar(d), 'registros en', ruta)
    if d is None:
        print('La respuesta no es JSON; revise', ruta, '(puede ser un mensaje de credenciales no validas).')
        return
    # coincidencias con Timbeque, para identificar el punto de medida
    texto = json.dumps(d, ensure_ascii=False)
    halladas = sorted(set(re.findall(r'\{[^{}]*TIM[^{}]*\}', texto, re.I)))
    with open(os.path.join(SALIDA, 'coincidencias_TIM.txt'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(halladas))
    print('Entidades que contienen "TIM":', len(halladas), '(ver coincidencias_TIM.txt)')

    t = llamar(s, 'GetAgentesJSon', cred); d, _ = guardar('agentes', t); print('Agentes ->', contar(d))
    for metodo in ('GetTEERegistrosHorarioskWhJSon', 'GetTEERegistrosHorariosValorizadosJSon',
                   'GetTEERegistrosContratadoskWhJSon', 'GetTEERegistrosFisicoskWhJSon'):
        for ano, mes in meses(a.desde, a.hasta):
            t = llamar(s, metodo, cred, Ano=ano, Mes=mes, IDAgente=a.agente)
            d, _ = guardar('%s_%d-%02d' % (metodo.replace('Get', '').replace('JSon', ''), ano, mes), t)
            print(metodo, ano, mes, '->', contar(d), 'registros')
    print('Listo. Archivos en', SALIDA)


if __name__ == '__main__':
    sys.exit(main())
