# -*- coding: utf-8 -*-
"""
overlays.py - Los overlays propios (recursos/overlays, los crea herramientas/hacer_overlays.py) en la linea del evento:
luz sobre negro en una pista de arriba, en modo «Pantalla» (Screen).

(17-nov, la persona: «crea elementos, overlays o transiciones súper potentes, dependiendo si son bodas o XV años»)

    DESTELLO  en cada cambio de momento (preparativos -> iglesia -> fiesta): la banda de luz llena el cuadro justo en
              el corte. Va con el «paso de aire» (XV_PASO) que pone sfx.momentos en los capitulos.
    BRILLOS   sobre el titulo con el nombre y sobre la tarjeta final: polvo de luz que sube.

El color lo da el tipo de evento (boda: blanco calido; los demas: dorado con rosa) y el formato, la linea (H o V).
Con el estado «overlays» en False (o TRAILER_OVERLAYS=0) no se pone nada.
"""
import os

import rutas

CARPETA = os.path.join(rutas.RECURSOS, "overlays")
PISTA = "LUZ"
DESTELLO_F, BRILLOS_F = 30, 96            # cuadros de cada overlay (24 por segundo)
DESTELLO_OPACIDAD = 55.0                  # (1.9.28) % del destello de los cambios de momento (era 100)


def con_pack():
    """(1.9.39, la persona: «ya no uses ninguna de las transiciones u overlays viejos, usa solo estos») con el pack de
    efectos instalado (packs.py) los overlays propios no van: la luz la ponen sus transiciones."""
    try:
        import packs
        return packs.instalado()
    except Exception:
        return False


def activos():
    if os.environ.get("TRAILER_OVERLAYS", "") == "0" or not os.path.isdir(CARPETA) or con_pack():
        return False
    try:
        import motor
        return motor.leer_estado().get("overlays", True) is not False
    except Exception:
        return True


def _archivo(tipo, efecto, vertical):
    for t in (("BODA" if str(tipo).lower() == "boda" else "XV"), "XV"):
        r = os.path.join(CARPETA, "%s_%s_%s.mp4" % (t, efecto, "V" if vertical else "H"))
        if os.path.exists(r):
            return r
    return None


def _pista_luz(tl):
    pista = next((t for t in range(1, tl.GetTrackCount("video") + 1)
                  if (tl.GetTrackName("video", t) or "").strip().upper() == PISTA), None)
    if pista is None:
        if not tl.AddTrack("video"):
            return None
        pista = tl.GetTrackCount("video")
        tl.SetTrackName("video", pista, PISTA)
    return pista


def _clip(mp, carpeta_mp, ruta):
    hay = {os.path.normcase(c.GetClipProperty("File Path") or ""): c for c in carpeta_mp.GetClipList() or []}
    if os.path.normcase(ruta) not in hay:
        mp.SetCurrentFolder(carpeta_mp)
        for c in mp.ImportMedia([ruta]) or []:
            hay[os.path.normcase(c.GetClipProperty("File Path") or "")] = c
    return hay.get(os.path.normcase(ruta))


def intro(resolve, tl, mp, carpeta_mp, tipo_intro, vertical, ini_f=0, log=print):
    """(1.9.28) Los destellos de las intros «destello» y «byn» (INTRO_<TIPO>_<H|V>.mp4, hacer_overlays.intro) en la
    pista LUZ, en «Pantalla», desde el primer cuadro de la intro (ini_f, desde el inicio de la linea). Es parte de la
    intro: va aunque los overlays esten apagados. Devuelve True si quedo."""
    ruta = os.path.join(CARPETA, "INTRO_%s_%s.mp4" % (str(tipo_intro).upper(), "V" if vertical else "H"))
    if not os.path.exists(ruta) or con_pack():          # (1.9.39) con el pack, sin los destellos viejos
        return False
    clip = _clip(mp, carpeta_mp, ruta)
    pista = _pista_luz(tl) if clip is not None else None
    if pista is None:
        return False
    try:
        largo = int(clip.GetClipProperty("Frames") or 48)
    except (TypeError, ValueError):
        largo = 48
    nuevo = mp.AppendToTimeline([{"mediaPoolItem": clip, "startFrame": 0, "endFrame": largo, "mediaType": 1,
                                  "trackIndex": pista, "recordFrame": tl.GetStartFrame() + int(ini_f)}]) or []
    if not nuevo:
        return False
    try:
        nuevo[0].SetProperty("CompositeMode", resolve.COMPOSITE_SCREEN)
    except Exception:
        pass
    log("Intro «%s»: destellos puestos sobre las fotos." % tipo_intro)
    return True


def poner(resolve, tl, mp, carpeta_mp, fps, tipo, vertical, cambios, log=print, calido=False, ocupar=(), largos=None):
    """cambios: cuadros (desde el inicio de la linea) donde empieza cada momento nuevo (sin el primero).
    ocupar: [(ini_f, fin_f)] ya usados en la pista (la intro). calido=True: (1.9.6, «denis y iris») el destello es una mancha de LUZ CALIDA que cruza (LUZ_CALIDA_H/V), uno de
    cada dos volteado para que entre por el otro lado, en vez de la raya de lente. Devuelve [(efecto, segundo)]."""
    if con_pack():
        # (1.9.39) con el pack: ni destellos ni brillos viejos; en lo VERTICAL, los quemados de pelicula de la persona
        return poner_pack(resolve, tl, mp, carpeta_mp, fps, cambios, log, ocupar) if vertical else []
    if not activos():
        return []
    rutas_ov = {e: _archivo(tipo, e, vertical) for e in ("DESTELLO", "BRILLOS")}
    if calido:
        r = os.path.join(CARPETA, "LUZ_CALIDA_%s.mp4" % ("V" if vertical else "H"))
        if os.path.exists(r):
            rutas_ov["DESTELLO"] = r
    hay = {os.path.normcase(c.GetClipProperty("File Path") or ""): c for c in carpeta_mp.GetClipList() or []}
    faltan = [r for r in rutas_ov.values() if r and os.path.normcase(r) not in hay]
    if faltan:
        mp.SetCurrentFolder(carpeta_mp)
        for c in mp.ImportMedia(faltan) or []:
            hay[os.path.normcase(c.GetClipProperty("File Path") or "")] = c
    clips = {e: hay.get(os.path.normcase(r)) for e, r in rutas_ov.items() if r}
    if not any(clips.values()):
        return []
    pista = _pista_luz(tl)
    if pista is None:
        return []
    st, fin = tl.GetStartFrame(), tl.GetEndFrame()
    pedidos = []
    if clips.get("DESTELLO") is not None:
        # (1.9.29) largos = {cuadro: cuadros}: lo que dura CADA destello de la referencia (edicion_ref.medir_destellos)
        pedidos += [("DESTELLO", int(c) - int((largos or {}).get(c, DESTELLO_F)) // 2,
                     int((largos or {}).get(c, DESTELLO_F))) for c in cambios]
    if clips.get("BRILLOS") is not None:
        for v in range(1, tl.GetTrackCount("video") + 1):
            for it in tl.GetItemListInTrack("video", v) or []:
                n = (it.GetName() or "").upper()
                if n.startswith("TEXTO NOMBRE") or n.startswith("TEXTO FINAL"):
                    pedidos.append(("BRILLOS", it.GetStart() - st, BRILLOS_F))
    puestos, ocupado = [], []
    for efecto, ini, largo in sorted(pedidos, key=lambda p: p[1]):
        ini = max(0, ini)
        largo = min(largo, fin - st - ini)
        if largo < (4 if largos else 8) or any(ini < b and ini + largo > a for a, b in ocupado + list(ocupar)):  # no se enciman
            continue
        nuevo = mp.AppendToTimeline([{"mediaPoolItem": clips[efecto], "startFrame": 0, "endFrame": largo,
                                      "mediaType": 1, "trackIndex": pista, "recordFrame": st + ini}]) or []
        if not nuevo:
            continue
        # (1.9.30, MEDIDO en la XV 1: con el MEDIO del clip la luz entraba de golpe y se veía como un corte 0,15 s
        # antes del de verdad) un destello corto va ACELERADO: sube y baja entero en lo que dura (DaVinci conserva el
        # largo en la línea y usa más clip desde su inicio, como build_trailers.poner_rapido)
        if efecto == "DESTELLO" and largo < DESTELLO_F:
            try:
                if nuevo[0].SetSpeed({"Percentage": round(DESTELLO_F * 100.0 / largo, 2), "PitchCorrection": False,
                                      "StretchKeyframesToFit": False, "RippleTimeline": False}):
                    nuevo[0].SetProperty("RetimeProcess", resolve.RETIME_FRAME_BLEND)
            except Exception:
                pass
        try:
            nuevo[0].SetProperty("CompositeMode", resolve.COMPOSITE_SCREEN)
            if efecto == "BRILLOS":
                nuevo[0].SetProperty("Opacity", 85.0)
            else:
                # (1.9.28, VISTO en el de 15 min de la boda 14-nov: el destello del cambio de capitulo dejaba el cuadro
                # casi blanco y a los 8:47 tapaba EL BESO) a media fuerza: la imagen se ve a traves
                nuevo[0].SetProperty("Opacity", DESTELLO_OPACIDAD)
                if calido and sum(1 for e, _s in puestos if e == "DESTELLO") % 2:
                    nuevo[0].SetProperty("FlipX", True)      # entra por la derecha
        except Exception:
            pass
        ocupado.append((ini, ini + largo))
        puestos.append((efecto, round(ini / float(fps), 1)))
    if puestos:
        log("Overlays de luz: %d destellos en los cambios de momento y %d brillos en los titulos." % (
            sum(1 for e, _ in puestos if e == "DESTELLO"), sum(1 for e, _ in puestos if e == "BRILLOS")))
    return puestos


OVERLAY_PACK_OPACIDAD = 90.0
SFX_PACK_DB = -8.0                # el sonido del quemado, por debajo de la musica


def _pista_sfx(tl):
    """La pista de audio «SFX OVERLAYS» (la crea si no esta)."""
    for t in range(1, tl.GetTrackCount("audio") + 1):
        if (tl.GetTrackName("audio", t) or "").strip().upper() == "SFX OVERLAYS":
            return t
    if not tl.AddTrack("audio", "stereo"):
        return None
    t = tl.GetTrackCount("audio")
    tl.SetTrackName("audio", t, "SFX OVERLAYS")
    return t


def poner_pack(resolve, tl, mp, carpeta_mp, fps, cambios, log=print, ocupar=()):
    """(1.9.39, la persona: «para las plantillas verticales te agregué una carpeta de overlays») En cada cambio, un
    quemado de pelicula del pack (packs.overlay_vertical: 2160x3840 sobre negro), centrado en el corte, en «Pantalla», y
    su sonido debajo. Devuelve [(efecto, segundo)]."""
    try:
        import packs
    except Exception:
        return []
    if not packs.overlays_verticales():
        return []
    pista = _pista_luz(tl)
    if pista is None:
        return []
    pista_a = _pista_sfx(tl)
    st, fin = tl.GetStartFrame(), tl.GetEndFrame()
    puestos, ocupado = [], []
    for c in sorted(int(x) for x in cambios):
        par = packs.overlay_vertical()
        if not par:
            break
        video, sonido = par
        clip = _clip(mp, carpeta_mp, video)
        if clip is None:
            continue
        try:
            largo = int(clip.GetClipProperty("Frames") or 24)
        except (TypeError, ValueError):
            largo = 24
        largo = max(6, min(largo, int(2.5 * fps)))
        ini = max(0, c - largo // 2)
        largo = min(largo, fin - st - ini)
        if largo < 6 or any(ini < b and ini + largo > a for a, b in ocupado + list(ocupar)):
            continue
        nuevo = mp.AppendToTimeline([{"mediaPoolItem": clip, "startFrame": 0, "endFrame": largo - 1, "mediaType": 1,
                                      "trackIndex": pista, "recordFrame": st + ini}]) or []
        if not nuevo:
            continue
        try:
            nuevo[0].SetProperty("CompositeMode", resolve.COMPOSITE_SCREEN)
            nuevo[0].SetProperty("Opacity", OVERLAY_PACK_OPACIDAD)
        except Exception:
            pass
        if sonido and pista_a:
            s_clip = _clip(mp, carpeta_mp, sonido)
            if s_clip is not None:
                a = mp.AppendToTimeline([{"mediaPoolItem": s_clip, "mediaType": 2, "trackIndex": pista_a,
                                          "recordFrame": st + ini}]) or []
                for x in a:
                    try:
                        x.SetProperty("Volume", SFX_PACK_DB)
                    except Exception:
                        pass
        ocupado.append((ini, ini + largo))
        puestos.append(("QUEMADO", round(ini / float(fps), 1)))
    if puestos:
        log("Overlays del pack: %d quemados de película con su sonido en los cambios." % len(puestos))
    return puestos
