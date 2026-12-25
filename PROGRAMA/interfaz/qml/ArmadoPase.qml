// (24-dic; VISTO en la boda 62: la tabla de Masterizar, quieta los dos últimos minutos del armado) EL PASE: con todos los videos ya a su
// volumen, corren uno tras otro, plano a plano, mientras a cada uno se le va poniendo lo que le falta: la última mirada de la IA y quedar
// editable en DaVinci. (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») Sin títulos: la pantalla, grande, con
// su capítulo; a la derecha, cada video con su foto y sus palomitas; abajo, su película. El plano que la IA pide mirar se enseña en cuanto
// lo dice, en ámbar, con el dibujo de su motivo y su minuto: eso sí se dice.
// Va dentro de ArmadoMaster.qml. De `datosArmado`: final, pruebas {imagen, mal, audio, nota, ia, porMirar, editable}, lineas, fotos.
// Los planos son los de su línea (el archivo del video aún no se abre: el programa todavía lo mueve).
// Fluidez: solo se mueven la raya de por dónde va y el cuadro que se acerca; la luz de fondo cambia con cada video.
import QtQuick

Item {
    id: pa
    property var esc: null                     // la escena de Masterizar: sus videos, su letra, sus colores
    property Component cosa: null              // …y su palomita (ArmadoMaster.Cosa)
    property bool toca: false
    readonly property bool vivo: toca && !!esc && esc.vivo
    readonly property string letra: esc ? esc.letra : "Segoe UI"
    readonly property var datos: esc ? esc.datos : ({})
    readonly property var videos: esc ? esc.videos : []
    readonly property var pruebas: datos.pruebas ? datos.pruebas : ({})
    readonly property int n: Math.min(9, videos.length)

    property int cual: 0                      // el video que corre
    property int vuelta: 0                    // cada vuelta enseña otros planos
    property var tomas: []                    // los suyos: [{i, s, u, c, k, av}]
    property int va: -1
    property real p: 0                        // lo que lleva ese plano (0-1)
    property real nace: 1                     // la película de abajo, al cambiar de video
    readonly property real sale: va >= tomas.length - 1 || _avisos.length ? 1 - seg(p, 0.9, 1) : 1      // …y al acabar el suyo
    readonly property var v: videos[cual] || ({})
    readonly property var toma: va >= 0 && va < tomas.length ? tomas[va] : null
    property var vista: null                  // la que ya se ve: el marco y lo que se dice cambian CON la imagen, no antes
    onPChanged: if (p > 0.2 && vista !== toma) vista = toma            // (si su imagen no abre, tampoco se quedan los de la anterior)
    readonly property bool avisa: !!vista && vista.av !== ""
    readonly property real lleva: tomas.length ? (Math.max(0, va) + p) / tomas.length : 0
    readonly property var tonos: ["E2B04F", "9FB7FF", "E58FB5", "8FD3B6", "C9B6F2", "F2A97E"]
    property var _dichos: ({})                // los planos por mirar que ya se enseñaron
    property var _avisos: []

    function seg(x, a, b) { return Math.max(0, Math.min(1, (x - a) / (b - a))) }
    function oc(x) { return 1 - Math.pow(1 - x, 3) }

    // ---------------------------------------------------------------- qué planos
    // el video en partes iguales y, de cada una, el plano que hay ahí; los que la IA pide mirar entran en lugar del de su parte
    function _elige(k, avisos) {
        var x = videos[k], L = x && datos.lineas ? datos.lineas[x.e] : null, fs = x && datos.fotos ? datos.fotos[x.e] || [] : []
        var vs = L && L.vista ? L.vista : [], out = [], ya = {}, j, m, i
        if (!vs.length) return out
        var cuantas = Math.min(12, vs.length), donde = [0.5, 0.2, 0.8][vuelta % 3]
        function mete(q, s, av) {
            i = q[2]
            var c = L.clips[i], u = c ? fs[i] || (esc.pagina ? esc.pagina.fotoDe(c.n) : "") : ""
            if (!u || (ya[i] && !av)) return
            ya[i] = true
            var cap = ""
            for (m = 0; m < (L.caps || []).length; m++) if (L.caps[m].k === c.c && !c.i) cap = String(L.caps[m].t)      // (la intro ya trae su título)
            out.push({ "i": i, "s": s, "u": u, "c": cap, "k": c.c, "av": av || "" })
        }
        for (j = 0; j < cuantas; j++) {
            var s = vs.length <= 12 ? vs[j][0] : (j + donde) * L.dur / cuantas
            for (m = 0; m < vs.length - 1; m++) if (s < vs[m][1]) break
            mete(vs[m], Math.max(vs[m][0], vs.length <= 12 ? vs[m][0] : Math.min(s, vs[m][1])), "")
        }
        for (j = 0; j < (avisos || []).length; j++) {
            var a = avisos[j]
            for (m = 0; m < vs.length - 1; m++) if (a[0] < vs[m][1]) break
            out = out.filter(function (o) { return o.i !== vs[m][2] })
            var cerca = 0
            for (i = 1; i < out.length; i++) if (Math.abs(out[i].s - a[0]) < Math.abs(out[cerca].s - a[0])) cerca = i
            if (out.length >= 12) out.splice(cerca, 1)
            mete(vs[m], a[0], String(a[1] || "por mirar"))
        }
        out.sort(function (a, b) { return a.s - b.s })
        return out
    }
    readonly property bool hay: { for (var k = 0; k < n; k++) if (_elige(k, null).length > 1) return true; return false }

    // ---------------------------------------------------------------- corre
    onTocaChanged: {
        if (!toca) { pasoA.stop(); naceA.stop(); return }
        vuelta = 0; _avisos = []; _mira()
        if (_avisos.length) _sigue(); else _empieza(0, null, 0)
    }
    function _empieza(k, avisos, saltados) {
        if (!toca || saltados > n) return
        var ts = _elige(k, avisos)
        if (ts.length < 2 && !(avisos && ts.length)) return _empieza((k + 1) % n, null, saltados + 1)
        pasoA.stop()
        cual = k; tomas = ts; va = -1
        nace = 0; naceA.restart()
        var de = 0
        if (avisos) for (var i = ts.length - 1; i >= 0; i--) if (ts[i].av) de = i
        _pon(de)
        esc.luz = ts[Math.min(ts.length - 1, de + (avisos ? 0 : 2))].u
    }
    function _pon(k) {
        va = k; p = 0
        var o = tomas[k]
        if (pantallaP.url === o.u) vista = o; else pantallaP.url = o.u
        pasoA.duration = o.av ? 4600 : tomas.length < 5 ? 3200 : 2300
        pasoA.restart()
    }
    function _sigue() {
        if (_avisos.length) { var a = _avisos[0]; _avisos = _avisos.slice(1); return _empieza(a.k, a.xs, 0) }
        if (va + 1 < tomas.length) return _pon(va + 1)
        if (cual + 1 >= n) vuelta++
        _empieza((cual + 1) % n, null, 0)
    }
    NumberAnimation { id: pasoA; target: pa; property: "p"; from: 0; to: 1; paused: running && !pa.vivo; onFinished: pa._sigue() }
    NumberAnimation { id: naceA; target: pa; property: "nace"; from: 0; to: 1; duration: 760 }

    // lo que la IA pide mirar, en cuanto lo dice: después de su plano, se va a ese
    onPruebasChanged: if (toca) _mira()
    function _mira() {
        var d = null
        for (var k = 0; k < n; k++) {
            var f = videos[k].f, xs = esc.pruebaDe(f).porMirar
            if (!xs || !xs.length || _dichos[f]) continue
            d = d || Object.assign({}, _dichos); d[f] = true
            _avisos = _avisos.concat([{ "k": k, "xs": xs.slice(0, 3) }])
        }
        if (d) _dichos = d
    }

    // ================================================================ LA PANTALLA
    ArmadoVisor {
        id: pantallaP
        width: 844; vivo: pa.vivo; letra: pa.letra; parado: !!pa.v.vertical
        cuadro.funde: 460; cuadro.acerca: 5200; cuadro.cuanto: 1.075
        onEntro: pa.vista = pa.toma
        antes: pa.tomas[pa.va - 1] ? pa.tomas[pa.va - 1].u : ""; sigue: pa.tomas[pa.va + 1] ? pa.tomas[pa.va + 1].u : ""
        marco: pa.avisa ? "#F2A541" : "#38FFFFFF"; grueso: pa.avisa ? 3.5 : 1
        titulo: !pa.vista ? "" : pa.avisa ? qsTr("Míralo en DaVinci") : pa.vista.c; tinte: pa.avisa ? "F2A541" : pa.vista ? pa.tonos[((pa.vista.k % 6) + 6) % 6] : "E2B04F"
        ArmadoSello { x: parent.width - width - 18; y: 18; tam: 46; chapa: true; tono: "#F2A541"; f: pa.avisa ? 1 : 0; motivo: pa.avisa ? pa.vista.av : ""; letra: pa.letra }
        Rectangle { x: 18; y: 18; height: 46; radius: 14; width: horaP.implicitWidth + 30; color: "#D9080B0C"; border.width: 1.5; border.color: "#F2A541"; visible: pa.avisa
            Text { id: horaP; anchors.centerIn: parent; color: "#F4F5F5"; font.family: pa.letra; font.pixelSize: 28; font.weight: Font.Bold; font.features: ({ "tnum": 1 }); text: pa.avisa && pa.esc ? pa.esc.mmss(pa.vista.s) : "" } }
    }

    // ================================================================ LO QUE LLEVA CADA VIDEO: su foto y sus palomitas
    Item {
        id: lista
        x: 872; width: 278; height: 475
        readonly property real alto: Math.min(92, 436 / Math.max(1, pa.n))
        readonly property real y0: 40 + (436 - alto * pa.n) / 2
        readonly property real c0: 100              // dónde empiezan las columnas y cuánto mide cada una
        readonly property real cw: 44
        Repeater {
            model: 4
            Image { required property int index; x: lista.c0 + lista.cw * (index + 0.5) - 12; y: lista.y0 - 36; width: 24; height: 24; smooth: true; sourceSize: Qt.size(48, 48)
                source: pa.esc ? "image://icono/" + pa.esc.cosas[index].i + "/C9D2D5/24" : "" }
        }
        // el que corre ahora
        Rectangle {
            y: lista.y0 + pa.cual * lista.alto + 1; width: 278; height: lista.alto - 4; radius: 14; color: "#1AFFFFFF"
            Behavior on y { enabled: pa.vivo; NumberAnimation { duration: 460; easing.type: Easing.OutCubic } }
        }
        Repeater {
            model: pa.n
            Item {
                id: fila
                required property int index
                readonly property var x_: pa.videos[index] || ({})
                readonly property real h: Math.min(48, lista.alto - 14)
                y: lista.y0 + index * lista.alto + 1; width: 278; height: lista.alto - 4
                ArmadoMini { readonly property real w: fila.x_.vertical ? (fila.h + 6) * 0.5625 : fila.h * 1.7778; x: 8 + (85 - w) / 2; y: (parent.height - height) / 2; width: w; height: fila.x_.vertical ? fila.h + 6 : fila.h; radio: 8; pide: 200; entera: 1
                    url: pa.esc ? pa.esc.fotoDe(fila.x_) : ""; luz: fila.index === pa.cual ? 1 : 0.72; colorBorde: "#40FFFFFF"
                    Pista { texto: fila.x_.x || "" } }
                Repeater {
                    model: 4
                    Loader { required property int index; readonly property int columna: index; x: lista.c0 + lista.cw * (index + 0.5) - 15; y: (fila.height - 30) / 2; width: 30; height: 30; sourceComponent: pa.cosa
                        onLoaded: { item.k = columna; item.f_ = Qt.binding(function () { return fila.x_.f || "" }) } }
                }
            }
        }
    }

    // ================================================================ LA PELÍCULA, CON SU SONIDO YA A SU VOLUMEN
    Item {
        id: peli
        y: 504; width: 1150; height: 134
        readonly property var l: pa.datos.lineas ? pa.datos.lineas[pa.v.e] || null : null
        Repeater {
            model: 12
            ArmadoMini {
                id: mi
                required property int index
                readonly property var o: index < pa.tomas.length ? pa.tomas[index] : null
                readonly property real cada: 1150 / Math.max(1, pa.tomas.length)
                readonly property real f: pa.oc(pa.seg(pa.nace, 0.18 + 0.4 * index / 12, 0.58 + 0.4 * index / 12))
                readonly property bool es: index === pa.va
                x: index * cada + 2; y: 6 + 12 * (1 - f); width: cada - 4; height: 68; radio: 9; pide: 240
                url: o ? o.u : ""; visible: o !== null && url !== "" && opacity > 0.01; opacity: f * pa.sale
                luz: es ? 1 : index < pa.va ? 0.8 : 0.34
                Behavior on luz { enabled: pa.vivo; NumberAnimation { duration: 320 } }
                borde: es ? 2.5 : 1; colorBorde: o && o.av ? "#F2A541" : es ? "#FFFFFFFF" : "#26FFFFFF"
            }
        }
        Image { y: 84; width: 1150; height: 48; source: peli.l && peli.l.onda ? peli.l.onda.gris : ""; opacity: 0.5 * pa.seg(pa.nace, 0.2, 0.8) * pa.sale; sourceSize: Qt.size(1150, 48); asynchronous: true }
        Item { y: 84; width: 1150 * pa.lleva; height: 48; clip: true; opacity: pa.seg(pa.nace, 0.2, 0.8) * pa.sale
            Image { width: 1150; height: 48; source: peli.l && peli.l.onda ? peli.l.onda.oro : ""; sourceSize: Qt.size(1150, 48); asynchronous: true } }
        Rectangle { x: 1150 * pa.lleva - 1; y: 0; width: 2; height: 134; color: "#F4F5F5"; opacity: pa.seg(pa.nace, 0.5, 1) * pa.sale
            Rectangle { x: -5; y: -5; width: 12; height: 12; radius: 6; color: "#E2B04F" } }
    }
}
