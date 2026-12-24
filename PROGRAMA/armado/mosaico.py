# -*- coding: utf-8 -*-
"""mosaico.py - (23-dic, mejora 2652) Un AUTOMATICO vertical con POCAS tomas: trocear lo bueno y alternarlo.

Los AUTOMATICO 1-3 solo llevan tomas verticales (regla de la persona) y muchos eventos traen un puñado de clips del
celular. VISTO en seco con el XV 19-dic (11 clips, todos de la fiesta, unos 50 s buenos): con pocas tomas
`automaticas.replanear` alarga los planos, `unir_corridas` junta los que siguen en la misma toma y el minuto salía con 7
planos: uno de 26 s seguidos y otro de 12 s de un jardín a oscuras; `intercalar_largos` no hallaba con qué cortarlos. Un
editor hace lo contrario: corta donde corta la canción y va alternando los trozos buenos de cada toma, sin repetir
ninguno. Eso busca `componer`: de todas las maneras de llenar los huecos, la que más vale (un recocido: se parte de un
plan cualquiera, se cambia un plano cada vez y se queda lo que mejora, y al principio también algo de lo que empeora).

Reglas: nunca dos planos seguidos de la misma toma (si no hay otra, el plano sigue y es UNO más largo) · nunca el mismo
trozo dos veces · cada hueco con una toma de SU momento del día · abre el sitio y cierra la festejada · lo movido, solo
si ya no queda nada limpio. La intro de fotos no se toca. Después lo mira el juez (armar_ref.el_juez_repasa).
"""
import datetime
import math
import random

PARTE = 0.65                    # hace falta con menos de esta parte de los cortes de su canción...
TOMAS_MAX = 10                  # ...y como mucho estas tomas distintas
MIN_S = 1.6                     # ningún plano más corto
PASOS, VUELTAS = 20000, 3       # del recocido: cambios que se prueban en cada vuelta, y vueltas (gana la mejor); unos 2 s
CALOR = (2.0, 0.05)             # de cuánto se deja empeorar al empezar a nada al acabar
NO = (1.0, 6.0)                 # lo que no puede ser (la misma toma con un salto, un trozo pisado…), por segundo: poco al
                                # empezar, para poder pasar por ahí de un plan bueno a otro mejor; prohibido al acabar
EMPIEZA_S = 3.5                 # el plan del que se parte, con planos de esto o más
SEMILLA = 2652                  # siempre la misma: el mismo material da el mismo plan
POR_TOMA = 10                   # trozos que se prueban de cada toma y largo, a medio plano (TROZO_LEJOS_S o más) entre sí:
                                # que no sean todos del mismo rato bueno
TROZO_LEJOS_S = 1.0
PASO = 0.5
BORDE_S = 0.3                   # la toma, sin su última punta
SEPARA_S = 0.3                  # entre dos trozos de la misma toma
USO_RESTA = 0.05                # por cada vez que la toma ya salió
CERCA_RESTA = 0.1               # si es la de hace dos planos
LARGOS_S = (4.5, 6.5)           # un plano (los cortes de la canción que se saltan lo alargan) resta esto por cada segundo
LARGO_RESTA = 0.35              # que pase del primero, y otro tanto por los que pasen del segundo…
SIGUE_MAX_S = 8.0               # …y de aquí en adelante, SIGUE_MAX_RESTA por cada uno (solo si no hay con qué)
SIGUE_MAX_RESTA = 2.0
SUCIO_RESTA = 0.45              # lo que la IA vio tapado, de espaldas o borroso
CIERRE_SUMA = 5.0               # el último plano, por cuánto se ve a la festejada y de cara: lo mejor de ella, al final
MENOS = (0, 14, 10)             # con todos los cortes de la canción (0); si no hay con qué, con menos huecos
PUNTAJE_TOPE = 1.2              # el puntaje va de 0 a 3 (la emoción multiplica): aquí, su raíz de 0 a 1 con este tope, para
                                # que un solo trozo estupendo no pague tres malos
MOVIDO_VALE = 0.6               # un segundo que solo falla por movido vale 0; si la IA lo vio bien, hasta esto (la que
                                # baila se mueve: no es un barrido)
PISO, PISO_RESTA = 0.25, 0.4    # un trozo que vale menos que esto es malo de verdad: resta (antes un plano más largo)
JUEZ_PESA = 0.2                 # la nota media del juez de cuadros, si ya lo miró: un 8,5 o más suma esto; un 2,5, lo resta
VIO_PESA = 0.2                  # lo que la IA vio en sus instantes de ese trozo: todos bien suma esto, todos mal lo resta
RELOJ_MIN = 20.0                # en el orden del día: una toma grabada estos minutos antes que otra que ya salió resta (la
RELOJ_RESTA = 0.1               # que más sale va entre medio de las demás y no cuenta: es el hilo)
SITIO_GENTE = 0.8               # una toma con menos gente que esto (CLIP, de media; las de fiesta dan 0,98 o más)
SITIO_SUMA = 1.2                # el sitio sin gente (el salón arreglado) abre el video; pasado el primer tercio, resta: no
                                # sale después del baile
SITIO_USOS = 2                  # (2690) y más de estas veces, también (VISTO: las telas del techo en 4 planos de 19)…
SITIO_LARGO_S = 3.5             # …y cada segundo suyo de aquí en adelante, LARGO_RESTA (VISTO: 6 s de esas telas)
MOVIDO = ("movida", "grabada sin querer")
# (VISTO en AUTOMATICO 1 del mismo XV: su canción corta cada 3,8 s y lo bueno venía en trozos de 2 a 3 s, que no cabían: el
# hueco se llenaba con una cabeza tapando la hora loca) un hueco largo también se puede partir en un golpe de la canción
# (23-dic, mejora 2690; VISTO en seco con el XV 19-dic cuando el juez de cuadros ya le había mirado las verticales: de 283 s
# quedaban 48 limpios para una canción de 60, no había con qué y volvía el plan de antes —5 planos, uno de 18 s seguidos
# de un jardín a oscuras; 4 de los 5, malos para el juez—) si lo limpio no llena la canción, manda LO QUE SE VE: primero lo
# que el juez mira y le parece bien aunque la medida o la IA rápida lo marquen (y sin el margen que se deja a cada lado de un
# cuadro malo); si tampoco, lo que la IA vio bien, lo que nadie dio por malo y, lo último, lo que el juez deja JUSTO en la
# raya por algo leve. Nunca lo demás que él da por malo
JUEZ_CERCA_S = 0.6              # el medio segundo vale lo que diga su cuadro más cercano, a esto o menos
JUEZ_CADA_S = 1.25              # lo que aún no ha mirado, un cuadro cada tanto…
JUEZ_MIRA_MAX = 160             # …y estos como mucho (unos dos minutos, y solo la primera de las verticales: queda en su
                                # memoria), empezando por lo que la IA vio bien
IA_CERCA_S = 1.0                # hasta dónde vale un instante que la IA vio bien
SOBRA = 1.12                    # con menos de estas veces lo que dura la canción no se prueba: entre trozo y trozo se pierde algo
NIVELES = ("lo limpio", "lo que el juez vio bien", "lo que la IA vio bien", "lo que nadie dio por malo",
           "lo que el juez deja en la raya por algo leve")
VALE_NIVEL = (0.0, 0.0, 0.35, 0.1, 0.05)       # lo que vale de base un segundo de los tres últimos; uno de 1, según su nota
NUNCA = ("arranque malo", "final malo", "acomodando la cámara", "cabina")      # esto no lo salva la IA; el juez, sí
GOLPE_FUERTE = 0.3              # entre sus golpes, el de en medio; lo que pesa además que suene fuerte
GOLPE_RESTA = 0.5               # cada corte de estos resta: solo si con él entra algo mejor


def hace_falta(elegidas, huecos, cancion, fotos=()):
    """¿Quedó con muchos menos cortes que su canción y de un puñado de tomas?"""
    n = sum(1 for k, h in enumerate(huecos) if not h.get("foto_intro") and k not in fotos)
    suyos = sum(1 for h in cancion if not h.get("foto_intro"))
    tomas = {(e[0] or {}).get("ruta") for k, e in enumerate(elegidas) if k not in fotos}
    return 0 < n < PARTE * suyos and 1 < len(tomas) <= TOMAS_MAX


def _en_golpes(ts, golpes):
    """{segundo} los golpes ([(segundo, fuerza 0-1)]) que parten cada hueco entre dos cortes seguidos de ts en otros de MIN_S
    o más."""
    mas, faltan = set(), list(zip(ts, ts[1:]))
    while faltan:
        a, b = faltan.pop()
        dentro = [(g, f) for g, f in golpes if a + MIN_S <= g <= b - MIN_S]
        if dentro:
            g = min(dentro, key=lambda q: abs(q[0] - (a + b) / 2.0) / (b - a) - GOLPE_FUERTE * q[1])[0]
            mas.add(g)
            faltan += [(a, g), (g, b)]
    return mas


def cortes(huecos, cancion, desde, n_max, golpes=()):
    """Los huecos desde el índice `desde`, con los cortes de la canción de vuelta (los que se quitaron al alargar):
    ninguno de menos de MIN_S y como mucho n_max (se quita primero el corte que deja el plano más corto). Con `golpes`,
    además los de _en_golpes, marcados «al_golpe»."""
    ini, fin = float(huecos[desde]["ini"]), float(huecos[-1]["fin"])
    ts = [ini]
    for h in cancion:
        t = float(h["ini"])
        if ts[-1] + MIN_S <= t <= fin - MIN_S:
            ts.append(t)
    ts.append(fin)
    while len(ts) - 1 > max(2, n_max):
        k = min(range(1, len(ts) - 1), key=lambda i: ts[i + 1] - ts[i - 1])
        del ts[k]
    mas = _en_golpes(ts, golpes)
    ts = sorted(set(ts) | mas)
    out = []
    for a, b in zip(ts, ts[1:]):
        out.append({"ini": round(a, 3), "fin": round(b, 3), "dur": round(b - a, 3), "entra": "corte"})
        if a in mas:
            out[-1]["al_golpe"] = True
    out[0] = dict({k: v for k, v in huecos[desde].items() if k != "final_fiesta"}, **{
        k: out[0][k] for k in ("ini", "fin", "dur")})
    if huecos[-1].get("final_fiesta"):
        out[-1]["final_fiesta"] = huecos[-1]["final_fiesta"]
    return out


class Sabe:
    """(mejora 2690) Lo que se sabe de cada medio segundo de las tomas: el mapa del planificador, los cuadros que el juez ya
    miró (juez = juez_plan._Fresco de esta línea, o None) y los instantes de la IA."""

    def __init__(self, plan, juez=None):
        self.plan, self.juez, self.hecho, self.dichas, self.mala, self.leves = plan, juez, {}, {}, 4, ()
        try:
            import juez_plan
            import vision_ia
            self.mala, self.leves = vision_ia.JUEZ_NOTA_MALA, juez_plan.MOTIVOS_LEVES
        except Exception:
            pass

    def notas(self, v):
        """[(segundo, nota, motivo)] los cuadros de la toma que el juez tiene mirados, en orden."""
        if v["ruta"] not in self.dichas:
            try:
                entera = self.juez._como_se_ve(v, 0.0, float(v.get("dur") or 0.0), False)
                self.dichas[v["ruta"]] = sorted((float(q[0]), float(q[1]), str(q[2] or ""))
                                                for q in self.juez._de_memoria(entera))
            except Exception:
                self.dichas[v["ruta"]] = []
        return self.dichas[v["ruta"]]

    def media(self, v, x, dur):
        """La nota media de los cuadros del juez en el trozo, 0 si alguno es malo; None si no miró ninguno."""
        ns = [n for t, n, _m in self.notas(v) if x - 0.3 <= t <= x + dur + 0.3]
        return None if not ns else 0.0 if min(ns) <= self.mala else sum(ns) / len(ns)

    def de(self, v):
        """[(nivel, nota)] por medio segundo: el de NIVELES (None = no sirve) y la nota del cuadro del juez más cercano, o
        None."""
        if v["ruta"] not in self.hecho:
            try:
                self.plan.vista(v)
                por = self.plan._mapas.get(v["ruta"]) or []
            except Exception:
                por = []
            notas, bien = self.notas(v), [float(q[0]) for q in (v.get("ia") or {}).get("instantes") or []
                                          if len(q) > 2 and q[2]]
            out = []
            for k, m in enumerate(por):
                t = (k + 0.5) * PASO
                _d, n, por_que = min(((abs(x - t), nota, mo) for x, nota, mo in notas if abs(x - t) <= JUEZ_CERCA_S),
                                     default=(0, None, ""))
                if not m or m in MOVIDO:
                    out.append((0, n))
                elif n is not None:
                    out.append((1 if n > self.mala else 4 if n == self.mala and por_que in self.leves else None, n))
                elif m in NUNCA or m.startswith("ya la vio"):
                    out.append((None, None))
                else:
                    out.append((2 if any(abs(x - t) <= IA_CERCA_S for x in bien) else 3, None))
            self.hecho[v["ruta"]] = out
        return self.hecho[v["ruta"]]

    def mirar(self, tomas):
        """Que el juez mire AHORA lo que aún no ha visto de las tomas (solo con motores: en el armado). Cuántos cuadros."""
        if not self.juez.todo or not self.juez._con_motores():
            return 0
        pide = []
        for v in tomas:
            ts = [q[0] for q in self.notas(v)]
            for k, (nivel, _n) in enumerate(self.de(v)):
                t = round((k + 0.5) * PASO, 2)
                if nivel != 0 and all(abs(t - x) >= JUEZ_CADA_S - 0.01 for x in ts):
                    ts.append(t)
                    pide.append((0 if nivel == 2 else 1 if lo_que_vio(v, t, 0.0) >= 0.0 else 2, len(pide), v, t))
        pide = sorted(pide, key=lambda q: q[:2])[:JUEZ_MIRA_MAX]
        if pide:
            self.juez.mirar_juntos([(v, t) for _q, _k, v, t in pide])
            self.hecho, self.dichas = {}, {}
        return len(pide)


def _rangos(plan, v, momento, sabe=None, nivel=0):
    """[(a, b)] los ratos de la toma en que nada falla, o solo por movido (MOVIDO). (2690) Con `sabe` y nivel > 0, además
    los de ese nivel o menos."""
    try:
        plan.vista(v)
        por = plan._mapas.get(v["ruta"]) or []
    except Exception:
        por = []
    if not por:
        return [(a, b) for a, b in plan.utiles(v, [momento] if momento else None)]
    if sabe is not None and nivel:
        por = ["" if q[0] is not None and q[0] <= nivel else "no" for q in sabe.de(v)]
    ratos, i, dur = [], 0, float(v.get("dur") or 0.0)
    while i < len(por):
        j = i
        while j < len(por) and (not por[j] or por[j] in MOVIDO):
            j += 1
        if j > i:
            ratos.append((max(i * PASO, PASO), min(j * PASO, dur - BORDE_S)))
        i = max(j, i + 1)
    if momento and v.get("tramos"):
        suyos = [(a, b) for a, b, m in v["tramos"] if m == momento]
        ratos = [(max(a, c), min(b, d)) for a, b in ratos for c, d in suyos]
    return [(a, b) for a, b in ratos if b - a >= MIN_S - 0.01]


def movido(plan, v, t):
    """¿El segundo que empieza en t falla por movido?"""
    por = (getattr(plan, "_mapas", None) or {}).get(v["ruta"]) or []
    return any(por[k] in MOVIDO for k in range(int(t / PASO), min(len(por), int(math.ceil((t + 1.0) / PASO)))))


def lo_que_vio(v, x, dur):
    """-1..1: lo que la IA dijo de los instantes que miró en ese trozo (o pegados a él), de media: malo -1; bueno, según
    su nota (un 9 = 1, un 5 = 0,2). 0 = no miró ninguno."""
    ia = v.get("ia") or {}
    dicho, ks = ia.get("instantes_dicho") or {}, []
    for q in ia.get("instantes") or []:
        if len(q) < 3 or q[2] is None or not x - 1.0 <= float(q[0]) <= x + dur + 1.0:
            continue
        try:
            nota = float((dicho.get(str(q[0])) or [6.5])[0] or 6.5)
        except (TypeError, ValueError):
            nota = 6.5
        ks.append(max(0.2, min(1.0, (nota - 4.0) / 5.0)) if q[2] else -1.0)
    return sum(ks) / len(ks) if ks else 0.0


def algo_bueno(v):
    """¿La IA dio por bueno algún instante de la toma?"""
    return any(len(q) > 2 and q[2] for q in (v.get("ia") or {}).get("instantes") or [])


def del_juez(plan, v, x, dur):
    """-1..1: la nota media que el juez de cuadros le puso a ese trozo (su memoria); 0 = no lo ha mirado."""
    try:
        f = plan.ojo().f
        notas = [q[1] for q in f._de_memoria(f._como_se_ve(v, x, dur, False)) if x - 0.3 <= q[0] <= x + dur + 0.3]
    except Exception:
        return 0.0
    return max(-1.0, min(1.0, (sum(notas) / len(notas) - 5.5) / 3.0)) if notas else 0.0


def _minutos(v):
    """La hora a la que se grabó, en minutos (None = no se sabe)."""
    try:
        return datetime.datetime.fromisoformat(str(v.get("hora"))).timestamp() / 60.0
    except (TypeError, ValueError):
        return None


def _trozos(v, ratos, dur, vale):
    """[inicio] los mejores trozos de `dur` s de la toma, separados entre sí."""
    todos = {}
    for a, b in ratos:
        x = math.ceil(a / PASO - 1e-6) * PASO
        while x + dur <= b + 1e-6:
            todos[x] = vale(v, x, dur)
            x += PASO
    out, lejos = [], max(TROZO_LEJOS_S, dur / 2.0)
    for x, _s in sorted(todos.items(), key=lambda q: -q[1]):
        if len(out) < POR_TOMA and all(abs(x - y) >= lejos for y in out):
            out.append(x)
    return out


def componer(plan, huecos, momentos, tomas, vale, cierra, sitio=None, sabe=None, nivel=0):
    """[(toma, inicio, dur, primer hueco, huecos que llena)] los planos, lo que más vale en total, o None si no hay con
    qué. vale(v, x, dur) = lo que vale ese trozo (0-1 y pico); cierra(v, x, dur) = lo que suma en el último plano;
    sitio(v) = ¿es el sitio, sin gente? Un plan aquí = por dónde se corta (cuts: el primer hueco de cada plano) y
    qué lleva cada plano (toma, inicio): un plano llena uno o varios huecos seguidos. sabe y nivel (2690): los de _rangos."""
    n_h, ts = len(huecos), [float(huecos[0]["ini"])]
    for h in huecos:
        ts.append(ts[-1] + float(h["dur"]))
    todas = range(len(tomas))
    de_golpe = {k for k, h in enumerate(huecos) if h.get("al_golpe")}
    rangos, guarda, listas = {}, {}, {}
    reloj = [_minutos(v) for v in tomas]
    vacias = {n for n in todas if sitio is not None and sitio(tomas[n])}

    def de(n, m):
        if (n, m) not in rangos:
            v = tomas[n]
            suya = not m or v.get("momento") == m or any(q[2] == m for q in v.get("tramos") or [] if len(q) > 2)
            rangos[(n, m)] = _rangos(plan, v, m, sabe, nivel) if suya else []
        return rangos[(n, m)]

    def val(n, x, d, m, cierre):                         # lo que vale ese trozo; None = no cabe en lo que sirve
        c = (n, x, round(d, 2), m, cierre)
        if c not in guarda:
            guarda[c] = None
            if any(a - 0.01 <= x and x + d <= b + 0.01 for a, b in de(n, m)):
                guarda[c] = vale(tomas[n], x, d) + (cierra(tomas[n], x, d) / d if cierre else 0.0)
        return guarda[c]

    def lista(d, m):                                     # [(toma, inicio)] los trozos que se prueban de ese largo
        c = (round(d, 2), m)
        if c not in listas:
            listas[c] = [(n, x) for n in todas for x in _trozos(tomas[n], de(n, m), d, vale)]
        return listas[c]

    def total(cs, ps):
        """(lo que vale el plan entero, segundos de lo que no puede ser)."""
        t = mal = 0.0
        usos, puesto, visto = {}, {}, None
        for n, _x in ps:
            usos[n] = usos.get(n, 0) + 1
        hilo = max(usos, key=lambda n: usos[n])
        usos = {}
        for i, (n, x) in enumerate(ps):
            k, k2 = cs[i], cs[i + 1] if i + 1 < len(cs) else n_h
            d, m = ts[k2] - ts[k], momentos[k]
            s = val(n, x, d, m, k2 == n_h)
            if s is None or (i and ps[i - 1][0] == n) or any(q != m for q in momentos[k:k2]):
                mal += d
            for a, b in puesto.get(n, ()):               # otro trozo suyo pisado o pegado
                if x < b + SEPARA_S - 0.01 and x + d > a - SEPARA_S + 0.01:
                    mal += d
                    break
            puesto.setdefault(n, []).append((x, x + d))
            s = (s or 0.0) - USO_RESTA * usos.get(n, 0) - (PISO_RESTA if (s or 0.0) < PISO else 0.0)
            usos[n] = usos.get(n, 0) + 1
            if i > 1 and ps[i - 2][0] == n:
                s -= CERCA_RESTA
            if n in vacias and (i == 0 or 3 * k > n_h or (sabe is not None and usos[n] > SITIO_USOS)):
                t += SITIO_SUMA if i == 0 else -SITIO_SUMA
            if n in vacias and sabe is not None:
                t -= LARGO_RESTA * max(0.0, d - SITIO_LARGO_S)
            if n != hilo and reloj[n] is not None:       # el orden del día, sin contar la que más sale
                if visto is not None and reloj[n] < visto - RELOJ_MIN:
                    s -= RELOJ_RESTA
                visto = reloj[n] if visto is None else max(visto, reloj[n])
            t += d * s - LARGO_RESTA * sum(max(0.0, d - y) for y in LARGOS_S) \
                - SIGUE_MAX_RESTA * max(0.0, d - SIGUE_MAX_S) - (GOLPE_RESTA if k in de_golpe else 0.0)
        return t, mal
    azar, mejor = random.Random(SEMILLA), None

    def largo(cs, i):
        return ts[cs[i + 1] if i + 1 < len(cs) else n_h] - ts[cs[i]]

    def cambia(cs, ps):
        cs, ps, que = list(cs), list(ps), azar.random()
        i = azar.randrange(len(ps))
        if que < 0.4:                                    # otro trozo
            li = lista(largo(cs, i), momentos[cs[i]])
            if li:
                ps[i] = azar.choice(li)
        elif que < 0.52:                                 # un poco antes o después
            ps[i] = (ps[i][0], round(ps[i][1] + azar.choice((-1.0, -0.5, 0.5, 1.0)), 2))
        elif que < 0.67:                                 # dos planos cambian de sitio
            j = azar.randrange(len(ps))
            ps[i], ps[j] = ps[j], ps[i]
        elif que < 0.84 and i:                           # el corte, un hueco antes o después
            c = cs[i] + azar.choice((-1, 1))
            if cs[i - 1] < c < (cs[i + 1] if i + 1 < len(cs) else n_h):
                cs[i] = c
        elif que < 0.93:                                 # un plano se parte en dos
            fin = cs[i + 1] if i + 1 < len(cs) else n_h
            if fin - cs[i] > 1:
                cs.insert(i + 1, azar.randrange(cs[i] + 1, fin))
                li = lista(largo(cs, i + 1), momentos[cs[i + 1]])
                ps.insert(i + 1, azar.choice(li) if li else ps[i])
        elif i:                                          # dos planos pasan a ser uno
            del cs[i]
            del ps[i if azar.random() < 0.5 else i - 1]
        return cs, ps
    for _v in range(VUELTAS):
        cs = [0]
        for k in range(1, n_h):
            if ts[k] - ts[cs[-1]] >= EMPIEZA_S and ts[n_h] - ts[k] >= EMPIEZA_S:
                cs.append(k)
        ps = []
        for i in range(len(cs)):
            li = lista(largo(cs, i), momentos[cs[i]])
            ps.append(azar.choice(li) if li else (0, 0.5))
        t, mal = total(cs, ps)
        for i in range(PASOS):
            va = i / float(PASOS)
            calor, no = CALOR[0] * (CALOR[1] / CALOR[0]) ** va, NO[0] * (NO[1] / NO[0]) ** va
            cs_q, ps_q = cambia(cs, ps)
            t_q, mal_q = total(cs_q, ps_q)
            sube = (t_q - no * mal_q) - (t - no * mal)
            if sube >= 0 or azar.random() < math.exp(sube / calor):
                cs, ps, t, mal = cs_q, ps_q, t_q, mal_q
                if not mal and (mejor is None or t > mejor[0]):
                    mejor = (t, cs, ps)
        if mejor is None and sabe is not None:           # (2690) ni una manera en toda una vuelta: otra más tampoco
            break
    if mejor is None:
        return None
    _t, cs, ps = mejor
    return [(tomas[n], x, largo(cs, i), cs[i], (cs[i + 1] if i + 1 < len(cs) else n_h) - cs[i])
            for i, (n, x) in enumerate(ps)]


def aplicar(plan, elegidas, huecos, momento_de, cancion, fotos=(), solo=None, festejada=None, ya=(), gente=None,
            golpes=(), juez=None):
    """Rehace en su sitio elegidas, huecos y momento_de desde el primer hueco que no es de la intro. solo(v) = ¿entra esa
    toma? · festejada(v, x, dur) y gente(v, x, dur) = 0-1 o None · ya = [(ruta, a, b)] lo que ya salió en otra
    plantilla (pesa menos) · golpes = [(segundo, fuerza)] los de su canción · juez (2690) = el de cuadros de esta línea
    (juez_plan._Fresco) o None. aplicar.nivel = hasta dónde hubo que bajar (NIVELES); aplicar.bien = {(ruta, inicio)} los
    planos con algo marcado que el juez de cuadros vio bien de punta a punta.
    Devuelve (planos de antes, planos de ahora, tomas distintas) o None si no hacía falta o no se pudo."""
    aplicar.nivel, aplicar.bien = 0, set()
    if not hace_falta(elegidas, huecos, cancion, fotos):
        return None
    sabe = Sabe(plan, juez) if juez is not None else None
    desde = max([k for k, h in enumerate(huecos) if h.get("foto_intro") or k in fotos], default=-1) + 1
    if desde >= len(huecos):
        return None
    # las «accidentales» (poca parte buena para el programa: de noche, oscuras) también, si la IA les vio algo bueno
    tomas = [v for v in list(plan.vids) + [q for q in getattr(plan, "vids_accidentales", None) or [] if algo_bueno(q)]
             if v.get("tipo") != "foto" and not v.get("descartar") and (solo is None or solo(v))]

    def momento_en(t):                                   # el del plano que hoy se ve ahí (el orden del día no cambia)
        for k in range(desde, len(huecos)):
            if float(huecos[k]["ini"]) - 0.01 <= t < float(huecos[k]["fin"]):
                return (elegidas[k][0] or {}).get("momento") or (momento_de[k] if k < len(momento_de) else None)
        return None
    guarda = {}

    def segundo(v, t):                                   # lo que vale el segundo que empieza en t
        c = (v["ruta"], t)
        if c not in guarda:
            s, vio = float(plan.puntaje(v, t, 1.0)), lo_que_vio(v, t, 1.0)
            s = math.sqrt(max(0.0, min(1.0, s / PUNTAJE_TOPE)))
            if movido(plan, v, t):
                s = max(s, MOVIDO_VALE * vio)
            peor = 0
            if aplicar.nivel:                            # (2690) lo marcado que el juez (o la IA) vio bien vale por eso
                dos = [q for q in sabe.de(v)[int(t / PASO):int(math.ceil((t + 1.0) / PASO))] if q[0] is not None]
                peor = max((q[0] for q in dos), default=0)
                ns = [q[1] for q in dos if q[1] is not None]
                if peor:
                    s = max(s, VALE_NIVEL[peor] if peor > 1 or not ns else min(0.9, max(0.1, (min(ns) - 3.5) / 5.0)))
            try:
                if peor != 1 and plan.sucio_en(v, t, 1.0):
                    s -= SUCIO_RESTA
            except Exception:
                pass
            s += VIO_PESA * vio + JUEZ_PESA * del_juez(plan, v, t, 1.0)
            if any(r == v["ruta"] and t < b and t + 1.0 > a for r, a, b in ya):
                s -= 0.1
            guarda[c] = s
        return guarda[c]

    def vale(v, x, dur):
        n = max(1, int(round(dur)))
        return sum(segundo(v, round((x + (dur - 1.0) * i / max(1, n - 1)) / PASO) * PASO) for i in range(n)) / n

    def cierra(v, x, dur):
        f = festejada(v, x, dur) if festejada is not None else None
        vio = max(0.0, lo_que_vio(v, x, dur))
        nota = sabe.media(v, x, dur) if sabe is not None else None
        if nota is not None:                             # (2690) si el juez ya lo miró, manda su nota: un 8,5 suma todo
            vio = max(0.0, min(1.0, (nota - 4.5) / 4.0))
        return CIERRE_SUMA * float(f or 0.0) * vio

    def sitio(v):
        g = gente(v, 0.0, float(v.get("dur") or 0.0)) if gente is not None else None
        return g is not None and g < SITIO_GENTE
    mejor, falta_s = None, float(huecos[-1]["fin"]) - float(huecos[desde]["ini"])
    for nivel in range(len(NIVELES) if sabe is not None else 1):
        aplicar.nivel = nivel
        if nivel == 1:                                   # (2690) antes de bajar el listón, que el juez mire lo que no ha visto
            sabe.mirar(tomas)
        if nivel:
            guarda.clear()
        if sabe is not None and sum(b - a for v in tomas for a, b in _rangos(plan, v, None, sabe, nivel)) < SOBRA * falta_s:
            continue
        for tantos in ((None,) if golpes else ()) + MENOS:
            hs_n = cortes(huecos, cancion, desde, tantos or 999, golpes if tantos is None else ())
            if len(hs_n) <= len(huecos) - desde:
                break
            ms_n = [momento_en((h["ini"] + h["fin"]) / 2.0) for h in hs_n]
            r = componer(plan, hs_n, ms_n, tomas, vale, cierra, sitio, sabe, nivel)
            if r:
                mejor = (r, hs_n, ms_n)
                break
        if mejor:
            break
    if mejor is None:
        return None
    for v, x, d, _k, _n in mejor[0] if aplicar.nivel else ():
        q = sabe.de(v)[int(x / PASO + 1e-6):int(math.ceil((x + d) / PASO - 1e-6))]
        if any(e[0] for e in q) and all(e[0] in (0, 1) for e in q):
            aplicar.bien.add((v["ruta"], round(x, 3)))
    sale, hs, ms = [], [], []
    for v, x, d, k, n_k in mejor[0]:                     # un plano que llena varios huecos = un hueco más largo
        h = dict(mejor[1][k], fin=mejor[1][k + n_k - 1]["fin"])
        h.pop("al_golpe", None)
        h["dur"] = round(h["fin"] - h["ini"], 3)
        if mejor[1][k + n_k - 1].get("final_fiesta"):
            h["final_fiesta"] = mejor[1][k + n_k - 1]["final_fiesta"]
        sale.append((v, round(x, 3), h["dur"]))
        hs.append(h)
        ms.append(mejor[2][k] or v.get("momento"))
    antes = len(huecos) - desde
    if len(hs) <= antes:
        return None
    elegidas[desde:] = sale
    huecos[desde:] = hs
    momento_de[desde:] = ms
    return antes, len(hs), len({e[0].get("ruta") for e in sale})
