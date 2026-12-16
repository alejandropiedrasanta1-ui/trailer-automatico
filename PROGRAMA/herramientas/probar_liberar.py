# -*- coding: utf-8 -*-
"""
probar_liberar.py - (16-dic) Prueba que el Tráiler NO cierra DxO ni Retouch4me mientras RawFlow procesa un evento
(marca %APPDATA%\\RawFlow\\evento_en_marcha.json con su pid vivo) y que sin evento cierra como antes.

Todo simulado: procesos, rutas, ventanas y TerminateProcess son de mentira; no se cierra NADA real.
    python PROGRAMA/herramientas/probar_liberar.py
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "nucleo"))
import liberar  # noqa: E402

# (pid, padre, exe en minúsculas) y la ruta de cada uno
PROCS = [(1000, 4, "purerawv6.exe"), (1001, 1000, "qtwebengineprocess.exe"), (1002, 4, "purerawv6_saver.exe"),
         (1003, 4, "retouch4me heal.exe"), (1004, 1003, "elevate.exe"), (1005, 4, "photoshop.exe"),
         (1006, 4, "notepad.exe")]
RUTAS = {1000: r"c:\program files\dxo\dxo pureraw 6\purerawv6.exe",
         1001: r"c:\program files\dxo\dxo pureraw 6\qtwebengineprocess.exe",
         1002: r"c:\program files\dxo\dxo pureraw 6\purerawv6_saver.exe",
         1003: r"c:\program files\retouch4me\heal\retouch4me heal.exe",
         1004: r"c:\program files\retouch4me\heal\elevate.exe",
         1005: r"c:\program files\adobe\photoshop\photoshop.exe",
         1006: r"c:\windows\notepad.exe"}
TASKLIST = "\n".join('"%s","%d","Console","1","%s K"' % (RUTAS[p].rsplit("\\", 1)[1], p, "100.000")
                     for p, _, _ in PROCS)


def _pid_muerto():
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    return p.pid


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.marca = os.path.join(self.dir, "RawFlow", "evento_en_marcha.json")
        self.terminados, self.logs = [], []
        vivos = {p for p, _, _ in PROCS}

        def terminar(pids):
            self.terminados.extend(pids)
            vivos.difference_update(pids)
            return len(pids)

        parches = [
            mock.patch.object(liberar, "marca_rawflow", lambda: self.marca),
            mock.patch.object(liberar, "_procesos", lambda: [x for x in PROCS if x[0] in vivos]),
            mock.patch.object(liberar, "_ruta_exe", lambda pid: RUTAS.get(pid, "")),
            mock.patch.object(liberar, "_terminar", terminar),
            mock.patch.object(liberar, "_ventanas", lambda pids: []),
            mock.patch.object(liberar, "activo", lambda *a: True),
            mock.patch.object(liberar.subprocess, "run", lambda *a, **k: mock.Mock(stdout="\n".join(
                l for l in TASKLIST.splitlines() if int(l.split('","')[1]) in vivos))),
            mock.patch.dict(os.environ, {"TRAILER_LIBERAR": "1"}),
        ]
        for p in parches:
            p.start()
            self.addCleanup(p.stop)
        liberar._avisado_rawflow.clear()

    def poner_marca(self, pid, no_cerrar=liberar.NO_CERRAR_RAWFLOW, crudo=None):
        os.makedirs(os.path.dirname(self.marca), exist_ok=True)
        with open(self.marca, "w", encoding="utf-8") as f:
            f.write(crudo if crudo is not None else json.dumps({
                "pid": pid, "evento": "XV ANA", "carpeta": r"D:\EVENTOS\XV ANA", "desde": "2026-12-16T02:30:00",
                "no_cerrar": list(no_cerrar), "que_es": "RawFlow procesando un evento"}))


class Marca(Base):
    def test_sin_marca(self):
        self.assertIsNone(liberar.evento_rawflow())

    def test_pid_vivo(self):
        self.poner_marca(os.getpid())
        ev = liberar.evento_rawflow()
        self.assertEqual(ev["evento"], "XV ANA")
        self.assertIn("retouch4me*", ev["no_cerrar"])

    def test_pid_muerto(self):
        self.poner_marca(_pid_muerto())
        self.assertIsNone(liberar.evento_rawflow())

    def test_json_roto(self):
        self.poner_marca(0, crudo="{no es json")
        self.assertIsNone(liberar.evento_rawflow())

    def test_sin_psutil(self):                       # el .exe puede no traer psutil: OpenProcess
        with mock.patch.dict(sys.modules, {"psutil": None}):
            self.assertTrue(liberar._pid_vivo(os.getpid()))
            self.assertFalse(liberar._pid_vivo(_pid_muerto()))

    def test_lista_vacia_usa_la_de_siempre(self):
        self.poner_marca(os.getpid(), no_cerrar=[])
        self.assertIn("purerawv6.exe", liberar.evento_rawflow()["no_cerrar"])

    def test_nombres(self):
        ev = {"no_cerrar": ["purerawv6.exe", "retouch4me*", "luminar neo.exe"]}
        self.assertTrue(liberar._de_rawflow(ev, "Retouch4me Dodge.exe", ruta=""))
        self.assertTrue(liberar._de_rawflow(ev, "luminar neo.exe", ruta=""))
        self.assertTrue(liberar._de_rawflow(ev, "crashpad_handler.exe", ruta=r"c:\program files\dxo\x\c.exe"))
        self.assertFalse(liberar._de_rawflow(ev, "photoshop.exe", ruta=r"c:\program files\adobe\photoshop.exe"))
        self.assertFalse(liberar._de_rawflow(None, "purerawv6.exe", ruta=""))


class AlAbrir(Base):
    def test_con_evento_no_cierra(self):
        self.poner_marca(os.getpid())
        self.assertEqual(liberar.de_google_y_claude(), {})
        self.assertEqual(liberar.cerrar_google_y_claude(self.logs.append, espera_s=0), 0)
        self.assertEqual(self.terminados, [])
        self.assertEqual(self.logs, ["RawFlow está procesando «XV ANA»: no cierro DxO ni Retouch4me."])
        liberar.cerrar_google_y_claude(self.logs.append, espera_s=0)      # el aviso, una sola vez
        self.assertEqual(len(self.logs), 1)

    def test_pid_muerto_cierra(self):
        self.poner_marca(_pid_muerto())
        self.assertEqual(liberar.cerrar_google_y_claude(self.logs.append, espera_s=0), 5)
        self.assertEqual(sorted(self.terminados), [1000, 1001, 1002, 1003, 1004])
        self.assertFalse(any("RawFlow" in l for l in self.logs))

    def test_sin_marca_cierra(self):
        self.assertEqual(liberar.cerrar_google_y_claude(self.logs.append, espera_s=0), 5)
        self.assertEqual(sorted(self.terminados), [1000, 1001, 1002, 1003, 1004])

    def test_solo_lo_de_la_lista(self):              # lista sin Retouch4me ni carpeta suya: Retouch4me sí se cierra
        self.poner_marca(os.getpid(), no_cerrar=["PureRAWv6.exe", "PureRAWv6_saver.exe"])
        with mock.patch.object(liberar, "CARPETAS_FUERA", (("\\dxo\\", "DxO"),)):
            liberar.cerrar_google_y_claude(self.logs.append, espera_s=0)
        self.assertEqual(sorted(self.terminados), [1003, 1004])


class AlArmar(Base):
    def test_con_evento_solo_photoshop(self):
        self.poner_marca(os.getpid())
        self.assertEqual(sorted(liberar.pesados()), ["Photoshop"])
        cerrados, siguen = liberar.cerrar(self.logs.append, espera_s=0)
        self.assertEqual(self.terminados, [])
        self.assertNotIn("DxO PureRAW", cerrados + siguen)
        self.assertEqual(self.logs[0], "RawFlow está procesando «XV ANA»: no cierro DxO ni Retouch4me.")

    def test_sin_evento_como_antes(self):
        self.assertEqual(sorted(liberar.pesados()), ["DxO PureRAW", "Photoshop", "Retouch4me"])
        cerrados, _ = liberar.cerrar(self.logs.append, espera_s=0)
        self.assertEqual(sorted(self.terminados), [1000, 1001, 1002, 1003, 1004])
        self.assertIn("DxO PureRAW", cerrados)


if __name__ == "__main__":
    unittest.main(verbosity=2)
