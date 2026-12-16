# -*- coding: utf-8 -*-
"""aviso_celular.py - (7-dic, la persona eligió «aviso al celular: cuando termina o falla un armado te llega una
notificación al teléfono; hoy solo suena en la PC») Avisos al celular con ntfy (https://ntfy.sh, libre y sin cuenta):
la persona instala la app «ntfy» (Android / iPhone) y se suscribe a SU código («trailer-xxxxxxxxxxxx», al azar, uno por
equipo, en el estado: «celular_tema»). El programa publica con un POST (JSON) a ntfy.sh, en su hilo: nunca frena la
ventana ni el armado. Encendido/apagado en Ajustes («aviso_celular», apagado de fábrica). Otro servidor ntfy propio:
estado «celular_servidor» o TRAILER_NTFY.

Solo viaja lo que dice el aviso (nombre del evento, cuántos videos o el error); quien no sepa el código no lo ve."""
import json
import os
import secrets
import threading
import urllib.request

import rutas

SERVIDOR = "https://ntfy.sh"
_LETRAS = "abcdefghijkmnpqrstuvwxyz23456789"      # sin l, o, 0 ni 1: se dicta y se escribe sin confundirse


def _estado():
    import motor
    return motor.leer_estado()


def activo():
    return bool(_estado().get("aviso_celular"))


def _nuevo_tema():
    return "trailer-" + "".join(secrets.choice(_LETRAS) for _ in range(12))


def tema(crear=True):
    """El código de este equipo en ntfy (lo crea la primera vez)."""
    import motor
    with motor._CANDADO_ESTADO:
        est = motor.leer_estado()
        t = str(est.get("celular_tema") or "").strip()
        if not t and crear:
            t = est["celular_tema"] = _nuevo_tema()
            motor.guardar_estado(est)
    return t


def encender(si=True):
    """Guarda el interruptor de Ajustes y, al encender, el código: todo en UNA escritura (antes, dos hilos guardando a
    la vez perdían el interruptor). Devuelve el código."""
    import motor
    with motor._CANDADO_ESTADO:
        est = motor.leer_estado()
        est["aviso_celular"] = bool(si)
        if si and not str(est.get("celular_tema") or "").strip():
            est["celular_tema"] = _nuevo_tema()
        motor.guardar_estado(est)
    return str(est.get("celular_tema") or "").strip()


def servidor():
    return (os.environ.get("TRAILER_NTFY") or _estado().get("celular_servidor") or SERVIDOR).strip().rstrip("/")


def enlace():
    return "%s/%s" % (servidor(), tema())


def _mandar(datos, log):
    try:
        req = urllib.request.Request(servidor() + "/", data=json.dumps(datos).encode("utf-8"), method="POST",
                                     headers={"Content-Type": "application/json", "User-Agent": "TrailerAutomatico"})
        with urllib.request.urlopen(req, timeout=20, context=rutas.contexto_ssl()) as r:
            ok = 200 <= r.status < 300
        if log:
            log("Aviso al celular: «%s» enviado." % datos.get("title", ""))
        return ok
    except Exception as ex:
        if log:
            log("Aviso al celular: no se pudo enviar (%s)." % ex)
        return False


def enviar(titulo, texto, error=False, forzar=False, esperar=False, log=None):
    """Manda el aviso (si está encendido, o con forzar: la prueba de Ajustes). esperar=False: en su hilo y devuelve
    True si salió a mandarse; esperar=True: devuelve si ntfy lo recibió (solo fuera de la ventana)."""
    if not forzar and not activo():
        return False
    if log is None:
        try:
            import registro
            log = registro.info
        except Exception:
            log = None
    datos = {"topic": tema(), "title": str(titulo)[:120], "message": str(texto)[:1000] or str(titulo)[:120],
             "priority": 5 if error else 4, "tags": ["rotating_light"] if error else ["clapper"]}
    if esperar:
        return _mandar(datos, log)
    threading.Thread(target=_mandar, args=(datos, log), daemon=True, name="aviso_celular").start()
    return True


if __name__ == "__main__":                       # python aviso_celular.py: manda una prueba al código de este equipo
    print("Código:", tema(), "·", enlace())
    print("Enviado:", enviar("Prueba", "Si ves esto, los avisos llegan al celular.", forzar=True, esperar=True,
                             log=print))
