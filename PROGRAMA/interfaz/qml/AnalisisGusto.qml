// (23-dic, mejora 2824) LAS MÁS BONITAS: mientras la IA de las tomas mide cada video, a la izquierda la que acaba de medir, con
// la emoción de las caras de principio a fin (una barra por medida); a la derecha, las tres con mejor nota de belleza, las tres con más
// emoción y todas las medidas, un punto cada una, de la menos a la más bonita. Con cada una que mide cae su punto, la que gana su puesto
// sube y las demás se corren. Cada cuadro es el del segundo que sacó esa nota. Los datos: datos_analisis._Obra (_a_gusto, _gusto).
// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») Sin títulos, puestos ni porcentajes: dos podios, el de la
// estrella y el del corazón (la primera, la más grande), y el punto de la que se mide cae en su sitio entre todas.
import QtQuick
import QtQuick.Effects

Item {
    id: gu
    property var pagina: null
    property var dia: null             // AnalisisDia: cada toma sale de su hora y vuelve a ella
    // {k, n, a: {id, i, foto, luz, emo, e: [0-1], pista}, f: [[[toma, cuadro], …], […]], v: [[toma, nota], …]}
    property var gusto: null
    property bool vivo: false
    property bool quieta: false
    property string familia: "Segoe UI"
    readonly property color oro: "#E2B04F"
    readonly property color rosa: "#E46FA8"
    readonly property bool anima: vivo && !quieta
    readonly property var a: gusto && gusto.a ? gusto.a : null
    readonly property int tomaDe: a ? a.i : -1
    readonly property string luz: a ? a.luz : ""      // (por su archivo: la página la pide desde otro hilo)
    readonly property int cuantas: 3
    readonly property real fw: 640
    readonly property real fh: 360
    readonly property real rx: fw + 44
    readonly property real suelo: 520         // donde se apoyan las barras y los puntos

    // ================================================================ la que acaba de medir
    property real sube: 1
    NumberAnimation { id: subeN; target: gu; property: "sube"; from: 0; to: 1; duration: 900 }
    onAChanged: ponA()
    Component.onCompleted: ponA()
    property int idA: -1
    function ponA() {
        if (!a || a.id === idA) return
        idA = a.id
        if (a.foto) visor.muestra(a.foto, a.i, a.i); else visor.sinFoto(a.i, a.i)
        if (anima) subeN.restart(); else sube = 1
    }
    function oc(g) { return 1 - Math.pow(1 - g, 3) }
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    AnalisisFoto {
        id: visor
        y: 4; z: nace < 1 ? 20 : 0; width: gu.fw; height: gu.fh; radio: 18
        cinta: gu.dia; vivo: gu.anima; acerca: 2600
        Pista { texto: gu.a ? gu.a.pista || "" : "" }
    }
    // la emoción de sus caras, de principio a fin; el corazón late con cuánta hay
    Item {
        id: barras
        x: 56; y: gu.suelo - 122; width: gu.fw - 56; height: 122; visible: gu.a !== null && gu.a.e.length > 1
        Repeater {
            model: gu.a ? gu.a.e.length : 0
            Rectangle {
                required property int index
                readonly property real q: gu.a && gu.a.e[index] ? gu.a.e[index] : 0
                readonly property real paso: barras.width / Math.max(1, gu.a ? gu.a.e.length : 1)
                readonly property real u: index / Math.max(1, gu.a ? gu.a.e.length : 1)
                x: index * paso + (paso - width) / 2; width: Math.min(20, paso * 0.62); height: 3 + 119 * q * gu.oc(gu.seg(gu.sube, 0.55 * u, 0.55 * u + 0.45)); y: 122 - height; radius: Math.min(3, width / 2)
                color: q >= 0.5 ? gu.rosa : "#7D9198"; opacity: q >= 0.5 ? 1 : 0.55
            }
        }
    }
    Image {
        x: 0; y: gu.suelo - 40; width: 38; height: 38; visible: barras.visible; smooth: true; sourceSize: Qt.size(76, 76)
        readonly property bool hay: gu.a !== null && gu.a.emo >= 0.005
        source: "image://icono/corazon_lleno/" + (hay ? "E46FA8" : "5C6A70") + "/23"
        scale: hay ? 0.8 + 0.36 * Math.min(1, gu.a.emo * 1.4) * (0.7 + 0.3 * Math.cos(gu.sube * 12.6)) : 0.72
    }

    // ================================================================ los dos podios
    component Podio: Item {
        id: po
        property var datos: []
        property string dibujo: ""
        property color tono: gu.oro
        x: gu.rx; width: gu.width - gu.rx; height: 152; visible: datos.length > 0
        Image { id: icono; x: 0; anchors.verticalCenter: parent.verticalCenter; width: 36; height: 36; smooth: true; sourceSize: Qt.size(72, 72)
            source: "image://icono/" + po.dibujo + "/" + String(po.tono).slice(1).toUpperCase() + "/22" }
        SequentialAnimation { id: celebra       // cambió el podio
            NumberAnimation { target: icono; property: "scale"; to: 1.4; duration: 120; easing.type: Easing.OutQuad }
            NumberAnimation { target: icono; property: "scale"; to: 1; duration: 420; easing.type: Easing.OutBack; easing.overshoot: 2.4 } }
        // cada toma es siempre la misma pieza: cambia de puesto, no de foto
        ListModel { id: puestos }
        onDatosChanged: acomoda()
        Component.onCompleted: acomoda()
        property string orden: ""
        function acomoda() {
            var i, k, hay = {}, o = datos.map(function (q) { return q[0] }).join()
            for (i = 0; i < datos.length; i++) hay[datos[i][0]] = i
            for (k = puestos.count - 1; k >= 0; k--) {
                var t = puestos.get(k).toma
                if (hay[t] === undefined) { if (puestos.get(k).puesto >= gu.cuantas) puestos.remove(k); else puestos.setProperty(k, "puesto", gu.cuantas) }
                else { puestos.set(k, { puesto: hay[t], url: datos[hay[t]][1] }); delete hay[t] }
            }
            for (var n in hay) puestos.append({ toma: Number(n), puesto: hay[n], url: datos[hay[n]][1] })
            if (orden !== "" && o !== orden && gu.anima) celebra.restart()
            orden = o
        }
        Repeater {
            model: puestos
            Item {
                id: pz
                required property int puesto
                required property string url
                readonly property bool fuera: puesto >= gu.cuantas
                property real sale: 0
                readonly property bool lista: foto.razonA > 0
                onListaChanged: if (lista) sale = 1
                Behavior on sale { enabled: gu.anima; NumberAnimation { duration: 480; easing.type: Easing.OutCubic } }
                // la primera, grande; la segunda y la tercera, a su lado, una sobre otra
                x: puesto === 0 ? 54 : 334; y: (puesto < 2 ? 0 : 80) + (fuera ? 34 : 22 * (1 - sale)); z: fuera ? 0 : 6 - puesto
                width: puesto === 0 ? 270 : 128; height: puesto === 0 ? 152 : 72; opacity: fuera ? 0 : sale; visible: opacity > 0.01
                Behavior on x { enabled: gu.anima && pz.sale > 0; NumberAnimation { duration: 620; easing.type: Easing.InOutCubic } }
                Behavior on y { enabled: gu.anima && pz.sale === 1; NumberAnimation { duration: 620; easing.type: Easing.InOutCubic } }
                Behavior on width { enabled: gu.anima && pz.sale > 0; NumberAnimation { duration: 620; easing.type: Easing.InOutCubic } }
                Behavior on height { enabled: gu.anima && pz.sale > 0; NumberAnimation { duration: 620; easing.type: Easing.InOutCubic } }
                Behavior on opacity { enabled: gu.anima && pz.fuera; NumberAnimation { duration: 380 } }
                RectangularShadow { anchors.fill: parent; radius: 10; blur: 30; spread: 1; color: "#B0000000" }
                AnalisisMini { id: foto; anchors.fill: parent; radio: 11; url: pz.url; entera: 0; borde: pz.puesto === 0 ? 2.4 : 1; colorBorde: pz.puesto === 0 ? po.tono : "#2EFFFFFF" }
            }
        }
    }
    Podio { y: 4; dibujo: "estrella"; datos: gu.gusto ? gu.gusto.f[0].slice(0, gu.cuantas) : [] }
    Podio { y: 184; dibujo: "corazon"; tono: gu.rosa; datos: gu.gusto ? gu.gusto.f[1].slice(0, gu.cuantas) : [] }

    // ================================================================ todas: un punto cada una, de la menos a la más bonita
    Item {
        id: todas
        x: gu.rx + 54; y: gu.suelo - 140; width: gu.width - x - 50; height: 140; visible: v.length > 2
        readonly property var v: gu.gusto && gu.gusto.v ? gu.gusto.v : []
        property var sitio: []         // de cada una: [x, y, su puesto]
        ListModel { id: puntos }       // (solo crece: con un número por modelo se rehacían todos con cada toma)
        onVChanged: acomoda()
        Component.onCompleted: acomoda()
        function acomoda() {
            var i, lo = 99, hi = 0, paso = 10, n = Math.floor(width / paso), pila = [], p = [], alto = 0
            for (i = 0; i < v.length; i++) { lo = Math.min(lo, v[i][1]); hi = Math.max(hi, v[i][1]) }
            lo = Math.floor(lo * 4 - 0.2) / 4; hi = Math.ceil(hi * 4 + 0.2) / 4      // (el borde, de cuarto en cuarto: si no, todas se corren con cada una)
            for (i = 0; i < v.length; i++) {
                var b = Math.max(0, Math.min(n - 1, Math.floor((v[i][1] - lo) / Math.max(0.01, hi - lo) * n)))
                pila[b] = (pila[b] || 0) + 1; alto = Math.max(alto, pila[b])
                p.push([b * paso, pila[b], 0])
            }
            var sube = Math.min(paso, 126 / Math.max(1, alto)), orden = p.map(function (_, k) { return k }).sort(function (a, b) { return v[b][1] - v[a][1] })
            for (i = 0; i < p.length; i++) { p[i][1] = 138 - p[i][1] * sube; p[orden[i]][2] = i }
            sitio = p
            while (puntos.count > v.length) puntos.remove(puntos.count - 1)
            while (puntos.count < v.length) puntos.append({ "k": puntos.count })
        }
        Rectangle { y: 140; width: parent.width; height: 1; color: "#33FFFFFF" }
        Image { x: parent.width + 14; y: 112; width: 30; height: 30; source: "image://icono/estrella/E2B04F/18"; sourceSize: Qt.size(60, 60); smooth: true }
        Repeater {
            model: puntos
            Rectangle {
                id: pt
                required property int k
                readonly property var s: todas.sitio[k] || [0, 0, 99]
                readonly property bool esta: gu.a !== null && todas.v[k] !== undefined && todas.v[k][0] === gu.a.i
                property real cae: 0
                width: 8; height: 8; radius: 4; x: s[0]; y: s[1] - 70 * (1 - cae)
                color: esta || s[2] < gu.cuantas ? gu.oro : "#7D9198"
                opacity: cae * (esta || s[2] < gu.cuantas ? 1 : 0.62); scale: esta ? 1.9 : 1; z: esta ? 2 : 0
                Behavior on x { enabled: gu.anima && pt.cae >= 1; NumberAnimation { duration: 520; easing.type: Easing.InOutCubic } }
                Behavior on scale { enabled: gu.anima; NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
                Component.onCompleted: if (gu.quieta) cae = 1; else caeN.start()
                SequentialAnimation {
                    id: caeN
                    PauseAnimation { duration: todas.v.length - pt.k < 4 ? 120 : 620 * pt.s[0] / Math.max(1, todas.width) }
                    NumberAnimation { target: pt; property: "cae"; to: 1; duration: 460; easing.type: Easing.InCubic }
                }
            }
        }
    }
}