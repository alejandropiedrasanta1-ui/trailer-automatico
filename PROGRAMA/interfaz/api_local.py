"""api_local.py - (2-dic) Controlar Tráiler automático desde otro programa o una IA (Claude Code, MCP).

La persona: «en Ajustes una que diga API para que se pueda controlar desde Claude Code u otra IA u otro programa, para
que le dé órdenes y ya empiece el armado… créale su API o MCP para que otros programas también puedan conectarse y hacer
procesos reales desde el programa».

Ajustes > «API» (estado «api_activa», apagada de fábrica) enciende un servidor HTTP SOLO en esta computadora
(127.0.0.1, puerto «api_puerto», 8765 de fábrica) con una clave propia («api_clave»). Dos formas de hablarle:

  MCP (Claude Code y otras IAs), en http://127.0.0.1:8765/mcp (JSON-RPC por HTTP, «Streamable HTTP» sin SSE):
      claude mcp add --transport http trailer-automatico http://127.0.0.1:8765/mcp --header "Authorization: Bearer <clave>"
  JSON simple (cualquier programa), con la cabecera «Authorization: Bearer <clave>»:
      GET  /api/estado          qué hace el programa: trabajando, paso, evento, material, último error, videos
      POST /api/armar           {"versiones": ["1min","15min"], "vertical": ["1min"], "render": true} -> como ▶
      POST /api/continuar       sigue el armado que quedó a medias
      POST /api/cancelar        corta el trabajo (lo ya armado queda en DaVinci)
      POST /api/material        {"carpetas": ["D:/Eventos/Ana"]} -> como soltar la carpeta en la ventana
      GET  /api/registro?lineas=80   las últimas líneas del registro
      GET  /api/videos          los videos terminados del evento
Lo hace la MISMA ventana (como si la persona pulsara): todo pasa al hilo de la ventana por una señal; el servidor nunca
toca la ventana desde su hilo. Sin la clave, 401; con un «Origin» de una página web, 403 (nadie desde el navegador).
DATOS/api.json lleva la dirección y la clave para quien la necesite en esta computadora."""
import json
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import rutas

PUERTO = 8765
VERSION_MCP = "2025-03-26"
_SERVIDOR = {"http": None, "hilo": None, "puente": None, "ventana": None, "puerto": None, "clave": None}


# ------------------------------------------------------------------------------------------- clave y configuración
def clave(est=None, crear=True):
    """La clave de la API (se crea una vez y queda en el estado)."""
    import motor
    est = est if est is not None else motor.leer_estado()
    c = est.get("api_clave")
    if not c and crear:
        c = secrets.token_urlsafe(24)
        d = motor.leer_estado()
        d["api_clave"] = c
        motor.guardar_estado(d)
    return c


def direccion():
    p = _SERVIDOR.get("puerto") or PUERTO
    return "http://127.0.0.1:%d" % p


def comando_claude_http():
    """El comando que conecta Claude Code con el programa abierto (MCP por HTTP)."""
    return ('claude mcp add --transport http --scope user trailer-automatico %s/mcp --header "Authorization: Bearer %s"'
            % (direccion(), _SERVIDOR.get("clave") or clave()))


def comando_claude():
    """(2-dic, «mejora su conexión») El comando que conecta Claude Code con el PUENTE (mcp_puente: stdio): conecta al
    instante y, si el programa está cerrado, lo abre. Desde el código, con este Python y trailer_xv.py."""
    import sys
    if rutas.CONGELADO:
        exe = '"%s" --mcp' % sys.executable
    else:
        exe = '"%s" "%s" --mcp' % (sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                               "trailer_xv.py"))
    return "claude mcp add --scope user trailer-automatico -- %s" % exe


NOMBRE_MCP = "trailer-automatico"


def _exe_puente():
    """(comando, [argumentos]) del puente stdio de ESTE programa (el .exe instalado, o Python y trailer_xv.py)."""
    import sys
    if rutas.CONGELADO:
        return sys.executable, ["--mcp"]
    return sys.executable, [os.path.join(os.path.dirname(os.path.abspath(__file__)), "trailer_xv.py"), "--mcp"]


def _escribir_json(ruta, cambiar):
    """Lee el JSON (o {}), lo cambia y lo escribe con escritura segura, sin tocar lo demás."""
    try:
        with open(ruta, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    cambiar(d)
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, ruta)


def _configs_escritorio():
    """Los claude_desktop_config.json de la app de Claude de esta computadora (normal, de la Tienda o Mac)."""
    import glob
    import sys
    rutas_c = []
    if sys.platform == "darwin":
        rutas_c.append(os.path.expanduser("~/Library/Application Support/Claude/claude_desktop_config.json"))
    else:
        rutas_c.append(os.path.join(os.environ.get("APPDATA", ""), "Claude", "claude_desktop_config.json"))
        rutas_c += glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Claude-Data", "anthropicpbc.claude_*",
                                          "claude_desktop_config.json"))
    return [r for r in rutas_c if os.path.isdir(os.path.dirname(r))]


def _claude_cli():
    """El claude.exe de Claude Code (en el PATH o el que trae la app de Claude), o None."""
    import glob
    import shutil
    c = shutil.which("claude")
    if c:
        return c
    cand = glob.glob(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Claude-Data", "anthropicpbc.claude_*",
                                  "claude-code", "*", "*", "claude.exe"))
    cand += glob.glob(os.path.join(os.path.expanduser("~"), ".local", "bin", "claude.exe"))
    if not rutas.ES_WIN:                     # (4-dic) Mac: abierta desde el Finder la app no tiene el PATH de la terminal
        cand += [p for p in (os.path.expanduser("~/.local/bin/claude"), os.path.expanduser("~/.claude/local/claude"),
                             "/opt/homebrew/bin/claude", "/usr/local/bin/claude") if os.path.isfile(p)]
    return max(cand, key=os.path.getmtime) if cand else None


def conectar_claude():
    """(2-dic, la persona: «mejora el pop up para solo poner aquí y ya te conectas») Un clic: el puente del programa
    queda en Claude Code (configuración de usuario: todas sus sesiones) y en la app de Claude (sus servidores MCP
    locales). El diálogo «conector personalizado» de Claude NO sirve: lo abre Anthropic desde internet y pide una
    dirección pública. Devuelve [(dónde, bien, detalle)]."""
    import subprocess
    cmd, args = _exe_puente()
    hechos = []
    cli = _claude_cli()
    if cli:
        try:
            kw = {"capture_output": True, "timeout": 60, "creationflags": getattr(rutas, "SIN_VENTANA", 0)}
            subprocess.run([cli, "mcp", "remove", NOMBRE_MCP, "-s", "user"], **kw)
            r = subprocess.run([cli, "mcp", "add", "--scope", "user", NOMBRE_MCP, "--", cmd] + args, **kw)
            hechos.append(("Claude Code", r.returncode == 0, "" if r.returncode == 0 else
                           (r.stderr or r.stdout or b"").decode(errors="replace")[-160:]))
        except Exception as ex:
            hechos.append(("Claude Code", False, str(ex)))
    else:
        try:                                            # sin el comando: su configuración de usuario, a mano
            def poner(d):
                d.setdefault("mcpServers", {})[NOMBRE_MCP] = {"type": "stdio", "command": cmd, "args": args, "env": {}}
            _escribir_json(os.path.join(os.path.expanduser("~"), ".claude.json"), poner)
            hechos.append(("Claude Code", True, ""))
        except Exception as ex:
            hechos.append(("Claude Code", False, str(ex)))
    for cfg in _configs_escritorio():
        try:
            _escribir_json(cfg, lambda d: d.setdefault("mcpServers", {}).__setitem__(NOMBRE_MCP, {"command": cmd,
                                                                                                "args": args}))
            hechos.append(("la app de Claude", True, ""))
        except Exception as ex:
            hechos.append(("la app de Claude", False, str(ex)))
    return hechos


def _anotar_archivo():
    try:
        os.makedirs(rutas.DATOS, exist_ok=True)
        with open(os.path.join(rutas.DATOS, "api.json"), "w", encoding="utf-8") as f:
            json.dump({"url": direccion(), "mcp": direccion() + "/mcp", "clave": _SERVIDOR.get("clave"),
                       "claude": comando_claude(), "claude_http": comando_claude_http()}, f, ensure_ascii=False,
                      indent=1)
    except OSError:
        pass


# ---------------------------------------------------------------------------------- lo que se hace en la ventana
def _en_ventana(fn, espera=15.0):
    """Corre fn() en el hilo de la ventana y devuelve su resultado (o lanza su error)."""
    puente = _SERVIDOR.get("puente")
    if puente is None:
        raise RuntimeError("la API no está encendida")
    caja = {"fn": fn, "res": None, "err": None, "listo": threading.Event()}
    puente.pedir.emit(caja)
    if not caja["listo"].wait(espera):
        raise RuntimeError("la ventana está ocupada (quizá hay un aviso abierto esperando a la persona)")
    if caja["err"] is not None:
        raise caja["err"]
    return caja["res"]


def _y_foto(fn):
    """Una orden en la ventana y, enseguida, la foto del estado al día (si no, «esperar» veía la de antes)."""
    def hacer():
        try:
            return fn()
        finally:
            tomar_foto()
    return _en_ventana(hacer)


def _ultimas_lineas(n=80):
    ruta = os.path.join(rutas.DATOS, "registro", "registro.log")
    try:
        with open(ruta, "rb") as f:
            f.seek(0, 2)
            tam = f.tell()
            f.seek(max(0, tam - 400 * max(1, n)))
            lineas = f.read().decode("utf-8", "replace").splitlines()
        return lineas[-n:]
    except OSError:
        return []


_FOTO = {"t": 0.0, "d": None}
FOTO_VALE_S = 3.0               # (2-dic, «mejora su rapidez») «estado» contesta con la foto de la ventana de hace < 3 s


def _leer_ventana():
    """Lo que dice la ventana ahora (en SU hilo)."""
    v = _SERVIDOR["ventana"]
    res = getattr(v, "resultado", None) or {}
    trabajando = v.trabajo is not None
    # (2-dic, VISTO por Claude Code: «Trabajando…» y 6,6 % sin decir en qué paso iba) el paso de la fila, lo que hace
    # ahora y la hora de fin, como en la ventana (progreso.Progreso, ya calculado por _refrescar_avance: aquí solo se
    # lee). El progreso va por tiempo estimado de cada paso: el render pesa mucho, por eso armando aún va bajo.
    pg = getattr(v, "_progreso", None) if trabajando else None
    activo = pg.activo() if pg is not None else None
    resto = getattr(v, "_resto", None) if pg is not None else None
    return {"trabajando": trabajando,
            "progreso": round(float(getattr(v, "_prog", 0.0) or 0.0), 3) if trabajando else None,
            "paso": (getattr(pg, "nombres", None) or {}).get(activo, activo) if activo else None,
            "ahora": (getattr(pg, "ahora", "") or "") if pg is not None else "",
            "falta_min": int(round(resto / 60.0)) if resto is not None else None,
            "listo_a_las": time.strftime("%H:%M", time.localtime(time.time() + resto)) if resto is not None else None,
            "titulo": v.titulo.text() if hasattr(v, "titulo") else "",
            "esperando_a_la_persona": getattr(v, "popup_abierto", None) is not None,
            "material_listo": bool((getattr(v, "material", None) or {}).get("ok")),
            "versiones": v._versiones(), "versiones_verticales": v._versiones_v(),
            "ultimo_error": getattr(v, "_ultimo_fallo", None),
            "videos_ultimo_armado": [{"linea": n, "ok": bool(si), "archivo": r}
                                     for n, si, r in (res.get("videos") or [])]}


def tomar_foto():
    """(en el hilo de la ventana, cada segundo mientras la API está encendida) la foto que «estado» devuelve al instante:
    nadie espera a que la ventana se desocupe para saber qué hace."""
    try:
        _FOTO.update(d=_leer_ventana(), t=time.time())
    except Exception:
        pass


def estado():
    import motor
    if _FOTO["d"] is not None and time.time() - _FOTO["t"] < FOTO_VALE_S:
        d = dict(_FOTO["d"])
    else:
        d = _en_ventana(_leer_ventana)
    est = motor.leer_estado()
    pend = motor.leer_pendiente() or {}
    lineas = [l for l in _ultimas_lineas(30) if l[:4].isdigit()]
    # (2-dic) «a_medias» = lo que «continuar» puede seguir; con un armado corriendo, lo anotado es ESE armado (su
    # etapa se anota al terminar cada pase: decía «analizando el material» con DaVinci ya armando) y no se ofrece
    d.update({"programa": "Tráiler automático", "version": _version(), "evento": est.get("evento"),
              "a_medias": ({"etapa": pend.get("etapa"), "evento": pend.get("evento"), "cuando": pend.get("cuando")}
                           if pend.get("op") and not d.get("trabajando") else None),
              "ultima_linea": lineas[-1][20:].strip() if lineas else ""})
    return d


def _version():
    try:
        with open(os.path.join(rutas.CONFIG_PROG, "version.txt"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def _marcar(grupos):
    """Deja marcadas en la ventana justo las versiones pedidas: [(pastillas, lista o None)]. (5-dic, VISTO: se pidió
    solo «3min» y armó 1 + 3) Primero se MARCAN las pedidas de los dos formatos y después se quitan las demás: al
    quitar antes la que estaba, la ventana («siempre al menos una») la volvía a marcar."""
    for marcar in (True, False):
        for pills, quiero in grupos:
            if quiero is None:
                continue
            for k, b in pills.items():
                if (k in quiero) == marcar:
                    b.setChecked(marcar)


def armar(versiones=None, vertical=None, render=None):
    v = _SERVIDOR["ventana"]
    validas = None
    try:
        import motor
        validas = set(motor.VERSIONES)
    except Exception:
        pass

    def hacer():
        if v.trabajo is not None:
            return {"ok": False, "motivo": "ya está trabajando"}
        # (15-dic, VISTO probando el instalado por la API: «armar» a los 2 s de abrir, con las pastillas de las versiones
        # aún sin hacer: _marcar no marcó nada y salieron las 4 duraciones y el vertical en vez del 1 min pedido)
        if (versiones and not v.pills) or (vertical and not v.pills_v):
            return {"ok": False, "motivo": "la ventana aún está cargando: pídelo otra vez en unos segundos"}
        for pills, quiero in ((v.pills, versiones), (v.pills_v, vertical)):
            if quiero is None:
                continue
            malas = [x for x in quiero if validas and x not in validas]
            if malas:
                return {"ok": False, "motivo": "duraciones no válidas: %s (valen %s)" % (malas, sorted(validas or []))}
        if versiones is not None and vertical is not None and not versiones and not vertical:
            # (8-dic) SOLO las plantillas elegidas, como en el popup «¿Qué videos salen?» con plantillas (vacio_ok):
            # con _marcar la ventana («siempre al menos una») volvía a marcar una duración
            # (11-dic) también las HORIZONTALES elegidas (Horizontal 1-4): antes solo miraba las verticales
            h = v._datos_modo_horizontal() if hasattr(v, "_datos_modo_horizontal") else {}
            if not (getattr(v.plantillas, "marcadas", None) or []) and not (h.get("modo") in ("plantilla", "ambos")
                                                                         and h.get("pl")):
                return {"ok": False, "motivo": "sin duraciones hay que elegir plantillas antes (elegir_plantillas)"}
            for pills in (v.pills, v.pills_v):
                for b in pills.values():
                    b.blockSignals(True)
                    b.setChecked(False)
                    b.blockSignals(False)
            v._cambio_plantillas(vacio_ok=True)
        else:
            _marcar(((v.pills, versiones), (v.pills_v, vertical)))
        v._render_pedido = None if render is None else bool(render)   # (9-dic) solo para este armado: lo lee _play
        v._play(auto=True)
        v._render_pedido = None
        if v.trabajo is None:
            # (4-dic, revision) el motivo lo deja _play en la ventana: el registro se escribe en su propio hilo y leerlo
            # justo despues podia dar el de un intento anterior
            motivo = getattr(v, "_no_arranco", None) or "no arrancó (mira /api/registro)"
            return {"ok": False, "motivo": motivo}
        return {"ok": True, "mensaje": "armado empezado: %s" % v._texto_versiones()}
    return _y_foto(hacer)


def continuar():
    import motor
    v = _SERVIDOR["ventana"]
    pend = motor.leer_pendiente()

    def hacer():
        if v.trabajo is not None:
            return {"ok": False, "motivo": "ya está trabajando"}
        if not pend:
            return {"ok": False, "motivo": "no hay ningún armado a medias"}
        op = dict(pend.get("op") or {}, continuar=True)
        v._arrancar(op, bool(op.get("render", True)), "Continuando el armado de %s…" % (pend.get("evento") or "tu evento"))
        return {"ok": v.trabajo is not None, "mensaje": "continúa donde se quedó (%s)" % (pend.get("etapa") or "")}
    return _y_foto(hacer)


def cancelar():
    v = _SERVIDOR["ventana"]

    def hacer():
        if v.trabajo is None:
            return {"ok": False, "motivo": "no hay ningún trabajo"}
        v._cancelar_sin_preguntar()
        return {"ok": True, "mensaje": "cancelando (lo ya armado queda en DaVinci)"}
    return _y_foto(hacer)


def material(carpetas):
    v = _SERVIDOR["ventana"]
    carpetas = [os.path.abspath(c) for c in carpetas or [] if isinstance(c, str)]
    faltan = [c for c in carpetas if not os.path.exists(c)]
    if not carpetas or faltan:
        return {"ok": False, "motivo": "no existe: %s" % (faltan or "(ninguna carpeta)")}

    def hacer():
        if v.trabajo is not None:
            return {"ok": False, "motivo": "está trabajando: suelta el material al terminar"}
        v._recibir(carpetas)
        return {"ok": True, "mensaje": "mirando el material (puede pedir datos en la ventana)"}
    return _y_foto(hacer)


# ------------------------------------------------------------------- (2-dic) más control: ajustes, plantillas, DaVinci
# La persona: «sigue mejorando para que tenga más control a todo el programa». Lo mismo que se hace en la ventana:
# Ajustes, los datos del evento, las plantillas, abrir en DaVinci y renderizar lo editado. Con un armado en marcha no
# se cambia nada (lo leería a medias); la API no se puede apagar a sí misma.
NO_TOCAR = {"api"}


def _ocupado(v):
    return {"ok": False, "motivo": "hay un trabajo en marcha: espera a que termine (herramienta «esperar»)"} \
        if v.trabajo is not None else None


def ajustes():
    v = _SERVIDOR["ventana"]

    def leer():
        import motor
        d = v._datos_ajustes()
        modo = v._datos_modo_horizontal() if hasattr(v, "_datos_modo_horizontal") else {}
        return {"interruptores": {x["clave"]: {"texto": x["texto"], "si": x["si"]}
                                  for x in (d.get("interruptores") or []) + (d.get("rendimiento") or [])},
                "ruido": d.get("ruido"),
                "voz_original": {x["clave"]: x["si"] for x in d.get("voz") or []},
                "versiones": v._versiones(), "versiones_verticales": v._versiones_v(),
                "evento": {"nombre": v.e_nombre.text(), "tipo": v.c_tipo.currentData(),
                           "tipos": [v.c_tipo.itemData(i) for i in range(v.c_tipo.count())],
                           "frase": v.e_frase.text(), "tarjeta_final": v.e_fecha.text(),
                           "fecha": motor.fecha_evento() or ""},
                "horizontal": {"modo": modo.get("modo"), "elegidas": modo.get("pl") or []}}
    return _en_ventana(leer)


def cambiar_ajustes(interruptores=None, ruido=None, voz=None, versiones=None, vertical=None):
    v = _SERVIDOR["ventana"]
    validas = set()
    try:
        import motor
        validas = set(motor.VERSIONES)
    except Exception:
        pass

    def hacer():
        if _ocupado(v):
            return _ocupado(v)
        hechos, malos = [], []
        acc = v._acciones_ajustes()
        for k, si in (interruptores or {}).items():
            if k in NO_TOCAR:
                malos.append("%s (la API no se apaga a sí misma)" % k)
                continue
            try:
                acc["interruptor"]({"clave": k, "si": bool(si)})
                hechos.append("%s=%s" % (k, "sí" if si else "no"))
            except KeyError:
                malos.append("%s (no existe)" % k)
        if ruido is not None:
            v.s_ruido.setValue(max(0, min(100, int(ruido))))
            hechos.append("ruido=%d" % v.s_ruido.value())
        for k, si in (voz or {}).items():
            if k in v.ch_voz:
                v.ch_voz[k].setChecked(bool(si))
                hechos.append("voz %s=%s" % (k, "sí" if si else "no"))
            else:
                malos.append("voz %s (no existe)" % k)
        for pills, quiero, nombre in ((v.pills, versiones, "versiones"), (v.pills_v, vertical, "verticales")):
            if quiero is None:
                continue
            fuera = [x for x in quiero if validas and x not in validas]
            if fuera:
                malos.append("%s no válidas: %s" % (nombre, fuera))
                continue
            _marcar(((pills, quiero),))
            hechos.append("%s=%s" % (nombre, quiero))
        if hechos:
            v._guardar()                               # queda en el estado, como al pulsar ▶
        return {"ok": not malos, "hecho": hechos, "no": malos}
    return _y_foto(hacer)


def datos_evento(nombre=None, tipo=None, frase=None, tarjeta_final=None, fecha=None):
    v = _SERVIDOR["ventana"]
    import motor

    def hacer():
        if _ocupado(v):
            return _ocupado(v)
        if tipo is not None:
            claves = [v.c_tipo.itemData(i) for i in range(v.c_tipo.count())]
            if tipo not in claves:
                return {"ok": False, "motivo": "tipo no válido: %s (valen %s)" % (tipo, claves)}
            i = claves.index(tipo)
            v.c_tipo.setCurrentIndex(i)
            try:
                v.seg_tipo.poner(i)
            except Exception:
                pass
        if fecha is not None:                    # (3-dic) la fecha del evento: AAAA-MM-DD o DD/MM/AAAA; «» la quita
            import datetime
            import re
            t = str(fecha).strip()
            m = re.match(r"^(\d{1,2})\D(\d{1,2})\D(\d{4})$", t)
            try:
                iso = (datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m
                       else datetime.date.fromisoformat(t)).isoformat() if t else ""
            except ValueError:
                return {"ok": False, "motivo": "fecha no válida: %s (AAAA-MM-DD o DD/MM/AAAA)" % t}
            motor.poner_datos_evento({"fecha_evento": iso})
        for campo, valor in ((v.e_nombre, nombre), (v.e_frase, frase), (v.e_fecha, tarjeta_final)):
            if valor is not None:
                campo.setText(str(valor).strip())
        v._guardar()
        return {"ok": True, "evento": {"nombre": v.e_nombre.text(), "tipo": v.c_tipo.currentData(),
                                       "frase": v.e_frase.text(), "tarjeta_final": v.e_fecha.text(),
                                       "fecha": motor.fecha_evento() or ""}}
    return _y_foto(hacer)


def plantillas():
    v = _SERVIDOR["ventana"]

    def leer():
        h = v._datos_modo_horizontal() if hasattr(v, "_datos_modo_horizontal") else {}
        pl = getattr(v, "plantillas", None)
        import motor
        return {"horizontal": {"modo": h.get("modo"), "elegidas": h.get("pl") or [],
                               "disponibles": [{"clave": f[0], "nombre": f[1], "dura_y_pesa": f[2]}
                                               for f in h.get("plantillas") or []]},
                "vertical": {"categoria": motor.categoria_plantillas(v.est),
                             "marcadas": sorted(getattr(pl, "marcadas", None) or []),
                             "disponibles": [i.get("nombre") for i in getattr(pl, "infos", None) or []]}}
    return _en_ventana(leer)


def elegir_plantillas(modo=None, horizontal=None, verticales=None, categoria=None):
    v = _SERVIDOR["ventana"]

    def hacer():
        if _ocupado(v):
            return _ocupado(v)
        hechos = []
        if categoria is not None:
            if categoria not in ("xv", "boda"):
                return {"ok": False, "motivo": "categoría: xv o boda"}
            v._categoria_plantillas(categoria)
            hechos.append("categoria=%s" % categoria)
        if modo is not None or horizontal is not None:
            actual = v._datos_modo_horizontal()
            m = modo or actual.get("modo") or "auto"
            if m not in ("auto", "plantilla", "ambos"):
                return {"ok": False, "motivo": "modo: auto, plantilla o ambos"}
            claves = {f[0] for f in actual.get("plantillas") or []}
            pl = list(horizontal if horizontal is not None else actual.get("pl") or [])
            fuera = [c for c in pl if c not in claves]
            if fuera:
                return {"ok": False, "motivo": "plantillas horizontales que no existen: %s (hay %s)" % (fuera, sorted(claves))}
            if m != "auto" and not pl:
                return {"ok": False, "motivo": "con «%s» elige al menos una plantilla horizontal" % m}
            v._poner_modo_horizontal(m, pl)
            hechos.append("horizontal=%s %s" % (m, pl))
        if verticales is not None:
            disp = {i.get("nombre") for i in getattr(v.plantillas, "infos", None) or []}
            fuera = [n for n in verticales if n not in disp]
            if fuera:
                return {"ok": False, "motivo": "verticales que no existen en la categoría: %s" % fuera}
            v.plantillas.elegidas(sorted(verticales))
            v._plantillas_elegidas(sorted(verticales))
            hechos.append("verticales=%s" % sorted(verticales))
        return {"ok": True, "hecho": hechos}
    return _y_foto(hacer)


def abrir_en_davinci(video):
    import motor
    v = _SERVIDOR["ventana"]
    ev = motor.leer_estado().get("evento")
    editables = motor.videos_editables(ev) if ev else []

    def hacer():
        if _ocupado(v):
            return _ocupado(v)
        if editables and video not in editables:
            return {"ok": False, "motivo": "ese video no está: %s" % editables}
        v._editar_en_davinci(video=video or None)
        return {"ok": True, "mensaje": "abriendo en DaVinci %s" % (video or "la línea del evento")}
    return _y_foto(hacer)


def renderizar_editado(videos=None):
    import motor
    v = _SERVIDOR["ventana"]
    ev = motor.leer_estado().get("evento")
    editables = motor.videos_editables(ev) if ev else []
    elegidos = list(videos or editables)

    def hacer():
        if _ocupado(v):
            return _ocupado(v)
        if not ev:
            return {"ok": False, "motivo": "todavía no hay ningún evento armado"}
        fuera = [x for x in elegidos if editables and x not in editables]
        if fuera or not elegidos:
            return {"ok": False, "motivo": "videos que se pueden renderizar: %s" % editables}
        v._renderizar_editado(elegidos=elegidos)
        return {"ok": v.trabajo is not None, "mensaje": "renderizando lo editado: %s" % elegidos}
    return _y_foto(hacer)


def abrir_carpeta():
    import motor
    ev = motor.leer_estado().get("evento")
    if not ev:
        return {"ok": False, "motivo": "todavía no hay ningún evento"}
    d = rutas.carpeta_terminado(ev)
    if not os.path.isdir(d):
        return {"ok": False, "motivo": "aún no existe: %s" % d}
    rutas.abrir(d)
    return {"ok": True, "carpeta": d}


ESPERAR_MAX_S = 600


def esperar(segundos=120):
    """(2-dic, «mejora su rapidez») Espera, sin preguntar a cada rato, a que el trabajo en curso termine o se detenga
    (como mucho «segundos», hasta 10 min); si no trabaja, contesta ya. Devuelve el estado y si terminó."""
    segundos = max(1.0, min(float(segundos or 120), ESPERAR_MAX_S))
    t0 = time.time()
    e = estado()
    if not e.get("trabajando"):
        return dict(e, termino=True, espero_s=0.0)
    while time.time() - t0 < segundos:
        time.sleep(0.5)
        d = _FOTO["d"] if _FOTO["d"] is not None and time.time() - _FOTO["t"] < FOTO_VALE_S else None
        if d is not None and not d.get("trabajando"):
            break
        if d is not None and d.get("esperando_a_la_persona"):
            break                                      # un aviso espera a la persona: que lo sepa quien pregunta
    e = estado()
    return dict(e, termino=not e.get("trabajando"), espero_s=round(time.time() - t0, 1))


def videos():
    import motor
    ev = motor.leer_estado().get("evento")
    if not ev:
        return {"evento": None, "videos": []}
    d = rutas.videos_terminados(ev)
    out = []
    try:
        for f in sorted(os.listdir(d)):
            if f.lower().endswith((".mp4", ".mov")):
                p = os.path.join(d, f)
                out.append({"archivo": p, "mb": round(os.path.getsize(p) / 1e6, 1)})
    except OSError:
        pass
    try:
        editables = motor.videos_editables(ev)
    except Exception:
        editables = []
    return {"evento": ev, "carpeta": d, "videos": out, "editables": editables}


# --------------------------------------------------------------------------------------------------- MCP (tools)
HERRAMIENTAS = [
    {"name": "estado", "description": "Qué está haciendo Tráiler automático: si trabaja, el paso (Analizar, IA y oído, "
     "Armar, Revisar, Renderizar, Masterizar), lo que hace ahora, el progreso (0-1, por el tiempo estimado de cada "
     "paso: el render pesa mucho), la hora de fin, el evento, si hay un armado a medias para continuar, el último "
     "error y los videos del último armado.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "armar", "description": "Empieza el armado (como pulsar ▶) con el material ya cargado: analiza, arma en "
     "DaVinci Resolve y renderiza. Sin argumentos usa lo elegido en la ventana. versiones y vertical vacías ([]) con "
     "plantillas elegidas (elegir_plantillas) = solo esas plantillas.",
     "inputSchema": {"type": "object", "properties": {
         "versiones": {"type": "array", "items": {"type": "string"},
                       "description": "duraciones horizontales: 1min, 3min, 15min, 30min"},
         "vertical": {"type": "array", "items": {"type": "string"}, "description": "duraciones verticales 9:16"},
         "render": {"type": "boolean", "description": "renderizar al terminar (de fábrica sí)"}}}},
    {"name": "continuar", "description": "Sigue el armado que quedó a medias (programa, DaVinci o PC cerrados): lo ya "
     "armado y renderizado no se repite.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "cancelar", "description": "Corta el trabajo en curso; lo ya armado queda en DaVinci.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "agregar_material", "description": "Agrega carpetas de fotos y videos del evento (como soltarlas en la "
     "ventana). La ventana puede pedir datos a la persona.",
     "inputSchema": {"type": "object", "properties": {"carpetas": {"type": "array", "items": {"type": "string"}}},
                     "required": ["carpetas"]}},
    {"name": "esperar", "description": "Espera (sin preguntar a cada rato) a que el trabajo en curso termine, falle o "
     "pida algo a la persona; como mucho «segundos» (de fábrica 120, hasta 600). Devuelve el estado y si terminó.",
     "inputSchema": {"type": "object", "properties": {"segundos": {"type": "integer", "default": 120}}}},
    {"name": "registro", "description": "Las últimas líneas del registro del programa (qué hizo y cuánto tardó cada paso).",
     "inputSchema": {"type": "object", "properties": {"lineas": {"type": "integer", "default": 80}}}},
    {"name": "videos", "description": "Los videos terminados del evento actual (ruta y tamaño) y los que se pueden "
     "abrir en DaVinci o renderizar de nuevo («editables»).", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "ajustes", "description": "Lee todos los ajustes: interruptores (igualar, ruido, nitidez, vert, datos, 4k, "
     "rescate, flujo = Optical Flow, super = Super Scale x2 Enhanced solo en las tomas que salen agrandadas, proxies, cache, liberar, api), nivel de ruido, voz original por versión, duraciones elegidas, datos del "
     "evento y modo horizontal.", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "cambiar_ajustes", "description": "Cambia ajustes como en la ventana (no con un trabajo en marcha). "
     "Ejemplo: {\"interruptores\": {\"4k\": true, \"nitidez\": false}, \"ruido\": 60, \"voz\": {\"15min\": true}, "
     "\"versiones\": [\"1min\", \"15min\"], \"vertical\": [\"1min\"]}. La API no se puede apagar desde aquí.",
     "inputSchema": {"type": "object", "properties": {
         "interruptores": {"type": "object", "additionalProperties": {"type": "boolean"}},
         "ruido": {"type": "integer", "minimum": 0, "maximum": 100},
         "voz": {"type": "object", "additionalProperties": {"type": "boolean"}},
         "versiones": {"type": "array", "items": {"type": "string"}},
         "vertical": {"type": "array", "items": {"type": "string"}}}}},
    {"name": "datos_evento", "description": "Pone los datos del evento: nombre(s) de la festejada o los novios, tipo "
     "(xv o boda), frase bajo el nombre, texto de la tarjeta final y la fecha del evento (AAAA-MM-DD: la de los títulos; "
     "«» vuelve a la del material). Lo vacío no cambia.",
     "inputSchema": {"type": "object", "properties": {"nombre": {"type": "string"}, "tipo": {"type": "string"},
                                                      "frase": {"type": "string"}, "fecha": {"type": "string"},
                                                      "tarjeta_final": {"type": "string"}}}},
    {"name": "plantillas", "description": "Las plantillas: horizontales (modo auto, plantilla o ambos y cuáles van) y "
     "verticales (categoría xv o boda, marcadas y disponibles).", "inputSchema": {"type": "object", "properties": {}}},
    {"name": "elegir_plantillas", "description": "Elige plantillas (no con un trabajo en marcha). modo: «auto» (el "
     "programa edita a las duraciones), «plantilla» (solo las elegidas) o «ambos». horizontal: claves de "
     "«plantillas» (p2 = Denis e Iris, t:<nombre>, l:<nombre>). verticales: nombres. categoria: xv o boda.",
     "inputSchema": {"type": "object", "properties": {
         "modo": {"type": "string", "enum": ["auto", "plantilla", "ambos"]},
         "horizontal": {"type": "array", "items": {"type": "string"}},
         "verticales": {"type": "array", "items": {"type": "string"}},
         "categoria": {"type": "string", "enum": ["xv", "boda"]}}}},
    {"name": "abrir_en_davinci", "description": "Abre en DaVinci, en Edición, el proyecto de UN video ya armado para "
     "retocarlo (nombre de «videos» > editables).", "inputSchema": {"type": "object", "properties": {
         "video": {"type": "string"}}, "required": ["video"]}},
    {"name": "renderizar_editado", "description": "Saca de nuevo los videos con lo retocado a mano en DaVinci, sin "
     "volver a armar (sin «videos»: todos los editables).", "inputSchema": {"type": "object", "properties": {
         "videos": {"type": "array", "items": {"type": "string"}}}}},
    {"name": "abrir_carpeta", "description": "Abre en el Explorador la carpeta de los videos terminados del evento.",
     "inputSchema": {"type": "object", "properties": {}}},
]


def _llamar(nombre, args):
    args = args or {}
    if nombre == "estado":
        return estado()
    if nombre == "armar":
        return armar(args.get("versiones"), args.get("vertical"), args.get("render"))
    if nombre == "continuar":
        return continuar()
    if nombre == "cancelar":
        return cancelar()
    if nombre == "agregar_material":
        return material(args.get("carpetas"))
    if nombre == "esperar":
        return esperar(args.get("segundos") or 120)
    if nombre == "registro":
        return {"lineas": _ultimas_lineas(max(1, min(1000, int(args.get("lineas") or 80))))}
    if nombre == "videos":
        return videos()
    if nombre == "ajustes":
        return ajustes()
    if nombre == "cambiar_ajustes":
        return cambiar_ajustes(args.get("interruptores"), args.get("ruido"), args.get("voz"), args.get("versiones"),
                               args.get("vertical"))
    if nombre == "datos_evento":
        return datos_evento(args.get("nombre"), args.get("tipo"), args.get("frase"), args.get("tarjeta_final"),
                            args.get("fecha"))
    if nombre == "plantillas":
        return plantillas()
    if nombre == "elegir_plantillas":
        return elegir_plantillas(args.get("modo"), args.get("horizontal"), args.get("verticales"), args.get("categoria"))
    if nombre == "abrir_en_davinci":
        return abrir_en_davinci(args.get("video"))
    if nombre == "renderizar_editado":
        return renderizar_editado(args.get("videos"))
    if nombre == "abrir_carpeta":
        return abrir_carpeta()
    raise KeyError(nombre)


def _mcp(msg):
    """Un mensaje JSON-RPC de MCP -> respuesta (o None si es una notificación)."""
    metodo, ident = msg.get("method"), msg.get("id")
    if ident is None:
        return None                                    # notificaciones (initialized, cancelled...): nada que decir

    def ok(res):
        return {"jsonrpc": "2.0", "id": ident, "result": res}
    if metodo == "initialize":
        return ok({"protocolVersion": (msg.get("params") or {}).get("protocolVersion") or VERSION_MCP,
                   "capabilities": {"tools": {"listChanged": False}},
                   "serverInfo": {"name": "trailer-automatico", "version": _version()},
                   "instructions": "Controla Tráiler automático (arma tráilers de eventos en DaVinci Resolve). Mira "
                                   "«estado» antes de «armar»; «registro» dice qué hace y cuánto tarda cada paso."})
    if metodo == "ping":
        return ok({})
    if metodo == "tools/list":
        return ok({"tools": HERRAMIENTAS})
    if metodo == "tools/call":
        p = msg.get("params") or {}
        try:
            res = _llamar(p.get("name"), p.get("arguments"))
            return ok({"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, indent=1)}],
                       "isError": isinstance(res, dict) and res.get("ok") is False})
        except KeyError:
            return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32602, "message": "herramienta desconocida"}}
        except Exception as ex:
            return ok({"content": [{"type": "text", "text": "Error: %s" % ex}], "isError": True})
    return {"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": "método no soportado: %s" % metodo}}


# ------------------------------------------------------------------------------------------------ servidor HTTP
class _Manejador(BaseHTTPRequestHandler):
    server_version = "TrailerAutomatico"
    protocol_version = "HTTP/1.1"      # (2-dic, «mejora su conexión») la conexión se reutiliza: sin abrir una por llamada

    def log_message(self, *_a):                         # sin ruido en la consola
        pass

    def _responder(self, codigo, cuerpo=None, tipo="application/json"):
        datos = b"" if cuerpo is None else json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo + "; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if datos:
            self.wfile.write(datos)

    def _permitido(self):
        origen = self.headers.get("Origin")
        # (17-dic, auditoría) con startswith pasaba «http://localhost.otro-sitio.com»: el ANFITRIÓN exacto (la clave
        # sigue protegiendo igual)
        anfitrion = ""
        if origen:
            try:
                from urllib.parse import urlsplit
                u = urlsplit(origen)
                anfitrion = (u.hostname or "") if u.scheme in ("http", "https") else ""
            except ValueError:
                anfitrion = ""
        if origen and anfitrion not in ("127.0.0.1", "localhost", "::1"):
            self._responder(403, {"error": "desde una página web, no"})
            return False
        dada = (self.headers.get("Authorization") or "").replace("Bearer ", "", 1).strip() or \
            (self.headers.get("X-Clave") or "").strip()
        if not dada or not secrets.compare_digest(dada, _SERVIDOR.get("clave") or ""):
            self._responder(401, {"error": "falta la clave (Ajustes > API)"})
            return False
        return True

    def _json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0:
            return {}
        return json.loads(self.rfile.read(min(n, 1 << 20)).decode("utf-8") or "{}")

    def do_GET(self):
        if not self._permitido():
            return
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path == "/api/estado":
                return self._responder(200, estado())
            if u.path == "/api/esperar":
                return self._responder(200, esperar(float((q.get("segundos") or ["120"])[0])))
            if u.path == "/api/registro":
                return self._responder(200, {"lineas": _ultimas_lineas(int((q.get("lineas") or ["80"])[0]))})
            if u.path == "/api/videos":
                return self._responder(200, videos())
            if u.path == "/api/ajustes":
                return self._responder(200, ajustes())
            if u.path == "/api/plantillas":
                return self._responder(200, plantillas())
            if u.path == "/mcp":
                return self._responder(405, {"error": "este servidor MCP no abre un flujo SSE: usa POST"})
            return self._responder(404, {"error": "no existe", "rutas": ["/api/estado", "/api/armar", "/api/continuar",
                                                                          "/api/cancelar", "/api/material",
                                                                          "/api/registro", "/api/videos", "/mcp"]})
        except Exception as ex:
            return self._responder(500, {"error": str(ex)})

    def do_POST(self):
        if not self._permitido():
            return
        u = urlparse(self.path)
        try:
            cuerpo = self._json()
        except ValueError:
            return self._responder(400, {"error": "JSON no válido"})
        try:
            if u.path == "/mcp":
                if isinstance(cuerpo, list):
                    res = [r for r in (_mcp(m) for m in cuerpo) if r is not None]
                    return self._responder(200, res) if res else self._responder(202)
                res = _mcp(cuerpo)
                return self._responder(200, res) if res is not None else self._responder(202)
            if u.path == "/api/armar":
                return self._responder(200, armar(cuerpo.get("versiones"), cuerpo.get("vertical"), cuerpo.get("render")))
            if u.path == "/api/continuar":
                return self._responder(200, continuar())
            if u.path == "/api/cancelar":
                return self._responder(200, cancelar())
            if u.path == "/api/material":
                return self._responder(200, material(cuerpo.get("carpetas")))
            if u.path in ("/api/ajustes", "/api/plantillas", "/api/datos_evento", "/api/abrir_en_davinci",
                          "/api/renderizar_editado", "/api/abrir_carpeta"):
                nombre = {"/api/ajustes": "cambiar_ajustes", "/api/plantillas": "elegir_plantillas"}.get(
                    u.path, u.path.rsplit("/", 1)[1])
                return self._responder(200, _llamar(nombre, cuerpo))
            return self._responder(404, {"error": "no existe"})
        except Exception as ex:
            return self._responder(500, {"error": str(ex)})

    def do_DELETE(self):                                  # fin de sesión MCP: no hay nada que cerrar
        if self._permitido():
            self._responder(200, {})


# ------------------------------------------------------------------------------------------- encender y apagar
class _Servidor(ThreadingHTTPServer):
    """(2-dic, VISTO en una prueba: con el programa instalado ya escuchando en 8765, otro servidor se abrió en el MISMO
    puerto —Windows lo deja con SO_REUSEADDR— y las llamadas se repartían entre los dos: unas «sin clave») el puerto es
    EXCLUSIVO: si está ocupado, encender() prueba el siguiente."""
    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self):
        import socket
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def encendida():
    return _SERVIDOR.get("http") is not None


def encender(ventana):
    """Enciende la API (desde el hilo de la ventana). Devuelve la dirección o lanza el motivo."""
    if encendida():
        return direccion()
    from PySide6.QtCore import QObject, Signal

    class Puente(QObject):
        pedir = Signal(object)

        def __init__(self):
            super().__init__()
            self.pedir.connect(self._hacer)

        def _hacer(self, caja):
            try:
                caja["res"] = caja["fn"]()
            except Exception as ex:
                caja["err"] = ex
            finally:
                caja["listo"].set()
    import motor
    est = motor.leer_estado()
    base = int(est.get("api_puerto") or PUERTO)
    http, ultimo = None, None
    for p in range(base, base + 10):                    # si el puerto está ocupado, el siguiente
        try:
            http = _Servidor(("127.0.0.1", p), _Manejador)
            break
        except OSError as ex:
            ultimo = ex
    if http is None:
        raise RuntimeError("no hay un puerto libre entre %d y %d (%s)" % (base, base + 9, ultimo))
    http.daemon_threads = True
    _SERVIDOR.update(http=http, puente=Puente(), ventana=ventana, puerto=http.server_address[1], clave=clave(est))
    from PySide6.QtCore import QTimer
    tomar_foto()
    reloj = QTimer(_SERVIDOR["puente"])                 # (2-dic) la foto del estado, cada segundo (hilo de la ventana)
    reloj.timeout.connect(tomar_foto)
    reloj.start(1000)
    _SERVIDOR["reloj"] = reloj
    _SERVIDOR["hilo"] = threading.Thread(target=http.serve_forever, daemon=True, name="api")
    _SERVIDOR["hilo"].start()
    _anotar_archivo()
    return direccion()


def apagar():
    http = _SERVIDOR.get("http")
    reloj = _SERVIDOR.get("reloj")
    if reloj is not None:
        reloj.stop()
    _FOTO.update(d=None, t=0.0)
    _SERVIDOR.update(http=None, hilo=None, reloj=None)
    if http is not None:
        threading.Thread(target=lambda: (http.shutdown(), http.server_close()), daemon=True).start()
