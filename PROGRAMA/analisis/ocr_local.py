# -*- coding: utf-8 -*-
"""
ocr_local.py - (1.9.30, 1-dic, la persona: «sí, las dos» IAs locales) Lector de texto PP-OCRv5 latino (PaddleOCR) en
ONNX (recursos/modelos/ocr_latin, Apache 2.0, 7,9 MB; corre en CPU con onnxruntime, sin tarjeta): lee español con
tildes y Ñ. Lo usa edicion_ref para leer cada caption de una plantilla SIN la IA grande (Gemma no cabe con DaVinci
abierto o en un equipo chico) y saber si es el NOMBRE (que se cambia por el del evento) o una frase (que se copia).

    leer(img_rgb)          -> (texto, confianza 0-1)     una línea de texto ya recortada
    es_nombre(texto)       -> True si parece un nombre propio («Damaris», «Denis & Iris»)
"""
import os
import re

import rutas

CARPETA = os.path.join(rutas.RECURSOS, "modelos", "ocr_latin")
ALTO = 48                                   # el modelo pide 48 de alto (entrada [n, 3, 48, ancho])
_estado = {}


def disponible():
    return os.path.isfile(os.path.join(CARPETA, "rec.onnx")) and os.path.isfile(os.path.join(CARPETA, "dict.txt"))


def _cargar():
    if "s" not in _estado:
        import onnxruntime as ort
        ort.disable_telemetry_events()        # (25-dic) en Windows dejaba datos de uso en el registro del sistema
        op = ort.SessionOptions()
        op.intra_op_num_threads = max(1, (os.cpu_count() or 4) // 2)
        op.add_session_config_entry("session.intra_op.allow_spinning", "0")      # (23-dic) sin hilos girando en vacío
        _estado["s"] = ort.InferenceSession(os.path.join(CARPETA, "rec.onnx"), op, providers=["CPUExecutionProvider"])
        with open(os.path.join(CARPETA, "dict.txt"), encoding="utf-8") as f:
            _estado["letras"] = [ln.rstrip("\r\n") for ln in f] + [" "]      # + el espacio (use_space_char)
    return _estado["s"], _estado["letras"]


def leer(img):
    """(texto, confianza) de UNA línea (RGB uint8). Como PaddleOCR: a 48 de alto, BGR, (x/255 - 0.5)/0.5, CTC."""
    import cv2
    import numpy as np
    if not disponible() or img is None or img.size == 0:
        return "", 0.0
    s, letras = _cargar()
    h, w = img.shape[:2]
    ancho = max(16, min(1600, int(round(w * ALTO / float(max(1, h))))))
    x = cv2.resize(cv2.cvtColor(img, cv2.COLOR_RGB2BGR), (ancho, ALTO), interpolation=cv2.INTER_CUBIC)
    x = ((x.astype(np.float32) / 255.0) - 0.5) / 0.5
    sal = s.run(None, {s.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0][0]      # (pasos, clases)
    idx, prob = sal.argmax(-1), sal.max(-1)
    texto, confs, antes = [], [], -1
    for i, p in zip(idx, prob):
        if i != antes and i != 0 and i - 1 < len(letras):
            texto.append(letras[i - 1])
            confs.append(float(p))
        antes = i
    return "".join(texto).strip(), (sum(confs) / len(confs) if confs else 0.0)


def leer_mascara(mascara):
    """Lee una máscara de letras (True = letra) como negro sobre blanco, con margen: así lee el texto limpio, sin el
    fondo de la toma (MEDIDO: es como mejor lee los captions blancos sobre fondos movidos)."""
    import numpy as np
    m = np.asarray(mascara, float)
    if m.max() <= 1.0:
        m = m * 255.0
    img = (255.0 - m).clip(0, 255).astype(np.uint8)
    pad = max(4, img.shape[0] // 4)
    img = np.pad(img, ((pad, pad), (pad, pad)), constant_values=255)
    return leer(np.repeat(img[..., None], 3, -1))


# palabras de frases de video (lo que NO es un nombre)
COMUNES = set("""
de la el los las lo mi mis tu tus su sus y e en un una unos unas a al del con por para que es son este esta estos
estas hoy siempre nuestro nuestra nuestros the of and our my your to in on for with is are this
fiesta xv x v quince quinceañera quinceañero quinceanera quinceanero años anos año ano boda bodas bautizo graduacion
graduación cumpleaños cumpleanos cumple feliz novios novia novio esposos familia celebracion celebración celebrando noche
dia día sueño sueños sueno suenos magia mágica magica mágico magico momento momentos recuerdo recuerdos amor juntos
bienvenidos bienvenida gracias presentando presenta invitación invitacion capitulo capítulo ceremonia iglesia
recepción recepcion vals brindis baile sorpresa preparativos maquillaje misa padres padrinos amigos especial princesa
reina reel trailer tráiler film cinematic wedding day love story forever together welcome thanks save date princess
queen happy birthday party night dream dreams memories moments first dance just married bride groom ceremony
mr mrs sr sra señor señora diosa vestido zapatillas zapatos anillos ramo pastel torta
""".split())


def _pegadas(p):
    """¿La palabra son palabras de frase pegadas? (MEDIDO: el lector lee «MIQUINCEAÑERO:» sin espacio). Trozos de 2
    letras o más (con las de una, «eva» = e + v + a)."""
    n = len(p)
    ok = [True] + [False] * n
    for i in range(1, n + 1):
        ok[i] = any(ok[j] and p[j:i] in COMUNES for j in range(max(0, i - 14), i - 1))
    return ok[n]


def es_nombre(texto):
    """¿Es un nombre propio? Sin números, con al menos una palabra que no es de frase y casi todas así («Damaris»,
    «Denis & Iris», «ANA Y LUIS»; no «MI QUINCEAÑERO:», «TUS 15», «en un reel»)."""
    t = str(texto or "").strip()
    if not t or any(ch.isdigit() for ch in t):
        return False
    palabras = [p.lower() for p in re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+", t)]
    if not palabras:
        return False
    propias = [p for p in palabras if p not in COMUNES and len(p) >= 2 and not _pegadas(p)]
    return bool(propias) and len(propias) >= 0.6 * len([p for p in palabras if p not in ("y", "e", "and")])
