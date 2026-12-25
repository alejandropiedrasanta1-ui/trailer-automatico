# -*- coding: utf-8 -*-
"""
textos_propios.py - (25-dic) Los textos del video SIN editor: títulos, frases, crédito y tarjeta final, dibujados por el programa
con las letras que ya trae (recursos/fuentes) y animados cuadro a cuadro. Es el diseño propio de build_trailers.disenar_titulo
(la letra que aparece de izquierda a derecha, subtítulo espaciado, halo y sombra suaves); los títulos de los packs comprados son
solo de DaVinci, y estos se les parecen.

    estilo_de(herramienta, que, comp, clip, cuadros)   de los ajustes de Fusion al estilo de la línea neutra (lo usa davinci_virtual)
    Texto(d, ancho, alto, fps).cuadro(k)                (x, y, color BGR ya multiplicado por su alfa, alfa) del cuadro k, o None
"""
import glob
import math
import os
import sys
import threading

import rutas

# El Size de Text+ va contra el ancho del cuadro. MEDIDO en los videos de DaVinci: un nombre de 14 letras en Great Vibes a 0,30 ocupa el
# 105 % del ancho y «UN FILM DE» en Lemon Milk Light a 0,0803 x 0,797 x 1,6 el 36 %: el cuerpo de la letra es 0,637 x Size x ancho
CUERPO = 0.637
MARGEN = 0.05                      # aire a los lados: un texto que no cabe se achica
# el cuerpo más chico de cada estilo, en anchos del cuadro (horizontal, vertical): en el celular una frase de 48 px no se leía
MINIMO = {"frase": (0.034, 0.060), "grande": (0.050, 0.088), "brillo": (0.050, 0.088), "subtitulo": (0.018, 0.034)}
# (25-dic) letras del molde que no se pueden repartir en un programa que se vende (recursos/licencias): si este equipo no las tiene, por cuál
# van según su peso (la pareja que aprobó el coordinador), y en mayúsculas, que es como se ven
SIN_PERMISO = {"lemonmilk": {"light": ("Outfit", "Light"), "": ("Outfit", "ExtraBold")}}
PAREJA = 1.10                      # lo que hay que agrandar esa pareja para que mida lo mismo (MEDIDO: ancho y alto, a menos del 4 %)
# lo que el CharacterSpacing de Text+ separa las letras: (espacio - 1) x Size x ancho, y el Size es el alto del renglón x 0,797. MEDIDO en
# DaVinci con cuatro subtítulos (letra_cabe.cuerpos lleva la misma cuenta)
RENGLON = 0.797
_FUENTES = {"leidas": False, "equipo": False, "d": {}}
_CANDADO = threading.Lock()


def _norma(s):
    return "".join(c for c in str(s or "").lower() if c.isalnum())


def _leer_fuentes(carpetas):
    from PIL import ImageFont
    for c in carpetas:
        for f in glob.glob(os.path.join(glob.escape(c), "**", "*.[ot]tf"), recursive=True):
            try:
                fam, est = ImageFont.truetype(f, 20).getname()
                _FUENTES["d"].setdefault((_norma(fam), _norma(est)), f)
            except (OSError, ValueError):
                continue


def _buscar_fuente(f, p):
    d = _FUENTES["d"]
    if (f, p) in d:
        return d[(f, p)]
    suyas = {k[1]: v for k, v in d.items() if k[0] == f}
    for q in ({"light": ("light", "regular"), "bold": ("bold", "semibold")}.get(p, ()) + ("regular", "medium", "semibold", "bold")):
        if q in suyas:
            return suyas[q]
    return next(iter(suyas.values()), None)


def archivo_fuente(familia, peso="Regular"):
    """El archivo de esa letra: las del programa y, si no está, las del equipo; si tampoco, Montserrat."""
    f, p = _norma(familia), _norma(peso) or "regular"
    with _CANDADO:
        if not _FUENTES["leidas"]:
            _FUENTES["leidas"] = True
            _leer_fuentes([os.path.join(rutas.RECURSOS, "fuentes"), os.path.join(rutas.DATOS, "fuentes")])
        r = _buscar_fuente(f, p)
        if not r and f and not _FUENTES["equipo"]:   # una letra que no es del programa (la de una plantilla de la persona)
            _FUENTES["equipo"] = True
            casa = os.path.expanduser("~")
            _leer_fuentes([os.path.join(casa, "Library", "Fonts"), "/Library/Fonts", "/System/Library/Fonts/Supplemental"]
                          if sys.platform == "darwin" else
                          [os.path.join(os.environ.get("LOCALAPPDATA") or casa, "Microsoft", "Windows", "Fonts"),
                           os.path.join(os.environ.get("WINDIR") or "C:\\Windows", "Fonts")])
            r = _buscar_fuente(f, p)
        if not r and f in SIN_PERMISO:
            r = _buscar_fuente(*(_norma(q) for q in SIN_PERMISO[f].get(p, SIN_PERMISO[f][""])))
        return r or _buscar_fuente("montserrat", p) or next(iter(_FUENTES["d"].values()))


def _agranda(fuente, archivo):
    """Cuánto más grande va el texto si su letra no está y sale con su pareja."""
    f = _norma(fuente)
    return PAREJA if f in SIN_PERMISO and f not in _norma(os.path.basename(archivo)) else 1.0


def _claves(h, ide):
    c = h._conex.get(ide)
    return sorted(c._curva.claves.items()) if c is not None and c._curva is not None else []


def estilo_de(h, que, comp, x, cuadros):
    """El estilo y la animación de una línea de texto, a partir de su herramienta de Fusion."""
    plantilla = (comp._plantilla or "").lower()
    if que.startswith("multi"):
        pre = "Text%s." % que[5:]
        z = h.GetInput(pre + "CenterZ") or 0.0
        # (sin Style, Fusion usa la negrita: el «CINEMA PRODUCTIONS» del molde no lo trae y en DaVinci sale en negrita)
        d = {"estilo": "credito", "peso": str(h.GetInput(pre + "Style") or "Bold"),
             "detalle": {"cerca": round(1.0 / (1.0 + 0.814 * float(z)), 4)}}
        if _norma(h.GetInput(pre + "Font")) in SIN_PERMISO:
            d["texto"] = str(h.GetInput(pre + "StyledText") or "").strip().upper()
        return d
    if "title 04" in plantilla:                      # la macro agranda su letra 1,27 (medido en los dos formatos)
        return {"estilo": "frase", "detalle": {"agranda": 1.27}}
    if "luxe" in plantilla:
        return {"estilo": "brillo"}
    if "title 01" in plantilla:
        return {"estilo": "grande"}
    det = {}
    if h._nombre == "Subtitulo":
        esp = _claves(h, "CharacterSpacing")
        if esp:
            det["espacio"] = [esp[0][1], esp[-1][1]]
        m = comp.FindTool("MezclaTitulo")
        bl = _claves(m, "Blend") if m is not None else []
        if bl:
            det["aparece"] = [bl[0][0], bl[-1][0]]
        return {"estilo": "subtitulo", "detalle": det}
    tam, fin = _claves(h, "Size"), _claves(h, "End")
    if fin:
        import letra_cabe
        if not letra_cabe.es_manuscrita(h.GetInput("Font")):
            return _como_el_pack(len("".join(str(h.GetInput("StyledText") or "").split())), cuadros, x._tl._fps())
    if tam and tam[0][1]:
        det["crece"] = round(tam[-1][1] / tam[0][1], 4)
    if fin:
        det["escribe"] = [fin[0][0], fin[-1][0]]
    return {"estilo": "escritura" if fin else "frase", "detalle": det}


def _como_el_pack(letras, cuadros, fps):
    """Un título de letra recta (de serifa): sus letras aparecen una tras otra, se quedan quietas y se van igual. MEDIDO cuadro a cuadro
    en los del pack mWedding («La entrada» en 120 cuadros: del 5 al 23 y del 103 al 119; una frase de 35 letras, del 5 al 31)."""
    s, mas = fps / 24.0, min(12, max(0, letras - 10) // 2)
    entra, sale = [5 * s, (23 + mas) * s], [cuadros - (17 + mas // 2) * s, cuadros - s]
    if sale[0] - entra[1] < 0.35 * cuadros:          # muy corto: lo que haya, sin comerse el rato en que se lee
        entra, sale = [0.0, 0.22 * cuadros], [0.82 * cuadros, cuadros - 1.0]
    return {"estilo": "escritura", "entra": 1, "sale": 1,
            "detalle": {"letras": "izquierda", "aparece": [round(q, 1) for q in entra], "se_va": [round(q, 1) for q in sale]}}


def largo(d):
    """Lo que mide de ancho un texto de la línea neutra, en píxeles de la línea (su renglón más largo)."""
    from PIL import ImageFont
    f = archivo_fuente(d.get("fuente"), d.get("peso"))
    fu = ImageFont.truetype(f, 200)
    return max(fu.getlength(l) for l in str(d.get("texto") or " ").split("\n")) / 200.0 * float(d.get("tam") or 0) * _agranda(d.get("fuente"), f)


def _suave(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3.0 - 2.0 * u)


class Texto:
    """Un texto de la línea neutra, listo para pintarse cuadro a cuadro."""

    def __init__(self, d, ancho, alto, fps):
        import numpy as np
        from PIL import Image, ImageDraw, ImageFont
        self.np, self.d, self.W, self.H, self.fps = np, d, ancho, alto, float(fps)
        self.det = dict(d.get("detalle") or {})
        self.estilo = d.get("estilo") or "frase"
        self.dura = max(1, int(d.get("dura") or 1))
        self.entra, self.sale = int(d.get("entra") or 0), int(d.get("sale") or 0)
        if self.estilo in ("credito", "frase", "grande", "brillo"):      # los de pack entran y salen con su propia animación
            self.entra = self.entra or int(min(0.5 * fps, self.dura * 0.3))
            self.sale = self.sale or int(min(0.45 * fps, self.dura * 0.25))
        lineas = [l.strip() for l in str(d.get("texto") or "").split("\n") if l.strip()]
        self.lineas = lineas
        self.vacio = not lineas
        if self.vacio:
            return
        crece = max(1.0, float(self.det.get("crece") or 1.0))
        f = archivo_fuente(d.get("fuente"), d.get("peso"))
        tam = float(d.get("tam") or 40.0) * crece * _agranda(d.get("fuente"), f)
        esp = self.det.get("espacio") or [1.0, 1.0]
        self.esp = [float(esp[0]), float(esp[-1])]
        fu = ImageFont.truetype(f, 200)
        largo = max(self._largo(fu, l, max(self.esp)) for l in lineas) / 200.0
        tope = ancho * (1.0 - 2.0 * MARGEN)
        if largo * tam > tope:
            tam = tope / largo                       # entero dentro del cuadro, siempre
        self.tam = tam
        self.fu = ImageFont.truetype(f, max(6, int(round(tam))))
        self.color = tuple(int(str(d.get("color") or "#FFFFFF")[i:i + 2], 16) for i in (1, 3, 5))
        self._Image, self._Draw = Image, ImageDraw
        self._sprites = {}

    @staticmethod
    def _paso(fu, esp):
        """Los píxeles de más entre letra y letra con la separación `esp` (1 = la de la letra)."""
        return (esp - 1.0) * sum(fu.getmetrics()) / RENGLON

    @staticmethod
    def _largo(fu, texto, esp):
        """El ancho de una línea con la separación `esp`."""
        return fu.getlength(texto) + Texto._paso(fu, esp) * max(0, len(texto) - 1)

    def _sprite(self, esp):
        """(alfa del texto, alfa de la sombra) con esa separación entre letras; se guarda la de cada medio píxel."""
        np = self.np
        clave = round(self._paso(self.fu, esp) * 4) / 4.0
        s = self._sprites.get(clave)
        if s is not None:
            return s
        asc, desc = self.fu.getmetrics()
        alto_l = (asc + desc) * 1.02
        m = int(self.fu.size * 0.55) + 6
        w = int(math.ceil(max(self._largo(self.fu, l, 1.0) + clave * max(0, len(l) - 1) for l in self.lineas))) + 2 * m
        h = int(math.ceil(alto_l * len(self.lineas))) + 2 * m
        im = self._Image.new("L", (w, h), 0)
        dr = self._Draw.Draw(im)
        for i, l in enumerate(self.lineas):
            largo = self._largo(self.fu, l, 1.0) + clave * max(0, len(l) - 1)
            x, y = (w - largo) / 2.0, m + i * alto_l
            if abs(clave) < 0.01:
                dr.text((x, y), l, font=self.fu, fill=255)
            else:
                for j, c in enumerate(l):            # letra a letra, con su sitio de siempre más la separación
                    dr.text((x + self.fu.getlength(l[:j]) + clave * j, y), c, font=self.fu, fill=255)
        import cv2
        a = np.asarray(im, dtype=np.float32) / 255.0
        k = self.fu.size
        halo = cv2.GaussianBlur(a, (0, 0), max(1.2, 0.17 * k)) * 1.25
        corta = cv2.GaussianBlur(np.roll(np.roll(a, int(round(0.03 * k)), 0), int(round(0.02 * k)), 1), (0, 0), max(0.8, 0.035 * k))
        sombra = np.clip(0.55 * np.clip(halo, 0, 1) + 0.45 * corta, 0.0, 0.8)
        if len(self._sprites) > 48:
            self._sprites.clear()
        s = self._sprites[clave] = (a, sombra)
        return s

    def cuadro(self, k):
        """(x, y, BGR float32 0-255 ya multiplicado por su alfa, alfa float32) del cuadro k del texto, o None si no se ve."""
        if self.vacio or k < 0 or k >= self.dura:
            return None
        np = self.np
        import cv2
        fuerza = 1.0
        if self.entra:
            fuerza *= _suave((k + 1.0) / (self.entra + 1.0))
        if self.sale:
            fuerza *= _suave((self.dura - k) / (self.sale + 1.0))
        u = k / float(max(1, self.dura - 1))
        ap = self.det.get("aparece") if not self.det.get("letras") else None       # (letra a letra: lo hace _borde)
        if ap:
            fuerza *= _suave((k - ap[0]) / float(max(1, ap[1] - ap[0])))
        if fuerza <= 0.004:
            return None
        esp = self.esp[0] + (self.esp[1] - self.esp[0]) * u
        if self.estilo in ("grande", "brillo"):
            esp = 1.0 + 0.05 * _suave(u * 1.4)
        a, s = self._sprite(esp)
        h, w = a.shape
        crece = float(self.det.get("crece") or 1.0)
        z = (1.0 + (crece - 1.0) * u) / max(1.0, crece)
        sube = 0.0
        if self.estilo in ("frase", "credito") and self.entra:
            sube = 0.22 * self.tam * (1.0 - _suave((k + 1.0) / (self.entra * 1.6 + 1.0)))
        cx, cy = float(self.d.get("x", 0.5)) * self.W, float(self.d.get("y", 0.5)) * self.H + sube
        x0, y0 = cx - w * z / 2.0, cy - h * z / 2.0
        ix, iy = int(math.floor(x0)), int(math.floor(y0))
        W2, H2 = int(math.ceil(w * z)) + 2, int(math.ceil(h * z)) + 2
        M = np.float32([[z, 0, x0 - ix], [0, z, y0 - iy]])
        a = cv2.warpAffine(a, M, (W2, H2), flags=cv2.INTER_LINEAR)
        s = cv2.warpAffine(s, M, (W2, H2), flags=cv2.INTER_LINEAR)
        borde = self._borde(k, W2, (int(self.fu.size * 0.55) + 6) * z)
        if borde is not None:
            a, s = a * borde, s * borde
        a, s = a * fuerza, s * fuerza
        alfa = a + s * (1.0 - a)                     # las letras sobre su sombra (negra: no suma color)
        color = a[..., None] * np.float32([self.color[2], self.color[1], self.color[0]])
        if self.estilo == "brillo":
            pos = (u * 1.9 - 0.45) * W2              # una luz que cruza las letras
            xs = np.arange(W2, dtype=np.float32)
            br = np.exp(-((xs - pos) / (0.10 * W2)) ** 2)[None, :, None]
            color = np.minimum(255.0, color * (0.86 + 0.40 * br))
        return ix, iy, color, alfa

    def _borde(self, k, w, margen=0.0):
        """Lo que se ve del texto, a lo ancho (None = todo): lo que ya se escribió («escribe»), la frase que entra, o las letras que
        aparecen una tras otra («letras»: de la izquierda, o del centro hacia afuera) y, con «se_va», se van en el mismo orden."""
        np = self.np

        def hecho(u, blando, sitio):
            v = np.clip((min(1.0, max(0.0, u)) * (1.0 + blando) - sitio) / blando, 0.0, 1.0)
            return v * v * (3 - 2 * v)
        xs = np.linspace(0.0, 1.0, w, dtype=np.float32)
        letras, esc = self.det.get("letras"), self.det.get("escribe")
        if letras:
            sitio = np.clip((np.arange(w, dtype=np.float32) - margen) / max(1.0, w - 2.0 * margen), 0.0, 1.0)
            if letras == "centro":
                sitio = np.abs(2.0 * sitio - 1.0)
            ap, va = self.det.get("aparece") or [0, 0], self.det.get("se_va")
            ve = hecho((k - ap[0]) / float(max(1, ap[1] - ap[0])), 0.6, sitio) if k < ap[1] else None
            if va and k > va[0]:
                ido = 1.0 - hecho((k - va[0]) / float(max(1, va[1] - va[0])), 0.6, sitio)
                ve = ido if ve is None else ve * ido
            return None if ve is None else ve[None, :]
        if esc:
            u, blando = (k - esc[0]) / float(max(1, esc[1] - esc[0])), 0.10
        elif self.estilo == "frase" and self.entra:
            u, blando = (k + 1.0) / (self.entra * 1.8), 0.45
        else:
            return None
        return hecho(u, blando, xs)[None, :] if u < 1.0 else None
