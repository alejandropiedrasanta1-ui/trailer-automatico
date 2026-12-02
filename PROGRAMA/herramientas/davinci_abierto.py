# -*- coding: utf-8 -*-
"""
davinci_abierto.py - (2-dic) Conectarse al DaVinci YA ABIERTO sin cambiar nada: ni proyecto, ni línea, ni página.

Para probar o diagnosticar desde un script. motor.conectar_resolve es del armado: si no ve el proyecto del evento abre
el de base (EVENTOS CINEMA) — en una prueba del 2-dic cambió el proyecto sin preguntar. Esto solo se conecta y mira.

    python PROGRAMA/herramientas/davinci_abierto.py      proyecto, carpeta, línea activa, página y líneas del proyecto

En un script:
    sys.path.insert(0, "PROGRAMA/herramientas"); import davinci_abierto
    r, p, tl = davinci_abierto.conectar(esperado="3 MIN")   # RuntimeError si DaVinci no está o el proyecto no es ese
"""
import os
import sys


def _api():
    """El módulo DaVinciResolveScript, con sus variables de entorno puestas como pide Blackmagic."""
    if os.name == "nt":
        pd = os.environ.get("PROGRAMDATA") or r"C:\ProgramData"
        api = os.path.join(pd, "Blackmagic Design", "DaVinci Resolve", "Support", "Developer", "Scripting")
        lib = r"C:\Program Files\Blackmagic Design\DaVinci Resolve\fusionscript.dll"
    elif sys.platform == "darwin":
        api = "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting"
        lib = "/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Libraries/Fusion/fusionscript.so"
    else:
        api = "/opt/resolve/Developer/Scripting"
        lib = "/opt/resolve/libs/Fusion/fusionscript.so"
    os.environ.setdefault("RESOLVE_SCRIPT_API", api)
    os.environ.setdefault("RESOLVE_SCRIPT_LIB", lib)
    modulos = os.path.join(os.environ["RESOLVE_SCRIPT_API"], "Modules")
    if modulos not in sys.path:
        sys.path.insert(0, modulos)
    import DaVinciResolveScript
    return DaVinciResolveScript


def conectar(esperado=None):
    """(resolve, proyecto, línea activa) del DaVinci abierto, SIN abrirlo ni cambiar nada. esperado: un trozo del nombre
    del proyecto; si el abierto no lo tiene, RuntimeError (así un script no toca el proyecto equivocado)."""
    r = _api().scriptapp("Resolve")
    if r is None:
        raise RuntimeError("DaVinci no está abierto (o no deja conectarse: Preferencias > General > scripting local)")
    p = r.GetProjectManager().GetCurrentProject()
    if p is None:
        raise RuntimeError("DaVinci está abierto pero sin proyecto")
    if esperado and esperado.lower() not in (p.GetName() or "").lower():
        raise RuntimeError("El proyecto abierto es «%s», no «%s»: no toco nada" % (p.GetName(), esperado))
    return r, p, p.GetCurrentTimeline()


def resumen():
    r, p, tl = conectar()
    pm = r.GetProjectManager()
    filas = ["DaVinci %s · página %s" % (r.GetVersionString(), r.GetCurrentPage()),
             "proyecto: %s  (carpeta: %s)" % (p.GetName(), pm.GetCurrentFolder()),
             "línea activa: %s" % (tl.GetName() if tl else "ninguna")]
    lineas = [p.GetTimelineByIndex(i).GetName() for i in range(1, int(p.GetTimelineCount() or 0) + 1)]
    filas.append("líneas del proyecto (%d): %s" % (len(lineas), ", ".join(lineas[:12]) + (" …" if len(lineas) > 12 else "")))
    try:
        cola = p.GetRenderJobList() or []
        if cola:
            filas.append("cola de render: %s" % ", ".join("%s (%s)" % (j.get("TimelineName"), j.get("JobId", "")[:8])
                                                         for j in cola))
    except Exception:
        pass
    return "\n".join(filas)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        print(resumen())
    except Exception as ex:
        print("No: %s" % ex)
