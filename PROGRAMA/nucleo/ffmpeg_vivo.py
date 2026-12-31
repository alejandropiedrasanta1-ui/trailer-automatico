# -*- coding: utf-8 -*-
"""ffmpeg_vivo.py - (31-dic) Ningún ffmpeg se queda esperando para siempre: escribirle, leerlo y esperar a que acabe, mirando si sigue ahí.

Lo usa todo lo que codifica con la tarjeta: el motor propio (entrega/motor_propio.py), las tomas firmes y el vuelo del dron (armado/firme_archivo.py,
vuelo_fluido.py) y los proxies (entrega/editable.py). En Windows el tubo se rompe con el proceso y todo va como siempre; la espera por ratos es de la Mac."""
import os
import re
import select
import subprocess
import sys
import tempfile
import time

import rutas

# (31-dic, VISTO en macOS 26, tres de tres con probar_motor_propio.py --veces 20: hora y media sin moverse) el ffmpeg que se cae mientras usa la tarjeta de
# Apple puede quedarse «saliendo» para siempre (ps lo da como E): ni está ni acaba, su tubo sigue abierto y quien le escribía o lo leía no volvía nunca, ni
# matándolo. En Mac se espera por ratos, mirando si sigue ahí de verdad. (En Windows el tubo se rompe con el proceso: como siempre)
MUERTO_S = 3.0                 # lo que se le espera al tubo de un ffmpeg que ya no está (puede quedar algo suyo por leer)


def se_acabo(p, desde):
    """¿Ya no hay a quién esperar? desde: cuándo fue la última vez que se movió."""
    if getattr(p, "trabado", False):
        return True
    ya = time.monotonic()
    if ya - max(desde, getattr(p, "mirado", 0)) <= MUERTO_S:
        return False
    if p.poll() is not None:
        return True
    p.mirado = ya
    if sys.platform != "darwin":
        return False
    try:
        r = subprocess.run(["/bin/ps", "-o", "stat=", "-p", str(p.pid)], stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
    except Exception:
        return False
    # (dos veces seguidas: uno sano también pasa por ahí un instante, al acabar)
    antes, p.saliendo = getattr(p, "saliendo", False), bool(re.search(rb"[EZ]", r.stdout)) or not r.stdout.strip()
    return antes and p.saliendo


def escribirle(p, datos):
    """Un cuadro entero al ffmpeg. OSError si ya no está."""
    v = memoryview(datos).cast("B")
    n, desde = 0, time.monotonic()
    if os.name == "nt":
        while n < len(v):                            # (con bufsize=0 puede tomar solo una parte)
            n += p.stdin.write(v[n:])
        return
    fd = p.stdin.fileno()
    os.set_blocking(fd, False)
    while n < len(v):
        try:
            n += os.write(fd, v[n:n + 1048576])
            desde = time.monotonic()
        except BlockingIOError:
            if not se_mueve(fd, select.POLLOUT) and se_acabo(p, desde):
                raise BrokenPipeError("el codificador ya no está") from None


def se_mueve(fd, que):
    """Un cuarto de segundo, como mucho, a que ese tubo tenga algo o sitio."""
    q = select.poll()
    q.register(fd, que)
    return bool(q.poll(250))


def leerle(p, v):
    """Lo que haya, en v; 0 = se acabó."""
    if os.name == "nt":
        return p.stdout.readinto(v)
    crudo, n, desde = getattr(p.stdout, "raw", p.stdout), 0, time.monotonic()      # (con bufsize=0 ya es el crudo)
    os.set_blocking(crudo.fileno(), False)
    while n < len(v):
        x = crudo.readinto(v[n:])
        if x is None:                                # (nada por ahora)
            if n:
                break
            if not se_mueve(crudo.fileno(), select.POLLIN) and se_acabo(p, desde):
                break
        elif not x:
            break
        else:
            n += x
    return n


def que_acabe(p, tope=900):
    """Espera a que ese ffmpeg termine; si lo cortaron por quedarse quieto y ni así se va, OSError."""
    fin, cortado = time.monotonic() + tope, None
    while True:
        try:
            return p.wait(0.5)
        except subprocess.TimeoutExpired:
            cortado = cortado or time.monotonic()
            if time.monotonic() - cortado > MUERTO_S and se_acabo(p, cortado):
                raise OSError("ni cortándolo se va") from None
            if time.monotonic() > fin:
                p.trabado = True
                p.kill()


def renglones(p):
    """Lo que va diciendo, renglón a renglón."""
    if os.name == "nt":
        yield from p.stdout
        return
    queda, trozo = b"", memoryview(bytearray(4096))
    while True:
        n = leerle(p, trozo)
        if not n:
            break
        *filas, queda = (queda + bytes(trozo[:n])).split(b"\n")
        yield from (f + b"\n" for f in filas)
    if queda:
        yield queda


def se_fue(p, tope=900):
    """¿Terminó de verdad? Sin error si no: se le da por perdido."""
    try:
        que_acabe(p, tope)
        return True
    except OSError:
        return False


def leer_entero(p, tam):
    """`tam` octetos justos, o None si ya no hay tantos."""
    q = bytearray(tam)
    v, o = memoryview(q), 0
    while o < tam:
        r = leerle(p, v[o:])
        if not r:
            return None
        o += r
    return q


def correr(orden, timeout=900, text=False):
    """Como subprocess.run(capture_output=True), pero vuelve siempre: subprocess.run, al pasarse de tiempo, lo mata y espera a que se vaya, y en Mac
    puede no irse nunca. Al que se quedó «saliendo» se le da por caído (returncode -9)."""
    con = dict(text=True, errors="replace") if text else {}
    if sys.platform != "darwin":
        return subprocess.run(orden, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout, creationflags=rutas.SIN_VENTANA, **con)
    with tempfile.TemporaryFile() as dice, tempfile.TemporaryFile() as queja:      # (a un archivo: leer su tubo tampoco volvía)
        p = subprocess.Popen(orden, stdin=subprocess.DEVNULL, stdout=dice, stderr=queja)
        try:
            r = que_acabe(p, timeout)
        except OSError:
            r = -9
        dice.seek(0), queja.seek(0)
        a, b = dice.read(), queja.read()
    return subprocess.CompletedProcess(orden, r, *((x.decode("utf-8", "replace") for x in (a, b)) if text else (a, b)))
