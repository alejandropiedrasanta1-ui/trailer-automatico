// (25-dic, la persona: «agrega más motions grafic») LA FOTO GRANDE HACE LA INTRO: con ocho fotos y el movimiento de la que esté elegida (las de
// armado/intro_fotos.py: Zoom, Abanico, Polaroids, Muro…), en unos dos segundos, y acaba en la foto que se ve. Una sola cuenta (`t`, en ms): al
// terminar no queda nada corriendo ni leído.      haz("Abanico")   ·   haz("") = nada
import QtQuick

Item {
    id: n
    property real k: 1
    property var fotos: []                       // las ocho; la última es la que queda
    property var donde: null                     // (IslaFoto) dónde están los novios en cada una: la última acaba encuadrada como la foto grande
    property real radio: 70
    property string cual: ""
    property real t: 0
    property int dura: 2200
    readonly property bool va: reloj.running
    property bool _lee: false                    // leyendo las fotos: aún no arranca
    property var _f: []                          // las de esta vez: aunque la foto grande cambie, no se mueven de carta
    readonly property bool ocupada: va || _lee
    readonly property bool tapa: va && t > 200 && t < dura - 560     // la foto grande no hace falta debajo (y no se quita de golpe: se funde con la intro que llega)
    readonly property var suDura: ({ "abanico": 2500, "polaroids": 2500, "pelicula": 2300, "mosaico": 2300, "muro": 2400, "giro": 2100, "vuelo": 2500, "luz suave": 2600, "sin fotos": 1700 })
    function clave(s) { return String(s).toLowerCase().replace("á", "a").replace("í", "i") }
    function haz(nombre) { reloj.stop(); if (!nombre || !fotos.length) { _lee = false; return } cual = clave(nombre); dura = suDura[cual] || 2100; t = 0; _f = fotos.slice(); _lee = true; tope.restart(); Qt.callLater(_sale) }
    function calla() { reloj.stop(); _lee = false; tope.stop() }
    function _sale() { if (!_lee) return; for (var j = 0; j < 8; j++) { var x = cartas.itemAt(j); if (!x || !x.lista) return } tope.stop(); reloj.duration = dura; _lee = false; reloj.restart() }
    Timer { id: tope; interval: 700; onTriggered: { n._lee = false; reloj.duration = n.dura; reloj.restart() } }
    NumberAnimation { id: reloj; target: n; property: "t"; from: 0; to: n.dura }
    // ---- el tiempo de cada estilo
    function f(a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function sale(x) { return 1 - Math.pow(1 - x, 4) }
    function pasa(x) { return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(2 - 2 * x, 3) / 2 }
    function mix(a, b, x) { return a + (b - a) * x }
    // cuándo entra cada foto en las que van una detrás de otra (en partes de lo que dura)
    readonly property var ritmo: ({ "acelera": [.26, .2, .15, .12, .09, .07, .06, .05], "frena": [.05, .06, .07, .09, .12, .15, .2, .26], "latido": [.08, .17, .08, .17, .08, .17, .08, .17], "rampa": [1, 1, 1, 1, 1, 1, 1, 1], "rafaga": [.22, .18, .15, .12, .1, .08, .08, .07], "luz suave": [1, 1, 1, 1, 1, 1, 1, 1] })
    readonly property var entra: { var r = ritmo[cual] || [.2, .17, .15, .12, .1, .09, .085, .085], s = r.reduce(function (a, b) { return a + b }, 0), x = 0, o = []; for (var j = 0; j < 8; j++) { o.push(x * dura * 0.86 / s); x += r[j] } return o }
    readonly property int turno: { var j = 7; while (j > 0 && t < entra[j]) j--; return j }
    // la foto j ahora: [centro x, centro y, ancho, alto (en 832×468, desde el medio), giro, opacidad, orden, radio, marco blanco]
    function pose(j) {
        var W = 832, H = 468, e, g, a, x, y, w, h, fin, c, u
        if (cual === "abanico") {                // salen de un mazo, se abren como cartas y la última llena
            fin = pasa(f(1780, 2360)); g = sale(f(120 + j * 50, 1000 + j * 50)) * (1 - pasa(f(1560, 1960))); a = (j - 3.5) * 11.5 * g; u = sale(f(0, 520))
            x = Math.sin(a * Math.PI / 180) * 400; y = 372 - Math.cos(a * Math.PI / 180) * 400 + 260 * (1 - u); w = 246; h = 166
            return j === 7 ? [mix(x, 0, fin), mix(y, 0, fin), mix(w, W, fin), mix(h, H, fin), mix(a, 0, fin), 1, 9, mix(14, 0, fin), 0] : [x, y, w, h, a, 1 - f(1960, 2160), j, 14, 0]
        }
        if (cual === "polaroids") {              // caen una a una sobre la mesa; la última se acerca
            e = sale(f(j * 190, j * 190 + 520)); fin = j === 7 ? pasa(f(1860, 2440)) : 0; a = [-13, 8, -5, 15, -9, 11, -14, 4][j]
            x = [-245, 210, -60, 262, -222, 86, 232, 0][j]; y = [-92, -78, 96, 84, 108, -104, 6, 4][j]
            return [mix(x, 0, fin), mix(y + -150 * (1 - e), 0, fin), mix(212 * mix(1.5, 1, e), W, fin), mix(150 * mix(1.5, 1, e), H, fin), mix(a + 16 * (1 - e), 0, fin), Math.min(1, f(j * 190, j * 190 + 90)), j, mix(4, 0, fin), 1 - fin]
        }
        if (cual === "pelicula") {               // la tira avanza de foto en foto y la última se abre
            fin = pasa(f(1660, 2220)); g = 0; for (c = 1; c < 8; c++) g += pasa(f(c * 205, c * 205 + 190)); w = mix(470, W, fin); h = mix(300, H, fin)
            return [(j - g) * (w + mix(16, 60, fin)), 0, w, h, 0, sale(f(0, 260)), j, mix(10, 0, fin), 0]
        }
        if (cual === "mosaico") {                // entran de los lados hasta armar el mural y la cámara se mete en la última
            var orden = [0, 7, 2, 5, 1, 6, 3, 4], q = orden[j]; if (j === 7) q = 5; else if (q === 5) q = 4
            e = sale(f(j * 120, j * 120 + 620)); fin = pasa(f(1560, 2240)); c = q % 4; g = Math.floor(q / 4)
            x = (c - 1.5) * 206; y = (g - 0.5) * 232; a = c < 2 ? -1 : 1; h = -103 * 0 + (5 % 4 - 1.5) * 206; u = 0.5 * 232; w = mix(1, W / 200, fin)
            return [(x + a * 620 * (1 - e) - h * fin) * w, (y + (g ? 1 : -1) * 60 * (1 - e) - u * fin) * w, 200 * w, (j === 7 ? mix(226, H / (W / 200), fin) : 226) * w, 0, Math.min(1, f(j * 120, j * 120 + 180)), j === 7 ? 9 : j, mix(12, 0, fin) * w, 0]
        }
        if (cual === "muro") {                   // columnas inclinadas que suben y bajan a saltos; al final la cámara entra
            fin = pasa(f(1640, 2320)); g = pasa(f(260, 640)) + pasa(f(760, 1140)) + pasa(f(1260, 1580)); c = j === 7 ? 1 : [0, 1, 2, 3, 0, 2, 3][j]; u = j === 7 ? 1 : j < 4 ? 0 : 1
            w = mix(1, 3.7, fin); x = (c - 1.5) * 236 + 118; y = (u - 0.5) * 300 + (c % 2 ? 1 : -1) * (150 - 100 * g) ; if (j === 7) y = (1 - fin) * (150 + 150 - 100 * g)
            a = -9 * (1 - fin); return j === 7 ? [mix(x, 0, fin), y, mix(226, W, fin), mix(284, H, fin), a, sale(f(0, 300)), 9, mix(14, 0, fin), 0] : [x * w, y * w, 226 * w, 284 * w, a, sale(f(0, 300)) * (1 - f(1980, 2240)), j, 14 * w, 0]
        }
        if (cual === "giro") {                   // cada foto entra girando sobre la anterior
            u = j * 215; e = j ? sale(f(u, u + 560)) : 1; a = (j % 2 ? 1 : -1) * 46 * (1 - e)
            return [(j % 2 ? 1 : -1) * 300 * (1 - e), 120 * (1 - e), W * mix(1.32, 1, e), H * mix(1.32, 1, e), a, j ? Math.min(1, f(u, u + 120)) : 1, j, 0, 0]
        }
        if (cual === "vuelo") {                  // la cámara vuela hacia delante entre fotos que flotan; la última llena
            u = j * 210; e = f(u, u + 1000); fin = j === 7 ? pasa(f(1470, 2440)) : 0; g = j === 7 ? mix(0.26, 1, fin) : 0.16 * Math.pow(9, e)
            x = [-300, 320, -170, 250, -330, 150, 340, 0][j]; y = [-120, 90, 150, -140, 60, 130, -60, 0][j]
            return j === 7 ? [0, 0, W * g, H * g, 0, f(1300, 1500), 0, mix(26, 0, fin), 0] : [x * g * 1.75, y * g * 1.7, 330 * g * 2.1, 220 * g * 2.1, 0, Math.min(1, e * 7) * (1 - Math.max(0, (e - 0.78) / 0.22)), 20 - j, 12 * g, 0]
        }
        if (cual === "sin fotos") return j < 7 ? [0, 0, W, H, 0, 0, 0, 0, 0] : [0, 0, W * 1.04, H * 1.04, 0, 1 - pasa(f(180, 800)) + pasa(f(1180, 1700)), 1, 0, 0]        // la última toma se funde a negro
        // ---- una detrás de otra, alejándose suave: Zoom, Rampa, Acelera, Frena, Latido, Destello, B/N, Ráfaga, Glitch, Luz suave, Fotos en 3D
        u = entra[j]; c = (j < 7 ? entra[j + 1] : dura) - u; if (t < u) return [0, 0, W, H, 0, 0, j, 0, 0]
        e = f(u, u + c * 1.15); g = cual === "luz suave" || cual === "fotos en 3d" ? mix(1, 1.16, j === 7 ? 0 : e) : mix(1.24, 1, sale(e)); x = cual === "glitch" ? (j % 2 ? 1 : -1) * 46 * Math.exp(-(t - u) / 46) : 0
        return [x, 0, W * g, H * g, 0, cual === "luz suave" || cual === "fotos en 3d" ? (j ? pasa(f(u, u + c * 0.8)) : 1) : 1, j, 0, 0]
    }
    opacity: va ? f(0, 180) * (1 - f(dura - 260, dura)) : 0; visible: _lee || opacity > 0.002
    // dibujada aparte y puesta con las mismas esquinas que la foto
    Item {
        anchors.fill: parent; layer { enabled: n.va; samplerName: "a"; effect: ShaderEffect {
            property var b: a
            property var a
            readonly property real radio: n.radio * n.k
            readonly property real mezcla: 0
            readonly property real hayA: 1
            readonly property real hayB: 1
            readonly property real oscuro: 0
            readonly property real pie: 0
            readonly property vector4d ra: Qt.vector4d(0, 0, 1, 1)
            readonly property vector4d rb: Qt.vector4d(0, 0, 1, 1)
            readonly property color base: "black"
            fragmentShader: "isla_foto.frag.qsb" } }
        Rectangle { anchors.fill: parent; color: "black" }
        Repeater { id: cartas; model: n._lee || n.va ? 8 : 0
            Item {
                id: u; required property int index
                readonly property bool lista: foto.lista
                readonly property var q: n.va ? n.pose(index) : [0, 0, 832, 468, 0, 0, index, 0, 0]
                onListaChanged: Qt.callLater(n._sale)
                width: q[2] * n.k; height: q[3] * n.k; x: parent.width / 2 + q[0] * n.k - width / 2; y: parent.height / 2 + q[1] * n.k - height / 2; rotation: q[4]; opacity: q[5]; z: q[6]; visible: opacity > 0.004 && (n.cual in n.suDura || index === n.turno || index === n.turno - 1)
                Rectangle { visible: u.q[8] > 0.01; anchors { fill: parent; margins: -11 * n.k * u.q[8]; bottomMargin: -30 * n.k * u.q[8] } color: "#F4F4F2"; radius: 5 * n.k; antialiasing: true }
                IslaFoto { id: foto; anchors.fill: parent; fuente: n._f.length ? String(n._f[u.index % n._f.length]) : ""; radio: u.q[7] * n.k; lado: u.index === 7 ? 1100 : 560; viva: false; funde: 0; donde: n.donde }
            } }
    }
}
