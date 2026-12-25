# -*- coding: utf-8 -*-
"""guardia_sesion.py - (25-dic, la persona: «mejora el ahorro de tokens»; ese día la semana iba al 99 %) Gancho UserPromptSubmit de .claude/settings.json: cada paso
relee TODA la conversación, así que lo que más gasta no es leer archivos, es una sesión enorme (la de ese día, 523.000 tokens por paso) y muchos agentes a la vez.
Cuando la sesión pasa de TOPE, y otra vez cada PASO más, se lo dice a Claude una vez: acabar lo pedido, anotarlo y seguir en una sesión nueva. No niega nada.

  python PROGRAMA/herramientas/guardia_sesion.py --probar        TRAILER_GUARDIA=0 lo apaga, como al candado de lectura"""
import json
import os
import re
import sys

TOPE, PASO = 200000, 100000
_USO = re.compile(r'"usage":\{[^{}]*?"input_tokens":(\d+)[^{}]*?"cache_creation_input_tokens":(\d+)[^{}]*?"cache_read_input_tokens":(\d+)')


def peso(ruta):
    """Lo que releyó el último paso, según la propia conversación (solo su final: el archivo puede pesar cientos de MB)."""
    try:
        with open(ruta, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 3000000))
            hay = _USO.findall(f.read().decode("utf-8", "replace"))
    except OSError:
        return 0
    return max((sum(map(int, x)) for x in hay[-3:]), default=0)


def aviso(n, marca):
    """El texto, o "" si no toca (una vez por escalón). «marca» guarda el último escalón dicho de esa sesión."""
    escalon = 0 if n < TOPE else 1 + (n - TOPE) // PASO
    try:
        with open(marca, encoding="utf-8") as f:
            dicho = int(f.read() or 0)
    except (OSError, ValueError):
        dicho = 0
    if escalon == dicho:
        return ""
    try:
        os.makedirs(os.path.dirname(marca), exist_ok=True)
        with open(marca, "w", encoding="utf-8") as f:
            f.write(str(escalon))
    except OSError:
        return ""
    if escalon < dicho:                                    # la compactaron: se vuelve a empezar a contar, callado
        return ""
    return ("Ahorro de tokens (guardia_sesion.py): esta sesión pesa %d mil tokens y CADA paso los relee. Acaba solo lo que pide este mensaje, con los menos pasos posibles; "
            "deja lo abierto en `pendientes` y en la nota lo-que-falta, y ofrece seguir en una sesión nueva. Agentes: ninguno nuevo sin mirar antes el límite semanal (get_usage)." % (n // 1000))


def main():
    if os.environ.get("TRAILER_GUARDIA") == "0":
        return
    try:
        d = json.load(sys.stdin)
        sesion = re.sub(r"\W", "", str(d.get("session_id") or ""))[:40]
        aqui = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "datos", "guardia_sesion")
        texto = aviso(peso(d.get("transcript_path") or ""), os.path.join(aqui, sesion or "sin_nombre"))
    except Exception:
        return                                             # un gancho nunca estorba
    if texto:
        sys.stdout.buffer.write(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": texto}}, ensure_ascii=True).encode("ascii"))


def probar():
    import tempfile
    d = tempfile.mkdtemp()
    m = os.path.join(d, "x", "marca")

    def linea(n):
        r = os.path.join(d, "t.jsonl")
        with open(r, "a", encoding="utf-8") as f:
            f.write('{"message":{"usage":{"input_tokens":2,"cache_creation_input_tokens":%d,"cache_read_input_tokens":%d,"output_tokens":9}}}\n' % (n // 10, n - n // 10 - 2) * 3)
        return peso(r)
    assert linea(50000) == 50000 and not aviso(50000, m), "pequeña: callado"
    assert "210 mil" in aviso(linea(210000), m), "al pasar del tope, avisa"
    assert not aviso(linea(260000), m), "en el mismo escalón, no repite"
    assert "305 mil" in aviso(linea(305000), m), "cien mil más: otra vez"
    assert not aviso(linea(40000), m) and "220 mil" in aviso(linea(220000), m), "compactada: vuelve a contar"
    assert peso(os.path.join(d, "no_hay")) == 0
    print("TODO BIEN")


if __name__ == "__main__":
    probar() if "--probar" in sys.argv else main()
