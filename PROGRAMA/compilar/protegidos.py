# -*- coding: utf-8 -*-
"""
protegidos.py - La musica, los SFX, las fuentes con licencia y las plantillas de fabrica van CIFRADOS en el repositorio
publico (no se redistribuyen): AES-256-GCM con una clave que vive solo en tu PC (PROGRAMA/datos/clave_recursos.txt) y en
el secreto TRAILER_CLAVE de GitHub. Dos paquetes, cada uno en partes de < 90 MB en recursos_protegidos/:

  protegidos.bin.parteNN   recursos/audio/* + FogtwoNo5 + canciones con dueño
  fuentes.bin.parte01      las otras fuentes con licencia (LEMON MILK del credito de la intro)
  plantillas.bin.parteNN   recursos/plantillas_ref/** (2-dic: las plantillas de fabrica en el .dmg de Mac; sus videos
                           llevan musica con dueño: fuera de git y de la actualizacion publica, como en Windows)

  python protegidos.py cifrar [plantillas|protegidos]   los dos (o uno); el que no cambio NO se vuelve a cifrar (cada
                                                        cifrado es distinto y sumaria cientos de MB a git)
  python protegidos.py descifrar [destino]              (con TRAILER_CLAVE o la clave local) -> PROGRAMA/recursos
"""
import os
import io
import sys
import json
import base64
import hashlib
import zipfile

PROG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECURSOS = os.path.join(PROG, "recursos")
SALIDA = os.path.join(PROG, "recursos_protegidos")
CLAVE_LOCAL = os.path.join(PROG, "datos", "clave_recursos.txt")
FUENTES_CON_LICENCIA = ("FogtwoNo5.ttf", "LEMONMILK-Light.otf", "LEMONMILK-Bold.otf")      # = rutas.FUENTES_LICENCIA
TROZO = 90 * 1024 * 1024
HUELLAS = os.path.join(SALIDA, "huellas.json")       # paquete -> huella de lo cifrado (para no repetir)
AAD = b"trailer-automatico"


FUENTES_EN_PROTEGIDOS = ("FogtwoNo5.ttf",)       # (2-dic) las LEMON MILK van en su paquete chico («fuentes»)


def _protegidos():
    out = []
    # (5-dic) con sus subcarpetas: recursos/audio/SFX/<TIPO>/ es el banco de SFX reales (armado/banco_sfx.py)
    base = os.path.join(RECURSOS, "audio")
    for raiz, carpetas, fs in os.walk(base):
        carpetas.sort()
        for f in sorted(fs):
            if f.lower() != "desktop.ini" and not f.startswith("."):
                out.append(os.path.relpath(os.path.join(raiz, f), RECURSOS))
    for f in FUENTES_EN_PROTEGIDOS:
        if os.path.exists(os.path.join(RECURSOS, "fuentes", f)):
            out.append(os.path.join("fuentes", f))
    return out + musica_con_licencia()


def _fuentes():
    """(2-dic) Las fuentes con licencia que no estaban en el paquete grande (LEMON MILK, del credito de la intro: sin
    ellas el render falla al 4 %). Aparte para no volver a subir los 634 MB de musica por dos archivos de 60 KB."""
    return [os.path.join("fuentes", f) for f in FUENTES_CON_LICENCIA
            if f not in FUENTES_EN_PROTEGIDOS and os.path.exists(os.path.join(RECURSOS, "fuentes", f))]


def musica_con_licencia():
    """(1.8.7) Las versiones de canciones con derechos que la persona agrego a los estilos de musica (A Thousand Years,
    Perfect, Time...): su nombre lleva « - » y el titulo («02 ROMANTICA C - A THOUSAND YEARS (VIOLIN).mp3»). No van en
    git (.gitignore) ni en las actualizaciones publicas (construir.ps1): van cifradas aqui, como recursos/audio."""
    out = []
    tu_musica = os.path.join(RECURSOS, "musica", "TU MUSICA")
    for raiz, carpetas, fs in os.walk(os.path.join(RECURSOS, "musica")):
        carpetas[:] = [c for c in carpetas if c not in ("xv", "_descartadas")]
        # (1.8.9) «Tu música» (las carpetas de musica de la persona): todas tienen dueño, lleven « - » o no
        toda = raiz == tu_musica or raiz.startswith(tu_musica + os.sep)
        out += [os.path.relpath(os.path.join(raiz, f), RECURSOS) for f in fs
                if f.lower().endswith((".mp3", ".wav", ".m4a", ".flac")) and (toda or " - " in f)]
    return sorted(out)


def _plantillas():
    """(2-dic) recursos/plantillas_ref/** (sin desktop.ini ni ocultos)."""
    base = os.path.join(RECURSOS, "plantillas_ref")
    out = []
    for raiz, carpetas, fs in os.walk(base):
        carpetas[:] = [c for c in carpetas if not c.startswith(".")]
        out += [os.path.relpath(os.path.join(raiz, f), RECURSOS) for f in fs
                if not f.startswith(".") and f.lower() != "desktop.ini"]
    return sorted(out)


PAQUETES = {"protegidos": _protegidos, "fuentes": _fuentes, "plantillas": _plantillas}


def _clave():
    k = os.environ.get("TRAILER_CLAVE", "").strip()
    if not k and os.path.exists(CLAVE_LOCAL):
        k = open(CLAVE_LOCAL, encoding="utf-8").read().strip()
    return base64.b64decode(k) if k else None


def _partes(paquete):
    return sorted(f for f in os.listdir(SALIDA) if f.startswith(paquete + ".bin.parte")) if os.path.isdir(SALIDA) else []


def _huella(archivos):
    """De lo que entraria en el paquete: nombre y contenido de cada archivo."""
    h = hashlib.sha256()
    for rel in archivos:
        h.update(rel.replace(os.sep, "/").encode("utf-8") + b"\0")
        with open(os.path.join(RECURSOS, rel), "rb") as f:
            for trozo in iter(lambda: f.read(1 << 20), b""):
                h.update(trozo)
    return h.hexdigest()


def _abrir(paquete, clave):
    """El zip descifrado de un paquete ya cifrado, o None."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    partes = _partes(paquete)
    if not partes:
        return None
    datos = b"".join(open(os.path.join(SALIDA, f), "rb").read() for f in partes)
    return zipfile.ZipFile(io.BytesIO(AESGCM(clave).decrypt(datos[:12], datos[12:], AAD)))


def _igual_a_lo_cifrado(paquete, archivos, clave):
    """Sin huella guardada (paquetes de antes): se abre lo cifrado y se compara nombre, tamaño y CRC de cada archivo."""
    try:
        z = _abrir(paquete, clave)
    except Exception:
        return False
    if z is None:
        return False
    dentro = {i.filename: (i.file_size, i.CRC) for i in z.infolist()}
    if set(dentro) != {r.replace(os.sep, "/") for r in archivos}:
        return False
    for rel in archivos:
        tam, crc = dentro[rel.replace(os.sep, "/")]
        ruta = os.path.join(RECURSOS, rel)
        if os.path.getsize(ruta) != tam:
            return False
        c = 0
        with open(ruta, "rb") as f:
            for trozo in iter(lambda: f.read(1 << 20), b""):
                c = zipfile.crc32(trozo, c)
        if c != crc:
            return False
    return True


def cifrar(solo=None):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    clave = _clave()
    if clave is None:
        clave = AESGCM.generate_key(bit_length=256)
        os.makedirs(os.path.dirname(CLAVE_LOCAL), exist_ok=True)
        open(CLAVE_LOCAL, "w", encoding="utf-8").write(base64.b64encode(clave).decode())
    os.makedirs(SALIDA, exist_ok=True)
    huellas = json.load(open(HUELLAS, encoding="utf-8")) if os.path.exists(HUELLAS) else {}
    for paquete, lista in PAQUETES.items():
        if solo and paquete != solo:
            continue
        archivos = lista()
        if not archivos:
            print("%s: nada que cifrar" % paquete)
            continue
        huella = _huella(archivos)
        if _partes(paquete) and (huellas.get(paquete) == huella or
                                 (paquete not in huellas and _igual_a_lo_cifrado(paquete, archivos, clave))):
            huellas[paquete] = huella
            print("%s: sin cambios (%d archivos): no se vuelve a cifrar" % (paquete, len(archivos)))
            continue
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
            for rel in archivos:
                z.write(os.path.join(RECURSOS, rel), rel.replace(os.sep, "/"))
        nonce = os.urandom(12)
        datos = nonce + AESGCM(clave).encrypt(nonce, buf.getvalue(), AAD)
        for f in _partes(paquete):
            os.remove(os.path.join(SALIDA, f))
        n = 0
        for i in range(0, len(datos), TROZO):
            n += 1
            open(os.path.join(SALIDA, "%s.bin.parte%02d" % (paquete, n)), "wb").write(datos[i:i + TROZO])
        huellas[paquete] = huella
        print("%s: cifrados %d archivos (%.0f MB) en %d partes" % (paquete, len(archivos), len(datos) / 1e6, n))
    json.dump(huellas, open(HUELLAS, "w", encoding="utf-8"), indent=1)


def descifrar(destino=None):
    clave = _clave()
    if clave is None:
        raise SystemExit("Falta la clave (TRAILER_CLAVE)")
    destino = destino or RECURSOS
    for paquete in PAQUETES:
        z = _abrir(paquete, clave)
        if z is None:
            continue
        with z:
            z.extractall(destino)
            print("%s: descifrados %d archivos" % (paquete, len(z.namelist())))


if __name__ == "__main__":
    orden = sys.argv[1]
    if orden == "cifrar":
        cifrar(sys.argv[2] if len(sys.argv) > 2 else None)
    elif orden == "descifrar":
        descifrar(sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        raise SystemExit(__doc__)
