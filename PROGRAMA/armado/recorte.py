# -*- coding: utf-8 -*-
"""
recorte.py - RECORTE DE PERSONA local (sin internet): de un tramo de video saca a la gente con transparencia.

(17-nov, la persona: «aplica Magic Mask para transiciones o captions») La Mascara Magica de DaVinci no se puede manejar
por script (pide marcar a la persona a mano). Esto hace lo mismo por fuera: una red da el alfa de cada cuadro, `Calma` le
quita el parpadeo y ffmpeg lo une al video; sale un .mov ProRes 4444 CON transparencia: solo la gente. Puesto en una pista
ENCIMA de un titulo, el texto queda DETRAS de la persona.

(25-dic) LA RED ES BiRefNet_lite (Peng Zheng y otros), CODIGO Y PESOS CON LICENCIA MIT:
recursos/modelos/recorte_gente/LICENCIA.txt.
Antes era RobustVideoMatting, que es GPL-3.0 y no se puede repartir dentro de un programa que se vende. Medido en 15 tramos
de una boda: donde RobustVideoMatting perdia a la novia (vestido y velo blancos) o a los dos novios, esta los saca enteros y
deja fuera a la gente lejana. Mira cada cuadro por su cuenta: sin `Calma` parpadea el doble que la de antes; con ella, menos.

Los modelos (recursos/modelos/recorte_gente, 92 MB): los pesos una sola vez, en fp16 (pesos_1.bin y pesos_2.bin), y
cuatro grafos chicos que los comparten: apaisado y vertical, para la tarjeta (DirectML, todo en fp16) y para el
procesador (cuentas en fp32 y la convolucion deformable con Gather en vez de GridSample: un 40 % menos de trabajo).

    recortar(video, salida_mov, ini_s, dur_s) -> {"cuadros", "cobertura" (parte del cuadro que es persona, 0-1),
                                                  "centro" (cobertura en la franja central, donde va el texto)}

    python PROGRAMA/armado/recorte.py <video> <salida.mov> [ini_s dur_s]        prueba suelta
"""
import contextlib
import os
import subprocess
import sys
import threading

if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nucleo"))
import rutas

CARPETA = os.path.join(rutas.RECURSOS, "modelos", "recorte_gente")
MODELO = os.path.join(CARPETA, "%s_%s.onnx")       # % ("tarjeta" | "cpu", "h" | "v")
PESOS = [os.path.join(CARPETA, "pesos_%d.bin" % i) for i in (1, 2)]      # en dos: GitHub no quiere archivos de mas de 50 MB
ANCHO_IA = 1024                    # el alfa se calcula a 1024 x 576 (576 x 1024 en vertical) y se sube al del video
VRAM_LIBRE_GB = 3.0                # la red ocupa 2,1 GB de video: con menos de esto libre (DaVinci abierto), en el procesador
BLOQUE, SOLAPE = 180, 24           # cuadros que se calman juntos, y los de alrededor que miran (lo normal, un titulo, cabe en uno)
_sesiones = {}
_ABIERTA = [0]                     # cuántos la quieren abierta (abierta())
_CANDADO = threading.RLock()       # con la tarjeta, de a uno: dos cuadros a la vez en la misma sesión de DirectML la cuelgan


def disponible():
    if not all(os.path.exists(f) for f in PESOS + [MODELO % (q, k) for q in ("tarjeta", "cpu") for k in "hv"]):
        return False
    try:
        import cv2  # noqa: F401
        import onnxruntime  # noqa: F401
        import numpy  # noqa: F401
        return True
    except Exception:
        return False


def _sesion_ia(vertical=False, procesador=False):
    """La red apaisada o vertical: con DirectML si lo hay, cabe y rinde (rendimiento.sesion_onnx lo mide una vez y lo
    apunta); si no, el grafo del procesador. MEDIDO en la RTX 5070 Ti: 29 ms por cuadro (RobustVideoMatting, 20)."""
    k = "v" if vertical else "h"
    if procesador or k not in _sesiones:
        import rendimiento
        hilos, s, libre = max(2, (os.cpu_count() or 4) - 2), None, rendimiento.vram_libre_gb()
        if not procesador and rendimiento.proveedores_onnx()[0] != "CPUExecutionProvider" and \
                (libre is None or libre >= VRAM_LIBRE_GB):
            s = rendimiento.sesion_onnx(MODELO % ("tarjeta", k), hilos)
            if rendimiento.proveedor(s) == "procesador":
                s = None
        if s is None:
            import onnxruntime as ort
            ort.disable_telemetry_events()        # (25-dic) en Windows dejaba datos de uso en el registro del sistema
            op = ort.SessionOptions()
            op.log_severity_level = 3
            op.intra_op_num_threads = hilos
            op.add_session_config_entry("session.intra_op.allow_spinning", "0")
            s = ort.InferenceSession(MODELO % ("cpu", k), op, providers=["CPUExecutionProvider"])
        _sesiones[k] = s
    return _sesiones[k]


def soltar():
    """Suelta la red (2,1 GB de video): DaVinci la necesita en cuanto se acaba de recortar. Abrirla otra vez son 2-3 s."""
    if not _ABIERTA[0]:
        _sesiones.clear()


@contextlib.contextmanager
def abierta():
    """Varios recortes seguidos con la red abierta UNA vez; al salir se suelta. (27-dic, MEDIDO en los videos largos: buscar dónde escribir cada frase la abría
    y la soltaba en cada plano, una docena de veces por frase: de los 7 min 21 s de los textos del de 30, casi todo era eso.)"""
    with _CANDADO:
        _ABIERTA[0] += 1
    try:
        yield
    finally:
        with _CANDADO:
            _ABIERTA[0] -= 1
            soltar()


def _alfa(rgb):
    """El alfa (uint8, mismo tamaño) de un cuadro RGB de 1024 x 576 o 576 x 1024, tal como sale de la red."""
    import numpy as np
    vertical = rgb.shape[0] > rgb.shape[1]
    x = rgb.transpose(2, 0, 1)[None].astype(np.float32) / 255.0
    with _CANDADO:
        try:
            a = _sesion_ia(vertical).run(None, {"rgb": x})[0]
        except Exception:                                      # la tarjeta fallo a medias: este y los demas, en el procesador
            a = _sesion_ia(vertical, procesador=True).run(None, {"rgb": x})[0]
    return (np.clip(a[0, 0], 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)


def _tamano(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height,r_frame_rate", "-of", "csv=p=0", video], capture_output=True, text=True, errors="replace",
                       timeout=60, creationflags=rutas.SIN_VENTANA)
    w, h, fr = [x for x in r.stdout.strip().splitlines() if x.strip()][0].strip().split(",")[:3]
    a, b = (fr.split("/") + ["1"])[:2]
    return int(w), int(h), float(a) / float(b or 1)


def _tamano_ia(w, h):
    """(ancho, alto) de la red: la proporcion del video se estira a 16:9 o 9:16 (asi se entreno: todo a un mismo tamaño)."""
    corto = ANCHO_IA * 9 // 16
    return (ANCHO_IA, corto) if w >= h else (corto, ANCHO_IA)


class Calma:
    """Le quita el parpadeo a los alfas de una red que mira cada cuadro por su cuenta, sin dejar estela. A cada punto se le
    sigue la pista por el flujo optico (DIS, en cuadros de 512 de lado largo), y solo donde el flujo es de fiar: el de ida y
    vuelta se anula y la imagen llevada coincide (con la luz igualada: en la pista cambia de color de un cuadro a otro).
      1. QUIEN: el alfa medio de cada punto en todo el tramo. Si casi siempre fue gente y este cuadro la pierde (la red deja
         de ver al novio medio segundo), se pone; si casi nunca lo fue (una silla, alguien del fondo que sale un momento), se
         quita. Solo manchas enteras, y si antes y despues no se contradicen: el borde es siempre el de la red.
      2. MEDIANA de siete cuadros, en chico: lo que tiembla dos o tres cuadros (un trozo de vestido, una mano).
      3. BORDE: media de los cinco cuadros mas cercanos que se parecen, a tamaño entero.
    Un corte, un destello o algo muy rapido no tienen pista: ahi queda lo que dijo la red en ese cuadro."""
    LADO = 512
    PARTE = 0.45                       # gente (o no) mas de esta parte del tramo: manda
    A_LADO_PONE, A_LADO_QUITA = 0.15, 0.8      # y por lo menos (o como mucho) esto en cada lado, antes y despues
    SIN_PISTA = 0.55                   # lo que se le resta a un lado sin pista (el principio, algo que lo tapaba)
    PROPIO = 2.0                       # el alfa del propio cuadro cuenta como tantos: con poca pista, manda el
    SUAVE = 3.0
    RADIO = 3
    SIGMA = 0.22                       # cuanto pueden diferir dos alfas para promediarse (sobre 1)
    # mediana de siete con minimos y maximos: queda en la posicion 3
    RED7 = ((0, 5), (0, 3), (1, 6), (2, 4), (0, 1), (3, 5), (2, 6), (2, 3), (3, 6), (4, 5), (1, 4), (1, 3), (3, 4))

    def __init__(self, ancho, alto):
        """ancho, alto: los de los cuadros chicos (chico())."""
        import cv2
        import numpy as np
        self.cv, self.np, self.w, self.h = cv2, np, ancho, alto
        self.dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
        self.yy, self.xx = np.mgrid[0:alto, 0:ancho].astype(np.float32)
        self.k3, self.k5 = np.ones((3, 3), np.uint8), np.ones((5, 5), np.uint8)
        self.k7 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        self.peso = np.exp(-((np.arange(256) / (255.0 * self.SIGMA)) ** 2)).astype(np.float32).reshape(1, 256)

    @classmethod
    def chico(cls, rgb):
        """El cuadro al tamaño en que se mira el movimiento."""
        import cv2
        k = cls.LADO / float(max(rgb.shape[:2]))
        return cv2.resize(rgb, (int(round(rgb.shape[1] * k)), int(round(rgb.shape[0] * k))), interpolation=cv2.INTER_AREA)

    def _lleva(self, img, mx, my):
        return self.cv.remap(img, mx, my, self.cv.INTER_LINEAR, borderMode=self.cv.BORDER_REPLICATE)

    # ---- el movimiento
    def _fiable(self, u, v, ct, cs):
        """0-255: cuanto fiarse de que el punto de t esta en s donde dice el flujo u (v, el de vuelta). ct, cs: a la mitad."""
        cv, np, h, w = self.cv, self.np, self.h, self.w
        mx, my = self.xx + u[..., 0], self.yy + u[..., 1]
        d = np.abs(u + self._lleva(v, mx, my)).max(-1)
        mitad = (w // 2, h // 2)
        ll = self._lleva(cs, (cv.resize(mx, mitad, interpolation=cv.INTER_AREA) - 0.5) * 0.5,
                         (cv.resize(my, mitad, interpolation=cv.INTER_AREA) - 0.5) * 0.5)
        lado = max(5, max(w, h) // 16 | 1)
        luz = np.clip((cv.blur(ct, (lado, lado)).astype(np.float32) + 8.0) /
                      (cv.blur(ll, (lado, lado)).astype(np.float32) + 8.0), 0.3, 3.3)
        f = cv.absdiff(ll.astype(np.float32) * luz, ct.astype(np.float32))
        f = cv.blur(cv.max(cv.max(f[..., 0], f[..., 1]), f[..., 2]), (3, 3))
        c = cv.resize(np.clip((26.0 - f) / 14.0, 0, 1), (w, h)) * np.clip((1.6 - d) / 1.0, 0, 1)
        c[(mx < 0) | (my < 0) | (mx > w - 1) | (my > h - 1)] = 0
        return (c * 255.0 + 0.5).astype(np.uint8)

    def _flujos(self, rgbs):
        """Por cuadro t (desde el 1): (flujo de t a t-1, cuanto fiarse, flujo de t-1 a t, cuanto fiarse). En fp16 y uint8: un
        tramo de 200 cuadros son 300 MB."""
        cv, corto, r, g0, m0 = self.cv, self.np.float16, [None], None, None
        for c in rgbs:
            g, m = cv.cvtColor(c, cv.COLOR_RGB2GRAY), cv.resize(c, (self.w // 2, self.h // 2), interpolation=cv.INTER_AREA)
            if g0 is not None:
                u, v = self.dis.calc(g, g0, None), self.dis.calc(g0, g, None)
                r.append((u.astype(corto), self._fiable(u, v, m, m0), v.astype(corto), self._fiable(v, u, m0, m)))
            g0, m0 = g, m
        return r

    def _paso(self, fl, t, s):
        """(flujo, cuanto fiarse 0-1) del cuadro t a su vecino s."""
        u, c = fl[t][:2] if s < t else fl[s][2:]
        return u.astype(self.np.float32), c.astype(self.np.float32) / 255.0

    def _cerca(self, t, fl, radio):
        """{s: (mapa x, mapa y, cuanto fiarse)} para traer al cuadro t lo de sus vecinos."""
        r = {}
        for p in (-1, 1):
            mx, my, f = self.xx, self.yy, None
            for d in range(1, radio + 1):
                s = t + p * d
                if not 0 <= s < len(fl):
                    break
                u, c = self._paso(fl, s - p, s)
                c, u = self._lleva(c, mx, my), self._lleva(u, mx, my)
                f = c if f is None else self.cv.min(f, c)
                mx, my = mx + u[..., 0], my + u[..., 1]
                r[s] = (mx, my, f)
        return r

    # ---- 1. quien es gente
    def _suma(self, M, a):
        """La memoria llevada M (suma del alfa, cuenta, suma de cuadrados) mas este cuadro. Si no se parecen en una raya fina
        es lo que se va destapando junto a alguien (el flujo le arrastra la memoria del de delante): se empieza de cero. Si es
        una mancha, es la red que cambio de idea: la memoria sigue."""
        cv, np = self.cv, self.np
        d = (np.abs(M[..., 0] / np.maximum(M[..., 1], 1e-3) - a) > 0.15).astype(np.uint8)
        if d.any():
            raya = d & (1 - (cv.dilate(cv.morphologyEx(d, cv.MORPH_OPEN, self.k7), self.k7) & d))
            if raya.any():
                M = M * (1.0 - raya.astype(np.float32))[..., None]
        return M + np.dstack([a, np.ones_like(a), a * a])

    def _quien(self, alfas, fl):
        """Los alfas con lo que falta puesto y lo que sobra quitado (_corrige), mirando todo el tramo."""
        cv, np, n = self.cv, self.np, len(alfas)
        ch = [self._achica(a) for a in alfas]
        M, ida = None, []
        for t in range(n):                                     # la memoria de los cuadros de antes, sin contar este
            if t:
                u, c = self._paso(fl, t, t - 1)
                M = self._lleva(M, self.xx + u[..., 0], self.yy + u[..., 1]) * c[..., None]
            a = ch[t].astype(np.float32) / 255.0
            M = self._suma(np.zeros(a.shape + (3,), np.float32) if M is None else M, a)
            ida.append((M - np.dstack([a, np.ones_like(a), a * a])).astype(np.float16))
        r, M = [None] * n, None
        for t in range(n - 1, -1, -1):                         # y la de los de despues, hacia atras
            if M is not None:
                v, c = self._paso(fl, t, t + 1)
                M = self._lleva(M, self.xx + v[..., 0], self.yy + v[..., 1]) * c[..., None]
            a = ch[t].astype(np.float32) / 255.0
            M = self._suma(np.zeros(a.shape + (3,), np.float32) if M is None else M, a)
            A = cv.GaussianBlur(ida.pop().astype(np.float32), (0, 0), self.SUAVE)
            D = cv.GaussianBlur(M - np.dstack([a, np.ones_like(a), a * a]), (0, 0), self.SUAVE)
            antes, desp = A[..., 0] / np.maximum(A[..., 1], 1e-2), D[..., 0] / np.maximum(D[..., 1], 1e-2)
            sa, sd = A[..., 1] < 3.0, D[..., 1] < 3.0          # sin pista por ese lado: lo del otro, con menos fuerza
            sin = self.SIN_PISTA * np.where(a > 0.5, 1.0, -1.0)
            antes, desp = np.where(sa, np.where(sd, a, desp + sin), antes), np.where(sd, np.where(sa, a, antes + sin), desp)
            s = A + D
            r[t] = self._corrige(alfas[t], a, (s[..., 0] + self.PROPIO * a) / (s[..., 1] + self.PROPIO), antes, desp,
                                 s[..., 2] / np.maximum(s[..., 0], 1e-2))
        return r

    def _enteras(self, flojo, fuerte):
        """Las manchas de `flojo` que lo son de verdad (al menos la mitad cumple `fuerte`), enteras: sin lunares."""
        cv, np = self.cv, self.np
        flojo = flojo.astype(np.uint8)
        z = cv.morphologyEx(flojo, cv.MORPH_OPEN, self.k7)
        if not z.any():
            return z
        n, et, st, _c = cv.connectedComponentsWithStats(z, connectivity=4)
        si = np.bincount(et.ravel(), weights=fuerte.ravel().astype(np.float32), minlength=n) >= 0.5 * st[:, cv.CC_STAT_AREA]
        si[0] = False
        return cv.dilate(si[et].astype(np.uint8), self.k7) & cv.dilate(flojo, self.k3)

    def _corrige(self, alfa, a, media, antes, desp, lleno):
        """El alfa entero con las manchas que faltan puestas y las que sobran quitadas. En chico y de cada punto: a, su alfa;
        media, el de todo el tramo; antes y desp, el de cada lado; lleno, el de cuando si era gente."""
        cv, np = self.cv, self.np
        falta = self._enteras((media > self.PARTE - 0.1) & (np.minimum(antes, desp) > self.A_LADO_PONE) & (a < 0.5 * lleno),
                              media > self.PARTE)
        sobra = self._enteras((media < self.PARTE + 0.1) & (np.maximum(antes, desp) < self.A_LADO_QUITA) & (a > 0.25),
                              media < self.PARTE)
        if sobra.any():                                        # los restos sueltos de lo que se quito, tambien fuera
            n, et, st, _c = cv.connectedComponentsWithStats(((a > 0.3) & (sobra == 0)).astype(np.uint8), connectivity=4)
            si = np.bincount(et[cv.dilate(sobra, self.k5) > 0], minlength=n) > 0
            si &= st[:, cv.CC_STAT_AREA] < min(int(sobra.sum()), a.size // 25)
            si[0] = False
            sobra |= si[et].astype(np.uint8)
            sobra = cv.dilate(sobra, self.k3) & ((a > 0.02) & ((a < 0.3) | (sobra > 0))).astype(np.uint8)
        m = falta | sobra
        if not m.any():
            return alfa
        bien = np.where(falta > 0, np.maximum(a, lleno), np.where(sobra > 0, 0.0, a)).astype(np.float32)
        return self._mezcla(alfa, cv.GaussianBlur(bien, (0, 0), 0.8) * 255.0, cv.dilate(m, self.k3).astype(np.float32))

    def _mezcla(self, alfa, chico, cuanto):
        """El alfa entero con lo del chico (0-255) donde `cuanto` (0-1) lo pide."""
        cv, np, (H, W) = self.cv, self.np, alfa.shape
        q = cv.resize(cv.GaussianBlur(cuanto, (0, 0), 1.0), (W, H))
        b = cv.resize(chico.astype(np.float32), (W, H), interpolation=cv.INTER_CUBIC)
        e = alfa.astype(np.float32)
        return np.clip(e + (b - e) * q + 0.5, 0, 255).astype(np.uint8)

    # ---- 2 y 3. lo que tiembla
    def _mediana(self, al, fl):
        cv, np, R = self.cv, self.np, self.RADIO
        ch, sal = [self._achica(a) for a in al], []
        for t in range(len(al)):
            v = self._cerca(t, fl, R)
            p = [ch[t]] + [np.where(v[s][2] > 0.5, self._lleva(ch[s], v[s][0], v[s][1]), ch[t]) if s in v else ch[t]
                           for s in range(t - R, t + R + 1) if s != t]
            for i, j in self.RED7:
                p[i], p[j] = cv.min(p[i], p[j]), cv.max(p[i], p[j])
            dif = cv.dilate(cv.absdiff(p[R], ch[t]), self.k3).astype(np.float32)
            q = np.clip((dif - 38.0) / 50.0, 0, 1)
            sal.append(self._mezcla(al[t], p[R], q) if float(q.max()) > 0 else al[t])
        return sal

    def _borde(self, al, fl):
        cv, np, (H, W) = self.cv, self.np, al[0].shape
        ex, ey, sal = W / float(self.w), H / float(self.h), []
        for t, c in enumerate(al):
            num, den = c.astype(np.float32), np.ones((H, W), np.float32)
            for s, (mx, my, f) in self._cerca(t, fl, 2).items():
                a = self._lleva(al[s], cv.resize((mx + 0.5) * ex - 0.5, (W, H)), cv.resize((my + 0.5) * ey - 0.5, (W, H)))
                p = cv.multiply(cv.LUT(cv.absdiff(a, c), self.peso), cv.resize(f, (W, H)))
                cv.accumulateProduct(a.astype(np.float32), p, num)
                den += p
            sal.append(cv.divide(num, den, dtype=cv.CV_8U))
        return sal

    def _achica(self, a):
        return self.cv.resize(a, (self.w, self.h), interpolation=self.cv.INTER_AREA)

    def todo(self, alfas, chicos):
        """Los alfas (uint8) ya quietos. chicos: los cuadros de chico(), uno por alfa."""
        if len(alfas) < 3:
            return list(alfas)
        fl = self._flujos(chicos)
        return self._borde(self._mediana(self._quien(alfas, fl), fl), fl)


def _calmados(pares):
    """De (alfa, cuadro chico) uno tras otro, los alfas ya quietos en el mismo orden, por bloques que se solapan."""
    alfas, chicos, dados = [], [], 0                           # dados: los del principio de la lista que ya se entregaron
    for a, c in pares:
        alfas.append(a)
        chicos.append(c)
        if len(alfas) == dados + BLOQUE + SOLAPE:
            yield from Calma(c.shape[1], c.shape[0]).todo(alfas, chicos)[dados:dados + BLOQUE]
            fuera = dados + BLOQUE - SOLAPE
            alfas, chicos, dados = alfas[fuera:], chicos[fuera:], SOLAPE
    if len(alfas) > dados:
        yield from Calma(chicos[0].shape[1], chicos[0].shape[0]).todo(alfas, chicos)[dados:]


def recortar(video, salida, ini_s=0.0, dur_s=None, log=print):
    """El tramo [ini_s, ini_s + dur_s] de `video`, solo la gente, a `salida` (.mov ProRes 4444 con alfa)."""
    import numpy as np
    w, h, fps = _tamano(video)
    wi, hi = _tamano_ia(w, h)
    tramo = ["-ss", "%.3f" % ini_s] + (["-t", "%.3f" % dur_s] if dur_s else [])
    lee = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error"] + tramo + ["-i", video, "-vf",
                            "scale=%d:%d:flags=area" % (wi, hi), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE, creationflags=rutas.SIN_VENTANA)
    os.makedirs(os.path.dirname(os.path.abspath(salida)), exist_ok=True)

    def pares():
        tam = wi * hi * 3
        while True:
            b = lee.stdout.read(tam)
            if len(b) < tam:
                return
            c = np.frombuffer(b, np.uint8).reshape(hi, wi, 3)
            yield _alfa(c), Calma.chico(c)
    escribe, n, cob, cen = None, 0, 0.0, 0.0
    try:
        for a in _calmados(pares()):
            if escribe is None:
                escribe = subprocess.Popen(
                    ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"] + tramo + ["-i", video, "-f", "rawvideo", "-pix_fmt", "gray",
                     "-s", "%dx%d" % (wi, hi), "-r", "%.6f" % fps, "-i", "-", "-filter_complex",
                     "[1:v]scale=%d:%d:flags=bicubic,format=gray[a];[0:v]format=yuv444p10le[v];[v][a]alphamerge" % (w, h),
                     "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-an", "-shortest", salida],
                    stdin=subprocess.PIPE, creationflags=rutas.SIN_VENTANA)
            cob += float(a.mean()) / 255.0
            cen += float(a[int(hi * 0.3):int(hi * 0.7), int(wi * 0.2):int(wi * 0.8)].mean()) / 255.0
            escribe.stdin.write(a.tobytes())
            n += 1
    finally:
        soltar()
        lee.kill()
        if escribe is not None:
            try:
                escribe.stdin.close()
            except Exception:
                pass
            escribe.wait()
    if not n or not os.path.exists(salida):
        return None
    return {"cuadros": n, "cobertura": round(cob / n, 3), "centro": round(cen / n, 3), "fps": fps}


def alfas(video, tiempos, ancho=ANCHO_IA, previos=5):
    """{t: alfa (alto x ancho, 0-1)} de la gente en esos segundos de `video`, sin escribir nada. (19-nov) Para decidir
    ANTES de recortar todo el tramo si el texto detras se va a poner. De los `previos` + 1 cuadros que acaban en t se miran
    tres y vale la mediana: si la red pierde a alguien justo en uno, no cambia la cuenta. (`ancho` ya no se usa: la red tiene
    su tamaño.)"""
    import numpy as np
    w, h, fps = _tamano(video)
    wi, hi = _tamano_ia(w, h)
    out, tam = {}, wi * hi * 3
    try:
        for t in tiempos:
            ini = max(0.0, t - previos / float(fps or 24))
            r = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.3f" % ini, "-i", video, "-frames:v", str(previos + 1),
                                "-vf", "scale=%d:%d:flags=area" % (wi, hi), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                               capture_output=True, timeout=120, creationflags=rutas.SIN_VENTANA)
            n = len(r.stdout) // tam
            a = [_alfa(np.frombuffer(r.stdout[i * tam:(i + 1) * tam], np.uint8).reshape(hi, wi, 3))
                 for i in sorted({0, n // 2, n - 1}) if n]
            if a:
                out[t] = (np.median(np.stack(a), 0) if len(a) > 2 else a[-1]).astype(np.float32) / 255.0
    finally:
        soltar()
    return out


if __name__ == "__main__":
    import time
    t0 = time.time()
    a = sys.argv[1:]
    r = recortar(a[0], a[1], float(a[2]) if len(a) > 2 else 0.0, float(a[3]) if len(a) > 3 else None)
    print(r, "en %.1f s" % (time.time() - t0))
