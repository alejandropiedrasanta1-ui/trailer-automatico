# -*- coding: utf-8 -*-
"""probar_traductor.py - Los textos de los QML en inglés y sin DaVinci (i18n.instalar), y que el programa no se quede
parado al abrir en Mac (25-dic).

  python PROGRAMA/herramientas/probar_traductor.py            todo (en Windows, unos 10 s)
  python PROGRAMA/herramientas/probar_traductor.py --antes    además, con el traductor de antes (solo el de Python): en Mac se tiene
                                                              que quedar parado; si no, la prueba no está viendo el fallo

Cada caso va en un proceso aparte, con la caché de los QML vacía (la primera vez que alguien abre el programa) y tope de
tiempo: comprueba que cada texto del diccionario sale traducido, que lo que lleva números también, y que al leer todos los
QML nadie llama a Python desde un hilo que no sea el de la ventana."""
import os
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
PROGRAMA = os.path.dirname(AQUI)
TOPE_S = 90
CASOS = (("en", "studio"), ("en", "propio"), ("es", "propio"), ("es", "studio"))


def dentro(antes):
    """Un caso, en su proceso: devuelve lo que está mal."""
    import threading
    sys.path[:0] = [os.path.join(PROGRAMA, "nucleo"), os.path.join(PROGRAMA, "interfaz")]
    from PySide6.QtCore import QCoreApplication, QTranslator, QUrl
    from PySide6.QtQml import QQmlComponent
    from PySide6.QtQuickWidgets import QQuickWidget
    from PySide6.QtWidgets import QApplication
    import barra_qml
    import i18n
    app = QApplication([])
    if antes:                                        # como hasta el 25-dic: solo el de Python
        i18n._qm = lambda _pares: b""
    hilos, mal, pedidos = set(), [], []
    de_verdad, mio = i18n.traducir, threading.get_ident()

    def traducir(texto):
        hilos.add(threading.get_ident())
        pedidos.append(texto)
        return de_verdad(texto)
    i18n.instalar(app)
    i18n.traducir = traducir
    for x in (*i18n.EN, *i18n.SIN_DAVINCI, "DaVinci: 12 tomas", "3 de 5 videos salieron", "Un texto que no está"):
        if QCoreApplication.translate("Ajustes", x) != de_verdad(x):
            mal.append("«%s» sale «%s» y no «%s»" % (x, QCoreApplication.translate("Ajustes", x), de_verdad(x)))
    pedidos.clear()
    for x in i18n._DE_QT:
        QCoreApplication.translate("QIODevice", x)
    if pedidos and not antes:
        mal.append("lo que pide Qt por dentro llega a Python: %s" % pedidos)
    motor = barra_qml.motor_qml()
    pedidos.clear()
    pieza = QQuickWidget(motor, None)
    pieza.setSource(QUrl.fromLocalFile(os.path.join(barra_qml.CARPETA, "BarraInicio.qml")))
    n = 0
    for d, _ds, fs in os.walk(barra_qml.CARPETA):
        for f in sorted(fs):
            if f.endswith(".qml"):
                QQmlComponent(motor, QUrl.fromLocalFile(os.path.join(d, f)))
                n += 1
    if hilos - {mio}:
        mal.append("se tradujo con Python desde otro hilo: ahí se puede quedar parado")
    if n < 100:
        mal.append("solo vi %d QML" % n)
    print("%d QML leídos, %d textos con Python, traductores: %s" % (n, len(pedidos), len(app.findChildren(QTranslator))))
    return mal


def caso(idioma, editor, antes=False):
    with tempfile.TemporaryDirectory(prefix="traductor_", ignore_cleanup_errors=True) as cache:
        env = dict(os.environ, TRAILER_IDIOMA=idioma, TRAILER_EDITOR=editor, TRAILER_LIBERAR="0", QT_QPA_PLATFORM="offscreen",
                   QT_QUICK_BACKEND="software", QML_DISK_CACHE_PATH=cache, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        env.pop("QML_DISABLE_DISK_CACHE", None)
        try:
            r = subprocess.run([sys.executable, os.path.abspath(__file__), "--dentro"] + ["--antes"] * antes, env=env, text=True,
                               capture_output=True, encoding="utf-8", errors="replace", timeout=TOPE_S)
        except subprocess.TimeoutExpired:
            return None, "PARADO: %d s sin acabar" % TOPE_S
        return r.returncode == 0, (r.stdout + ("" if r.returncode == 0 else r.stderr[-1500:])).strip()


def main():
    from concurrent.futures import ThreadPoolExecutor
    casos = [(i, e, False) for i, e in CASOS] + ([("en", "studio", True)] if "--antes" in sys.argv else [])
    bien = True
    with ThreadPoolExecutor(len(casos)) as cola:
        for (i, e, antes), (ok, dicho) in zip(casos, cola.map(lambda c: caso(*c), casos)):
            if antes:
                print("--  con el traductor de antes: %s" % ("se queda PARADO (es el fallo)" if ok is None else "no se para aquí"))
                continue
            bien = bien and bool(ok)
            print("%s  %s · %s: %s" % ("OK" if ok else "MAL", i, e, dicho))
    print("Todo bien." if bien else "HAY FALLOS")
    return 0 if bien else 1


if __name__ == "__main__":
    if "--dentro" in sys.argv:
        fallos = dentro("--antes" in sys.argv)
        for linea in fallos[:12]:
            print("  - " + linea)
        sys.exit(1 if fallos else 0)
    sys.exit(main())
