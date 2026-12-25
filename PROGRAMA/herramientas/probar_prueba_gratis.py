# Tráiler automático · CINEMA PRODUCTIONS
# herramientas/probar_prueba_gratis.py — los 3 días de prueba gratis: que duran 3 días y que no se pueden reiniciar.
"""
  python PROGRAMA/herramientas/probar_prueba_gratis.py        (unos 5 s; sin internet, sin tocar tu licencia ni tu prueba)

Todo aparte: una carpeta temporal en vez de la de la licencia, otra clave del registro (se borra al acabar), un reloj de mentira y
un servidor de licencias local que firma con una clave de prueba (nucleo/firma_ed25519.py). Comprueba:
  empezar, cuánto queda y cuándo acaba · borrar una copia, la otra, editarla, traer la de otra computadora o una vieja ·
  atrasar el reloj (antes y después de acabar, y cada día) · adelantarlo por accidente y arreglarlo con internet ·
  comprar durante la prueba · licencia bloqueada, soltada o borrada: sin prueba · el servidor que recuerda el comienzo ·
  una respuesta sin firma o de otro pedido no vale.
"""
import http.server
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import urllib.parse
from pathlib import Path

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "nucleo"))
os.environ["TRAILER_CON_LICENCIA"] = "1"
os.environ["TRAILER_LIBERAR"] = "0"
CARPETA = tempfile.mkdtemp(prefix="trailer_prueba_gratis_")
os.environ["TRAILER_DATOS"] = os.path.join(CARPETA, "datos")

import firma_ed25519   # noqa: E402
import licencia        # noqa: E402
import prueba_gratis as pg   # noqa: E402

DIA, HORA = 86400.0, 3600.0
REG = r"Software\TrailerAutomatico_probar_%d" % os.getpid()
LLAVE = firma_ed25519.nueva_privada()
fallos = []


class Reloj:
    """La hora de la computadora (la mueve la prueba) y la de verdad (la del servidor)."""
    pc = verdad = 1_800_000_000.0

    @classmethod
    def pasa(cls, s):
        cls.pc += s
        cls.verdad += s


class Servidor(http.server.BaseHTTPRequestHandler):
    cuenta_pruebas, sin_firma, viejo, inicios, licencias = False, False, False, {}, {}

    def do_POST(self):
        q = {k: v[0] for k, v in urllib.parse.parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode()).items()}
        a, eq, clave = q.get("accion"), q.get("equipo", ""), q.get("clave", "")
        S, codigo, r, extra, http_ = Servidor, a, {"valida": False, "codigo": a}, {}, 200
        S.ultima = q
        if a == "prueba" and not S.cuenta_pruebas:
            return self.responder(400, {"valida": False, "codigo": "error", "error": "Faltan datos."})
        if a == "prueba":
            extra = {"inicio": S.inicios.setdefault(eq, int(Reloj.verdad))}
        elif a in ("activar", "verificar"):
            estado = S.licencias.get(clave, "invalida")
            if estado != "activa":
                return self.responder(403, {"valida": False, "codigo": estado})
            codigo, r = "activa", {"valida": True, "codigo": "activa", "licencia": {"limite": 2, "usados": 1}}
        elif a == "desactivar":
            return self.responder(200, {"valida": False, "codigo": "desactivada"})
        t = json.dumps(dict({"v": 1, "codigo": codigo, "clave": clave, "equipo": eq, "ts": int(Reloj.verdad),
                             "nonce": "0" * 32 if S.viejo else q.get("nonce")}, **extra))
        if not S.sin_firma:
            import base64
            r.update(token=t, firma=base64.b64encode(firma_ed25519.firmar(LLAVE, t.encode())).decode())
        self.responder(http_, r)

    def responder(self, codigo, r):
        datos = json.dumps(r).encode()
        self.send_response(codigo)
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def log_message(self, *a):
        pass


def registro(poner=None, borrar=False):
    import winreg
    if borrar:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, REG)
        except OSError:
            pass
    elif poner is not None:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG) as k:
            winreg.SetValueEx(k, "estado", 0, winreg.REG_SZ, poner)
    else:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG) as k:
                return winreg.QueryValueEx(k, "estado")[0]
        except OSError:
            return ""


def dat():
    return os.path.join(licencia._carpeta(), "prueba.dat")


def limpio():
    """Computadora recién comprada: sin prueba, sin licencia, con la hora bien."""
    registro(borrar=True)
    shutil.rmtree(licencia._carpeta(), ignore_errors=True)
    Reloj.pc = Reloj.verdad = 1_800_000_000.0
    S = Servidor
    S.cuenta_pruebas, S.sin_firma, S.viejo, S.inicios, S.licencias = False, False, False, {}, {}
    licencia.LIC_API = URL
    pg._CACHE["t"] = None


def que():
    pg._CACHE["t"] = None
    return pg.estado()["codigo"]


def quedan(dias, por=0.02):
    pg._CACHE["t"] = None
    e = pg.estado()
    return e["codigo"] == "prueba" and abs(e["queda"] / DIA - dias) < por


def horas_de_uso(cada_h, atras_h, dias=14, paso_h=0.5):
    """Las horas que se puede trabajar en `dias` de verdad si cada `cada_h` horas se atrasa el reloj `atras_h`."""
    limpio()
    licencia.LIC_API = "http://127.0.0.1:9/x"          # sin internet: lo peor
    pg.empezar()
    uso = desde = 0.0
    for _ in range(int(dias * 24 / paso_h)):
        pg._CACHE["t"] = None
        uso += paso_h if licencia.vigente() else 0.0
        Reloj.pasa(paso_h * HORA)
        desde += paso_h
        if desde >= cada_h:
            pg._CACHE["t"] = None
            licencia.vigente()
            Reloj.pc -= atras_h * HORA
            desde = 0.0
    return uso


def ver(nombre, bien, detalle=""):
    print("  %s %s%s" % ("ok  " if bien else "MAL ", nombre, "" if bien else "   <- %s" % (detalle,)))
    if not bien:
        fallos.append(nombre)


CLAVE = "TA-ABCD-EFGH-JKLM-NPQR"


def aparte():
    """Carpeta, registro, reloj y servidor de mentira (también para la ventana: capturas_web/guion_licencia.py, CAP_FLUJO=1)."""
    global URL
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Servidor)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    URL = "http://127.0.0.1:%d/licencia.php" % srv.server_address[1]
    licencia.LIC_PUBLICA = firma_ed25519.publica(LLAVE).hex()
    licencia._carpeta = lambda: os.path.join(CARPETA, "licencia")
    licencia.TIMEOUT_S = 4
    pg._REGISTRO = REG
    time_ = type("T", (), {"time": staticmethod(lambda: Reloj.pc), "sleep": staticmethod(time.sleep)})
    pg.time = licencia.time = time_
    limpio()
    return srv


def recoger():
    registro(borrar=True)
    shutil.rmtree(CARPETA, ignore_errors=True)


def main():
    srv = aparte()
    EQ = licencia.id_equipo()

    print("Empezar y acabar")
    limpio()
    ver("sin empezar no se puede armar", not licencia.vigente() and pg.disponible())
    r = licencia.comprobar()
    ver("al abrir pide empezar (sin licencia)", (r.ok, r.codigo) == (False, "sin_licencia"), r)
    ver("empieza", pg.empezar() and licencia.vigente() and not pg.disponible())
    v = pg.para_ver()
    ver("dice 3 días", (v["n"], v["que"]) == (3, "días"), v)
    r = licencia.comprobar()
    ver("con el servidor de hoy (sin contar pruebas) sigue", (r.ok, r.codigo) == (True, "prueba"), r)
    ver("no manda nombre ni nada de la persona", set(Servidor.ultima) == {"accion", "equipo", "version", "nonce"}, Servidor.ultima)
    Reloj.pasa(1.5 * DIA)
    ver("a día y medio dice 2 días", (pg.para_ver()["n"], pg.para_ver()["que"]) == (2, "días"), pg.para_ver())
    Reloj.pasa(1.0 * DIA)
    ver("en el último medio día dice 12 horas", (pg.para_ver()["n"], pg.para_ver()["que"]) == (12, "horas"), pg.para_ver())
    ver("y se puede armar", licencia.vigente())
    Reloj.pasa(0.5 * DIA + 60)
    ver("a los 3 días se acaba", que() == "terminada" and not licencia.vigente())
    try:
        licencia.exigir()
        ver("el motor no arma", False)
    except licencia.ErrorLicencia as e:
        ver("el motor no arma y lo dice", "terminó" in str(e), e)
    ver("no se puede volver a empezar", not pg.empezar() and not pg.disponible())

    print("Reiniciarla")
    limpio()
    pg.empezar()
    vieja_f, vieja_r = Path(dat()).read_text(encoding="utf-8"), registro()
    Reloj.pasa(2 * DIA)
    que()
    os.remove(dat())
    ver("borrar el archivo (o reinstalar): sigue la cuenta y se repone", quedan(1) and os.path.exists(dat()), pg.estado())
    registro(borrar=True)
    ver("borrar la otra copia: sigue la cuenta y se repone", quedan(1) and bool(registro()), pg.estado())
    with open(dat(), "w", encoding="utf-8") as f:
        f.write(vieja_f)
    registro(poner=vieja_r)
    ver("devolver las dos copias del primer día no da días", quedan(1), pg.estado())
    c = json.loads(Path(dat()).read_text(encoding="utf-8"))
    c["datos"]["usado"] = 0
    with open(dat(), "w", encoding="utf-8") as f:
        json.dump(c, f)
    registro(borrar=True)
    ver("editarla la acaba", que() == "terminada")

    print("El reloj")
    for cada, atras in ((22, 22), (24, 48), (3, 2), (1.5, 0.9), (1, 0.5)):
        h = horas_de_uso(cada, atras)
        ver("cada %g h se atrasa %g h: en 14 días da %.0f h de uso (tope 72)" % (cada, atras, h), h <= 72.5, h)
    ver("sin tocarlo da las 72 h enteras", 71.5 <= horas_de_uso(10 ** 6, 0) <= 72.5)
    limpio()
    pg.empezar()
    Reloj.pasa(3.2 * DIA)
    que()
    Reloj.pc -= 3 * DIA
    ver("acabada, atrasarlo no la revive", que() == "terminada")
    limpio()
    licencia.LIC_API = "http://127.0.0.1:9/x"          # sin internet
    pg.empezar()
    Reloj.pasa(1 * DIA)
    que()
    Reloj.pc -= 5 * DIA
    ver("atrasado y sin internet: en pausa", que() == "reloj" and not licencia.vigente())
    r = licencia.comprobar()
    ver("  y lo dice", (r.ok, r.codigo) == (False, "prueba_reloj"), r)
    licencia.LIC_API = URL
    r = licencia.comprobar()
    ver("con internet sigue, con lo ya usado", r.ok and 1.9 < pg.estado()["queda"] / DIA < 2.1, (r, pg.estado()))
    limpio()
    pg.empezar()
    licencia.comprobar()
    Reloj.pasa(0.5 * DIA)
    Reloj.pc += 400 * DIA                              # la pila de la placa: un año de más
    ver("adelantado por accidente se da por acabada…", que() == "terminada")
    Reloj.pc -= 400 * DIA
    licencia.comprobar()
    ver("…y con internet vuelve lo que quedaba", 2.4 < pg.estado()["queda"] / DIA < 2.6, pg.estado())

    print("Con licencia")
    limpio()
    pg.empezar()
    Reloj.pasa(1 * DIA)
    Servidor.licencias[CLAVE] = "activa"
    r = licencia.activar(CLAVE)
    ver("comprar durante la prueba activa la clave", r.ok and licencia.vigente(), r)
    # (25-dic) con el reloj adelantado un rato por accidente y luego corregido, quien pagó no se queda fuera
    Reloj.pc += 40 * DIA
    licencia._anotar_visto(licencia.local())
    Reloj.pc -= 40 * DIA
    ver("adelantado y corregido, sin internet la licencia espera…", not licencia.vigente())
    ver("…y en cuanto el servidor contesta, vuelve", licencia.comprobar().ok and licencia.vigente(), licencia.local())
    Reloj.pc -= 3 * DIA
    ver("atrasarlo sin internet sigue sin valer", not licencia.vigente())
    Reloj.pc += 3 * DIA
    Servidor.licencias[CLAVE] = "bloqueada"
    r = licencia.comprobar()
    ver("reembolsada: ni licencia ni prueba", r.codigo == "bloqueada" and not licencia.vigente(), r)
    os.remove(licencia._archivo())
    ver("borrar la licencia bloqueada no da prueba", not licencia.vigente() and not pg.disponible() and not pg.empezar())
    limpio()
    Servidor.licencias[CLAVE] = "activa"
    licencia.activar(CLAVE)
    licencia.desactivar()
    ver("soltar la licencia no da prueba", not licencia.vigente() and not pg.disponible())
    ver("  ni comparando con el servidor", not licencia.comprobar().ok and que() == "terminada")

    print("El servidor")
    limpio()
    Servidor.cuenta_pruebas = True
    pg.empezar()
    licencia.comprobar()
    Reloj.pasa(2.5 * DIA)
    registro(borrar=True)
    shutil.rmtree(licencia._carpeta())                 # se borran las dos marcas y se empieza otra vez
    pg._CACHE["t"] = None
    pg.empezar()
    licencia.comprobar()
    ver("cuando el servidor cuente, borrar las dos marcas tampoco la reinicia", 0.4 < pg.estado()["queda"] / DIA < 0.6, pg.estado())
    limpio()
    pg.empezar()
    Reloj.pasa(1 * DIA)
    que()
    Reloj.pc -= 5 * DIA
    for nombre, attr in (("sin firma", "sin_firma"), ("de otro pedido", "viejo")):
        setattr(Servidor, attr, True)
        ver("una respuesta %s no vale" % nombre, not licencia.comprobar().ok)
        setattr(Servidor, attr, False)

    print("Otra computadora")
    limpio()
    pg.empezar()
    Reloj.pasa(1 * DIA)
    que()
    registro(borrar=True)
    licencia._CACHE["equipo"] = "AAAA-BBBB-CCCC-DDDD"   # la misma carpeta, en un disco externo, conectada a otra
    pg._CACHE["t"] = None
    ver("la carpeta en otra computadora: allí tiene su prueba", pg.disponible() and pg.empezar())
    licencia._CACHE["equipo"] = EQ
    registro(borrar=True)
    srv.shutdown()


if __name__ == "__main__":
    try:
        main()
    finally:
        recoger()
    print("\nTODO BIEN" if not fallos else "\nMAL: %d\n  - %s" % (len(fallos), "\n  - ".join(fallos)))
    sys.exit(1 if fallos else 0)
