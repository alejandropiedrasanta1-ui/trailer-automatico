# -*- coding: utf-8 -*-
"""
guardia_lectura.py - Gancho PreToolUse de Claude Code: NIEGA leer entero un archivo grande del proyecto.

(21-dic, la persona: «un plan completo para ahorrar tokens, para que no relea el proyecto completo nunca… aplica todo»)
Una regla escrita en CLAUDE.md se puede saltar; esto no. Lo llama .claude/settings.json antes de cada Read, Bash y
PowerShell, con la llamada en JSON por la entrada. Sin salida = pasa; si imprime la negativa (JSON), la llamada no se
hace y Claude lee el motivo, que ya dice la orden correcta.

  Read      archivo del proyecto de más de LINEAS_GRANDE líneas (o PESO_GRANDE bytes): solo con «limit» ≤ TROZO.
            docs/mapa.json: nunca (se consulta con mapa_codigo.py).
            El MISMO trozo otra vez sin que el archivo haya cambiado: se niega UNA vez («ya lo leíste»); si de verdad
            hace falta (el contexto se resumió), la segunda pasa.
  Bash/PS   cat · type · Get-Content · gc · more · less · bat sobre uno de esos archivos sin recorte en su misma orden
            (head, tail, -TotalCount, -Tail, Select-Object -First/-Last, Select-String, Measure-Object, .Length…).

Fuera del proyecto, imágenes, PDF y cuadernos: pasa todo. Un error del gancho: pasa (nunca estorba el trabajo).
Apagarlo: TRAILER_GUARDIA=0 en el entorno.   Probarlo: python PROGRAMA/herramientas/guardia_lectura.py --probar
"""
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]            # la carpeta del proyecto (esto está en PROGRAMA/herramientas)
LINEAS_GRANDE = 400                                   # más que esto, nunca entero
PESO_GRANDE = 60_000                                  # bytes: un JSON de pocas líneas larguísimas también es grande
TROZO = 200                                           # líneas por lectura de un archivo grande
REPETIR_DESDE = 60                                    # líneas: releer algo más corto no se vigila
SIEMPRE_NO = ("PROGRAMA/docs/mapa.json",)
PASAN = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".ico", ".pdf", ".ipynb"}
MAPA = "python PROGRAMA/herramientas/mapa_codigo.py"

VOLCAR = re.compile(r"(?:^|[\s(|;&{])(cat|type|gc|Get-Content|more|less|bat)\s+", re.I)
RECORTE = re.compile(
    r"-TotalCount|-Tail\b|-First\b|-Last\b|-Skip\b|\bhead\b|\btail\b|Measure-Object|Select-String|\bsls\b|\bgrep\b"
    r"|\brg\b|\bfindstr\b|\bwc\b|\.Length\b|\.Count\b|Where-Object|ConvertFrom-Json|\bjq\b|\bsed\b|\bawk\b|\bcut\b"
    r"|\bpython\b|\bsort\b|\buniq\b|\bdiff\b|Compare-Object|Out-Null|Out-File|Set-Content|Get-FileHash"
    r"|\$\w+\s*=|\w+=\$\(|\[\s*-?\d+\s*\.\.|(?<![0-9&])>\s*[^&\s]", re.I)
TROZOS_ORDEN = re.compile(r"\"[^\"]*\"|'[^']*'|[^\s|;&)]+")


def _ruta(texto, cwd=None):
    """El archivo que nombra un texto (Windows o «/e/carpeta» de Git Bash), o None si no se puede saber."""
    t = (texto or "").strip().strip("\"'")
    if not t or any(c in t for c in "*?$`<>"):
        return None
    m = re.match(r"^/([a-zA-Z])/(.*)$", t)
    if m:
        t = "%s:/%s" % (m.group(1), m.group(2))
    p = Path(t)
    if not p.is_absolute():
        p = (_ruta(cwd) or RAIZ) / p
    return p


def _dentro(p):
    """La ruta dentro del proyecto («PROGRAMA/armado/x.py»), o None si está fuera."""
    try:
        return p.resolve().relative_to(RAIZ).as_posix()
    except Exception:
        return None


def _medir(p):
    """(líneas, bytes) de un archivo de texto; None si no es archivo o no se vigila."""
    if p.suffix.lower() in PASAN or not p.is_file():
        return None
    peso = p.stat().st_size
    if peso > 200_000_000:
        return 10 ** 9, peso
    n = 0
    with open(p, "rb") as f:
        for trozo in iter(lambda: f.read(1 << 20), b""):
            n += trozo.count(b"\n")
    return n + 1, peso


def _grande(m):
    return bool(m) and (m[0] > LINEAS_GRANDE or m[1] > PESO_GRANDE)


def _consejo(rel, p):
    if rel in SIEMPRE_NO:
        return "se consulta con «%s mapa <palabras>» y «mapa id=<tema> [vigente N | nota N | buscar <palabras>]»" % MAPA
    if p.suffix.lower() == ".py":
        return ("usa «%s simbolo <nombre>» (el código de UNA función) · «donde <nombre>» · «modulo %s <palabras>» · "
                "«llamadas <nombre>»; o Grep y luego Read con offset y limit ≤ %d" % (MAPA, p.stem, TROZO))
    return "usa Grep para dar con la línea y luego Read con offset y limit ≤ %d" % TROZO


# ---------------------------------------------------------------- lo ya leído en esta sesión
def _archivo_estado(sesion):
    carpeta = Path(tempfile.gettempdir()) / "trailer_guardia"
    carpeta.mkdir(parents=True, exist_ok=True)
    f = carpeta / (re.sub(r"[^\w-]", "_", sesion)[:80] + ".json")
    if not f.exists():                                # sesión nueva: de paso se barren las de hace más de 3 días
        for viejo in carpeta.glob("*.json"):
            try:
                if time.time() - viejo.stat().st_mtime > 3 * 86400:
                    viejo.unlink()
            except OSError:
                pass
    return f


def _ya_leido(sesion, rel, p, a, b):
    """True si [a, b] de ese archivo ya se leyó en esta sesión, el archivo no cambió y es la PRIMERA vez que se repite
    (se niega una vez; la siguiente pasa). Apunta la lectura."""
    if not sesion or b - a + 1 < REPETIR_DESDE:
        return False
    f = _archivo_estado(sesion)
    try:
        estado = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        estado = {}
    cambio = p.stat().st_mtime_ns
    e = estado.get(rel)
    if not e or e.get("cambio") != cambio:
        e = {"cambio": cambio, "leido": [], "avisado": []}
    repetido = any(x <= a and b <= y for x, y in e["leido"])
    negar = repetido and [a, b] not in e["avisado"]
    if negar:
        e["avisado"].append([a, b])
    elif repetido:
        e["avisado"].remove([a, b])
    else:
        e["leido"].append([a, b])
    estado[rel] = e
    f.write_text(json.dumps(estado), encoding="utf-8")
    return negar


# ---------------------------------------------------------------- cada herramienta
def revisar_read(ti, sesion=""):
    """El motivo para negar este Read, o None si pasa."""
    p = _ruta(ti.get("file_path"))
    rel = _dentro(p) if p else None
    m = _medir(p) if rel else None
    if not m:
        return None
    lineas = m[0]
    limite = int(ti.get("limit") or 0)
    desde = max(1, int(ti.get("offset") or 1))
    if _grande(m):
        if rel in SIEMPRE_NO:
            return "«%s» no se lee: %s." % (rel, _consejo(rel, p))
        if not limite or limite > TROZO:
            return "«%s» tiene %d líneas: no se lee entero ni en trozos de más de %d. Mejor: %s." % (
                rel, lineas, TROZO, _consejo(rel, p))
    hasta = min(lineas, desde + limite - 1) if limite else lineas
    if _ya_leido(sesion, rel, p, desde, hasta):
        return ("Ya leíste «%s» líneas %d-%d en esta sesión y el archivo no ha cambiado: está en tu contexto, no lo "
                "releas. Si de verdad ya no lo tienes (el contexto se resumió), repite la lectura: la segunda pasa."
                % (rel, desde, hasta))
    return None


def revisar_orden(orden, cwd=None):
    """El motivo para negar esta orden de Bash o PowerShell, o None si pasa."""
    for sentencia in re.split(r";|&&|\|\||\n", orden or ""):
        m = VOLCAR.search(sentencia)
        if not m or RECORTE.search(sentencia):
            continue
        resto = sentencia[m.end():].split("|")[0]
        for trozo in TROZOS_ORDEN.findall(resto):
            if trozo.startswith("-"):
                continue
            p = _ruta(trozo, cwd)
            rel = _dentro(p) if p else None
            med = _medir(p) if rel else None
            if _grande(med):
                return "«%s» tiene %d líneas: «%s» lo volcaría entero. Mejor: %s; o recorta en la misma orden (%s)." % (
                    rel, med[0], m.group(1), _consejo(rel, p),
                    "| Select-Object -First N, -TotalCount N, Select-String, | head -n N")
    return None


def decidir(dato):
    herramienta, ti = dato.get("tool_name"), dato.get("tool_input") or {}
    if herramienta == "Read":
        return revisar_read(ti, "%s_%s" % (dato.get("session_id") or "", dato.get("agent_id") or ""))
    if herramienta in ("Bash", "PowerShell"):
        return revisar_orden(ti.get("command"), dato.get("cwd"))
    return None


def _probar():
    """Los casos de siempre, sin Claude: «python guardia_lectura.py --probar»."""
    grande = "PROGRAMA/armado/build_trailers.py"
    chico = "PROGRAMA/config/version.txt"
    s = "prueba_%d" % os.getpid()
    casos = [
        ("Read entero de uno grande", {"tool_name": "Read", "tool_input": {"file_path": grande}}, True),
        ("Read de 500 líneas", {"tool_name": "Read", "tool_input": {"file_path": grande, "limit": 500}}, True),
        ("Read de 80 líneas", {"tool_name": "Read", "session_id": s,
                               "tool_input": {"file_path": grande, "offset": 100, "limit": 80}}, False),
        ("el mismo trozo otra vez", {"tool_name": "Read", "session_id": s,
                                     "tool_input": {"file_path": grande, "offset": 100, "limit": 80}}, True),
        ("y la tercera pasa", {"tool_name": "Read", "session_id": s,
                               "tool_input": {"file_path": grande, "offset": 100, "limit": 80}}, False),
        ("mapa.json, ni a trozos", {"tool_name": "Read", "tool_input": {"file_path": SIEMPRE_NO[0], "limit": 50}}, True),
        ("un archivo pequeño", {"tool_name": "Read", "tool_input": {"file_path": chico}}, False),
        ("fuera del proyecto", {"tool_name": "Read", "tool_input": {"file_path": str(Path(tempfile.gettempdir()) / "x.txt")}}, False),
        ("Get-Content entero", {"tool_name": "PowerShell", "tool_input": {"command": "Get-Content %s" % grande}}, True),
        ("Get-Content recortado", {"tool_name": "PowerShell",
                                   "tool_input": {"command": "Get-Content %s | Select-Object -First 20" % grande}}, False),
        ("Get-Content para contar", {"tool_name": "PowerShell",
                                     "tool_input": {"command": "(Get-Content \"%s\" -Raw).Length" % grande}}, False),
        ("cat entero", {"tool_name": "Bash", "tool_input": {"command": "cd x && cat '%s' 2>/dev/null" % grande}}, True),
        ("cat con head", {"tool_name": "Bash", "tool_input": {"command": "cat %s | head -5" % grande}}, False),
        ("otra orden cualquiera", {"tool_name": "Bash", "tool_input": {"command": "git status"}}, False),
    ]
    mal = 0
    for nombre, dato, se_niega in casos:
        motivo = decidir(dato)
        bien = bool(motivo) == se_niega
        mal += not bien
        print("%s  %-26s %s" % ("bien " if bien else "FALLA", nombre, "negado" if motivo else "pasa"))
    try:
        _archivo_estado(s + "_").unlink()
    except OSError:
        pass
    print("Todo bien." if not mal else "%d caso(s) fallan." % mal)
    return mal


def main():
    if "--probar" in sys.argv:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        return _probar()
    if os.environ.get("TRAILER_GUARDIA") == "0":
        return 0
    try:
        motivo = decidir(json.loads(sys.stdin.buffer.read().decode("utf-8", "replace")))
    except Exception:
        return 0                                      # un fallo del gancho nunca para el trabajo
    if motivo:
        sys.stdout.write(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": "[guardia de lectura] " + motivo}}))     # ASCII: sin líos de consola
    return 0


if __name__ == "__main__":
    sys.exit(main())
