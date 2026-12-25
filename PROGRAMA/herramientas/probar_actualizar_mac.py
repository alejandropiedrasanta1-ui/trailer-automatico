"""«Instalar ahora» e «instalar al cerrar» en Mac, sin una Mac: se simulan el servicio, el .dmg y el instalador.
(25-dic: sin el servicio de root el .dmg ya está en la carpeta donde se copiaba, «are the same file»: el programa se cerraba,
no instalaba nada y no volvía a abrirse) Uso: python PROGRAMA/herramientas/probar_actualizar_mac.py"""
import json
import os
import shutil
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "nucleo"))
CASA = tempfile.mkdtemp(prefix="probar_mac_")
os.environ["TRAILER_DATOS"] = os.path.join(CASA, "datos")
import rutas                                            # noqa: E402, F401  (pone el código en sys.path)
import actualizar_fondo as fondo                        # noqa: E402

NUEVA = b"disco nuevo" * 5000
MAL = []


class Mundo:
    """Una Mac de mentira: qué se instaló, qué se abrió y qué se bajó."""

    def __init__(self, root=False, internet=True, falla=None):
        self.puesto, self.abierto, self.bajado = [], [], 0
        self.user = os.path.join(CASA, "datos", "actualizacion")
        self.raiz = os.path.join(CASA, "raiz")
        for d in (self.user, self.raiz):
            shutil.rmtree(d, ignore_errors=True)
            os.makedirs(d)
        self.carpeta = self.raiz if root else self.user
        bien = os.path.join(CASA, "bien.dmg")
        with open(bien, "wb") as f:
            f.write(NUEVA)
        sha = fondo.act.sha256_de(bien)
        ficha = {"url": "https://ejemplo/Trailer-9.9.9.dmg", "nombre": "Trailer-9.9.9.dmg", "sha256": sha, "tam": len(NUEVA)}

        def comprobar(*a, **k):
            return {"estado": "nueva", "version": "9.9.9", "archivo": ficha} if internet else {"estado": "error", "mensaje": "sin internet"}

        def descargar(archivo, carpeta=None, *a, **k):
            self.bajado += 1
            p = os.path.join(carpeta or self.user, "Trailer-9.9.9.dmg")
            with open(p, "wb") as f:
                f.write(NUEVA)
            return p

        def instalar(dmg, reabrir=False):
            if falla:
                raise falla
            with open(dmg, "rb") as f:
                self.puesto.append(f.read() == NUEVA)
            if reabrir:
                self.abierto.append("nueva")
            return True

        fondo.act.comprobar, fondo.act.descargar = comprobar, descargar
        fondo.act.nombre_de = lambda a: a["nombre"]
        fondo._instalar_mac = instalar
        fondo._es_root = lambda: root
        fondo.servicio_root_mac = lambda: False
        fondo.app_de_paso = lambda *a: False
        fondo.app_instalada = lambda: "/Applications/TrailerAutomatico.app"
        fondo.carpeta_estado = lambda: self.carpeta
        fondo._esperar_cierre = lambda *a, **k: True
        fondo._como_usuario = lambda orden: self.abierto.append("la de antes") if "open" in orden[0] else None
        fondo._log = lambda *a: None
        fondo._estado = dict

    def corre(self, dmg, reabrir=True):
        fondo._tomar_pedidos = lambda: [{"pid": 0, "dmg": dmg, "reabrir": reabrir}]
        try:
            fondo._correr_mac()
            return None
        except Exception as ex:
            return ex


def caso(nombre, bien, detalle=""):
    print("%s  %s%s" % ("BIEN" if bien else "MAL ", nombre, "" if bien else "  -> " + str(detalle)))
    if not bien:
        MAL.append(nombre)


def disco(carpeta, datos=NUEVA):
    p = os.path.join(carpeta, "Trailer-9.9.9.dmg")
    with open(p, "wb") as f:
        f.write(datos)
    return p


def main():
    m = Mundo()                                         # lo normal: app arrastrada, sin servicio de root
    ex = m.corre(disco(m.user))
    caso("el .dmg ya está en su carpeta: instala y abre la nueva, sin bajar otra vez",
         ex is None and m.puesto == [True] and m.abierto == ["nueva"] and m.bajado == 0, (ex, vars(m)))

    m = Mundo()
    ex = m.corre(disco(m.user), reabrir=False)
    caso("al cerrar el programa: instala y no abre nada", ex is None and m.puesto == [True] and m.abierto == [], (ex, vars(m)))

    m = Mundo(root=True)
    ex = m.corre(disco(m.user))
    caso("con el servicio de root: lo copia a la carpeta de root, lo comprueba y lo instala",
         ex is None and m.puesto == [True] and os.path.isfile(os.path.join(m.raiz, "Trailer-9.9.9.dmg")) and m.bajado == 0, (ex, vars(m)))

    m = Mundo()
    ex = m.corre(disco(m.user, b"a medias"))
    caso("el .dmg quedó a medias: lo baja entero y lo instala", ex is None and m.puesto == [True] and m.bajado == 1, (ex, vars(m)))

    m = Mundo()
    ex = m.corre(os.path.join(m.user, "no existe.dmg"))
    caso("el .dmg ya no está: lo baja y lo instala", ex is None and m.puesto == [True] and m.bajado == 1, (ex, vars(m)))

    m = Mundo(internet=False)
    ex = m.corre(disco(m.user))
    caso("sin internet para comprobarlo: no instala y vuelve a abrir el de antes",
         ex is None and m.puesto == [] and m.abierto == ["la de antes"], (ex, vars(m)))

    m = Mundo(falla=RuntimeError("no se pudo abrir el .dmg"))
    ex = m.corre(disco(m.user))
    caso("falla al instalar: lo dice y vuelve a abrir el de antes", isinstance(ex, RuntimeError) and m.abierto == ["la de antes"], (ex, vars(m)))

    m = Mundo(falla=RuntimeError("no se pudo abrir el .dmg"))
    ex = m.corre(disco(m.user), reabrir=False)
    caso("falla al instalar tras cerrarlo la persona: no abre nada", isinstance(ex, RuntimeError) and m.abierto == [], (ex, vars(m)))

    if hasattr(os, "symlink"):
        m = Mundo(root=True)
        real = disco(m.user)
        enlace = os.path.join(m.user, "enlace.dmg")
        try:
            os.symlink(real, enlace)
        except OSError:
            enlace = None                               # Windows sin permiso para enlaces
        if enlace:
            ex = m.corre(enlace)
            caso("un enlace en vez del .dmg: de root no se fía, lo baja él", ex is None and m.bajado == 1 and m.puesto == [True], (ex, vars(m)))
    print("TODO BIEN" if not MAL else "MAL: " + json.dumps(MAL, ensure_ascii=False))
    return 1 if MAL else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        shutil.rmtree(CASA, ignore_errors=True)
