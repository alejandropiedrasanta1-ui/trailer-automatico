# -*- coding: utf-8 -*-
"""
otro.py - El tipo de evento «Otro» (24-dic; la persona quiere anunciar: «puedes subir tu video de referencia, ya sea de
cualquier nicho, deporte o lo que sea, y te analiza el material y te arma tu video según ese»): deporte, viajes, moda,
comida, un negocio… lo que no es una fiesta.

Un evento tiene novios o festejada, momentos del día y un orden. Esto, no: aquí ninguna toma cae por no enseñar a nadie, por
estar de espaldas o por ser de otro día, y el día no se parte en preparativos, ceremonia y fiesta. Las tomas las elige
armado/elegir_otro.py: por lo bien que se ven y por lo que se parecen al plano de la referencia que ocupa ese hueco.

Todo lo de aquí pregunta primero si el tipo es «otro»: con XV, boda, bautizo, graduación o cumpleaños no hace NADA.

    es(tipo)              ¿ese tipo es «otro»?
    activo()              ¿lo es el del evento abierto? (el estado; para el análisis, que no recibe el tipo)
    ordenar(items)        el «día» de un «otro»: las tomas en tercios, por su hora de verdad (también de varios días)
    limpia(item)          la toma sin lo que una IA de bodas dijo de ella (copia: lo guardado no se toca)

Liviano a propósito (lo importan rutas, el motor y la ventana): nada de numpy ni de IA.
"""
import datetime
import json
import os
import re

TIPO = "otro"
NOMBRE = "Otro"
MOMENTOS = ("MAQUILLAJE", "IGLESIA", "FIESTA")       # como se llaman por dentro: aquí son inicio, medio y final

# lo que una IA que busca novios da por malo y en un partido, un viaje o una cocina es lo normal: gente de espaldas, nadie a la
# vista. (24-dic, VISTO en la hoja de una prueba) «piso», «techo» y «pared» NO van aquí: sin ellos entraban el suelo entre pies y
# un cojín borroso
DE_FIESTA = ("sin_cara", "sin_cabeza")
CUADROS_DE_FIESTA = ("espaldas", "sin_sujeto")

# como en perfiles_evento.json, por si la persona editó el suyo antes de que existiera este tipo: sin textos de nadie
PERFIL = {"nombre": NOMBRE, "prefijo": "VIDEO", "titulo": "", "frase": "", "plantilla": {}, "actos": {}, "capitulos": {},
          "frases": {}, "gracias": "", "momentos": dict(zip(MOMENTOS, ("Inicio", "Medio", "Final")))}

_memo = {"mt": None, "tipo": ""}


def es(tipo):
    return str(tipo or "").strip().lower() == TIPO


FIESTA_EN_NOMBRE = (("boda", re.compile(r"\b(bodas?|novios|wedding|matrimonio)\b", re.I)),
                    ("xv", re.compile(r"\b(xv|quince|quincea[ñn]era|15 ?a[ñn]os)\b", re.I)))


def fiesta_de(nombres):
    """(29-dic, mejora 3271) «boda» o «xv» si estos nombres (el evento, sus carpetas) dicen UNA de las dos; «» si ninguna o las dos."""
    texto = " | ".join(re.sub(r"[_\-.]+", " ", str(n or "")) for n in nombres)
    tipos = [t for t, rx in FIESTA_EN_NOMBRE if rx.search(texto)]
    return tipos[0] if len(tipos) == 1 else ""


def carpetas_de_arriba(carpetas, cuantas=2):
    """Los nombres de las carpetas que contienen a estas: «BODA 62 - 14 NOV 2026» de «…/BODA 62 - 14 NOV 2026/03 VIDEO ORIGINAL/DRON»."""
    out = []
    for c in carpetas or ():
        partes = [p for p in re.split(r"[\\/]+", str(c).rstrip("\\/")) if p and not p.endswith(":")]
        out += [p for p in partes[-1 - cuantas:-1] if p not in out]
    return out


def perfil(tipo):
    """El perfil de un «Otro», o None si el tipo es de una fiesta."""
    return dict(PERFIL) if es(tipo) else None


def activo():
    """¿El evento abierto es de tipo «Otro»? Se lee del estado solo cuando el archivo cambió."""
    try:
        import rutas
        mt = os.stat(rutas.ESTADO).st_mtime_ns
        if mt != _memo["mt"]:
            with open(rutas.ESTADO, encoding="utf-8") as f:
                _memo["tipo"] = str(json.load(f).get("tipo_evento") or "")
            _memo["mt"] = mt
    except FileNotFoundError:
        return False
    except (OSError, ValueError):                    # (29-dic) otro proceso lo está guardando justo: vale lo último que se leyó, no «es una fiesta»
        pass
    return es(_memo["tipo"])


SIN_PONER_DIAS = 60          # una cámara cuya fecha queda a más de estos días de TODO lo que está en hora: no es un viaje, es su reloj


def _dia(texto):
    try:
        return datetime.date.fromisoformat(str(texto)[:10]).toordinal()
    except ValueError:
        return None


def _sin_poner(items):
    """(29-dic, mejora 3293; VISTO en la boda 62 armada como «Otro»: la SONY marcaba 2018 y el resto 2026, así que sus 728 fotos iban todas
    antes que los 137 videos: el inicio y el medio salían sin un solo video) Los archivos corregidos cuya cámara tenía el reloj sin poner."""
    try:
        import mejoras
        if not mejoras.activa(3293):
            return set()
    except Exception:
        pass
    bien = [d for d in (_dia(i.get("hora")) for i in items if i.get("reloj") == "ok" and i.get("origen_hora") != "archivo") if d]
    if not bien:
        return set()
    a, b = min(bien) - SIN_PONER_DIAS, max(bien) + SIN_PONER_DIAS
    return {id(i) for i in items if i.get("reloj") in ("dudoso", "corregido") and not a <= (_dia(i.get("hora_camara")) or a) <= b}


def ordenar(items):
    """Deja en su sitio las tomas de un «otro» ya clasificadas como si fueran de un evento (analizar_material.clasificar):
      · lo grabado otro día entra (un viaje, una temporada): en una boda es de otra fiesta y queda fuera;
      · cada toma, con la hora que puso su cámara (la clasificación la mueve al día del evento); menos la de un reloj SIN PONER, que se
        queda con la que le puso la clasificación (`_sin_poner`);
      · inicio, medio y final son los tercios de las tomas por su hora: no hay preparativos ni ceremonia.
    Cambia los items en su sitio y devuelve cuántos de otro día volvieron a entrar."""
    vuelven, malas = 0, _sin_poner(items)
    for it in items:
        it.pop("tramos", None)
        if it.pop("otro_dia", None):
            if str(it.get("por_descarte") or "").startswith("grabada otro día"):
                it["descartar"] = False
                it.pop("por_descarte", None)
                vuelven += 1
        if it.get("hora_camara") and it.get("reloj") in ("dudoso", "corregido") and it.get("origen_hora") != "archivo" and id(it) not in malas:
            it["hora"] = it["hora_camara"]
            it["reloj"] = "ok"
    orden = sorted((i for i in items if not i.get("descartar")), key=lambda i: (str(i.get("hora") or ""), str(i.get("nombre") or "")))
    n = float(max(1, len(orden)))
    for k, it in enumerate(orden):
        it["momento"], it["por"] = MOMENTOS[min(2, int(3 * k / n))], "orden (otro)"
    for it in items:
        if it.get("descartar") and it.get("momento") not in MOMENTOS:
            it["momento"] = MOMENTOS[1]
    return vuelven


def sin_fiesta(item):
    """La toma para lo que se escribe o se lee de ella (metadatos del archivo): sin momento del día, sin vals ni festejada."""
    it = limpia(item)
    it["momento"], it["der"], it["acciones"] = "", {}, None
    it.pop("prota", None)
    it["ia_tomas"] = {k: v for k, v in (it.get("ia_tomas") or {}).items() if k not in ("clave", "festejada", "mom", "vistas")}
    if isinstance(it.get("ia"), dict):
        import vision_otro
        it["ia"] = dict(it["ia"], etiquetas=[e for e in it["ia"].get("etiquetas") or [] if e in vision_otro.ETIQUETAS])
    return it


def avisos(lista):
    """Los avisos del análisis sin los que hablan del día del evento: aquí las tomas pueden ser de una semana entera."""
    return [a for a in lista if not any(x in a for x in ("del evento", "fecha mal puesta", "el reloj estaba sin poner"))]


def limpia(item):
    """La toma sin lo que dijo de ella una IA que miraba una fiesta (una copia: lo guardado no se toca, y si el tipo vuelve a
    ser boda, todo sigue ahí). Lo que ya se preguntó como «Otro» (ia["tema"]) vale tal cual."""
    it = dict(item)
    ia = it.get("ia")
    it["pasajes"] = []
    if not isinstance(ia, dict):
        return it
    if es(ia.get("tema")):
        return it
    ia = dict(ia)
    ia.pop("util", None)
    inst = []
    for x in ia.get("instantes") or []:
        if isinstance(x, (list, tuple)) and len(x) > 3 and x[2] is False and x[3] in DE_FIESTA:
            x = [x[0], x[1], True, ""] + list(x[4:])
        inst.append(x)
    ia["instantes"] = inst
    ia.pop("instantes_dicho", None)                  # la nota de cada cuadro la puso buscando a los novios
    det = ia.get("detalle")
    if isinstance(det, dict):
        det = dict(det)
        cs = [[c[0], "bien" if c[1] in CUADROS_DE_FIESTA else c[1]] if isinstance(c, (list, tuple)) and len(c) == 2 else c
              for c in det.get("cuadros") or ()]
        malos = [c for c in cs if isinstance(c, (list, tuple)) and len(c) == 2 and c[1] != "bien"]
        det["cuadros"] = cs
        for k in ("fase", "clave", "quien"):         # la recepción, el vals, los novios
            det.pop(k, None)
        det["mala"] = bool(cs) and len(malos) >= 0.66 * len(cs)
        for punta, k in (("inicio", 0), ("final", -1)):
            if cs and det.get(punta) is False and isinstance(cs[k], (list, tuple)) and cs[k][1] == "bien":
                det[punta] = True
        ia["detalle"] = det
    it["ia"] = ia
    return it
