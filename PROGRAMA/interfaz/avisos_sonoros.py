"""avisos_sonoros.py - (2-dic) Lo que se OYE al terminar o al fallar un trabajo, para saberlo sin mirar la pantalla.

La persona: «pon un sonido de error que hace dun dun… sube al máximo el volumen… y cuando termine un pling, un sonido de
felicidad, se logró… si no se escucha, cada 5 minutos… mejor una voz que diga "por favor, revisar un error"… "proyecto
terminado"». recursos/avisos: AVISO_ERROR.wav («dun dun» + la voz) y AVISO_TERMINADO.wav («pling» + la voz), hechos con
herramientas/hacer_avisos.py (sonidos propios + una voz en español). (17-dic, la persona: «mejora los anuncios con voz»)
la voz de mujer de Piper es_MX-claude-high (natural, dataset Apache-2.0) en vez de la de Windows: «¡Listo! Tu proyecto
está terminado.» y «Atención: hubo un error. Revisa el programa, por favor.», los dos a -18 LUFS. Antes de sonar, el volumen general sin
silencio y en VOLUMEN_AVISO (30 %, volumen.py). Todo en su propio hilo: la ventana solo da la orden.
TRAILER_AVISOS=0 los calla (pruebas)."""
import os
import sys
import threading

import rutas

ERROR, TERMINADO = "AVISO_ERROR.wav", "AVISO_TERMINADO.wav"
# (2-dic, la persona: «cada 5 minutos que no haga nada vuelve a notificar hasta que yo vuelva; mejor cada 2 minutos»)
REPETIR_ERROR_S = 120           # el error se repite cada 2 min hasta que la persona lo atiende
# (2-dic, la persona, después de oírlos al 100 %: «pon el volumen al 30 % de cada notificación o aviso del programa»)
# el volumen del equipo, sin silencio, se pone en este nivel para cada aviso
VOLUMEN_AVISO = 0.30


def ruta(nombre):
    return os.path.join(rutas.RECURSOS, "avisos", nombre)


def sonar(tipo):
    """tipo «error» o «ok»: suena el aviso en su hilo, con el volumen al máximo. No espera."""
    if os.environ.get("TRAILER_AVISOS") == "0":
        return
    threading.Thread(target=_tocar, args=(ERROR if tipo == "error" else TERMINADO,), daemon=True,
                     name="aviso sonoro").start()


def _tocar(nombre):
    r = ruta(nombre)
    if not os.path.isfile(r):
        return
    try:
        import volumen
        volumen.al_maximo(VOLUMEN_AVISO)
    except Exception:
        pass
    try:
        if os.name == "nt":
            import winsound
            winsound.PlaySound(r, winsound.SND_FILENAME | winsound.SND_NODEFAULT)
        elif sys.platform == "darwin":
            import subprocess
            subprocess.run(["afplay", r], capture_output=True, timeout=30)
    except Exception:
        pass
