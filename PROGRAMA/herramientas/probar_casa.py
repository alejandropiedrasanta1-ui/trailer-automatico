# -*- coding: utf-8 -*-
"""
probar_casa.py - (24-dic, la persona: «que no salga nada de esa carpeta que escoja») El programa DE VERDAD, desde el código y con
una casa de prueba (TRAILER_CASA), vigilado: cada archivo que abre para escribir él o cualquiera de sus procesos de Python, cada
carpeta que hace y cada clave del registro. Abre la ventana (fuera de la vista), suelta un evento de muestra, lo analiza en la
sala, enseña el armado con un trabajo de mentira, vuelve, cambia de página y cierra. Al final dice qué se escribió FUERA.

  python PROGRAMA/herramientas/probar_casa.py [--casa E:/carpeta] [--segundos 60] [--analisis 40]  (más rato mirando el análisis)

Sin DaVinci, sin internet y sin la licencia de la persona. Los programas que no son de Python (ffmpeg, la tarjeta) se vigilan
mirando qué nació en la carpeta del usuario mientras tanto y lleva nombre nuestro.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.dirname(AQUI)
CAPT = os.path.join(AQUI, "capturas_web")

VIGIA = r'''# -*- coding: utf-8 -*-
import os, sys
_log = os.environ.get("PRUEBA_VIGIA")
if _log:
    _fd = os.open(_log, os.O_WRONLY | os.O_APPEND | os.O_CREAT)
    _ya = set()
    def _di(que, ruta):
        try:
            r = os.path.abspath(os.fsdecode(ruta))
        except Exception:
            r = str(ruta)
        k = (que, r)
        if k in _ya or r.startswith("\\\\.\\") or r.lower().endswith("\\nul"):
            return
        _ya.add(k)
        os.write(_fd, ("%s\t%s\t%s\n" % (os.getpid(), que, r)).encode("utf-8", "replace"))
    def _ojo(ev, a):
        try:
            if ev == "open":
                ruta, modo, f = a
                if isinstance(ruta, int):
                    return
                if (isinstance(modo, str) and any(c in modo for c in "wax+")) or (modo is None and f & 3):
                    _di("escribe", ruta)
            elif ev in ("os.mkdir", "os.symlink", "_winapi.CreateJunction"):
                _di("carpeta", a[0] if ev != "_winapi.CreateJunction" else a[1])
            elif ev in ("os.rename", "shutil.move", "shutil.copyfile"):
                _di("escribe", a[1])
            elif ev in ("winreg.CreateKey", "winreg.SetValue"):
                _di("registro", str(a[1]))
            elif ev == "subprocess.Popen":
                _di("abre", str(a[0] or (a[1] if isinstance(a[1], str) else a[1][0])))
        except Exception:
            pass
    sys.addaudithook(_ojo)
'''


def main():
    seg = float(sys.argv[sys.argv.index("--segundos") + 1]) if "--segundos" in sys.argv else 60.0
    casa = os.path.abspath(sys.argv[sys.argv.index("--casa") + 1]) if "--casa" in sys.argv else \
        tempfile.mkdtemp(prefix="casa_", dir=os.path.join(PROG, "datos", "pruebas"))
    zona = tempfile.mkdtemp(prefix="vigia_")
    with open(os.path.join(zona, "sitecustomize.py"), "w", encoding="utf-8") as f:
        f.write(VIGIA)
    log = os.path.join(zona, "vigia.txt")
    open(log, "w").close()
    sys.path.insert(0, CAPT)
    import capturar
    material = capturar.material(os.path.join(zona, "mat"))
    antes_mat = sorted(os.path.join(d, f) for d, _s, fs in os.walk(material) for f in fs)
    os.makedirs(os.path.join(casa, "Datos", "analisis"), exist_ok=True)
    with open(os.path.join(casa, "Datos", "analisis", "estado_programa.json"), "w", encoding="utf-8") as f:
        json.dump({"renderizar": False, "plantillas_solo7": True}, f)
    env = {k: v for k, v in os.environ.items() if k not in ("TRAILER_DATOS", "TRAILER_BASE", "TRAILER_SALIDA", "TRAILER_ENTORNO_DE_ANTES")}
    env.update(TRAILER_CASA=casa, PRUEBA_VIGIA=log, PYTHONPATH=zona, PYTHONIOENCODING="utf-8", TRAILER_LIBERAR="0", TRAILER_AVISOS="0",
               TRAILER_VISION_MODELO="ninguno", TRAILER_IA_DESCARGA="0", TRAILER_ADELANTAR_DAVINCI="0", TRAILER_DAVINCI_SIN_VENTANA="0",
               TRAILER_SIN_DAVINCI="1", TRAILER_QUIETO="0", TRAILER_MEDIR_FLUIDEZ=os.path.join(casa, "Datos", "temporal", "fotos"),
               CAP_MATERIAL=material, CAP_GESTOS="arrastra,suelta,empieza,termina,vuelve,sala_a_horizontal,a_ajustes,sala_a_inicio",
               RESOLVE_SCRIPT_LIB=os.path.join(zona, "no_hay"), RESOLVE_SCRIPT_API=zona)
    usuario = os.path.expanduser("~")
    ojos = [os.path.join(usuario, "AppData", "Local"), os.path.join(usuario, "AppData", "Roaming"), usuario,
            os.path.join(usuario, "Videos"), os.path.join(usuario, "Desktop"), r"C:\ProgramData"]
    t0 = time.time()
    p = subprocess.Popen([sys.executable, "-c", capturar.LANZAR % {"aqui": CAPT, "prog": PROG, "guion": "guion_movimiento"}],
                         env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    try:
        sal = p.communicate(timeout=seg + 60)[0]
    except subprocess.TimeoutExpired:
        p.kill()
        sal = p.communicate()[0]
    print("ventana: %.0f s · %s" % (time.time() - t0, " | ".join(x for x in sal.splitlines() if x.startswith("movimiento"))[-260:]))
    if "Traceback" in sal:
        print(sal[-1500:])
    # el análisis de la sala sigue en su proceso cuando la ventana se va: se le deja un rato (también se vigila) y se cierra. Solo los
    # nuestros: los que llevan ESTA carpeta en su entorno (puede haber otras ventanas del programa abiertas a la vez)
    import psutil
    time.sleep(float(sys.argv[sys.argv.index("--analisis") + 1]) if "--analisis" in sys.argv else 8)
    for q in psutil.process_iter(["name"]):
        try:
            if (q.info["name"] or "").lower() in ("python.exe", "ffmpeg.exe", "ffprobe.exe", "llama-server.exe") and q.pid != os.getpid() \
                    and q.environ().get("TRAILER_CASA") == casa:
                q.kill()
        except (psutil.Error, OSError):
            pass
    time.sleep(1)
    dentro, fuera, abre = 0, {}, {}
    nc, repo, nz = (os.path.normcase(x) for x in (casa, PROG, zona))
    with open(log, encoding="utf-8", errors="replace") as f:
        for x in f:
            _pid, que, r = x.rstrip("\n").split("\t", 2)
            n = os.path.normcase(r)
            if que == "abre":
                e = os.path.basename(r).lower()
                abre[e] = abre.get(e, 0) + 1
            elif n.startswith(nc):
                dentro += 1
            elif que == "registro" or not (n.startswith(nz) and "mat" not in n or "__pycache__" in n):
                fuera.setdefault((que, r), 0)
                fuera[(que, r)] += 1
    print("escrito dentro de la carpeta: %d cosas · procesos: %s" % (dentro, ", ".join("%s ×%d" % x for x in sorted(abre.items(), key=lambda x: -x[1])[:8])))
    nacidos = []
    for raiz in ojos:                                        # lo que hicieron los que no son de Python (y Qt)
        for d, ds, fs in os.walk(raiz):
            nivel = d[len(raiz):].count(os.sep)
            if nivel >= (1 if raiz == usuario else 5):
                ds[:] = []
            ds[:] = [x for x in ds if x not in ("Google", "Claude-Data", "Packages", "Microsoft", "Temp", "NVIDIA", "AppData")]
            try:
                if os.path.getctime(d) >= t0 or any(x in d.lower() for x in ("tráiler", "trailer", "qtshadercache", "\\python\\cache")):
                    for f in fs:
                        q = os.path.join(d, f)
                        if os.path.getmtime(q) >= t0 and not os.path.normcase(q).startswith((nz, repo)):
                            nacidos.append(q)
            except OSError:
                pass
    # la marca que el programa deja en cada archivo del evento («foto.jpg:trailer», para que lo analizado viaje con él) es del
    # material de la persona, no de la instalación: se cuenta aparte
    marcas = [k for k in fuera if k[1].lower().endswith(":trailer") or os.path.normcase(k[1]).startswith(os.path.normcase(material))]
    for k in marcas:
        del fuera[k]
    # la caché de la interfaz: la nuestra va en la casa; si además nace en la del usuario es de OTRA ventana abierta desde el código
    qml = os.path.join(casa, "Datos", "cache", "qml")
    nuestra = len(os.listdir(qml)) if os.path.isdir(qml) else 0
    ajena = [q for q in nacidos if "qmlcache" in q.lower()]
    if nuestra and ajena:
        nacidos = [q for q in nacidos if q not in ajena]
        print("caché de la interfaz: %d archivos en la carpeta (y %d de otra ventana abierta a la vez, fuera)" % (nuestra, len(ajena)))
    else:
        print("caché de la interfaz: %d archivos en la carpeta" % nuestra)
    print("marcas en los archivos del evento: %d" % len(marcas))
    lut = [k for k in fuera if "\\davinci resolve\\support\\lut\\mcp" in k[1].lower()]      # DaVinci solo lee el color de su carpeta
    for k in lut:
        del fuera[k]
    if lut:
        print("lo que va a la carpeta de color de DaVinci (solo la lee ahí): %d" % len(lut))
    for (que, r), n in sorted(fuera.items()):
        print("  FUERA %s: %s" % (que, r))
    for q in nacidos[:30]:
        print("  FUERA (otro proceso): %s" % q)
    ahora_mat = sorted(os.path.join(d, f) for d, _s, fs in os.walk(material) for f in fs)
    print("en la carpeta del material: %s" % ("nada nuevo" if ahora_mat == antes_mat else "%d archivos nuevos: %s" % (
        len(set(ahora_mat) - set(antes_mat)), [os.path.relpath(x, material) for x in sorted(set(ahora_mat) - set(antes_mat))[:4]])))
    print("la carpeta por dentro:", ", ".join(sorted(os.listdir(casa))), "| Datos:", ", ".join(sorted(os.listdir(os.path.join(casa, "Datos")))))
    for _ in range(12):
        if "--casa" in sys.argv or not os.path.exists(casa):
            break
        shutil.rmtree("\\\\?\\" + casa, ignore_errors=True)
        time.sleep(0.5)
    shutil.rmtree(zona, ignore_errors=True)
    print("NADA FUERA" if not fuera and not nacidos else "HAY %d COSAS FUERA" % (len(fuera) + len(nacidos)))
    return 1 if fuera or nacidos else 0


if __name__ == "__main__":
    sys.exit(main())
