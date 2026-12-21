# -*- coding: utf-8 -*-
"""
progreso.py - (23-nov) Lo que lleva cada paso, lo que falta y lo que esta haciendo ahora (pantalla de trabajo).

La persona (23-nov): «mejora el proceso, ya que se mantiene el tiempo igual y no sé si está avanzando... que indique
el proceso de cada paso». VISTO en su registro (boda de 654 archivos sin analizar, 20:07-20:27): las personas, la IA y
el oido tardaron 15 min y en todo ese rato la barra se quedo en 11 % (solo contaba «  N/M  archivo»), «faltan X min»
casi no cambiaba (salia de ese 11 %) y la linea de lo que hacia estaba oculta mientras trabaja.

Sin Qt (se prueba repitiendo un registro real con sus horas): lee lo mismo que va al registro (linea) y el avance del
motor (avance), y estado(t) da:
  - cada paso: hecho / activo / pendiente, un detalle corto («40 de 57», «62 %»), su avance (0-1; -1 = sin cuenta),
    desde cuando corre (la ventana cuenta los segundos) o cuanto tardo;
  - el avance de todo (0-1) POR TIEMPO: cada paso pesa lo que se estima que tarda (motor.estimar_partes);
  - lo que falta: lo que le queda al paso de ahora, a la velocidad a la que de verdad va, mas lo estimado de los que
    vienen; la hora de fin se suaviza (no salta con cada linea);
  - «ahora»: lo que esta haciendo, en una linea.
"""
import math
import re
import time

MIN_EST = 20.0                # ningun paso que de verdad corre se estima en menos (los de 0 s: material ya analizado)
SUAVE_S = 20.0                # la hora de fin se acerca a la nueva en ~20 s (no salta de minuto en minuto)
EST_VERTICAL_SOLO = 150.0     # el vertical de 1 min que se agrega solo (23-nov, medido: 213 s con su analisis; 91 s eran
#                               «Terminando de reconocer a las personas»)
EST_PLANTILLA = 26.0          # cada plantilla de referencia (23-nov, medido: 4 en 104 s)
DUR_DEFECTO = 180.0           # s de video de una version sin duracion conocida (una plantilla)
_CUENTA = re.compile(r"^\s*(\d+)/(\d+)\s+(\S.*)$")                                   # «  605/654  DSC_4998.MP4»
_PISTA = re.compile(r"^\s*(personas|IA revisión|IA detalle|IA fin|IA lenta|IA|oído)\s+(\d+)/(\d+)\b\s*(.*)$")   # «  IA 10/57  X.MP4: ...»
_LISTA = re.compile(r"^(.*?) lista: \d+ (?:clips|planos)")                         # «... 1 MIN lista: 58 clips»
_RENDER = re.compile(r"^\s*(?:\d+ s\s+)?(.+?) (\w+) (\d+)%\s*$")                   # «  95 s  1min Rendering 45%»
_ESTADOS_RENDER = ("Rendering", "Complete", "Ready", "Queued", "Failed", "Cancelled")
_FONDO_LISTO = re.compile(r" Ready for background render( \d+%)\s*$", re.I)       # DaVinci 21: en la cola de fondo
_FONDO_ESTADO = re.compile(r" Background Render (\w+)( \d+%)\s*$", re.I)        # «… Background Render Cancelled 0%»
_FIN_JOB = re.compile(r"^(.+?): (Complete|Failed|Cancelled)\s")                    # «… 3 MIN: Complete  C:\…»
_VIDEO = re.compile(r"\.(mp4|mov|mxf|m4v|avi|mts|m2ts|mkv|insv|lrv|3gp|webm)\b", re.I)
# «IA y oído»: tres pistas a la vez; lo que pesa cada una (medido 23-nov, boda de 654 archivos: 265 / 850 / 713 s)
# (2-dic) «detalle»: Florence-2 + Qwen3 + X-CLIP (analizar_material._Detalle; medido 2-dic, boda de 394 fotos: 302 s)
# (8-dic) «fin»: la IA grande mira cada toma de principio a fin DESPUÉS de lo demás (boda del 27-nov, 161 tomas:
# 643 s la primera vista + 2632 s cuadro por cuadro; el pase entero, unos 10 s por toma): cuenta desde el principio,
# o el paso llegaría al 100 % y se quedaría ahí media hora
# (16-dic, mejora 2319) «lenta»: la IA grande revisa cada medio segundo lo que puede ir en cámara lenta (revision_lenta;
# boda 13-dic: 3979 cuadros de 39 tomas en 37 min, con el material ya analizado: la página se quedaba en «Analizar 0 %»)
PESO_PISTA = {"personas": 1.0, "vista": 2.5, "oido": 2.0, "detalle": 1.5, "fin": 1.2, "lenta": 2.5}
_NOMBRE_PISTA = {"personas": "personas", "IA": "ia", "IA revisión": "revision", "IA detalle": "detalle", "IA fin": "fin",
                 "IA lenta": "lenta", "oído": "oido"}


def duracion(s):
    """«40 s», «12 min», «1 h 05 min»."""
    s = max(0, int(round(s)))
    if s < 60:
        return "%d s" % s
    m = int(round(s / 60.0))
    return "%d min" % m if m < 60 else "%d h %02d min" % (m // 60, m % 60)


def falta(s):
    """«faltan 18 min», «falta 1 min», «falta 1 h 05 min»."""
    if s < 60:
        return "falta menos de 1 min"
    m = int(round(s / 60.0))
    if m >= 60:
        return "falta %d h %02d min" % (m // 60, m % 60)
    return "falta 1 min" if m == 1 else "faltan %d min" % m


def _num(texto, patron):
    a = re.search(patron, texto)
    return int(a.group(1)) if a else None


def _corto(m, largo=118):
    """Una linea del registro para la persona: sin «== ==», con «…» y sin espacios de sobra."""
    s = re.sub(r"\s+", " ", str(m)).strip()
    if s.startswith("== ") and s.endswith(" =="):
        s = s[3:-3]
    s = s.replace("...", "…")
    if len(s) > largo:
        s = s[:largo - 1].rstrip(" ,.;:·") + "…"
    return s


def _version(etq):
    """«1min» -> «1 min», «VERTICAL 1min» -> «vertical 1 min»; (2-dic) una plantilla, como su tarjeta:
    «HORIZONTAL 3 HORIZONTAL» -> «Horizontal 3»."""
    if not re.search(r"\d+min$", etq):
        e = re.sub(r" HORIZONTAL$", "", etq)
        return e[:1] + e[1:].lower()
    s = re.sub(r"(\d+)min\b", r"\1 min", etq)
    return s.replace("VERTICAL", "vertical")


# (23-nov, la persona: «que el proceso que indica los tiempos sea más conciso y no se quede parado») Lo que dice el
# trabajo es para el registro (rutas, medidas, avisos largos: 77 letras de media y hasta 118 en la corrida del 23-nov).
# La persona ve UNA frase corta de lo que se hace ahora: (como empieza la linea, lo que se muestra). "" = no se muestra
# (queda lo de antes); {v} = la version que se arma; lo que no esta en la lista y es largo o tecnico tampoco se muestra.
AHORA_MAX = 64
_FRASES = (
    ("Material YA ANALIZADO", "Material ya analizado"), ("Recuperé el análisis", "Análisis recuperado del material"),
    ("== Analizando material", "Revisando fotos y videos"), ("Analizando ", "Revisando fotos y videos"),
    ("Reconociendo a las personas", "Reconociendo a las personas"),
    ("Terminando de reconocer", "Reconociendo a las personas"), ("Personas reconocidas", "Personas reconocidas"),
    ("El oído termina", "El oído termina de escuchar"), ("Clasificacion automatica", "Ordenando por momentos"),
    ("== Plan previo", "Planeando cada versión"), ("== Plan (", "Planeando cada versión"),
    ("== Conectando con DaVinci", "Conectando con DaVinci"), ("Abriendo DaVinci", "Abriendo DaVinci"),
    ("Esperando a DaVinci", "Abriendo DaVinci"), ("DaVinci contestó", "DaVinci listo"),
    ("Abriendo el proyecto", "Abriendo el proyecto"), ("Archivos reenlazados", "Material enlazado en DaVinci"),
    ("== Armando timelines", "Armando las versiones"), ("Media pool: ", "Ordenando el media pool"),
    ("Metadatos en DaVinci", "Ordenando el media pool"), ("Personas (IA de DaVinci)", "Personas reconocidas"),
    ("Escuchando ", "DaVinci escucha votos y brindis"), ("Ritmo: ", "Midiendo el ritmo de la música"),
    ("Música propia", "{v} · música"), ("color medido", "{v} · color plano por plano"),
    ("Estabilizados", "{v} · estabilizando"), ("Overlays de luz", "{v} · luces y destellos"),
    ("Ambiente real", "{v} · sonido"), ("SFX", "{v} · sonido"), ("texto detrás", "{v} · títulos"),
    ("ruido quitado", "{v} · limpiando el ruido"),
    ("== Formato vertical", "Armando el vertical"), ("== Plantillas", "Armando tus plantillas"),
    ("== Preparando las plantillas", "Preparando tus plantillas"), ("Preparando la plantilla", None),
    ("DaVinci dejó de responder", "DaVinci no respondía: me conecto de nuevo"),
    ("Renderizando ", "Renderizando"), ("== Renderizando", "Renderizando"), ("Memoria de video libre", "Renderizando"),
    ("== Masterizando", "Dejando el audio listo"), ("Audio masterizado", "Audio listo"),
    ("Imagen ", "Revisando la imagen"), ("Audio de ", "Revisando el audio"), ("Escuchando el audio", "Revisando el audio"),
    ("Revisando con IA", "La IA revisa los videos"), ("Revision con IA", "La IA revisó los videos"),
    ("Proxies", "Haciendo proxies para editar"), ("Haciendo proxies", "Haciendo proxies para editar"),
    ("Haciendo la plantilla", "Guardando las plantillas de DaVinci"), ("Videos en:", "Videos listos"),
    ("LISTO:", "Video terminado"), ("Listo en", ""),
)
_CALLADAS = ("Carpeta de trabajo", "Instalacion", "Metadatos escritos", "Midiendo", "Aviso", "AVISO", "VIGIA", "Zonas",
             "Lo que DaVinci", "Renombrados", "Prioridad", "Con el video que hay", "Hay ", "▶", "[preanalisis]",
             "MAQUILLAJE ", "IGLESIA ", "FIESTA ", "Formato vertical", "La IA local", "El oído escuchó", "plantilla:",
             "1min", "3min", "15min", "30min", "45min", "VERTICAL ", "Orden del media pool", "DaVinci quedó", "== Terminado",
             # (1.9.33, la persona: «los procesos de cada paso… son muy falsos») lo interno no se muestra como si fuera
             # lo que hace: avisos de la ventana, la IA que se eligio, detalles del armado y las lecturas de plantillas
             "La ventana", "IA local para", "nitidez", "Plantilla «", "Ritmo con IA", "Voz:", "Música propia",
             "Ruido:", "Licencia", "Tarea de", "Liberando", "Registro limpiado", "Plantillas de ")


def humano(m, v=""):
    """La frase corta que ve la persona por una linea del trabajo; None = esa linea no se muestra."""
    s = re.sub(r"\s+", " ", str(m)).strip()
    if not s:
        return None
    if s.startswith("toma ") and " | " in s:          # (3-dic) el veredicto de cada toma: lo enseña su escena, no aquí
        return None
    if s.startswith(("capitulos ", "capitulo ")) and " | " in s:    # (3-dic, propuesta 5) los capítulos: su escena
        return None
    a = re.match(r"^copia (\d+)/(\d+)\s+([\d.]+) de ([\d.]+) GB", s)   # (3-dic) de la memoria USB a la PC
    if a:
        return "Copiando de la memoria USB · %s de %s GB" % (a.group(3).replace(".", ","), a.group(4).replace(".", ","))
    if s.startswith("Copiando el material de la memoria USB"):
        return "Copiando tu material de la memoria USB a la PC"
    a = re.match(r"^(\d+)/(\d+) escuchados", s)
    if a:
        return "DaVinci escucha · %s de %s" % a.groups()
    a = re.search(r"VIDEO FINAL (HORIZONTAL|VERTICAL) (\d+) MIN(.*)$", s)
    if a:
        cual = ("vertical " if a.group(1) == "VERTICAL" else "") + "%s min" % a.group(2)
        resto = a.group(3)
        if " lista:" in resto:
            return _mayus("%s armado · %s clips" % (cual, (re.search(r"(\d+) clips", resto) or re.search(r"(\d+)", resto)
                                                         ).group(1)))
        if "Complete" in resto:
            return _mayus("%s renderizado" % cual)
        if "encuadre" in resto:
            return "Armando %s · encuadre" % cual
        return None if len(resto) > 30 else _mayus(cual)
    a = re.match(r"^plantilla: (\d+) huecos", s)
    if a:
        return ""                                    # (la cuenta la pone Progreso: «Plantilla 2 de 4»)
    a = re.match(r"^proxies (enlazados )?(\d+)/(\d+)", s)
    if a:
        return "%s proxies · %s de %s" % ("Enlazando" if a.group(1) else "Haciendo", a.group(2), a.group(3))
    a = re.match(r"^Preparando la plantilla «(.+?)» \((\d+) de (\d+)\)", s)
    if a:                                            # (1.9.33) «Preparando la plantilla X · 1 de 2»
        return "Preparando «%s» · %s de %s" % (a.group(1).title(), a.group(2), a.group(3))
    for empieza, frase in _FRASES:
        if s.startswith(empieza):
            if not frase:
                return None
            return frase.replace("{v}", "Armando %s" % v if v else "Armando")
    if s.startswith(_CALLADAS) or ":\\" in s or str(m)[:1].isspace():
        return None
    s = s[3:-3] if s.startswith("== ") and s.endswith(" ==") else s
    s = s.replace("...", "…")
    return s if len(s) <= AHORA_MAX else None


def etiqueta(nombre_linea):
    """«XV ANA - VIDEO FINAL HORIZONTAL 3 MIN» -> «3min» (como rutas.etiqueta_de, sin importar rutas)."""
    e = str(nombre_linea).split(" - ")[-1].strip()
    m = re.match(r"VIDEO FINAL (VERTICAL |HORIZONTAL )?(\d+) MIN$", e, re.I)
    if m:
        return ("VERTICAL " if (m.group(1) or "").upper().startswith("V") else "") + "%smin" % m.group(2)
    return e


def _mayus(s):
    return s[:1].upper() + s[1:]


class Progreso:
    def __init__(self, pasos, etapas, estimados=None, versiones=(), t=None, videos_nuevos=0, saltar=(),
                 duraciones=None):
        """pasos: [(clave, nombre)] de la fila; etapas: [(texto del registro, clave)] = el paso que empieza;
        estimados: {clave: segundos}; versiones: lo que se arma (cuenta «Armar», el render y el masterizado);
        videos_nuevos: los videos sin analizar (al analizar, una foto tarda 0,02 s y un video ~5 s: cuentan ellos).
        saltar: (2-dic) los pasos que este trabajo no hace («Renderizar lo editado»: ni analiza, ni la IA, ni revisa):
        quedan «saltado», sin tiempo ni peso (antes salian «hechos» en 0 s).
        duraciones: (2-dic) {version: segundos de video}: el render pesa cada video por lo que dura (el de 30 min
        diez veces el de 3; antes valian igual y «faltan X min» saltaba al pasar de uno a otro)."""
        self.pasos = [c for c, _ in pasos]
        self.nombres = dict(pasos)    # (2-dic) clave -> nombre de la fila («Armar»): lo dice «estado» de la API
        self.etapas = list(etapas)
        self.saltar = {c for c in (saltar or ()) if c in self.pasos}
        self.est = {c: 0.0 if c in self.saltar else float((estimados or {}).get(c) or 0.0) for c in self.pasos}
        self.n_vers = max(1, len(versiones))
        self.versiones = [str(v) for v in versiones]
        # «Armar»: cuantas cosas se arman en total (versiones + el vertical que se agrega solo + las plantillas de
        # referencia) y cuantas plantillas van. (23-nov, VISTO: «1 de 1 · 66 %» quieto 6,5 min y «faltan 2 min» todo
        # ese rato, porque el vertical automatico y 4 plantillas no contaban)
        self.n_arm = self.n_vers
        self.plantillas = (0, 0)      # (las que ya empezaron, las que son)
        self.plantillas_hechas = 0    # (2-dic) al continuar: las armadas antes del corte
        self.vertical_solo = False
        self._hito = None             # cuando se armo lo ultimo (entre hito e hito el avance sigue andando)
        self.n_vid = max(0, int(videos_nuevos or 0))
        self.inicio = time.time() if t is None else float(t)
        self.estado_paso = {c: "saltado" if c in self.saltar else "pendiente" for c in self.pasos}
        self.sin_hacer = set()        # los que quedaron atras sin correr
        self.desde, self.hasta = {}, {}
        self.cuenta = (0, 0)          # «Analizar»: archivos (n, total)
        self.vids = set()             # «Analizar»: videos ya contados
        self.pistas = {}              # «IA y oído»: pista -> {n, total, fin, t0, tn, paso}
        self.espera_fin = False       # (8-dic) con la IA grande viene después el pase «de principio a fin»
        self.listas = set()           # «Armar»: versiones ya armadas
        self.davinci = False          # «Armar»: DaVinci ya contesto (antes: abriendolo)
        self.render = 0.0             # 0-1: lo mas alto entre el avance del motor y la cola de render de DaVinci
        self.partes = {}              # cola de render: version -> 0-1
        # (2-dic, VISTO en «Renderizar lo editado» de 3 videos: sale UNO a la vez —render, audio, revision— y con el
        # primero «Complete» el render quedaba al 100 % y la fila pasaba a «Masterizar» mientras el de 30 min seguia
        # renderizando 40 min) cuantos videos salen del render y cuales ya salieron (bien o mal)
        self.n_render = 0             # 0 = aun no se sabe: las versiones
        self.salidos = set()
        self.a_render = set()         # los que se mandaron a la cola (de todas las tandas)
        self._por_video = False       # «Renderizar lo editado»: una tanda por video
        self.dur = {str(k): float(v) for k, v in (duraciones or {}).items() if v}
        self.orden_render = []        # en que orden salen (la cola de DaVinci o una tanda tras otra)
        self.t_salio = {}             # version -> cuando salio del render
        self.master = 0               # videos con el audio masterizado
        self.ahora = "Empezando…"
        self.f = 0.0
        self.terminado = None
        self._fin = self._t_fin = None
        self._activar(next((c for c in self.pasos if c not in self.saltar), self.pasos[0]), self.inicio)

    # ---------------------------------------------------------------- lo que llega
    def _activar(self, c, t):
        for k in self.pasos[:self.pasos.index(c)]:     # los de antes quedan hechos (como la fila de la ventana)
            if k in self.saltar:
                continue
            if self.estado_paso[k] == "activo":
                self.hasta[k] = t
            if self.estado_paso[k] == "pendiente":   # (2-dic) no corrio: no hacia falta (material ya analizado)
                self.sin_hacer.add(k)
            if self.estado_paso[k] in ("pendiente", "activo"):
                self.estado_paso[k] = "hecho"
        self.estado_paso[c] = "activo"
        self.desde[c] = t

    def activo(self):
        return next((c for c in self.pasos if self.estado_paso[c] == "activo"), None)

    def _i_activo(self):
        c = self.activo()
        if c is not None:
            return self.pasos.index(c)
        return max([i for i, k in enumerate(self.pasos) if self.estado_paso[k] == "hecho"] or [-1])

    def total_render(self):
        """Cuantos videos salen del render en este trabajo."""
        return max(1, self.n_render or self.n_vers, len(self.a_render), len(self.salidos))

    def _render_pendiente(self):
        """True mientras quede algun video por salir del render (o el render aun no empezo)."""
        return len(self.salidos) < self.total_render()

    def _peso(self, etq):
        if etq in self.dur:
            return self.dur[etq]
        a = re.search(r"(\d+)\s*min$", etq)
        return int(a.group(1)) * 60.0 if a else DUR_DEFECTO

    def _universo(self):
        """Los videos que salen del render, en su orden (los que aun no se anuncian: las versiones)."""
        orden = list(self.orden_render)
        for e in list(self.partes) + sorted(self.salidos):
            if e not in orden:
                orden.append(e)
        for e in self.versiones:
            if len(orden) >= self.total_render():
                break
            if e not in orden:
                orden.append(e)
        return orden

    def _f_render_cola(self):
        """El avance del render pesado por lo que dura cada video (0-1), o None si aun no hay cola."""
        if not self.partes:
            return None
        u = self._universo()
        total = sum(self._peso(e) for e in u)
        falta = max(0, self.total_render() - len(u)) * DUR_DEFECTO
        return min(1.0, sum(self._peso(e) * self.partes.get(e, 0.0) for e in u) / max(1.0, total + falta))

    def _poner_render(self):
        f = self._f_render_cola()
        if f is not None:
            self.render = max(self.render, min(0.99, f) if self._render_pendiente() else f)

    def _salio(self, etq, t=None):
        self.salidos.add(etq)
        self.partes[etq] = 1.0
        self.t_salio.setdefault(etq, time.time() if t is None else t)
        self._poner_render()

    def salen(self, t):
        """{version: hora (s de la epoca)} en que sale del render cada video que falta: lo que le queda al render
        repartido por lo que le falta a cada uno, en el orden en que salen. Vacio fuera del render."""
        if self.activo() != "render" or self.terminado is not None:
            return {}
        r = self._resto("render", t)
        u = [e for e in self._universo() if e not in self.salidos]
        resto = [(e, self._peso(e) * (1.0 - self.partes.get(e, 0.0))) for e in u]
        total = sum(x for _, x in resto)
        out, acum = {}, 0.0
        for e, x in resto:
            acum += x
            out[e] = t + r * (acum / total if total > 0 else 1.0)
        return out

    def linea(self, m, t=None):
        """Una linea de lo que va diciendo el trabajo (la misma que va al registro)."""
        t = time.time() if t is None else float(t)
        m = str(m)
        if self.terminado is not None or not m.strip():
            return
        a = _FIN_JOB.match(m)                         # «… VIDEO FINAL … 3 MIN: Complete  C:\…»: ESE video salio
        if a and " - " in a.group(1):
            self._salio(etiqueta(a.group(1)), t)
        for txt, c in self.etapas:                    # el paso que empieza (nunca hacia atras), como _paso_vista
            if txt in m:
                # (23-nov, VISTO: el audio de cada video se masteriza en cuanto ese video sale; con el primero la fila
                # pasaba a «Masterizar · 1 de 2» y ahi se quedaba 202 s mientras se renderizaba el siguiente)
                # (2-dic) y lo mismo con la revision de ese video («Escuchando el audio», «Revisando con IA»): mientras
                # quede un video por renderizar, «Masterizar» espera. «Proxies y plantillas» es ya el final: siempre
                espera = c == "master" and self.estado_paso.get("render") != "saltado" and \
                    not m.startswith("Proxies y plantillas") and self._render_pendiente()
                if c in self.estado_paso and self.estado_paso[c] != "saltado" and \
                        self.pasos.index(c) > self._i_activo() and not espera:
                    self._activar(c, t)
                break
        self._contar(m, t)

    def avance(self, pct, texto, t=None):
        """El avance(pct, texto) del motor: 45-95 es el render."""
        # (nunca el 100 % mientras quede un video por salir; con la cola a la vista manda ella: pesa por duracion)
        if 45 <= pct <= 96 and not self.partes:
            self.render = max(self.render, min(0.99 if self._render_pendiente() else 1.0, (pct - 45) / 50.0))
        self.linea(texto, t)

    def _pista(self, nombre, t, n=None, total=None, fin=False):
        p = self.pistas.get(nombre)
        if p is None:
            p = self.pistas[nombre] = {"n": 0, "total": 0, "fin": False, "t0": t, "tn": t, "paso": 0}
        if n is not None and n > p["n"]:
            p["paso"] = max(p["paso"], n - p["n"])  # cada cuanto avisa (personas de 100 en 100, la IA de 10 en 10)
            p["n"], p["tn"] = n, t
        if total:
            p["total"] = total
        if fin:
            p["fin"] = True

    def _texto_pistas(self):
        """«La IA revisa cada toma 40 de 57 · personas 600 de 654 · oído 30 de 48» (lo que aun corre)."""
        p, partes = self.pistas, []
        cuenta = lambda q: " %d de %d" % (q["n"], q["total"]) if q["total"] else ""
        if "revision" in p and not p["revision"]["fin"]:      # (23-nov) la cuenta va por cuadro (avanza parejo)
            partes.append("La IA revisa cuadro por cuadro" + (" ·" + cuenta(p["revision"]) if p["revision"]["total"]
                                                               else ""))
        elif "ia" in p and not p["ia"]["fin"]:
            partes.append("La IA mira cada toma" + cuenta(p["ia"]))
        if "detalle" in p and not p["detalle"]["fin"]:
            partes.append("La IA describe cada foto y video" + cuenta(p["detalle"]))
        if "fin" in p and not p["fin"]["fin"]:      # (8-dic) el pase de la IA grande: cuadros, cortes y veredicto
            partes.append("La IA mira cada toma de principio a fin" + cuenta(p["fin"]))
        if "lenta" in p and not p["lenta"]["fin"]:  # (16-dic, mejora 2319) cada medio segundo de lo que va en lento
            partes.append("La IA revisa la cámara lenta" + cuenta(p["lenta"]))
        for clave, nombre in (("personas", "personas"), ("oido", "oído")):
            if clave in p and not p[clave]["fin"]:
                partes.append(nombre + cuenta(p[clave]))
        return " · ".join(partes) if partes else None

    def _contar(self, m, t):
        a = _PISTA.match(m)
        if a:
            self._pista(_NOMBRE_PISTA[a.group(1)], t, int(a.group(2)), int(a.group(3)))
            self.ahora = self._texto_pistas() or self.ahora
            return
        a = _CUENTA.match(m)
        if a and "escuchados" not in m:
            n, total = int(a.group(1)), int(a.group(2))
            if total:
                self.cuenta = (n, total)
                archivo = a.group(3).split(" | ")[0].strip()      # (3-dic) sin la ficha medida
                if _VIDEO.search(archivo):
                    self.vids.add(archivo)
                self.ahora = "Revisando fotos y videos · %d de %d" % (n, total)
            return
        # las pistas de «IA y oído» que empiezan o terminan
        pista = False
        for empieza, nombre, total in (("Reconociendo a las personas", "personas", None),
                                       ("Viendo cada toma con la IA", "ia", r"(\d+) archivos"),
                                       ("La IA local revisa cada toma", "revision", None),
                                       ("La IA mira el detalle de cada toma", "detalle", r"(\d+) archivos"),
                                       ("La IA ve de principio a fin", "fin", r"a fin (\d+) tomas"),
                                       ("La IA revisa cada medio segundo", "lenta", None),
                                       ("El oído (earshot) escucha", "oido", r"escucha (\d+) tomas")):
            if m.startswith(empieza):
                self._pista(nombre, t, 0, _num(m, total) if total else None)
                dura = _num(m, r", unos (\d+) min\)") if nombre == "lenta" else None
                if dura:
                    self.pistas["lenta"]["dura"] = dura * 60.0
                if dura and self.activo() == "ia":
                    # (16-dic, mejora 2319) la revisión lenta dice cuánto tarda (37 min en la boda 13-dic): el paso se
                    # estima con eso y el % de todo avanza con ella (antes «IA y oído» contaba 2 min y el total se
                    # quedaba en 8 % media hora)
                    self.est["ia"] = max(self.est.get("ia", 0.0), (t - self.desde.get("ia", t)) + dura * 60.0)
                if nombre == "ia" and "gemma" in m.lower():
                    self.espera_fin = True
                pista = True
        for termina, nombre in (("Personas reconocidas", "personas"), ("La IA local vio", "ia"),
                                ("La IA local revisó", "revision"), ("El oído escuchó", "oido"),
                                ("La IA miró el detalle", "detalle"), ("De principio a fin (", "fin"),
                                ("Cámara lenta revisada", "lenta")):
            if m.startswith(termina):
                self._pista(nombre, t, fin=True)
                pista = True
        if self.activo() == "ia" and (pista or self.pistas):     # mientras corren: lo que lleva cada una
            resumen = self._texto_pistas()
            if resumen:
                self.ahora = resumen
                return
        # (2-dic) lo que sale del render: cuantos y cuales (tambien al continuar y en «Renderizar lo editado»)
        a = re.match(r"^Renderizando (\d+) timelines?: (.+)$", m)
        if a:
            for n in a.group(2).split(", "):
                self.a_render.add(etiqueta(n))
                self.partes.setdefault(etiqueta(n), 0.0)
                if etiqueta(n) not in self.orden_render:
                    self.orden_render.append(etiqueta(n))
            if not self._por_video:               # una sola cola: salen esos (y los ya renderizados antes del corte)
                self.n_render = len(self.a_render)
        a = re.match(r"^== Renderizando lo editado en su proyecto: (.+?) ==$", m)
        if a:                                     # de a uno, cada video desde su proyecto: salen todos esos
            self._por_video = True
            self.n_render = len([x for x in a.group(1).split(", ") if x.strip()])
        a = re.match(r"^Ya estaban renderizados antes del corte: (.+?)\. Falta", m)
        if a:
            for e in a.group(1).split(", "):
                self.a_render.add(e.strip())
                if e.strip() not in self.orden_render:
                    self.orden_render.append(e.strip())
                self._salio(e.strip(), t)
                self.master += 1                  # (ya salieron terminados: con su audio)
        # (2-dic) al continuar: lo armado antes del corte cuenta como armado
        a = re.match(r"^(.+?) ya estaba armada antes del corte", m)
        if a and a.group(1).strip() not in self.listas:
            self.listas.add(a.group(1).strip())
            self._hito = t
        if re.match(r"^La plantilla «.+?» ya estaba armada antes del corte", m):
            self.plantillas_hechas += 1
            self._hito = t
        # la cola de render de DaVinci: «  95 s  1min Rendering 45% | 3min Ready 0%» (cada parte, su version)
        partes = []
        for x in m.split(" | "):
            # (21-dic, VISTO en la prueba de todas las plantillas: DaVinci 21 da «Ready for background render» y
            # «Background Render Cancelled»: salía un video fantasma «… Background Render» que contaba como ya salido)
            x = _FONDO_LISTO.sub(r" Ready\1", x)
            x = _FONDO_ESTADO.sub(r" \1\2", x)
            r = _RENDER.match(x)
            if r and r.group(2) in _ESTADOS_RENDER:
                partes.append(r.groups())
        if partes:
            for etq, est, pct in partes:
                if etq not in self.orden_render:
                    self.orden_render.append(etq)
                if est == "Complete":
                    self._salio(etq, t)
                    continue
                # (21-dic) «Failed»/«Cancelled» en la cola no es que salió: el render lo reintenta (el final de cada
                # uno, bien o mal, lo dice «…: Complete|Failed» —_FIN_JOB— y el fin del trabajo)
                v = int(pct) / 100.0 if est == "Rendering" else 0.0
                self.partes[etq] = max(self.partes.get(etq, 0.0), v)
            self._poner_render()
            activa = next(((e, p) for e, s, p in partes if s == "Rendering"), None)
            if activa:
                self.ahora = "Renderizando %s · %s %%" % (_version(activa[0]), activa[1])
            return
        a = _LISTA.match(m)
        if a and a.group(1).strip() not in self.listas:
            self.listas.add(a.group(1).strip())
            self._hito = t
        if m.startswith(("DaVinci contestó", "Abriendo el proyecto", "Archivos reenlazados", "== Armando timelines")):
            if not self.davinci:
                self._hito = t
            self.davinci = True
        if "se arma tambien el VERTICAL" in m and not self.vertical_solo:      # el vertical que se agrega solo
            self.vertical_solo = True
            self.n_arm = max(self.n_arm, len(self.listas)) + 1
            self.est["armar"] = self.est.get("armar", 0.0) + EST_VERTICAL_SOLO
        if m.startswith("== Plantillas:"):                                     # «== Plantillas: A, B, C ==»
            n = len([x for x in m.strip("= ").partition(":")[2].split(",") if x.strip()])
            self.plantillas = (0, n)
            if len(self.listas) + n > self.n_arm:                              # (no venian en las versiones)
                self.est["armar"] = self.est.get("armar", 0.0) + EST_PLANTILLA * (len(self.listas) + n - self.n_arm)
                self.n_arm = len(self.listas) + n
            self._hito = t
        if re.match(r"^\s*plantilla: \d+ huecos", m) and self.plantillas[1]:
            self.plantillas = (min(self.plantillas[0] + 1, self.plantillas[1]), self.plantillas[1])
            self._hito = t
            self.ahora = "Armando tu plantilla %d de %d" % self.plantillas
            return
        if m.startswith("Audio masterizado"):
            self.master += 1
        try:
            h = humano(m, self._armando())
        except Exception:                             # una linea rara nunca tumba el avance: queda lo de antes
            h = None
        # (2-dic) «Renderizando» (el avance del motor, cada 5 s) no tapa «Renderizando 30 min · 45 %» (la cola)
        if h and not (self.ahora.startswith(h) and len(self.ahora) > len(h)):
            self.ahora = h

    def _armados(self):
        """Cuantas cosas ya quedaron armadas (versiones + plantillas ya empezadas menos la que corre)."""
        return len(self.listas) + self.plantillas_hechas + max(0, self.plantillas[0] - 1)

    def _armando(self):
        """«3 min», «vertical 1 min»: la version que se arma ahora (la que sigue a las ya listas)."""
        k = len(self.listas)
        if k < len(self.versiones) and re.search(r"\d+min", self.versiones[k]):
            return _version(self.versiones[k])
        return "el vertical" if self.vertical_solo and not self.plantillas[1] else ""

    def terminar(self, t=None):
        """Termino (bien o con error): el paso de ahora deja de contar segundos."""
        t = time.time() if t is None else float(t)
        if self.terminado is None:
            self.terminado = t
            c = self.activo()
            if c is not None:
                self.hasta[c] = t

    def tiempos(self):
        """{paso: segundos} lo que tardo de verdad cada paso que corrio y termino (para aprender: motor.guardar_tiempos)."""
        return {c: round(self.hasta[c] - self.desde[c], 1) for c in self.pasos
                if c in self.desde and c in self.hasta and self.hasta[c] > self.desde[c]}

    # ---------------------------------------------------------------- lo que se muestra
    def _f_tiempo(self, c, t):
        """Sin cuenta: por el tiempo estimado (90 % al llegar a lo estimado; despues sigue, cada vez mas lento)."""
        est = max(MIN_EST, self.est.get(c, 0.0))
        x = max(0.0, t - self.desde.get(c, t)) / est
        return 0.9 * x if x < 1 else 0.9 + 0.09 * (1.0 - math.exp(-(x - 1.0)))

    def _f_pistas(self, t):
        """«IA y oído»: lo que llevan las pistas, cada una por su peso. Entre dos avisos (la IA avisa cada 10 tomas: en
        la boda del 23-nov pasaron 5 min sin ninguno) sigue a la velocidad que lleva, sin pasar del aviso siguiente:
        el % no se queda quieto ni promete mas de lo que se ve."""
        p = self.pistas
        if not p:
            return None

        def fr(nombre):
            q = p[nombre]
            if q["fin"]:
                return 1.0
            tot = q["total"] or (p["ia"]["total"] if nombre == "revision" and "ia" in p else 0)  # las mismas tomas
            if not tot:
                return 0.0
            if q["n"] > 0 and q["tn"] - q["t0"] >= 1:
                ritmo = q["n"] / (q["tn"] - q["t0"])
            else:                                     # aun sin avisos: al ritmo de lo estimado para el paso
                ritmo = tot / max(MIN_EST, self.est.get("ia", 0.0))
            paso = max(1, q["paso"] or min(10, tot))
            # se acerca al aviso siguiente cada vez mas despacio (63 % de ese tramo en lo que deberia tardar, 95 % en
            # el triple): siempre se mueve y nunca pasa de lo que de verdad va a decir el aviso
            visto = q["n"] + paso * (1.0 - math.exp(-ritmo * max(0.0, t - q["tn"]) / paso))
            return min(1.0, visto / float(tot))
        q = p.get("lenta")
        if q and q.get("dura") and not q["fin"] and all(v["fin"] for k, v in p.items() if k != "lenta"):
            # (16-dic, mejora 2319) solo queda la revisión lenta y dijo cuánto tarda: el paso va por tiempo (lo de antes
            # vale lo que tardó; con su peso fijo, un «detalle» de 11 s valía de golpe el 37 % del paso)
            antes = max(0.0, q["t0"] - self.desde.get("ia", q["t0"]))
            return (antes + fr("lenta") * q["dura"]) / (antes + q["dura"])
        partes = []
        if "personas" in p:
            partes.append(("personas", fr("personas")))
        if "ia" in p or "revision" in p:
            fi = fr("ia") if "ia" in p else 1.0
            partes.append(("vista", 0.33 * fi + (0.67 * fr("revision") if "revision" in p else 0.0)))
        if "oido" in p:
            partes.append(("oido", fr("oido")))
        if "detalle" in p:
            partes.append(("detalle", fr("detalle")))
        if "fin" in p or self.espera_fin:
            partes.append(("fin", fr("fin") if "fin" in p else 0.0))
        if "lenta" in p:
            partes.append(("lenta", fr("lenta")))
        return sum(PESO_PISTA[k] * v for k, v in partes) / sum(PESO_PISTA[k] for k, _ in partes)

    def _sub(self, c, t):
        """(avance 0-1 del paso, True si sale de una cuenta de verdad)."""
        if c == "analizar" and self.cuenta[1]:
            f = self.cuenta[0] / float(self.cuenta[1])
            if self.n_vid:                            # lo que tarda son los videos (una foto: 0,02 s; un video: ~5 s)
                f = 0.15 * f + 0.85 * min(1.0, len(self.vids) / float(self.n_vid))
            return f, True
        if c == "ia":
            f = self._f_pistas(t)
            if f is not None:
                return f, True
        if c == "armar" and (self.davinci or self.listas):
            # lo ya armado y, entre uno y otro, lo que va del que se arma (se acerca al siguiente sin llegar: el
            # avance nunca se queda quieto ni promete lo que aun no se ve)
            n = float(max(1, self.n_arm))
            cada = max(MIN_EST, 0.85 * max(MIN_EST, self.est.get("armar", 0.0)) / n)
            va = 0.9 * (1.0 - math.exp(-max(0.0, t - (self._hito or self.desde.get(c, t))) / cada))
            return 0.15 + 0.85 * min(n, self._armados() + va) / n, True
        if c == "render" and self.render > 0:
            return self.render, True
        if c == "master" and self.master:
            # (2-dic) «Masterizar» lleva también la comprobación del video ya hecho (la IA, proxies, plantillas): el
            # audio de todos es la mitad; lo demás avanza con el tiempo estimado, sin llegar al 100 % antes de terminar
            n = self.total_render()
            f = 0.5 * min(1.0, self.master / float(n))
            if self.master >= n:
                f = 0.5 + 0.45 * self._f_tiempo(c, t)
            return f, True
        return self._f_tiempo(c, t), False

    def _resto(self, c, t):
        """Lo que le queda al paso de ahora: lo estimado y, en cuanto hay cuenta, a la velocidad real."""
        est = max(MIN_EST, self.est.get(c, 0.0))
        pasado = max(0.0, t - self.desde.get(c, t))
        sub, contado = self._sub(c, t)
        # (3-dic, la persona: «si el paso 1 dice que termina en un minuto es mentira, termina en más») pasado lo estimado
        # quedaba el 12 % de lo estimado PARA SIEMPRE («menos de 1 min» durante 10 min). Ahora, sin cuenta, lo que queda
        # crece con lo que ya lleva (se supone que va por la mitad de lo que de verdad tarda)
        r_est = max(est - pasado, 0.12 * est, (pasado - est) * 0.5 if pasado > est else 0.0)
        if contado and sub >= 0.03 and pasado >= 15:
            w = min(1.0, sub * 1.6)
            return (1.0 - w) * r_est + w * pasado * (1.0 - sub) / sub
        return r_est

    def tarde(self, c, t):
        """(3-dic) El paso ya pasó lo estimado y no hay una cuenta de verdad: no se promete un número."""
        est = max(MIN_EST, self.est.get(c, 0.0))
        return t - self.desde.get(c, t) > est * 1.1 and not self._sub(c, t)[1]

    def _detalle(self, c, sub, contado):
        if c == "analizar":
            return "%d de %d" % self.cuenta if self.cuenta[1] else "Revisando"
        if c == "armar":
            k = self._armados()
            return "%d de %d" % (min(k, self.n_arm), self.n_arm) if k else ("Preparando" if self.davinci
                                                                             else "Abriendo DaVinci")
        if c == "master":
            n = self.total_render()
            return "%d de %d" % (min(self.master, n), n) if self.master else ""
        if c == "render" and self.total_render() > 1 and (self.salidos or self.n_render):
            # (2-dic) de a un video: «2 de 3» = el que sale ahora (el % de todo el render va en el aro)
            return "%d de %d" % (min(len(self.salidos) + 1, self.total_render()), self.total_render())
        if c in ("ia", "render"):
            return "%d %%" % int(round(sub * 100)) if contado else "Empezando"
        return ""

    def _resumen(self, c):
        """Lo que hizo un paso ya hecho («654 archivos», «3 versiones»)."""
        plural = lambda n, uno, varios: "%d %s" % (n, uno if n == 1 else varios)
        if c in self.sin_hacer:
            return "No hizo falta"
        if c == "analizar" and self.cuenta[1]:
            return plural(self.cuenta[1], "archivo", "archivos")
        if c == "ia" and self.pistas.get("ia", {}).get("total"):
            return plural(self.pistas["ia"]["total"], "toma", "tomas")
        if c == "armar" and self.listas:
            return plural(len(self.listas), "versión", "versiones") + (
                " y %s" % plural(self.plantillas[1], "plantilla", "plantillas") if self.plantillas[1] else "")
        if c == "render":
            n = len(self.salidos)
            return plural(n, "video", "videos") if n else ""
        if c == "master" and self.master:
            return plural(self.master, "video", "videos")
        return ""

    def estado(self, t=None):
        """{"pasos": {clave: {estado, detalle, tiempo, pct, desde}}, "f", "resto" (s o None), "ahora", "activo"}.
        desde = milisegundos de la epoca del paso que corre (la ventana cuenta), 0 si no corre."""
        t = time.time() if t is None else float(t)
        if self.terminado is not None:
            t = min(t, self.terminado)
        activo = self.activo()
        pasos, hecho, total = {}, 0.0, 0.0
        for c in self.pasos:
            e = self.estado_paso[c]
            est = max(MIN_EST, self.est[c]) if (e == "activo" or c in self.desde) else self.est[c]
            total += est
            d = {"estado": e, "detalle": "", "tiempo": "", "pct": -1.0, "desde": 0.0, "resta": -1.0}
            if e == "activo":
                sub, contado = self._sub(c, t)
                hecho += est * min(1.0, sub)
                d["detalle"] = self._detalle(c, sub, contado)
                d["pct"] = round(min(1.0, sub), 3) if contado else -1.0
                if self.terminado is None:
                    d["desde"] = self.desde[c] * 1000.0
                else:
                    d["tiempo"] = duracion(self.terminado - self.desde[c])
            elif e == "hecho":
                hecho += est
                d["detalle"] = self._resumen(c)
                if c in self.desde and c in self.hasta:
                    d["tiempo"] = duracion(self.hasta[c] - self.desde[c])
            pasos[c] = d
        self.f = max(self.f, min(0.99, hecho / total) if total > 0 else 0.0)
        resto = None
        if activo is not None and self.terminado is None:
            # (2-dic, VISTO: «faltan 54 min · este paso: faltan ~199 min») lo que le queda al paso sale del MISMO
            # calculo que el total (antes la ventana lo sacaba aparte, del % del paso): el total nunca es menor
            r_paso = self._resto(activo, t)
            despues = sum(self.est[c] for c in self.pasos[self.pasos.index(activo) + 1:])
            if self.tarde(activo, t):                 # (3-dic) -2: «tarda más de lo pensado», sin número inventado
                pasos[activo]["resta"] = -2.0
            elif despues >= 60:                       # (si es lo ultimo que queda, el total ya lo dice)
                pasos[activo]["resta"] = float(round(r_paso, -1))     # (de 10 en 10 s: no reenvia la fila por nada)
            r = r_paso + despues
            fin = t + r
            if self._fin is None:
                self._fin = fin
            else:                                    # se acerca a la nueva hora poco a poco (por tiempo, no por linea)
                a = 1.0 - math.exp(-max(0.0, t - self._t_fin) / SUAVE_S)
                self._fin += a * (fin - self._fin)
            self._t_fin = t
            resto = max(0.0, self._fin - t, r_paso)
        return {"pasos": pasos, "f": self.f, "resto": resto, "ahora": self.ahora, "activo": activo,
                "pasado": t - self.inicio}
