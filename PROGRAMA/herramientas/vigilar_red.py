# -*- coding: utf-8 -*-
"""
vigilar_red.py - (25-dic) ¿A dónde se conecta el programa YA compilado? Lo abre como un cliente, le da una boda con cientos de fotos con caras,
lo deja analizar (y, con --armar, hacer el video) y apunta cada conexión suya y de lo que cuelga de él, en Windows y en Mac. La página de
privacidad promete que no manda estadísticas a nadie: esto es lo que lo comprueba antes de publicar.

  python vigilar_red.py --programa <TrailerAutomatico.exe | TrailerAutomatico.app> --salida <carpeta>
      --minutos 4        lo menos que tiene que durar mirando, desde que recibe el material
      --fotos 700        fotos con caras (el detector de la 1.9.147 no avisa a Google hasta el minuto de estar abierto)
      --armar            además arma y hace el video de 1 min, sin DaVinci. Solo en GitHub: empieza ahí los 3 días de prueba
      --con-ias          el paquete de IA ya está puesto: no se le quita bajar lo que falte, y si baja algo es que falta
      --administrador    en Windows, enciende el registro de DNS (solo en GitHub: cambia el equipo mientras dura)
      --abre             nada más abrirlo de cuatro maneras (como siempre, sin editor, con la prueba gratis, y las dos) y ver que contesta; si se
                         queda parado, saca en qué. Solo en GitHub (VISTO con la 1.9.148 en Mac: parada al abrir)
      --rojo             se espera rojo: sale con 0 si ve a Google. Es la prueba de la prueba, con la 1.9.147

Sale con 0 si todo está en la LISTA, con 1 si hay algo de fuera y con 2 si la prueba NO VALE (no analizó, o la captura no vio las dos
conexiones de control, una antes y otra después: sin ellas un verde no diría nada). Deja resultado.txt, conexiones.json, lo crudo y el registro
del programa. Solo la biblioteca de Python; las fotos las fabrica el ffmpeg del propio programa.

Mac: tcpdump, que ahí dice de qué proceso es cada paquete y no muestrea; el nombre, del saludo TLS o del DNS. Pide sudo sin contraseña (en
GitHub lo hay). Windows: la tabla TCP cada ~10 ms (CapturaWindows). NO VE: en Windows, lo que vaya por UDP; en los dos, qué se manda (va cifrado).
"""
import ctypes
import glob
import ipaddress
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET
from ctypes import wintypes as w

PROG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIN, MAC = os.name == "nt", sys.platform == "darwin"
GITHUB = os.environ.get("GITHUB_ACTIONS") == "true"
CONTROL = "pypi.org"                    # ni nuestro ni de la lista: si saliera a nombre del programa, se vería
OJOS = re.compile(r"Ojos, sonrisa y mirada en (\d+) fotos \((?:MediaPipe, )?(\d+) s\)")
CASA = "TrailerAutomatico"              # lo que corre desde su carpeta aunque no cuelgue de él (en Mac, el servicio que actualiza)

# ------------------------------------------------------------------------------------------------------------------- la lista
LISTA = (("siempre", ("github.com", "*.githubusercontent.com", "cinemaproductions.shop")),
         # solo si la persona enciende el aviso al celular o falta una IA: con el paquete puesto no debe salir ninguna
         ("pedido", ("ntfy.sh", "huggingface.co", "*.huggingface.co", "*.hf.co")),
         # con el motor dentro del paquete ya no hacen falta: si salen, el paquete va incompleto
         ("motor", ("download.pytorch.org", "ollama.com", "*.ollama.com", "pypi.org", "files.pythonhosted.org")),
         ("google", ("*.google.*", "google.com", "*.googleapis.com", "*.gstatic.com", "*.googleusercontent.com", "*.1e100.net",
                     "*.google-analytics.com", "*.googletagmanager.com", "*.doubleclick.net")))
DICE = {"siempre": "de la lista", "pedido": "solo cuando la persona lo pide o falta una IA", "motor": "debería venir en el paquete de IA",
        "google": "GOOGLE", "sin nombre": "SIN NOMBRE conocido", "fuera": "FUERA de la lista", "local": "de la red de casa"}


def grupo(nombre, ip="8.8.8.8"):
    """En qué grupo cae una conexión. Con varios nombres posibles manda Google y luego el de la lista; una pista («?…») nunca da verde."""
    if ip and not ipaddress.ip_address(ip).is_global:
        return "local"
    ns = (nombre or "").lower().split()

    def cae(n, sitios):
        return any(re.fullmatch(re.escape(s).replace("\\*", "[a-z0-9.-]+"), n) for s in sitios)
    if any(cae(n.lstrip("?"), dict(LISTA)["google"]) for n in ns):
        return "google"
    seguros = [n for n in ns if not n.startswith("?")]
    for g, sitios in LISTA:
        if any(cae(n, sitios) for n in seguros):
            return g
    return "fuera" if seguros else "sin nombre"


# --------------------------------------------------------------------------------------------------------------------- en Mac
def procesos_mac():
    """{pid: (pid del padre, orden)} de todo el equipo, ahora."""
    r = {}
    for l in subprocess.run(["ps", "-axo", "pid=,ppid=,command="], capture_output=True, text=True, errors="replace").stdout.splitlines():
        p = l.split(None, 2)
        if len(p) == 3:
            r[int(p[0])] = (int(p[1]), p[2])
    return r


def sni(t):
    """El nombre que pide un saludo TLS (ClientHello), o None."""
    try:
        if t[0] != 0x16 or t[5] != 1:
            return None
        p = 43                                                       # registro (5), cabecera (4), versión (2) y azar (32)
        p += 1 + t[p]                                                # sesión
        p += 2 + int.from_bytes(t[p:p + 2], "big")                   # cifrados
        p += 1 + t[p]                                                # compresión
        p += 2                                                       # cuánto ocupan las extensiones
        while p + 4 <= len(t):
            que, largo = struct.unpack(">2H", t[p:p + 4])
            if que == 0:
                n = int.from_bytes(t[p + 7:p + 9], "big")
                return t[p + 9:p + 9 + n].decode("ascii").lower() or None
            p += 4 + largo
    except (IndexError, struct.error, UnicodeDecodeError):
        pass
    return None


def dns(d):
    """(lo que se pregunta, [IPs]) de un mensaje de DNS: sin IPs si es la pregunta; (None, []) si no lo es."""
    def nombre(p):
        partes, fin = [], None
        for _ in range(60):
            n = d[p]
            if n >= 0xC0:                                            # apunta a otro sitio del paquete
                fin = fin or p + 2
                p = (n & 0x3F) << 8 | d[p + 1]
            elif n:
                partes.append(d[p + 1:p + 1 + n].decode("ascii", "replace"))
                p += 1 + n
            else:
                break
        return ".".join(partes).lower(), fin or p + 1
    try:
        _id, banderas, preguntas, respuestas = struct.unpack(">4H", d[:8])
        if preguntas != 1:
            return None, []
        que, p = nombre(12)
        if not banderas & 0x8000:
            return que, []
        p, ips = p + 4, []
        for _ in range(respuestas):
            _n, p = nombre(p)
            tipo, _c, _t, largo = struct.unpack(">2HIH", d[p:p + 10])
            p += 10
            if (tipo, largo) in ((1, 4), (28, 16)):
                ips.append(str(ipaddress.ip_address(d[p:p + largo])))
            p += largo
        return que, ips
    except (IndexError, struct.error):
        return None, []


class CapturaMac:
    """tcpdump sobre «pktap», que en Mac dice el proceso de cada paquete: cada conexión que se abre (SYN), cada saludo TLS (el nombre), lo que
    vaya por QUIC y el DNS, donde dice también por cuenta de quién se pregunta (eproc). No muestrea, y si se le escapa un paquete quedan los
    otros: para no ver un sitio tendría que perder la pregunta, la apertura y el saludo."""
    TLS = "tcp[((tcp[12:1] & 0xf0) >> 2):1] = 0x16 and tcp[((tcp[12:1] & 0xf0) >> 2) + 5:1] = 0x01"
    FILTRO = "(tcp[tcpflags] & (tcp-syn|tcp-ack) = tcp-syn) or (%s) or udp port 53 or udp port 443 or (ip6 and tcp)" % TLS
    # las opciones de Apple cambian de un macOS a otro: la primera con la que se vea el control
    FORMAS = ((["-i", "pktap,all", "-k", "NP"], FILTRO), (["-i", "pktap", "-k", "NP"], FILTRO), (["-i", "pktap,all", "-k"], FILTRO),
              (["-i", "pktap", "-k"], "tcp or udp port 53 or udp port 443"), (["-i", "en0", "-k", "NP"], FILTRO))
    CABEZA = re.compile(r"^\d\d:\d\d:\d\d\.\d+ ")
    HEXA = re.compile(r"^\s+0x[0-9a-f]{4}:\s+((?:[0-9a-f]{2,4}(?:\s|$))+)")
    QUIEN = re.compile(r"\b(e?)proc ([^,()]*?):(\d+)")
    IPS = re.compile(r"\bIP6? (\S+?)\.(\d+) > (\S+?)\.(\d+):")

    def __init__(self, carpeta):
        self.carpeta, self.p, self.candado = carpeta, None, threading.Lock()
        self.vistas, self.dadas, self.de_ip = {}, set(), {}          # (puerto propio, ip, puerto) -> [hora, pid, proceso, nombre]
        self.preguntas = {}                                          # (pid, nombre) -> (hora, proceso)
        self.cabeza, self.datos, self.ultima, self.paquetes = None, bytearray(), 0.0, 0

    def empieza(self):
        """None, o un texto con por qué no puede."""
        os.makedirs(self.carpeta, exist_ok=True)
        if subprocess.run(["sudo", "-n", "true"], capture_output=True).returncode:
            return "hace falta sudo sin contraseña para leer la red (en las Mac de GitHub lo hay)"
        for i, (como, filtro) in enumerate(self.FORMAS):
            self._abre(como, filtro, i)
            if self._control():
                return None
            self._cierra()
        return "tcpdump no enseña de qué proceso es cada paquete (lo crudo, en tcpdump_*.txt)"

    def _abre(self, como, filtro, i):
        self.crudo = open(os.path.join(self.carpeta, "tcpdump_%d.txt" % i), "w", encoding="utf-8")
        self.crudo.write("tcpdump %s %s\n" % (" ".join(como), filtro))
        self.crudo.flush()
        self.p = subprocess.Popen(["sudo", "-n", "tcpdump"] + como + ["-n", "-l", "-x", "-s", "0", "-B", "65536", filtro], stdout=subprocess.PIPE,
                                  stderr=self.crudo, text=True, errors="replace", bufsize=1)
        threading.Thread(target=self._lee, args=(self.p, self.crudo), daemon=True).start()
        time.sleep(2.0)

    def _control(self):
        h = control()
        for _ in range(40):
            if any(c[1] == h.pid and CONTROL in (c[5] or "") for c in self._filas()):
                return True
            time.sleep(0.2)
        return False

    def _cierra(self):
        if self.p is not None and self.p.poll() is None:             # (lo abrió sudo: se le pide a sudo, que se lo pasa a tcpdump)
            subprocess.run(["sudo", "-n", "kill", "-INT", str(self.p.pid)], capture_output=True)
            try:
                self.p.wait(8)
            except subprocess.TimeoutExpired:
                subprocess.run(["sudo", "-n", "kill", str(self.p.pid)], capture_output=True)

    def _lee(self, p, crudo):
        escritas = 0
        for l in p.stdout:
            if escritas < 20000:                                     # (lo crudo, para poder arreglar esto si un macOS lo cambia)
                crudo.write(l)
                escritas += 1
            with self.candado:
                self.ultima = time.time()
                if self.CABEZA.match(l):
                    self._entero()
                    self.cabeza = l
                else:
                    m = self.HEXA.match(l)
                    if m:
                        self.datos += bytes.fromhex("".join(m.group(1).split()))

    def _entero(self):
        """El paquete que se acaba de leer (con el candado puesto)."""
        cabeza, d, self.cabeza, self.datos = self.cabeza, bytes(self.datos), None, bytearray()
        m = cabeza and self.IPS.search(cabeza)
        if not m:
            return
        self.paquetes += 1
        try:
            _de, a = ipaddress.ip_address(m.group(1).split("%")[0]), ipaddress.ip_address(m.group(3).split("%")[0])
        except ValueError:
            return
        sp, dp = int(m.group(2)), int(m.group(4))
        i = d.find(a.packed)                                         # dónde empieza el paquete IP, traiga delante lo que traiga
        if a.version == 4:
            d = d[i - 16:] if i >= 16 else b""
            proto, resto = (d[9], d[(d[0] & 15) * 4:]) if len(d) > 20 else (0, b"")
        else:
            d = d[i - 24:] if i >= 24 else b""
            proto, resto = (d[6], d[40:]) if len(d) > 40 else (0, b"")
        if a.is_loopback:
            return
        quien = self.QUIEN.findall(cabeza)                           # proc = quien lo manda; eproc = por cuenta de quién
        quien = next((q for q in quien if q[0]), quien[0] if quien else ("", "?", "0"))
        clave = (sp, str(a), dp)
        if proto == 17 and sp == 53:
            que, ips = dns(resto[8:])
            for ip in ips:
                self.de_ip.setdefault(ip, []).append(que)
        elif proto == 17 and dp == 53:
            que = dns(resto[8:])[0]
            if que:
                self.preguntas.setdefault((int(quien[2]), que), (time.time(), quien[1]))
        elif proto == 6 and len(resto) >= 20:
            if resto[13] & 0x12 == 0x02:
                self.vistas.setdefault(clave, [time.time(), int(quien[2]), quien[1], None])
            else:
                n = sni(resto[(resto[12] >> 4) * 4:])
                if n:
                    self.vistas.setdefault(clave, [time.time(), int(quien[2]), quien[1], None])[3] = n
        elif proto == 17 and dp == 443:
            self.vistas.setdefault(clave, [time.time(), int(quien[2]), quien[1] + " (QUIC)", None])

    def _filas(self):
        with self.candado:
            if self.cabeza and time.time() - self.ultima > 0.4:      # el último paquete no tiene otro detrás que lo cierre
                self._entero()
            return [(h, pid, exe, ip, puerto, n or " ".join(sorted(set(self.de_ip.get(ip, ())))) or None)
                    for (_s, ip, puerto), (h, pid, exe, n) in self.vistas.items()]

    def nuevas(self):
        """[(hora, pid, proceso, ip, puerto, nombre o None)]: las que ya tienen su nombre, o llevan 3 s sin él."""
        r = [f for f in self._filas() if (f[5] or time.time() - f[0] > 3) and f[:5] not in self.dadas]
        self.dadas |= {f[:5] for f in r}
        return r

    def acaba(self):
        """TODAS otra vez, ya con el nombre que llegó tarde, y los sitios por los que se preguntó sin que se viera abrir la conexión (sin IP)."""
        time.sleep(1.5)
        self._cierra()
        r = self._filas()
        con = {(f[1], n) for f in r for n in (f[5] or "").split()}
        r = sorted(r + [(h, pid, exe, "", 53, n) for (pid, n), (h, exe) in self.preguntas.items() if (pid, n) not in con], key=lambda f: f[0])
        with open(os.path.join(self.carpeta, "conexiones_mac.json"), "w", encoding="utf-8") as f:
            json.dump([list(x) for x in r], f, indent=1, ensure_ascii=False)
        return r


# ----------------------------------------------------------------------------------------------------------------- en Windows
# (de a1851c29ac1260379)
SIN_VENTANA = 0x08000000
CANAL = "Microsoft-Windows-DNS-Client/Operational"
# los de la lista (para reconocerlos) y los que no deben salir nunca (para nombrarlos si salen)
CONOCIDOS = ("github.com", "api.github.com", "codeload.github.com", "objects.githubusercontent.com", "raw.githubusercontent.com",
             "release-assets.githubusercontent.com", "github-releases.githubusercontent.com", "cinemaproductions.shop", "www.cinemaproductions.shop",
             "huggingface.co", "cdn-lfs.huggingface.co", "cdn-lfs.hf.co", "cas-bridge.xethub.hf.co", "cas-server.xethub.hf.co", "transfer.xethub.hf.co",
             "ntfy.sh", "download.pytorch.org", "ollama.com", "pypi.org", "files.pythonhosted.org", "play.googleapis.com", "storage.googleapis.com")


class _Proceso(ctypes.Structure):
    _fields_ = [("s", w.DWORD), ("u", w.DWORD), ("pid", w.DWORD), ("h", ctypes.c_size_t), ("m", w.DWORD), ("t", w.DWORD), ("padre", w.DWORD),
                ("p", w.LONG), ("f", w.DWORD), ("exe", w.WCHAR * 260)]


def procesos_windows():
    """{pid: (pid del padre, nombre del .exe)} de todo el equipo, ahora."""
    k = ctypes.WinDLL("kernel32")
    k.CreateToolhelp32Snapshot.restype = w.HANDLE
    foto, e, r = w.HANDLE(k.CreateToolhelp32Snapshot(2, 0)), _Proceso(), {}
    e.s = ctypes.sizeof(_Proceso)
    hay = k.Process32FirstW(foto, ctypes.byref(e))
    while hay:
        r[e.pid] = (e.padre, e.exe)
        hay = k.Process32NextW(foto, ctypes.byref(e))
    k.CloseHandle(foto)
    return r


def _tabla_tcp(_f=[]):
    """{(pid, ip, puerto)} de las conexiones TCP del equipo (IPv4 e IPv6), sin las que solo escuchan."""
    if not _f:
        _f.append(ctypes.WinDLL("iphlpapi").GetExtendedTcpTable)
    r = set()
    for familia, tam in ((2, 24), (23, 56)):
        n = w.DWORD(0)
        _f[0](None, ctypes.byref(n), False, familia, 5, 0)
        for _ in range(5):                                          # la tabla puede crecer entre preguntar cuánto mide y leerla
            n.value += 4096
            b = ctypes.create_string_buffer(n.value)
            if _f[0](b, ctypes.byref(n), False, familia, 5, 0) == 0:
                break
        else:
            continue
        m = b.raw
        for i in range(struct.unpack_from("<I", m)[0]):
            o = 4 + i * tam
            if familia == 2:                                        # estado, ip y puerto propios, ip y puerto de fuera, pid
                est, _a, _b, _c, puerto, pid = struct.unpack_from("<6I", m, o)
                ip = socket.inet_ntop(socket.AF_INET, m[o + 12:o + 16])
            else:                                                   # ip[16] zona puerto (propios), ip[16] zona puerto (de fuera), estado, pid
                ip = socket.inet_ntop(socket.AF_INET6, m[o + 24:o + 40])
                puerto, est, pid = struct.unpack_from("<3I", m, o + 44)
            puerto = socket.ntohs(puerto & 0xffff)
            if est == 2 or not puerto or not pid or ip in ("0.0.0.0", "::"):       # 2 = escuchando; pid 0 = ya cerrada, sin dueño
                continue
            a = ipaddress.ip_address(ip)
            if not (a.is_loopback or (a.version == 6 and a.ipv4_mapped and a.ipv4_mapped.is_loopback)):
                r.add((pid, str(a.ipv4_mapped) if a.version == 6 and a.ipv4_mapped else ip, puerto))
    return r


class CapturaWindows:
    def __init__(self, carpeta, administrador=False, conocidos=CONOCIDOS):
        self.carpeta, self.administrador, self.conocidos = carpeta, administrador, conocidos
        self.parar, self.candado = threading.Event(), threading.Lock()
        self.vistas, self.cola, self.exes = {}, [], {}              # (pid, ip, puerto) -> hora
        self.de_ip, self.de_pid = {}, {}                            # ip -> nombres · (pid, ip) -> nombres (solo con administrador)
        self.pistas = {}                                            # ip -> nombre inverso
        self.canal_estaba, self.desde, self.error = None, None, None

    # ---- hilos
    def _muestrea(self):
        while not self.parar.is_set():
            try:
                t = _tabla_tcp()
            except OSError as e:
                self.error = str(e)
                t = set()
            nuevas = [c for c in t if c not in self.vistas]
            if nuevas:
                ps = procesos_windows()
                with self.candado:
                    for c in nuevas:
                        self.vistas[c] = time.time()
                        self.exes[c] = ps.get(c[0], (0, "?"))[1]
                        self.cola.append(c)
            self.parar.wait(0.01)

    def _nombra(self):
        while not self.parar.is_set():
            self._memoria_dns()
            self.parar.wait(2.0)

    def _pregunta(self):
        """Las direcciones de los sitios conocidos: van rotando, por eso se preguntan todo el rato y se guardan todas."""
        while not self.parar.is_set():
            self._conocidos()
            self.parar.wait(3.0)

    def _conocidos(self):
        for n in self.conocidos:
            try:
                ips = {x[4][0] for x in socket.getaddrinfo(n, 443, type=socket.SOCK_STREAM)}
            except OSError:
                continue
            with self.candado:
                for ip in ips:
                    self.de_ip.setdefault(ip, set()).add(n)

    def _inverso(self, ips):
        """Nombre inverso de cada IP que sigue sin nombre (a la vez: la que no tiene tarda en contestar)."""
        def uno(ip):
            try:
                self.pistas[ip] = "?" + socket.gethostbyaddr(ip)[0].lower()
            except OSError:
                self.pistas[ip] = None
        hs = [threading.Thread(target=uno, args=(ip,), daemon=True) for ip in ips if ip not in self.pistas]
        [h.start() for h in hs]
        [h.join(12) for h in hs]

    # ---- nombres
    def _memoria_dns(self):
        """La memoria de DNS de Windows (de todo el equipo). Un apodo (CNAME) vale por el nombre que se pidió."""
        try:
            s = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-DnsClientCache | ForEach-Object { $_.Entry + '|' + $_.Data }"],
                               capture_output=True, text=True, errors="replace", timeout=40, creationflags=SIN_VENTANA).stdout
        except (OSError, subprocess.SubprocessError):
            return
        apodos, ips = {}, {}
        for l in s.splitlines():
            n, _x, d = l.strip().lower().partition("|")
            if n and d:
                try:
                    ips.setdefault(str(ipaddress.ip_address(d)), set()).add(n)
                except ValueError:
                    apodos.setdefault(d, set()).add(n)
        for ns in ips.values():
            for _ in range(4):                                      # apodo de un apodo
                ns |= {a for n in ns for a in apodos.get(n, ())}
        with self.candado:
            for ip, ns in ips.items():
                self.de_ip.setdefault(ip, set()).update(ns)

    def _wevtutil(self, *a):
        return subprocess.run(["wevtutil"] + list(a), capture_output=True, text=True, errors="replace", timeout=120, creationflags=SIN_VENTANA)

    def _registro_dns(self):
        """Lo que apuntó DNS-Client/Operational: el 3008 trae el nombre, sus respuestas y, en el sobre, el proceso que preguntó."""
        r = self._wevtutil("qe", CANAL, "/f:xml", "/q:*[System[(EventID=3008) and TimeCreated[@SystemTime>='%s']]]" % self.desde)
        with open(os.path.join(self.carpeta, "dns_crudo.xml"), "w", encoding="utf-8") as f:
            f.write("<todo>%s</todo>" % r.stdout)
        try:
            todo = ET.fromstring("<todo>%s</todo>" % r.stdout)
        except ET.ParseError as e:
            self.error = "registro de DNS ilegible: %s" % e
            return
        q = "{http://schemas.microsoft.com/win/2004/08/events/event}"
        for ev in todo:
            pid = int(ev.find("%sSystem/%sExecution" % (q, q)).get("ProcessID"))
            d = {x.get("Name"): x.text or "" for x in ev.iter(q + "Data")}
            nombre = d.get("QueryName", "").lower().rstrip(".")
            for ip in re.split(r"[;\s]+", d.get("QueryResults", "")):
                try:
                    a = ipaddress.ip_address(ip)
                except ValueError:
                    continue
                self.de_pid.setdefault((pid, str(a.ipv4_mapped) if a.version == 6 and a.ipv4_mapped else ip), set()).add(nombre)

    def _fila(self, c):
        ns = self.de_pid.get((c[0], c[1])) or self.de_ip.get(c[1]) or ()
        return self.vistas[c], c[0], self.exes.get(c, "?"), c[1], c[2], " ".join(sorted(ns)) or self.pistas.get(c[1])

    # ---- lo que se usa
    def empieza(self):
        """None, o un texto con por qué no puede."""
        os.makedirs(self.carpeta, exist_ok=True)
        try:
            _tabla_tcp()
        except (OSError, struct.error) as e:
            return "Windows no deja leer la tabla de conexiones: %s" % e
        if self.administrador:
            g = self._wevtutil("gl", CANAL)
            self.canal_estaba = bool(re.search(r"(?mi)^enabled:\s*true", g.stdout))
            if not self.canal_estaba and self._wevtutil("sl", CANAL, "/e:true").returncode:
                self.canal_estaba = None
                return "no deja encender %s: hace falta administrador" % CANAL
            self.desde = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() - 2))
        for f in (self._muestrea, self._nombra, self._pregunta):
            threading.Thread(target=f, daemon=True).start()
        return None

    def nuevas(self):
        """[(hora, pid, proceso, ip, puerto, nombre o None)] de todo el equipo, las que aparecieron desde la última vez."""
        with self.candado:
            c, self.cola = self.cola, []
            return [self._fila(x) for x in c]

    def acaba(self):
        """TODAS otra vez, ya con el nombre que llegó tarde; y deja el equipo como estaba."""
        self.parar.set()
        self._memoria_dns()
        self._conocidos()
        if self.administrador and self.canal_estaba is not None:
            try:
                self._registro_dns()
            finally:
                if not self.canal_estaba:
                    self._wevtutil("sl", CANAL, "/e:false")
        self._inverso({c[1] for c in self.vistas if c[1] not in self.de_ip and (c[0], c[1]) not in self.de_pid and ipaddress.ip_address(c[1]).is_global})
        with self.candado:
            r = sorted(self._fila(c) for c in self.vistas)
        with open(os.path.join(self.carpeta, "conexiones_windows.json"), "w", encoding="utf-8") as f:
            json.dump([list(x) for x in r], f, indent=1, ensure_ascii=False)
        return r


def nacio_windows(pid):
    k, t = ctypes.WinDLL("kernel32"), [w.FILETIME() for _ in range(4)]
    k.OpenProcess.restype = w.HANDLE
    h = w.HANDLE(k.OpenProcess(0x1000, False, pid))
    if not h:
        return None
    ok = k.GetProcessTimes(h, *[ctypes.byref(x) for x in t])
    k.CloseHandle(h)
    return ((t[0].dwHighDateTime << 32) + t[0].dwLowDateTime) / 1e7 - 11644473600.0 if ok else None


def ruta_windows(pid):
    """La ruta del .exe de un proceso, o «»."""
    k, n = ctypes.WinDLL("kernel32"), w.DWORD(1024)
    k.OpenProcess.restype = w.HANDLE
    h, b = w.HANDLE(k.OpenProcess(0x1000, False, pid)), ctypes.create_unicode_buffer(1024)
    try:
        return b.value if h and k.QueryFullProcessImageNameW(h, 0, b, ctypes.byref(n)) else ""
    finally:
        k.CloseHandle(h)


# ----------------------------------------------------------------------------------------------------------------- lo común
def procesos():
    return procesos_windows() if WIN else procesos_mac()


def nacio(pid):
    """Cuándo nació ese proceso (como time.time()), o None si no deja mirarlo. En Mac siempre 0: allí los números tardan mucho en repetirse."""
    return nacio_windows(pid) if WIN else 0.0


def control():
    """Una conexión conocida, de un proceso hijo NUESTRO: la captura la tiene que ver con su nombre (el hijo espera, para que dé tiempo)."""
    p = subprocess.Popen([sys.executable, "-I", "-c",
                          "import socket, ssl, sys, time\n"
                          "s = socket.create_connection((sys.argv[1], 443), 20)\n"
                          "ssl._create_unverified_context().wrap_socket(s, server_hostname=sys.argv[1])\n"
                          "time.sleep(2)", CONTROL], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    p.wait(60)
    return p


class Nuestros:
    """De quién es cada conexión: del programa que se abrió, de todo lo que cuelga de él y de lo que corre desde su carpeta sin colgar de él (el
    servicio que actualiza). Un proceso es (número, hora en que nació), y es hijo de otro solo si nació mientras el otro vivía: Windows estrena
    enseguida el número de uno que se cerró (VISTO por a1851c29ac1260379: el «gh.exe» de otra ventana salía como hijo del programa)."""

    def __init__(self, pid, exe):
        self.vida, self.vivos = {(pid, nacio(pid)): time.time()}, {pid}              # (número, nació) -> última vez que se vio
        self.exe, self.rutas = os.path.normcase(exe), {}

    def es_el(self, p, cuando, orden):
        """¿Es de ESTE programa aunque no cuelgue de él? En Windows, por la ruta de su .exe: puede haber otro instalado y abierto."""
        if p == os.getpid() or CASA not in (orden if WIN else orden.split(" --")[0]):
            return False
        if WIN and (p, cuando) not in self.rutas:
            self.rutas[(p, cuando)] = os.path.normcase(ruta_windows(p))
        return not WIN or self.rutas[(p, cuando)] == self.exe

    def mira(self):
        """{pid: (pid del padre, orden)} de todo el equipo, ahora; y en «vivos», los suyos."""
        ahora, t = procesos(), time.time()
        nac, suyos = {p: nacio(p) for p in ahora}, {}
        for p, x in self.vida:
            suyos.setdefault(p, []).append(x)

        def suma(p):
            self.vida[(p, nac[p])] = t
            suyos.setdefault(p, []).append(nac[p])
        nuevos = [p for p in ahora if nac[p] is not None and (p, nac[p]) not in self.vida]
        for p in nuevos:
            if self.es_el(p, nac[p], ahora[p][1]):
                suma(p)
        crece = True
        while crece:
            crece = False
            for p in nuevos:
                padre = ahora[p][0]
                if (p, nac[p]) not in self.vida and any(y - 0.01 <= nac[p] <= (t if nac.get(padre) == y else self.vida[(padre, y)] + 0.5)
                                                        for y in suyos.get(padre, ())):
                    suma(p)
                    crece = True
        self.vivos = {p for p in ahora if (p, nac[p]) in self.vida}
        for p in self.vivos:
            self.vida[(p, nac[p])] = t
        return ahora

    def es_suya(self, pid, hora):
        """¿La conexión de ese número, a esa hora, la abrió uno de los suyos?"""
        return any(p == pid and x - 0.5 <= hora <= (u + 1.0 if WIN else hora) for (p, x), u in self.vida.items())

    def trabaja(self, ahora, raiz):
        """¿Hay un trabajo suyo en marcha? El análisis y el armado van en otro proceso del mismo programa."""
        return any(p != raiz and CASA in ahora[p][1] and (WIN or "--trabajo" in ahora[p][1]) for p in self.vivos)


class Programa:
    """El programa compilado, abierto con sus cosas aparte y manejado por su propia API, como lo haría la persona."""

    def __init__(self, ruta, zona, args):
        if ruta.rstrip("/\\").endswith(".app"):
            ruta = os.path.join(ruta, "Contents", "MacOS", CASA)
        self.exe, self.zona, self.datos, self.p = os.path.abspath(ruta), zona, os.path.join(zona, "datos"), None
        self.orden = [self.exe]
        self.env = dict(os.environ, TRAILER_DATOS=self.datos, TRAILER_BASE=os.path.join(zona, "trabajo"), TRAILER_API="1", TRAILER_AVISOS="0",
                        TRAILER_LIBERAR="0", TRAILER_SITIO="0", TRAILER_PERFIL="normal", TRAILER_SIN_DAVINCI="1", PYTHONIOENCODING="utf-8",
                        RESOLVE_SCRIPT_LIB=os.path.join(zona, "no_hay", "fusionscript"), RESOLVE_SCRIPT_API=os.path.join(zona, "no_hay"))
        if "--con-ias" not in args:
            self.env["TRAILER_IA_DESCARGA"] = "0"                    # (son 9,6 GB: bajarlas no es lo que se mira aquí)
        if "--armar" in args:
            self.env["TRAILER_EDITOR"] = "propio"

    def ffmpeg(self):
        raiz = os.path.dirname(self.exe) if WIN else os.path.dirname(os.path.dirname(self.exe))
        for c, _ds, fs in os.walk(raiz):
            for n in fs:
                if n in ("ffmpeg", "ffmpeg.exe"):
                    return os.path.join(c, n)
        return shutil.which("ffmpeg")

    def material(self, n):
        """La boda de mentira del programa (fotos, videos y dron) y, dentro, n fotos con caras: tres del repositorio, cada vez distintas."""
        d = os.path.join(self.zona, "para soltar")
        os.makedirs(d)
        subprocess.run(self.orden + ["--tarea", "material_prueba", d], env=self.env, timeout=900)
        evento = next((os.path.join(d, x) for x in os.listdir(d) if os.path.isdir(os.path.join(d, x))), None)
        if not evento:
            raise RuntimeError("el programa no creó el material de prueba")
        caras = os.path.join(evento, "Fotos cámara 2")
        os.makedirs(caras)
        for k, f in enumerate(("boda_09.jpg", "boda_10.jpg", "boda_11.jpg")):
            subprocess.run([self.ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-loop", "1",
                            "-i", os.path.join(PROG, "recursos", "inicio_fotos", f), "-vf",
                            "scale=3240:-2,crop=3000:2000:x='(iw-ow)*(0.5+0.5*sin(n*1.7))':y='(ih-oh)*(0.5+0.5*cos(n*2.3))',"
                            "hue=h='6*sin(n)':b='0.6*sin(n/3)',noise=alls=6:allf=t", "-frames:v", str(n // 3 + 1), "-q:v", "3",
                            os.path.join(caras, "DSC_%d%%03d.jpg" % (k + 1))], check=True, timeout=900)
        fotos = sorted(glob.glob(os.path.join(caras, "*.jpg")))
        dia = time.mktime((2026, 10, 17, 11, 0, 0, 0, 0, -1))
        for i, f in enumerate(fotos):
            os.utime(f, (dia + 45 * i,) * 2)
        return evento, len(fotos)

    def abre(self):
        with open(os.path.join(self.zona, "programa.txt"), "w", encoding="utf-8") as f:
            self.p = subprocess.Popen(self.orden, env=self.env, stdout=f, stderr=f)
        return self.p.pid

    def pide(self, que, cuerpo=None):
        """GET o POST a su API; {} si no contesta."""
        try:
            with open(os.path.join(self.datos, "api.json"), encoding="utf-8") as f:
                api = json.load(f)
            r = urllib.request.Request(api["url"] + "/api/" + que, None if cuerpo is None else json.dumps(cuerpo).encode("utf-8"),
                                       {"Authorization": "Bearer %s" % api["clave"], "Content-Type": "application/json"})
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=40) as x:
                return json.loads(x.read().decode("utf-8"))
        except (OSError, ValueError, KeyError) as e:
            return {"ok": False, "motivo": "no contesta: %s" % e}

    def que_le_pasa(self, salida):
        """Si no contesta: ¿sigue vivo?, qué está haciendo por dentro (Mac: sample), la pantalla y todo lo que dejó escrito."""
        vivo = self.p.poll() is None
        os.makedirs(salida, exist_ok=True)
        if MAC:
            ps, suyos = procesos_mac(), [self.p.pid]                 # (¿espera a un hijo, un «security» u «osascript» con un cuadro de macOS?)
            for p in suyos:
                suyos += [h for h, (padre, _o) in ps.items() if padre == p]
            with open(os.path.join(salida, "procesos.txt"), "w", encoding="utf-8") as f:
                f.write("\n".join("%d (de %d)  %s" % (p, ps[p][0], ps[p][1][:300]) for p in suyos if p in ps))
                f.write("\n\nTodo lo demás:\n" + "\n".join("%d (de %d)  %s" % (p, d, o[:160]) for p, (d, o) in sorted(ps.items()) if p not in suyos))
            for p in suyos[:6] if vivo else ():
                subprocess.run(["sudo", "-n", "sample", str(p), "4", "-mayDie", "-file", os.path.join(salida, "por_dentro_%d.txt" % p)],
                               capture_output=True, timeout=90)
            subprocess.run(["screencapture", "-x", os.path.join(salida, "pantalla.png")], capture_output=True, timeout=60)
            for f in glob.glob(os.path.expanduser("~/Library/Logs/DiagnosticReports/%s*" % CASA)):
                shutil.copy2(f, salida)
        for a in (os.path.join(self.datos, "registro"), os.path.join(self.zona, "programa.txt")):
            if os.path.isdir(a):
                shutil.copytree(a, os.path.join(salida, "registro"), dirs_exist_ok=True)
            elif os.path.exists(a):
                shutil.copy2(a, salida)
        return "sigue abierto, sin contestar" if vivo else "se cerró solo, con el código %s" % self.p.returncode

    def registro(self):
        try:
            with open(os.path.join(self.datos, "registro", "registro.log"), encoding="utf-8", errors="replace") as f:
                return f.read()
        except OSError:
            return ""


def empezar_prueba():
    """Los 3 días de prueba, como si se pulsara su botón: sin eso el programa compilado no arma. Solo en una máquina de GitHub, que se tira al
    acabar; en la de una persona le gastaría la suya."""
    if not GITHUB:
        raise RuntimeError("--armar solo va en GitHub: aquí gastaría la prueba gratis de esta computadora")
    sys.path.insert(0, os.path.join(PROG, "nucleo"))
    import rutas  # noqa: F401
    import prueba_gratis
    prueba_gratis._guardar(0.0, time.time(), 0.0, 0)


def abre(args, salida, di):
    """¿Abre y contesta, también con la prueba gratis en marcha y sin ningún editor? 20 s con cada una, y que siga contestando al final."""
    mal = 0
    for nombre, propio, prueba in (("como siempre", 0, 0), ("sin editor", 1, 0), ("con la prueba gratis", 0, 1), ("con la prueba gratis y sin editor", 1, 1)):
        if prueba:
            empezar_prueba()
        pg = Programa(args[args.index("--programa") + 1], tempfile.mkdtemp(prefix="trailer_abre_"), [])
        if propio:
            pg.env["TRAILER_EDITOR"] = "propio"
        t0, primera = time.time(), None
        pg.abre()
        while time.time() - t0 < (90 if primera is None else primera + 20) and pg.p.poll() is None:
            if pg.pide("estado").get("version") and primera is None:
                primera = time.time() - t0
            time.sleep(0.5)
        e = pg.pide("estado")
        if e.get("version") and primera is not None:
            di("OK", "%s: abre y contesta a los %.0f s (%s · %s)" % (nombre, primera, e["version"], e.get("titulo")))
        else:
            mal += 1
            di("FALLA", "%s: %s" % (nombre, pg.que_le_pasa(os.path.join(salida, nombre.replace(" ", "_")))))
        if pg.p.poll() is None:
            pg.p.terminate()
            time.sleep(4)
            if pg.p.poll() is None:
                pg.p.kill()
    return 1 if mal else 0


def main(args):
    def opcion(n, otra=None):
        return args[args.index(n) + 1] if n in args else otra
    salida = os.path.abspath(opcion("--salida", "red"))
    os.makedirs(salida, exist_ok=True)
    res = open(os.path.join(salida, "resultado.txt"), "w", encoding="utf-8")
    cuenta = {"FALLA": 0, "NO VALE": 0}

    def di(que, texto):
        l = "%-6s %s" % (que, texto)
        print(l, flush=True)
        res.write(l + "\n")
        res.flush()
        cuenta[que] = cuenta.get(que, 0) + 1

    def bien(si, texto, si_no="NO VALE"):
        di("OK" if si else si_no, texto)
        return si
    if "--abre" in args:
        return abre(args, salida, di)
    zona = tempfile.mkdtemp(prefix="trailer_red_")
    pg = Programa(opcion("--programa"), zona, args)
    captura = CapturaWindows(salida, "--administrador" in args) if WIN else CapturaMac(salida)
    todas, nuestros, raiz, mirando = [], None, None, False
    try:
        evento, n = pg.material(int(opcion("--fotos", 700)))
        di("NOTA", "material: la boda de mentira y %d fotos con caras" % n)
        if "--armar" in args:
            empezar_prueba()
        error = captura.empieza()
        if not bien(not error, "la captura funciona%s" % (": " + error if error else "")):
            return 2
        mirando = True
        controles = [control().pid]
        raiz = pg.abre()
        nuestros = Nuestros(raiz, pg.exe)
        t0 = time.time()
        while time.time() - t0 < 180 and not pg.pide("estado").get("version") and pg.p.poll() is None:
            nuestros.mira()
            time.sleep(1)
        e = pg.pide("estado")
        if not bien(e.get("version"), "el programa abre y contesta (%s)" % (e.get("version") or "%s: %s" % (e.get("motivo"), pg.que_le_pasa(salida)))):
            return 2
        r = {}
        for _ in range(20):                                          # (recién abierto puede pedir unos segundos)
            r = pg.pide("material", {"carpetas": [evento]})
            if r.get("ok"):
                break
            time.sleep(3)
        if not bien(r.get("ok"), "recibe el material: %s" % (r.get("mensaje") or r.get("motivo"))):
            return 2
        t0 = desde = cambio = activo = time.time()
        fase, texto, reloj, dichas, minutos, armado = "analiza", "", 0.0, set(), float(opcion("--minutos", 4)), False
        while time.time() - t0 < 60 * float(opcion("--tope", 55)):
            time.sleep(0.2)
            ahora, t = nuestros.mira(), time.time()
            for f in captura.nuevas():
                if nuestros.es_suya(f[1], f[0]) and (f[2], f[5] or f[3]) not in dichas:
                    dichas.add((f[2], f[5] or f[3]))
                    print("       %5.0f s  %s → %s" % (t - t0, f[2], f[5] or f[3]), flush=True)
            if raiz not in nuestros.vivos:
                bien(False, "el programa se cerró solo a los %d s" % (t - t0))
                break
            if nuestros.trabaja(ahora, raiz):
                activo = t
            if t - reloj < 2:
                continue
            reloj, antes, texto = t, texto, pg.registro()
            if texto != antes:
                cambio = t
                print("       %5.0f s  %s" % (t - t0, (texto.strip().splitlines() or [""])[-1][:150]), flush=True)
            if fase == "analiza" and t - t0 > 45 and (t - activo > 25 or OJOS.search(texto) and t - cambio > 120):      # acabó de analizar
                fase, desde = "espera", t
                if "--armar" in args:
                    r = pg.pide("armar", {"versiones": ["1min"], "vertical": [], "render": True})
                    armado = bien(r.get("ok"), "empieza a armar: %s" % (r.get("mensaje") or r.get("motivo")))
                    fase = "arma" if armado else fase
            elif fase == "arma" and t - desde > 20 and pg.pide("estado").get("trabajando") is False:
                fase = "espera"
            elif fase == "espera" and t - t0 > 60 * minutos:
                break
        else:
            bien(False, "se acabó el tiempo y seguía en «%s»" % fase)
        duro, ojos = time.time() - t0, OJOS.findall(pg.registro())
        seg, vistos = max([int(s) for _n, s in ojos] or [0]), sum(int(x) for x, _s in ojos)
        bien(vistos >= n // 2, "el detector de caras miró %d fotos en %d s" % (vistos, seg))
        bien(duro >= 60 * minutos, "mirando la red %.1f min con el programa abierto" % (duro / 60))
        if armado:
            v = pg.pide("videos")
            bien(re.search(r"\.mp4|\.mov", json.dumps(v)), "el video salió: %s" % json.dumps(v, ensure_ascii=False)[:160])
        controles.append(control().pid)
        time.sleep(3)
    finally:
        if raiz and pg.p.poll() is None:                             # el que abrió esta prueba, y solo ese
            nuestros.mira()
            pg.p.terminate()
            time.sleep(4)
        if mirando:
            todas = captura.acaba()
        for a, b in ((os.path.join(pg.datos, "registro", "registro.log"), "registro.log"), (os.path.join(zona, "programa.txt"), "programa.txt")):
            if os.path.exists(a):
                shutil.copy2(a, os.path.join(salida, b))
    for i, pid in enumerate(controles):
        bien(any(f[1] == pid and CONTROL in (f[5] or "") for f in todas), "la conexión de control %s se ve, con su proceso y su nombre"
             % ("de antes" if not i else "de después"))
    de = {}
    for h, pid, exe, ip, puerto, nombre in todas:
        if nuestros.es_suya(pid, h) or MAC and CASA[:15] in exe:         # (en Mac no hay otro: el que nació y murió entre dos miradas)
            x = de.setdefault((grupo(nombre, ip), nombre or ip), {"veces": 0, "quien": set(), "primera": h})
            x["veces"] += bool(ip)                                   # (0: lo preguntó y no se vio abrir la conexión)
            x["quien"].add(exe)
    con_ias, rojo = "--con-ias" in args, "--rojo" in args
    for (g, nombre), x in sorted(de.items(), key=lambda p: p[1]["primera"]):
        mal = g in ("google", "motor", "sin nombre", "fuera") or g == "pedido" and con_ias
        di("FALLA" if mal else "NOTA" if g in ("local", "pedido") else "OK", "%s · %s · %d conexiones de %s, la primera a los %d s" % (
            nombre, DICE[g], x["veces"], ", ".join(sorted(x["quien"])), x["primera"] - t0))
    if not de:
        di("NOTA", "el programa no se conectó a ningún sitio")
    with open(os.path.join(salida, "conexiones.json"), "w", encoding="utf-8") as f:
        json.dump([{"sitio": k, "grupo": g, "veces": x["veces"], "quien": sorted(x["quien"]), "segundo": round(x["primera"] - t0)}
                   for (g, k), x in de.items()], f, indent=1, ensure_ascii=False)
    google = any(g == "google" for g, _n in de)
    if rojo:
        di("OK" if google else "NO VALE", "se esperaba rojo y %s" % ("lo dio: esta prueba sabe ver a Google" if google else "NO vio a Google"))
        print("\nLA PRUEBA SIRVE" if google else "\nLA PRUEBA NO VALE", flush=True)
        return 0 if google and not cuenta["NO VALE"] else 2
    veredicto = 2 if cuenta["NO VALE"] else 1 if cuenta["FALLA"] else 0
    print("\n" + ("TODO EN LA LISTA", "HAY CONEXIONES FUERA DE LA LISTA", "LA PRUEBA NO VALE")[veredicto], flush=True)
    return veredicto


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
