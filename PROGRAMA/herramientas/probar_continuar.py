# -*- coding: utf-8 -*-
"""
probar_continuar.py - (25-dic) «Continuar» un armado que se cortó con TODO ya armado, sin plantillas ni video de dron por armar.
Segundos: sin DaVinci, sin analizar, sin tarjeta y con datos aparte.

    python PROGRAMA/herramientas/probar_continuar.py                    con el motor.py de ahora
    python PROGRAMA/herramientas/probar_continuar.py --git 8dfd51d      con el de ese commit (el de antes del arreglo: falla)
    python PROGRAMA/herramientas/probar_continuar.py --motor <archivo>  con ese motor.py

Qué mira (sale 0 si todo va bien, 1 si algo falla):
  1. Al llegar al render, el proyecto abierto es el del EVENTO. Antes era EVENTOS CINEMA: sin nada en su cola, «0 de 0 videos».
  2. Si había videos armados y no salió ninguno, es un error y lo que quedó a medias SIGUE ahí para continuar. Antes se daba por
     terminado y se borraba.
Corre armar_todo de verdad; es de mentira lo que lo rodea: DaVinci (dos proyectos con su cola), el render y lo de después. El DaVinci de
mentira elige proyecto como motor._conectar_resolve: el que diga motor.proyecto_evento() o, si no dice ninguno, el general.
"""
import argparse
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import types

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(AQUI)
EVENTO = "BODA DE PRUEBA"
LINEA = EVENTO + " - VIDEO FINAL HORIZONTAL 1 MIN"


def _aparte():
    """Datos y salida en una carpeta temporal, y nada que toque este equipo (ANTES de cargar rutas y motor)."""
    zona = tempfile.mkdtemp(prefix="probar_continuar_")
    os.environ.update(TRAILER_DATOS=os.path.join(zona, "datos"), TRAILER_BASE=os.path.join(zona, "trabajo"), TRAILER_LIBERAR="0",
                      TRAILER_AVISOS="0", TRAILER_IA_DESCARGA="0", TRAILER_PRIORIDAD="0", TRAILER_SIN_DAVINCI="1", TRAILER_EDITOR="studio",
                      TRAILER_NO_ESCRIBIR_MATERIAL="1")
    sys.path.insert(0, os.path.join(PROG, "nucleo"))
    return zona


def _motor(archivo, zona):
    import rutas                                      # noqa: F401  (pone las demás carpetas en sys.path)
    spec = importlib.util.spec_from_file_location("motor", archivo)
    m = sys.modules["motor"] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    if not os.path.abspath(m.PENDIENTE).startswith(os.path.abspath(zona)):
        sys.exit("PARO: los datos no están aparte (%s)" % m.PENDIENTE)
    return m


class Proyecto:
    def __init__(self, nombre, cola=()):
        self.nombre, self.cola = nombre, list(cola)

    def GetName(self):
        return self.nombre

    def GetRenderJobList(self):
        return list(self.cola)


class DaVinci:
    """El general y el del evento, este con su video en la cola de render."""
    def __init__(self, m, con_cola):
        trabajo = {"JobId": "1", "TimelineName": LINEA}
        self.m, self.abiertos = m, []
        self.proyectos = {m.PROYECTO: Proyecto(m.PROYECTO), EVENTO: Proyecto(EVENTO, [trabajo] if con_cola else [])}

    def conectar(self, _log=None, quedarse=False):
        nombre = self.m.proyecto_evento()[0] or self.m.PROYECTO
        self.abiertos.append(nombre)
        return self.proyectos[nombre]


def _de_mentira(m, dv):
    def nada(*_a, **_k):
        return None

    def modulo(nombre, **que):
        x = sys.modules[nombre] = types.ModuleType(nombre)
        x.__dict__.update(que)
        return x

    def rearmar(*_a, **_k):
        raise AssertionError("volvió a armar lo que ya estaba")

    def renderizar(log, evento, _avance, solo=None):           # como renderizar.renderizar: los trabajos de ESE proyecto
        jobs = [j for j in dv.conectar().GetRenderJobList() if j["TimelineName"].startswith(evento + " - ")]
        if not jobs:
            log("No hay trabajos de render para %s en la cola." % evento)
        return [(j["TimelineName"], True, "C:/no/%s.mov" % j["TimelineName"]) for j in jobs]

    class Quieto:
        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False
    modulo("renderizar", renderizar=renderizar, poner_revision_ia=nada, MOTIVO_FALLO={})
    modulo("revision_previa", revisar=nada)
    modulo("calidad", aplicar=nada)
    modulo("liberar", cerrar=nada, al_abrir=nada, seguir_prioridad=nada, parar_prioridad=nada, ARMANDO={"si": False})
    modulo("vision_ia", aviso_dwm=nada, aviso_memoria=nada, soltar_gpu=nada)
    modulo("vigia_davinci", abierto=lambda: False, reintentar=lambda f, *_a, **_k: f())
    for nombre, que in dict(armar=rearmar, conectar_resolve=dv.conectar, preparar_plantillas=nada, _plan_a_la_vez=nada, _tanda_musica=nada,
                            armar_video_dron=lambda *_a, **_k: [], espacio_para_render=lambda *_a, **_k: (1e6, 0.0),
                            plantillas_a_mp4=lambda v, *_a: v, marcar_terminado=nada, hojas_de_contacto=nada, preparar_edicion=nada,
                            quitar_mov_sobrantes=nada, abrir_al_terminar=nada, boveda_tras_armar=nada, davinci_con_ventana=nada,
                            davinci_sin_ventana_abierto=lambda: False, SinDormir=Quieto).items():
        if not hasattr(m, nombre):
            sys.exit("PARO: motor.%s ya no existe: pon al día esta prueba" % nombre)
        setattr(m, nombre, que)
    m.rutas.ordenar_videos = lambda _e, v, *_a: v


def _a_medias(m):
    """Lo que deja un armado cortado con el de 1 min ya armado (visto en una prueba real, sin los nombres)."""
    os.makedirs(os.path.dirname(m.PENDIENTE), exist_ok=True)
    op = {"evento": "", "tipo_evento": "boda", "solo": ["1min"], "horizontal": True, "vertical": [], "render": True, "voz": {"1min": False}}
    with open(m.PENDIENTE, "w", encoding="utf-8") as f:
        json.dump({"op": op, "etapa": "armando el video de dron", "evento": EVENTO, "versiones": [LINEA], "pases": ["horizontal 1min"],
                   "etiquetas": ["1min"], "pedidas": ["1min"], "avisos": []}, f)
    return dict(op, continuar=True)


def continuar(m, con_cola):
    """(resultado o None, error o None, proyectos que se abrieron, si sigue a medias, lo que dijo)"""
    m._PROYECTO_EVENTO.update(nombre=None, carpeta=None, armado=None, hecho=None, rehacer=False)      # (el programa se volvió a abrir)
    dv, dicho = DaVinci(m, con_cola), []
    _de_mentira(m, dv)
    op = _a_medias(m)
    try:
        r, error = m.armar_todo(lambda s: dicho.append(str(s)), None, **op), None
    except RuntimeError as ex:
        r, error = None, str(ex)
    return r, error, dv.abiertos, bool(m.leer_pendiente()), dicho


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--motor")
    ap.add_argument("--git")
    a = ap.parse_args()
    zona = _aparte()
    archivo = a.motor or os.path.join(PROG, "nucleo", "motor.py")
    if a.git:
        r = subprocess.run(["git", "-C", PROG, "show", "%s:PROGRAMA/nucleo/motor.py" % a.git], capture_output=True)
        if r.returncode:
            sys.exit(r.stderr.decode("utf-8", "replace"))
        archivo = os.path.join(zona, "motor.py")
        with open(archivo, "wb") as f:
            f.write(r.stdout)
    m, mal = _motor(archivo, zona), []

    def di(que, bien, dicho):
        print("%s  %s" % ("BIEN" if bien else "MAL ", que))
        if not bien:
            mal.append(que)
            print("      lo último que dijo: %s" % " | ".join(dicho[-3:]))
    print("motor.py: %s" % (a.git or archivo))
    r, error, abiertos, a_medias, dicho = continuar(m, con_cola=True)
    di("al render llega el proyecto del evento (abrió: %s)" % (abiertos[-1] if abiertos else "ninguno"), abiertos[-1:] == [EVENTO], dicho)
    di("y sale su video: %d" % len((r or {}).get("videos") or []), len((r or {}).get("videos") or []) == 1 and not a_medias, dicho)
    r, error, abiertos, a_medias, dicho = continuar(m, con_cola=False)
    di("si no salió ninguno, es un error: %s" % (error or "lo dio por terminado"), bool(error) and "no salió ninguno" in error, dicho)
    di("y se puede volver a continuar", a_medias, dicho)
    print("TODO BIEN" if not mal else "FALLA: %d de 4" % len(mal))
    sys.stdout.flush()
    os._exit(1 if mal else 0)                          # (sin esperar a los hilos de fondo que motor deja puestos)


if __name__ == "__main__":
    main()
