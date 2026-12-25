// (22-dic, mejora 2626) MASTERIZAR. (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») Sin LUFS, dB ni frases:
// cuando a un video le toca el sonido, sus barras REALES suben o bajan sobre su propia imagen hasta quedar a su volumen, el altavoz va con
// ellas de donde sonaba a su raya y, al llegar, todo se pone verde. Entre uno y otro, la tabla: cada video con su foto, su sonido y una
// palomita que se traza por cada cosa que ya pasó; de qué es cada columna lo dicen su dibujo y UNA palabra.
// Con todos a su volumen, la tabla se ve un momento y corren los videos (ArmadoPase.qml) hasta el final.
// De `datosArmado`: final, master {antes, ahora, a, b}, pruebas, fotos.
import QtQuick

Item {
    id: ma
    property var pagina: null
    property bool toca: false
    opacity: toca && ocupa ? 1 : 0
    visible: opacity > 0.01
    Behavior on opacity { enabled: !!ma.pagina && ma.pagina.vivo; NumberAnimation { duration: 380; easing.type: Easing.InOutQuad } }
    readonly property bool vivo: !!pagina && pagina.vivo && toca
    readonly property string letra: pagina ? pagina.familia : "Segoe UI"
    readonly property var datos: pagina && pagina.datosArmado ? pagina.datosArmado : ({})
    readonly property color oro: "#E2B04F"
    readonly property color blanco: "#F4F5F5"
    readonly property color verde: "#5CD69A"
    readonly property color ambar: "#F2A541"

    readonly property var videos: datos.final ? datos.final : []
    readonly property bool ocupa: videos.length > 0
    readonly property bool ocupado: curva !== null
    property string luz: ""

    readonly property bool m28: !!datos.con && datos.con.m2828 === true
    readonly property var pruebas: datos.pruebas ? datos.pruebas : ({})
    function numeros(f) { var ms = datos.master || []; for (var i = 0; i < ms.length; i++) if (ms[i].f === f) return ms[i]; return null }
    function pruebaDe(f) { return pruebas[base(f || "")] || ({}) }
    // ---- cómo va cada cosa de cada video («espera», «va», «listo» o «mirar»): a cada uno, primero la imagen y luego el volumen (a
    // veces a varios a la vez); con todos listos, la última mirada de la IA y su plantilla
    readonly property var cosas: [{ "i": "pelicula", "p": qsTr("Imagen") }, { "i": "altavoz", "p": qsTr("Sonido") }, { "i": "ojo", "p": qsTr("Revisado") }, { "i": "lapiz", "p": qsTr("Editable") }]
    readonly property int editables: { var c = 0; for (var i = 0; i < videos.length; i++) if (pruebaDe(videos[i].f).editable) c++; return c }
    readonly property bool todosConNota: { for (var i = 0; i < videos.length; i++) if (!pruebaDe(videos[i].f).nota) return false; return videos.length > 0 }
    readonly property bool creando: datos.crea === true || editables > 0
    function estado(f, k) {
        var p = pruebaDe(f), m = numeros(f)
        if (k === 0) return p.mal ? "mirar" : p.imagen ? "listo" : "espera"
        if (k === 1) return p.audio || (m && m !== curva) ? "listo" : m || (m28 && (p.imagen || p.mal)) ? "va" : "espera"
        if (k === 2) return p.porMirar ? "mirar" : p.ia ? "listo" : p.nota || todosConNota ? "va" : "espera"       // (la nota de sus cuadros y la última mirada de la IA)
        if (p.editable) return "listo"
        if (!creando) return "espera"
        for (var i = 0; i < videos.length; i++) if (!pruebaDe(videos[i].f).editable) return videos[i].f === f ? "va" : "espera"
        return "espera"
    }
    function explica(f, k) {
        var p = pruebaDe(f), m = numeros(f), d = m ? m.ahora - m.antes : 0
        if (k === 0 && p.mal) return String(p.mal).replace(/(\d)\.(\d)/g, "$1,$2")
        if (k === 1 && m) return (Math.abs(d) < 0.15 ? "Ya sonaba en su punto" : d > 0 ? "Sonaba bajito: subió " + dec(d) + " dB" : "Sonaba muy fuerte: bajó " + dec(-d) + " dB") + " · " + dec(m.ahora) + " LUFS"
        if (k === 2 && p.porMirar) return p.porMirar.length + (p.porMirar.length === 1 ? " plano por mirar" : " planos por mirar")
        if (k === 2 && (p.nota || p.ia)) return (p.nota ? "Nota: " + p.nota + " de 100" : "") + (p.ia ? (p.nota ? " · " : "") + "la IA: " + p.ia : "")
        return cosas[k].p
    }

    property var curva: null                 // el video que se masteriza a la vista ({x, antes, ahora, a, b})
    property var _cola: []
    property int _ult: 0
    property var ga: []                      // sus barras (0-1): como salió y como quedó
    property var gb: []
    property real f: 0                       // 0 = como salió · 1 = como quedó
    property real nace: 0
    property real llega: 0                   // ya está a su volumen: todo en verde
    readonly property int nb: 96

    function seg(v, a, b) { return Math.max(0, Math.min(1, (v - a) / (b - a))) }
    function mix(a, b, f) { return a + (b - a) * f }
    function oc(v) { return 1 - Math.pow(1 - v, 3) }
    function mmss(s) { s = Math.max(0, Math.round(s)); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2) }
    function dec(v) { return Number(v).toFixed(1).replace(".", ",").replace("-", "−") }
    function alto(db) { return Math.max(0.012, Math.min(1, (db + 30) / 24)) }      // de -30 a -6 LUFS del momento
    function barras(vs, n) {
        var out = []
        for (var i = 0; i < n; i++) {
            var a = Math.floor(i * vs.length / n), b = Math.max(a + 1, Math.floor((i + 1) * vs.length / n)), s = 0
            for (var k = a; k < b; k++) s += vs[Math.min(k, vs.length - 1)]
            out.push(alto(s / (b - a)))
        }
        return out
    }
    function base(f) { return String(f).replace(/\.\w{3,4}$/, "") }
    // la imagen de cada video: una toma suya, de hacia el primer tercio; en uno acostado, una acostada (de pie, quedaba en medio entre dos
    // franjas oscuras)
    function fotoDe(v) {
        var fs = (datos.fotos || {})[v.e] || [], n = fs.length, L = (datos.lineas || {})[v.e], c = L ? L.clips : [], i, j, u
        for (var pasada = v.vertical ? 1 : 0; pasada < 2; pasada++)
            for (i = 0; i < n; i++) { j = (Math.floor(n * 0.3) + i) % n; if (fs[j] && (pasada === 1 || !c[j] || !/VERTICAL/i.test(c[j].n))) return fs[j] }
        if (v.cuadros && v.cuadros.length) return v.cuadros[0]
        // (23-dic; VISTO: el de dron, sin imagen hasta el final) mientras llega, la miniatura de siempre de una toma suya
        for (i = 0; i < c.length; i++) { u = pagina ? pagina.fotoDe(c[i].n) : ""; if (u) return u }
        return ""
    }

    onDatosChanged: Qt.callLater(_mira)          // (lo que depende de `datos` se entera después)
    onTocaChanged: if (toca) { espera.restart(); Qt.callLater(_mira) } else { espera.stop(); muestra.stop(); curva = null; corre = false }
    // (24-dic) todos a su volumen: la tabla, unos segundos para verla, y el pase hasta que termine
    property bool corre: false
    readonly property bool listos: { for (var i = 0; i < videos.length; i++) if (!numeros(videos[i].f)) return false; return videos.length > 0 }
    onCurvaChanged: if (curva) corre = false
    onListosChanged: if (!listos) corre = false
    Timer { interval: 3200; running: ma.m28 && ma.vivo && ma.pagina.liviano !== true && !ma.corre && ma.listos && ma.curva === null && ma._cola.length === 0 && pase.hay
        onTriggered: ma.corre = true }
    // la primera curva llega un instante antes que su paso, y el nombre del paso (en grande) tapa su primer segundo
    Timer { id: espera; interval: 1500; onTriggered: ma._mira() }
    function _mira() {
        var ms = datos.master || [], i, ya = Date.now()
        if (!ms.length) { _ult = 0; _cola = []; muestra.stop(); curva = null; return }
        for (i = 0; i < ms.length; i++)
            if (ms[i].id > _ult) { _ult = ms[i].id; if (ms[i].b.length) _cola = _cola.concat([{ "c": ms[i], "t": ya }]).slice(-6) }
        if (!toca || !pagina) return
        if (!pagina.vivo) _cola = []
        if (m28 && _cola.length > 1) _cola = _cola.slice(-1)                 // el de ahora: los de antes ya están en su renglón
        if (m28 && curva && _cola.length && f >= 1) { muestra.stop(); return _sigue() }
        if (!curva && _cola.length && !espera.running) _sigue()
        for (i = videos.length - 1; i >= 0 && !curva && !corre; i--) { var u = fotoDe(videos[i]); if (u) { luz = u; break } }
    }
    function _sigue() {
        var ya = Date.now()
        _cola = _cola.filter(function (q) { return ya - q.t < 25000 })       // si la página no se veía, lo viejo no se repite
        if (!_cola.length) { curva = null; return }
        var c = _cola[0].c
        _cola = _cola.slice(1)
        ga = barras(c.a.length ? c.a : c.b, nb); gb = barras(c.b, nb)
        f = 0; nace = 0; llega = 0
        curva = c
        for (var i = 0; i < videos.length; i++) if (videos[i].f === c.f) luz = fotoDe(videos[i])
        muestra.restart()
    }
    SequentialAnimation {
        id: muestra
        NumberAnimation { target: ma; property: "nace"; from: 0; to: 1; duration: 560; easing.type: Easing.OutCubic }
        PauseAnimation { duration: 260 }
        NumberAnimation { target: ma; property: "f"; from: 0; to: 1; duration: 1700; easing.type: Easing.InOutSine }
        NumberAnimation { target: ma; property: "llega"; from: 0; to: 1; duration: 700 }
        PauseAnimation { duration: ma.m28 ? 900 : 1600 }
        ScriptAction { script: ma._sigue() }
    }

    // lo que se va, primero; lo que entra, después (como en ArmadoJuez.qml)
    component Relevo: SequentialAnimation {
        id: relevo
        property bool entra_: true
        PauseAnimation { duration: relevo.entra_ ? 200 : 0 }
        NumberAnimation { duration: relevo.entra_ ? 320 : 190; easing.type: Easing.InOutQuad }
    }

    // ================================================================ LA TABLA
    // una cosa que pasa: su aro, su palomita o, en ámbar, lo que pide mirarse. (También la usa el pase)
    component Cosa: Item {
        id: co
        property string f_: ""
        property int k: 0
        readonly property string e: ma.estado(f_, k)
        Aro { anchors.fill: parent; visible: co.e !== "mirar"; estado: co.e === "mirar" ? "espera" : co.e; f: -1; vivo: ma.vivo && co.visible }
        Rectangle { anchors.fill: parent; radius: width / 2; visible: co.e === "mirar"; color: "#33F2A541"; border.width: Math.max(1.5, width * 0.095); border.color: ma.ambar
            Image { anchors.centerIn: parent; width: Math.round(parent.width * 0.5); height: width; smooth: true; sourceSize: Qt.size(width * 2, height * 2); source: parent.visible ? "image://icono/bandera/F2A541/" + Math.max(8, width) : "" } }
        Pista { texto: ma.explica(co.f_, co.k) }
    }
    Item {
        id: tabla
        anchors.fill: parent
        opacity: ma.curva || ma.corre ? 0 : 1
        visible: opacity > 0.01
        Behavior on opacity { id: bTabla; enabled: ma.vivo; Relevo { entra_: bTabla.targetValue > 0.5 } }
        readonly property int n: Math.min(ma.m28 ? 9 : 5, ma.videos.length)
        readonly property real paso: Math.min(156, 574 / Math.max(1, n))
        readonly property real h: paso - (n > 5 ? 10 : 22)
        readonly property real y0: 72 + (574 - n * paso) / 2
        readonly property real lado: Math.min(54, h * 0.62)
        readonly property real cx: 734                      // dónde empiezan las columnas y cuánto mide cada una
        readonly property real cw: 104
        // de qué es cada columna
        Repeater {
            model: 4
            Item { required property int index; x: tabla.cx + tabla.cw * index; y: tabla.y0 - 72; width: tabla.cw; opacity: index < 3 || ma.creando ? 1 : 0.4
                Image { anchors.horizontalCenter: parent.horizontalCenter; width: 28; height: 28; smooth: true; sourceSize: Qt.size(56, 56); source: "image://icono/" + ma.cosas[parent.index].i + "/C9D2D5/28" }
                Text { anchors.horizontalCenter: parent.horizontalCenter; y: 32; text: ma.cosas[parent.index].p; color: "#8E9A9E"; font.family: ma.letra; font.pixelSize: 16; font.weight: Font.DemiBold } }
        }
        Repeater {
            model: tabla.n
            Item {
                id: reng
                required property int index
                readonly property var v: ma.videos[index] || ({})
                readonly property var m: { var ms = ma.datos.master || []; for (var i = 0; i < ms.length; i++) if (ms[i].f === v.f) return ms[i]; return null }
                property real entra: 0
                Component.onCompleted: if (ma.vivo) entraA.start(); else entra = 1
                SequentialAnimation { id: entraA; PauseAnimation { duration: 90 * reng.index }
                    NumberAnimation { target: reng; property: "entra"; to: 1; duration: 420; easing.type: Easing.OutCubic } }
                y: tabla.y0 + index * tabla.paso + 26 * (1 - entra); width: 1150; height: tabla.h; opacity: entra
                ArmadoMini {
                    readonly property real w: reng.v.vertical ? tabla.h * 0.5625 : Math.min(236, tabla.h * 1.7778)
                    x: (236 - w) / 2; y: (tabla.h - height) / 2; width: w; height: reng.v.vertical ? tabla.h : w * 0.5625; radio: 12; pide: 480; entera: 1; url: ma.fotoDe(reng.v); colorBorde: "#40FFFFFF"
                    Pista { texto: reng.v.x || "" }
                }
                // su sonido, ya a su volumen: las barras y la raya a la que llegan todas
                Item {
                    id: suyo
                    x: 276; width: 420; height: parent.height
                    readonly property var bs: reng.m && reng.m.b.length ? ma.barras(reng.m.b, 52) : []
                    property real crece: 0
                    readonly property bool listo: reng.m !== null && !(ma.curva && ma.curva.f === reng.v.f)
                    onListoChanged: if (listo && crece < 1) { if (ma.vivo) creceA.restart(); else crece = 1 }
                    Component.onCompleted: if (listo) { if (ma.vivo) creceA.restart(); else crece = 1 }
                    NumberAnimation { id: creceA; target: suyo; property: "crece"; from: 0; to: 1; duration: 900 }
                    readonly property real hb: Math.min(92, tabla.h * 0.8)
                    readonly property real y1: (tabla.h + hb) / 2
                    Rectangle { y: suyo.y1 - suyo.hb * ma.alto(-14); width: 420 * ma.oc(suyo.crece); height: 1.5; color: "#38FFFFFF" }
                    // (mientras no le toca, un punto por barra: de ahí crecen)
                    Repeater {
                        model: 52
                        Rectangle {
                            required property int index
                            readonly property real k: suyo.bs.length ? ma.oc(ma.seg(suyo.crece, 0.6 * index / 52, 0.6 * index / 52 + 0.4)) : 0
                            x: index * 8.08; width: 5; radius: 2.5; height: Math.max(5, suyo.hb * (suyo.bs[index] || 0) * k); y: suyo.y1 - height; color: k > 0.02 ? ma.verde : "#FFFFFF"; opacity: k > 0.02 ? 0.9 : 0.2
                        }
                    }
                    // sin su curva: de donde sonaba a su raya
                    Item {
                        visible: !suyo.bs.length && reng.m !== null
                        readonly property real de: ma.alto(reng.m ? reng.m.antes : -14)
                        readonly property real a: ma.alto(reng.m ? reng.m.ahora : -14)
                        Rectangle { x: 420 * ma.oc(suyo.crece) - 7; y: suyo.y1 - suyo.hb * ma.mix(parent.de, parent.a, ma.oc(suyo.crece)) - 7; width: 14; height: 14; radius: 7; color: ma.verde }
                    }
                }
                Repeater { model: 4; Cosa { required property int index; k: index; f_: reng.v.f || ""; width: tabla.lado; height: width; x: tabla.cx + tabla.cw * (index + 0.5) - width / 2; y: (tabla.h - height) / 2 } }
            }
        }
    }

    // ================================================================ EL PASE: cada video, plano a plano, hasta que termine
    ArmadoPase {
        id: pase
        anchors.fill: parent; esc: ma; toca: ma.corre && ma.toca; cosa: laCosa
        opacity: ma.corre ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { id: bPase; enabled: ma.vivo; Relevo { entra_: bPase.targetValue > 0.5 } }
    }
    Component { id: laCosa; Cosa {} }

    // ================================================================ A SU VOLUMEN: las barras, sobre la imagen de su video
    Item {
        id: grande
        anchors.fill: parent
        opacity: ma.curva ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { id: bCurva; enabled: ma.vivo; Relevo { entra_: bCurva.targetValue > 0.5 } }
        // lo último que se enseñó sigue ahí mientras se apaga
        property var c: ({})
        property string foto: ""
        Connections { target: ma; function onCurvaChanged() { if (!ma.curva) return; grande.c = ma.curva; grande.foto = ma.luz; for (var i = 0; i < ma.videos.length; i++) if (ma.videos[i].f === ma.curva.f) grande.foto = ma.fotoDe(ma.videos[i]) } }
        ArmadoCuadro { y: 8; width: 1150; height: 628; radio: 22; vivo: ma.vivo; funde: 420; acerca: 9000; cuanto: 1.05; url: grande.foto; luz: 0.34; gris: 0.25; visible: hay; colorBorde: Qt.rgba(ma.mix(1, 0.36, ma.llega), ma.mix(1, 0.84, ma.llega), ma.mix(1, 0.6, ma.llega), 0.16 + 0.5 * Math.sin(Math.PI * ma.llega)); borde: 1.5 }
        Item {
            id: caja
            x: 128; y: 62; width: 986; height: 520
            readonly property real ancho: width / ma.nb
            readonly property real raya: height * (1 - ma.alto(-14))
            readonly property real va: height * (1 - ma.alto(ma.mix(typeof grande.c.antes === "number" ? grande.c.antes : -14, typeof grande.c.ahora === "number" ? grande.c.ahora : -14, ma.f)))
            Repeater {
                model: ma.nb
                Rectangle {
                    required property int index
                    readonly property real k: ma.oc(ma.seg(ma.f * 1.10, index / ma.nb, index / ma.nb + 0.10))
                    readonly property real n: ma.oc(ma.seg(ma.nace, 0.5 * index / ma.nb, 0.5 * index / ma.nb + 0.5))
                    readonly property real w: ma.seg(ma.llega, 0.5 * index / ma.nb, 0.5 * index / ma.nb + 0.4)
                    readonly property real v: ((ma.ga[index] || 0) * (1 - k) + (ma.gb[index] || 0) * k) * n
                    x: index * caja.ancho + 1.5; width: caja.ancho - 3; radius: 3.5; height: Math.max(3, caja.height * v * (1 + 0.05 * Math.sin(Math.PI * w))); y: caja.height - height
                    // gris como salió, oro mientras se ajusta, verde a su volumen
                    color: Qt.rgba(ma.mix(ma.mix(0.56, 0.886, k), 0.36, w), ma.mix(ma.mix(0.66, 0.69, k), 0.84, w), ma.mix(ma.mix(0.70, 0.31, k), 0.60, w), ma.mix(0.62, 1, k))
                }
            }
            // hasta dónde llegaba antes: una rayita en cada una
            Repeater {
                model: ma.nb
                Rectangle {
                    required property int index
                    x: index * caja.ancho + 1.5; width: caja.ancho - 3; height: 3; radius: 1.5; y: caja.height - Math.max(3, caja.height * (ma.ga[index] || 0)); color: ma.blanco
                    opacity: ma.f > index / ma.nb ? 0.5 * (1 - 0.7 * ma.llega) : 0
                }
            }
            // a donde tiene que llegar, y el altavoz, que baja o sube hasta ella
            Rectangle { x: -44; y: caja.raya - 1; width: (caja.width + 44) * ma.nace; height: 2; color: ma.llega > 0 ? ma.verde : ma.blanco; opacity: 0.9 }
            Rectangle { x: -44; y: caja.va - 1; width: caja.width + 44; height: 2; color: ma.oro; opacity: 0.8 * ma.nace * (1 - ma.llega); visible: opacity > 0.01 }
            Item {
                x: -106; y: caja.va - 36; width: 72; height: 72; opacity: ma.nace; scale: 1 + 0.16 * Math.sin(Math.PI * ma.seg(ma.llega, 0, 0.5))
                Repeater { model: 2
                    Rectangle { required property int index; readonly property real q: ma.seg(ma.llega, 0.18 * index, 0.18 * index + 0.7)
                        anchors.centerIn: parent; width: 72 + 80 * q; height: width; radius: width / 2; color: "transparent"; border.width: 2.5; border.color: ma.verde; opacity: 0.8 * (1 - q); visible: q > 0 && q < 1 } }
                Rectangle { anchors.fill: parent; radius: 36; color: "#F00B1113"; border.width: 4; border.color: ma.llega > 0.1 ? ma.verde : ma.oro }
                Image { anchors.centerIn: parent; width: 36; height: 36; smooth: true; sourceSize: Qt.size(72, 72); source: "image://icono/altavoz/" + (ma.llega > 0.1 ? "5CD69A" : "E2B04F") + "/36" }
                Pista { texto: grande.c.f ? (grande.c.x || "") + ": " + ma.explica(grande.c.f, 1) : "" }
            }
        }
    }
}
