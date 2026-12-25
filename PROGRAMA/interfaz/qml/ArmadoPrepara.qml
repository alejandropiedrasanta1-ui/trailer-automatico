// (22-dic, mejora 2622) DAVINCI SE PREPARA. (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») Sin frases ni
// nombres de archivo: las fotos del evento VUELAN a sus montones y cada uno cuenta las suyas; mientras DaVinci pone la línea (minutos), la
// historia pasa en la pantalla, capítulo a capítulo, sobre la tira de todos ellos (cada uno, tan ancho como dura); y cuando se escuchan las
// tomas, se ve quién habla con sus palabras de subtítulo y cómo suena (en oro, donde alguien habla).
// De `datosArmado`: prepara, oyendo, frases, guion.
import QtQuick

Item {
    id: pr
    property var pagina: null
    property bool toca: false
    readonly property bool vivo: !!pagina && pagina.vivo && toca
    readonly property string letra: pagina ? pagina.familia : "Segoe UI"
    readonly property var datos: pagina && pagina.datosArmado ? pagina.datosArmado : ({})
    readonly property var p: datos.prepara ? datos.prepara : ({})
    readonly property color oro: "#E2B04F"
    readonly property color blanco: "#F4F5F5"

    // (23-dic, mejora 2826) mientras la línea no está puesta: cómo se cuenta ESE video, con las tomas de cada capítulo
    readonly property var guion: datos.con && datos.con.m2826 === true && datos.guion && datos.guion.caps ? datos.guion : null
    readonly property var caps: guion ? guion.caps : []
    readonly property var tonos: ["E2B04F", "9FB7FF", "E58FB5", "8FD3B6", "C9B6F2", "F2A97E"]
    property real gf: 1
    NumberAnimation { id: gfA; target: pr; property: "gf"; from: 0; to: 1; duration: 1400 }
    property string modo: ""                 // "" · carpetas · oye · guion
    readonly property bool ocupa: modo !== ""
    readonly property bool ocupado: carpetasT.running || frase !== null
    property string luz: ""
    readonly property var carpetas: (p.carpetas || []).filter(function (c) { return c.k > 0 }).slice(0, 4)

    property var toma: null                  // la que se escucha ({id, a, x, m, n, de, d, u, onda, voz})
    property var ondaA: []                   // sus barras: de las de antes a las suyas
    property var ondaB: []
    property var vozB: []
    property real f: 1
    property var frase: null
    property int _fraseId: 0
    property string _pool: ""
    property int _tomaId: 0

    function mmss(s) { s = Math.max(0, Math.floor(s)); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2) }
    function mix(a, b, f) { return a + (b - a) * f }
    function seg(v, a, b) { return Math.max(0, Math.min(1, (v - a) / (b - a))) }
    function oc(v) { return 1 - Math.pow(1 - v, 3) }
    function mayus(s) { return s ? s.charAt(0).toUpperCase() + s.slice(1) : "" }

    // (24-dic; VISTO: la historia no salía y seguían los montones) lo que depende de `datos` (guion, carpetas) aún no se entera aquí mismo:
    // con todo en una sola entrega no había otra que lo arreglara
    onDatosChanged: Qt.callLater(_mira)
    onTocaChanged: if (toca) Qt.callLater(_mira); else carpetasT.stop()      // («vivo» se entera después que «toca»)
    function _mira() {
        if (!datos.prepara) { if (modo !== "") { modo = ""; toma = null; frase = null; _frases = []; fraseT.stop(); _fraseId = 0; _pool = ""; _tomaId = 0; ondaB = [] } return }
        var i, fs = datos.frases || []
        if (guion) {
            if (toca && modo !== "guion") {
                modo = "guion"; carpetasT.stop(); fraseT.stop(); frase = null; _frases = []
                if (vivo) gfA.restart(); else gf = 1
            }
            if (paseo < 0) _pasea()
            for (i = 0; i < fs.length; i++) _fraseId = Math.max(_fraseId, fs[i].id)
            return
        }
        // las carpetas, una vez por proyecto (y otra si vuelve a ordenarlas para otro video)
        // (23-dic: ya salieron mientras DaVinci abría; con las mismas cuentas no vuelven a caer)
        var clave = JSON.stringify(carpetas.map(function (c) { return c.n + c.k })) + (datos.lineas ? Object.keys(datos.lineas).length : 0)
        if (toca && carpetas.length && clave !== _pool) {
            _pool = clave
            modo = "carpetas"; carpetasT.restart()
            if (vivo) { entran = 0; despega.van = 0; despega.restart() } else entran = 1
        }
        var o = datos.oyendo
        if (o && o.id && (o.id !== _tomaId || (toma && o !== toma && o.id === toma.id))) {
            if (o.id !== _tomaId || (!ondaB.length && o.onda.length)) {
                if (o.onda.length) { ondaA = ondaB; ondaB = o.onda; vozB = o.voz || []; if (vivo) { f = 0; fA.restart() } else f = 1 }
                else if (o.id !== _tomaId && ondaB.length) { ondaA = ondaB; ondaB = []; vozB = []; if (vivo) { f = 0; fA.restart() } else f = 1 }
            }
            _tomaId = o.id
            toma = o
            if (o.u && !frase) luz = o.u
        }
        for (i = 0; i < fs.length; i++)
            if (fs[i].id > _fraseId) { _fraseId = fs[i].id; if (toca) _frases = _frases.concat([fs[i]]).slice(-4) }
            else if (frase && fs[i].id === frase.id && fs[i].u && !frase.u) frase = fs[i]
        if (_frases.length && !fraseT.running) _sigueFrase()
        if (toca && modo !== "oye" && !carpetasT.running) _aOir()
    }
    // sin saber qué toma suena (ni qué se dijo) no hay nada que enseñar: siguen las carpetas, con la cuenta
    function _aOir() { if ((p.oye || 0) > 0 && (toma !== null || frase !== null)) modo = "oye" }
    Timer { id: carpetasT; interval: 5200; onTriggered: pr._aOir() }
    property var _frases: []
    Timer { id: fraseT; interval: 5600; onTriggered: pr._sigueFrase() }
    function _sigueFrase() {
        if (!_frases.length) { frase = null; return }
        frase = _frases[0]; _frases = _frases.slice(1); fraseT.restart()
    }
    property real entran: 1
    // vuelan cuando las primeras de cada montón ya se pueden ver (un segundo como mucho): caían cartas negras
    Timer { id: despega; interval: 40; repeat: true; property int van: 0; onTriggered: if (++van > 25 || cajas.listas >= Math.min(2 * cajas.n, cajas.todas)) { stop(); entranA.restart() } }
    NumberAnimation { id: entranA; target: pr; property: "entran"; from: 0; to: 1; duration: 2400 }
    NumberAnimation { id: fA; target: pr; property: "f"; from: 0; to: 1; duration: 900 }

    // lo que se va, primero; lo que entra, después (23-dic; como en ArmadoJuez.qml)
    component Relevo: SequentialAnimation {
        id: relevo
        property bool entra: true
        PauseAnimation { duration: relevo.entra ? 200 : 0 }
        NumberAnimation { duration: relevo.entra ? 320 : 190; easing.type: Easing.InOutQuad }
    }

    // ================================================================ LOS MONTONES
    // cada foto sale de arriba, de una en una y para todos los montones a la vez, y cae en el suyo dando la vuelta
    Item {
        id: cajas
        anchors.fill: parent
        opacity: pr.modo === "carpetas" ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { id: bCarpetas; enabled: pr.vivo; Relevo { entra: bCarpetas.targetValue > 0.5 } }
        readonly property int n: Math.max(1, pr.carpetas.length)
        readonly property real cada: Math.min(400, 1150 / n)
        readonly property real an: Math.min(330, cada - 58)
        readonly property real al: an * 0.5625
        readonly property real y0: (650 - al - 190) / 2
        property int listas: 0                // cuántas de sus fotos ya se pueden ver, de cuántas
        readonly property int todas: pr.carpetas.reduce(function (s, c) { return s + Math.min(4, (c.u || []).length) }, 0)
        // el dibujo de cada momento; el que no tenga uno claro lleva su nombre
        function dibujo(m) { m = String(m || "").toUpperCase(); return /MAQUILL|PREPARA/.test(m) ? "pincel" : /IGLESIA|CEREMON|CIVIL/.test(m) ? "iglesia" : /FIESTA/.test(m) ? "fiesta" : /DRON/.test(m) ? "dron" : /SESI/.test(m) ? "corazon" : "" }
        Repeater {
            model: cajas.n
            Item {
                id: caja
                required property int index
                readonly property var d: pr.carpetas[index] || ({})
                readonly property var fotos: d.u || []
                readonly property string dib: cajas.dibujo(d.n)
                x: 575 + (index - (cajas.n - 1) / 2) * cajas.cada - cajas.an / 2; y: cajas.y0
                width: cajas.an; height: cajas.al
                // el hueco donde caen
                Rectangle { anchors.fill: parent; anchors.margins: -4; radius: 16; color: "#0FFFFFFF"; border.width: 1; border.color: "#1FFFFFFF"; visible: caja.fotos.length === 0 }
                Repeater {
                    model: 4
                    ArmadoMini {
                        required property int index
                        readonly property real t: pr.seg(pr.entran, 0.16 * index + 0.05 * caja.index, 0.16 * index + 0.05 * caja.index + 0.34)
                        readonly property real e: t < 1 ? 1 - Math.pow(1 - t, 3) : 1
                        readonly property real giro: [-10, 7, -4, 2.5][index]
                        x: pr.mix(575 - caja.x - width / 2 + [-120, 90, -40, 60][index], [-34, 32, -10, 8][index], e); y: pr.mix(-320, [-14, -4, 10, 26][index], 1 - Math.pow(1 - t, 2))
                        width: cajas.an; height: cajas.al; radio: 14
                        rotation: giro + (index % 2 ? 130 : -130) * (1 - e); scale: 0.62 + 0.38 * e; opacity: Math.min(1, t * 5) * asoma
                        readonly property bool hay: razonA > 0
                        onHayChanged: cajas.listas += hay ? 1 : -1
                        Component.onDestruction: if (hay) cajas.listas--
                        property real asoma: hay ? 1 : 0
                        Behavior on asoma { enabled: pr.vivo; NumberAnimation { duration: 240 } }
                        visible: t > 0.01 && opacity > 0.01
                        url: caja.fotos.length > index ? caja.fotos[index] : ""; pide: 480; entera: 1
                        luz: 0.8 + 0.07 * index; colorBorde: "#4DFFFFFF"
                    }
                }
                // cuántas: su dibujo y su número, que sube con cada una que cae
                Dato {
                    id: cuantas
                    x: (cajas.an - width) / 2; y: cajas.al + 74
                    icono: caja.dib; tam: 76; letra: pr.letra; vivo: false; pista: pr.mayus(String(caja.d.n || "").toLowerCase())
                    texto: { var n = Math.round((caja.d.k || 0) * pr.oc(pr.seg(pr.entran, 0.1 + 0.05 * caja.index, 0.9))); return String(n).replace(/\B(?=(\d{3})+$)/g, ".") }
                }
                Text { visible: caja.dib === ""; anchors.horizontalCenter: cuantas.horizontalCenter; y: cajas.al + 172; text: pr.mayus(String(caja.d.n || "").toLowerCase())
                    color: "#C9D2D5"; font.family: pr.letra; font.pixelSize: 22; font.weight: Font.DemiBold }
            }
        }
        // mientras DaVinci abre o escucha: el aro que avanza
        Aro {
            x: 575 - width / 2; y: 574; width: 60; height: 60; vivo: pr.vivo && cajas.visible; estado: "va"
            readonly property bool escucha: (pr.p.oye || 0) > 0
            icono: escucha ? "oido" : "claqueta"; f: escucha && (pr.p.van || 0) > 0 ? Math.min(1, pr.p.van / pr.p.oye) : -1
            opacity: (escucha && (pr.p.van || 0) < pr.p.oye) || pr.p.abre === 1 ? pr.seg(pr.entran, 0.8, 1) : 0; visible: opacity > 0.01
            Pista { texto: parent.escucha ? "DaVinci escucha tus videos" : "DaVinci se abre" }
        }
    }

    // ================================================================ CÓMO SE CUENTA (2826)
    // (23-dic) mientras DaVinci lo pone (minutos), la página pasea por la historia. (24-dic) En la misma pantalla y sobre la misma tira en
    // las que después se arma la línea: cada capítulo, tan ancho como dura; el que toca se enciende y se ve en grande con sus tomas
    property int paseo: -1
    property int cualT: 0                     // cuál de sus tomas
    function _pasea() {
        for (var i = 1, k = paseo; i <= caps.length; i++) {      // el que sigue y ya tiene su imagen
            k = (k + 1) % caps.length
            if (caps[k] && caps[k].u.length) { if (k <= paseo) vuelta++; paseo = k; cualT = 0; luz = caps[k].u[0]; return }
        }
    }
    property int vuelta: 0
    onGuionChanged: if (!guion || (guion.l || "") !== _deQuien) { _deQuien = guion ? guion.l || "" : ""; paseo = -1; vuelta = 0 }
    property string _deQuien: ""
    Timer { interval: 1500; repeat: true; running: pr.vivo && pr.modo === "guion" && pr.gf >= 1 && pr.caps.length > 0 && !(pr.pagina && pr.pagina.liviano)
        onTriggered: { var c = pr.caps[pr.paseo]; if (c && pr.cualT + 1 < Math.min(3, c.u.length)) pr.cualT++; else pr._pasea() } }
    Item {
        id: cuento
        anchors.fill: parent
        opacity: pr.modo === "guion" ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { id: bCuento; enabled: pr.vivo; Relevo { entra: bCuento.targetValue > 0.5 } }
        readonly property real dur: pr.guion ? Math.max(1, pr.guion.dur) : 1
        readonly property var c: pr.caps[pr.paseo] || null
        ArmadoVisor {
            vivo: pr.vivo; letra: pr.letra; cuadro.funde: 420; cuadro.acerca: 4200
            url: cuento.c ? cuento.c.u[(pr.cualT + 3 * pr.vuelta) % cuento.c.u.length] || cuento.c.u[0] : ""
            parado: !!pr.guion && pr.guion.vertical === true; antes: suya(-1); sigue: suya(1)
            function suya(d) { var u = cuento.c ? cuento.c.u : []; return u.length > 2 ? u[(pr.cualT + 3 * pr.vuelta + d + u.length) % u.length] : "" }
            titulo: cuento.c ? cuento.c.t : ""; tinte: pr.tonos[Math.max(0, pr.paseo) % 6]
            insignia: cuento.c && cuento.c.v ? "microfono" : ""; insigniaDice: "Con su sonido en vivo"
        }
        // la historia entera: cada capítulo con su foto, tan ancho como dura
        Item {
            id: tiraC
            y: 502; width: 1150; height: 116
            // (el más corto también se ve: 14 px como poco, y los demás se reparten lo que queda)
            readonly property var sitios: {
                var n = pr.caps.length, out = [], x = 0, hueco = 5, libre = 1150 - hueco * (n - 1) - 14 * n
                for (var i = 0; i < n; i++) { var w = 14 + libre * Math.max(0, pr.caps[i].seg) / cuento.dur; out.push([x, w]); x += w + hueco }
                return out
            }
            Repeater {
                model: pr.caps.length
                Item {
                    id: cp
                    required property int index
                    readonly property var c: pr.caps[index] || ({ "u": [] })
                    readonly property var s: tiraC.sitios[index] || [0, 0]
                    readonly property bool es: pr.paseo === index
                    readonly property real v: pr.oc(pr.seg(pr.gf, 0.55 * index / Math.max(1, pr.caps.length), 0.55 * index / Math.max(1, pr.caps.length) + 0.45))
                    property real cerca: es ? 1 : 0
                    Behavior on cerca { enabled: pr.vivo; NumberAnimation { duration: 380; easing.type: Easing.InOutCubic } }
                    x: s[0]; width: s[1]; y: 40 * (1 - v) - 8 * cerca; height: 96; opacity: v; z: es ? 2 : 1
                    Repeater {
                        id: suyasC
                        model: Math.max(1, Math.min(cp.c.u.length, Math.round(cp.width / 150)))
                        ArmadoMini { required property int index
                            readonly property real w: (cp.width - 3 * (suyasC.count - 1)) / Math.max(1, suyasC.count)
                            x: index * (w + 3); width: w; height: cp.height; radio: Math.min(11, w / 2.4); pide: 420; url: cp.c.u[index] || ""; luz: 0.44 + 0.56 * cp.cerca
                            borde: 1 + 1.5 * cp.cerca; colorBorde: cp.es ? "#F2FFFFFF" : "#2EFFFFFF"; fondo: Qt.tint("#12181A", "#47" + pr.tonos[cp.index % 6]) }      // (mientras llega su foto, el color de su capítulo)
                    }
                    Rectangle { y: 104 + 8 * cp.cerca; width: parent.width; height: 6; radius: 3; color: "#" + pr.tonos[cp.index % 6]; opacity: 0.45 + 0.55 * cp.cerca }
                    Pista { texto: (cp.c.t || "") + " · " + pr.mmss(cp.c.seg || 0) + " · " + (cp.c.n || 0) + (cp.c.n === 1 ? " toma" : " tomas") }
                }
            }
        }
    }

    // ================================================================ SE ESCUCHAN
    Item {
        id: oye
        anchors.fill: parent
        opacity: pr.modo === "oye" ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { id: bOye; enabled: pr.vivo; Relevo { entra: bOye.targetValue > 0.5 } }
        readonly property bool dice: pr.frase !== null
        readonly property int van: pr.toma ? pr.toma.n : pr.p.van || 0
        // el cuadro es el de quien habla mientras se leen sus palabras
        ArmadoVisor {
            id: pantallaO
            vivo: pr.vivo; letra: pr.letra; cuadro.funde: 420; cuadro.acerca: 14000; cuadro.cuanto: 1.10
            url: oye.dice && pr.frase.u ? pr.frase.u : pr.toma ? pr.toma.u : ""
            Rectangle { width: parent.width - 2; x: 1; height: 180; y: parent.height - height - 1; radius: 17; opacity: oye.dice ? 1 : 0; visible: opacity > 0.01
                Behavior on opacity { enabled: pr.vivo; NumberAnimation { duration: 260 } }
                gradient: Gradient { GradientStop { position: 0; color: "#00040A0C" } GradientStop { position: 1; color: "#D9040A0C" } } }
            // lo que se dijo en ella
            ArmadoFrase { x: 30; y: parent.height - 76; width: parent.width - 60; letra: pr.letra; tam: 36; vivo: pr.vivo; texto: pr.frase ? pr.frase.x : "" }
        }
        // cuántas lleva, y las frases que guarda
        Item {
            x: 24; y: 166; width: 88; height: 150
            Aro { width: 88; height: 88; estado: "va"; grosor: 5; icono: "oido"; f: Math.min(1, oye.van / Math.max(1, pr.p.oye || 1)); vivo: pr.vivo }
            ArmadoNumero { anchors.horizontalCenter: parent.horizontalCenter; y: 100; valor: oye.van; vivo: pr.vivo; dura: 300; font.family: pr.letra; font.pixelSize: 40; font.weight: Font.Bold }
            Pista { texto: "Videos escuchados, de " + (pr.p.oye || 0) }
        }
        Dato { x: 1012; y: 210; visible: (pr.p.claves || 0) > 0; icono: "frase"; valor: pr.p.claves || 0; tam: 44; letra: pr.letra; vivo: pr.vivo; pista: "frases importantes marcadas" }
        // ---- cómo suena esa toma de principio a fin: en oro, donde alguien habla
        Item {
            y: 500; width: 1150; height: 132
            visible: pr.ondaB.length > 0 || pr.ondaA.length > 0
            Repeater {
                model: 96
                Rectangle {
                    required property int index
                    readonly property real e: pr.oc(pr.seg(pr.f, 0.55 * index / 96, 0.55 * index / 96 + 0.45))
                    readonly property real h: (pr.ondaA.length ? pr.ondaA[index] : 0.03) * (1 - e) + (pr.ondaB.length ? pr.ondaB[index] : 0.03) * e
                    readonly property bool habla: e > 0.5 && pr.vozB.length > 0 && pr.vozB[index] === 1
                    x: index * 12; width: 7; height: 5 + 122 * h; y: 66 - height / 2; radius: 3.5
                    color: habla ? pr.oro : "#7D9198"; opacity: habla ? 1 : 0.62
                }
            }
            Pista { texto: pr.vozB.indexOf(1) >= 0 ? "Así suena: en oro, donde alguien habla" : "Así suena: música y ambiente" }
        }
    }
}
