// (23-dic, mejora 2824) LAS MÁS BONITAS: mientras la IA de las tomas mide cada video, a la izquierda la que acaba de medir, con
// su puesto entre todas y la emoción de las caras de principio a fin (una barra por medida); a la derecha, las tres con mejor
// nota de belleza, las tres con más emoción y todas las medidas, un punto cada una, de la menos a la más bonita. Con cada una
// que mide cae su punto, la que gana su puesto sube y las demás se corren. Cada cuadro es el del segundo que sacó esa nota.
// Los datos: datos_analisis._Obra (_a_gusto, _gusto).
import QtQuick
import QtQuick.Effects

Item {
    id: gu
    property var pagina: null
    property var dia: null             // AnalisisDia: cada toma sale de su hora y vuelve a ella
    // {k, n, a: {id, i, nombre, hora, foto, puesto, de, emo, e: [0-1]}, f: [[[toma, cuadro, texto, hora], …], […]], v: [[toma, nota], …]}
    property var gusto: null
    property bool vivo: false
    property bool quieta: false
    property string familia: "Segoe UI"
    readonly property color oro: "#E2B04F"
    readonly property color rosa: "#E46FA8"
    readonly property color gris: "#A4AEB2"
    readonly property color claro: "#C9D2D5"
    readonly property bool anima: vivo && !quieta
    readonly property var a: gusto && gusto.a ? gusto.a : null
    readonly property int tomaDe: a ? a.i : -1
    readonly property string luz: a ? a.foto : ""
    readonly property int cuantas: 3
    readonly property real fw: 562
    readonly property real fh: 316
    readonly property real rx: fw + 44
    readonly property real aire: 12
    readonly property real cw: (width - rx - (cuantas - 1) * aire) / cuantas
    readonly property real ch: cw * 9 / 16
    property real cuenta: gusto ? gusto.k : 0
    Behavior on cuenta { enabled: gu.anima; NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }

    // ================================================================ la que acaba de medir
    property real sube: 1
    NumberAnimation { id: subeN; target: gu; property: "sube"; from: 0; to: 1; duration: 620; easing.type: Easing.OutCubic }
    onAChanged: ponA()
    Component.onCompleted: ponA()
    property int idA: -1
    function ponA() {
        if (!a || a.id === idA) return
        idA = a.id
        if (a.foto) visor.muestra(a.foto, a.i, a.i); else visor.sinFoto(a.i, a.i)
        if (anima) subeN.restart(); else sube = 1
    }
    AnalisisFoto {
        id: visor
        y: 8; z: nace < 1 ? 20 : 0; width: gu.fw; height: gu.fh; radio: 16
        cinta: gu.dia; vivo: gu.anima; velo: 0.38; acerca: 2600
        Text { id: horaA; z: 4; x: 20; anchors.verticalCenter: parent.bottom; anchors.verticalCenterOffset: -38; text: gu.a ? gu.a.hora : ""; color: "#F4F5F5"
            font.family: gu.familia; font.pixelSize: /^\d/.test(text) ? 36 : 25; font.weight: Font.Bold; font.features: { "tnum": 1 } }
        Text { z: 4; anchors.left: horaA.right; anchors.leftMargin: 14; anchors.verticalCenter: horaA.verticalCenter; text: gu.a ? gu.a.nombre : ""
            color: gu.claro; font.family: gu.familia; font.pixelSize: 15 }
        Text { id: puestoA; z: 4; anchors.right: detras.left; anchors.rightMargin: 9; anchors.verticalCenter: horaA.verticalCenter; text: gu.a ? gu.a.puesto + ".ª" : ""; color: gu.oro
            font.family: gu.familia; font.pixelSize: 38; font.weight: Font.Bold; font.features: { "tnum": 1 } }
        Column { id: detras; z: 4; anchors.right: parent.right; anchors.rightMargin: 20; anchors.verticalCenter: horaA.verticalCenter
            Text { text: "más bonita"; color: "#F4F5F5"; font.family: gu.familia; font.pixelSize: 14; font.weight: Font.DemiBold }
            Text { text: gu.a ? "de " + gu.a.de : ""; color: gu.claro; font.family: gu.familia; font.pixelSize: 14; font.features: { "tnum": 1 } } }
    }
    // la emoción de sus caras, de principio a fin
    Item {
        y: 346; width: gu.fw; height: 132; visible: gu.a !== null && gu.a.e.length > 1
        Repeater {
            model: gu.a ? gu.a.e.length : 0
            Rectangle {
                required property int index
                readonly property real q: gu.a && gu.a.e[index] ? gu.a.e[index] : 0
                readonly property real paso: gu.fw / Math.max(1, gu.a ? gu.a.e.length : 1)
                x: index * paso + (paso - width) / 2; width: Math.min(18, paso * 0.62); height: 3 + 87 * q * gu.sube; y: 92 - height; radius: Math.min(3, width / 2)
                color: q >= 0.5 ? gu.rosa : "#7D9198"; opacity: q >= 0.5 ? 1 : 0.55
            }
        }
        Text { y: 104; text: !gu.a ? "" : gu.a.emo < 0.005 ? "sin emoción en las caras" : "emoción en las caras: " + Math.round(100 * gu.a.emo) + " % de la toma"; color: "#F4F5F5"; font.family: gu.familia; font.pixelSize: 17; font.weight: Font.DemiBold; font.features: { "tnum": 1 } }
    }

    // ================================================================ las que van ganando
    Text { id: van; x: gu.rx; y: -4; text: Math.round(gu.cuenta); color: "#F4F5F5"; font.family: gu.familia; font.pixelSize: 40; font.weight: Font.Bold; font.features: { "tnum": 1 } }
    Text { anchors.left: van.right; anchors.leftMargin: 10; anchors.baseline: van.baseline; text: gu.gusto ? "de " + gu.gusto.n + " tomas medidas" : ""
        color: gu.gris; font.family: gu.familia; font.pixelSize: 16; font.features: { "tnum": 1 } }

    component Fila: Item {
        id: fi
        property var datos: []
        property string titulo: ""
        property string mide: ""
        property color tono: gu.oro
        x: gu.rx; width: gu.width - gu.rx; height: gu.ch + 30; visible: datos.length > 0
        Text { id: rotulo; text: fi.titulo; color: "#F4F5F5"; font.family: gu.familia; font.pixelSize: 20; font.weight: Font.DemiBold }
        Text { anchors.left: rotulo.right; anchors.leftMargin: 10; anchors.baseline: rotulo.baseline; text: fi.mide; color: gu.gris; font.family: gu.familia; font.pixelSize: 14 }
        // cada toma es siempre la misma pieza: cambia de puesto, no de foto
        ListModel { id: puestos }
        onDatosChanged: acomoda()
        Component.onCompleted: acomoda()
        function acomoda() {
            var i, k, hay = {}
            for (i = 0; i < datos.length; i++) hay[datos[i][0]] = i
            for (k = puestos.count - 1; k >= 0; k--) {
                var t = puestos.get(k).toma
                if (hay[t] === undefined) { if (puestos.get(k).puesto >= gu.cuantas) puestos.remove(k); else puestos.setProperty(k, "puesto", gu.cuantas) }
                else { puestos.set(k, { puesto: hay[t], nota: datos[hay[t]][2], hora: datos[hay[t]][3], url: datos[hay[t]][1] }); delete hay[t] }
            }
            for (var n in hay) puestos.append({ toma: Number(n), puesto: hay[n], url: datos[hay[n]][1], nota: datos[hay[n]][2], hora: datos[hay[n]][3] })
        }
        Repeater {
            model: puestos
            Item {
                id: pz
                required property int puesto
                required property string url
                required property string nota
                required property string hora
                readonly property bool fuera: puesto >= gu.cuantas
                property real sale: 0
                readonly property bool lista: foto.razonA > 0
                onListaChanged: if (lista) sale = 1
                Behavior on sale { enabled: gu.anima; NumberAnimation { duration: 480; easing.type: Easing.OutCubic } }
                x: Math.min(gu.cuantas - 1, puesto) * (gu.cw + gu.aire) + (fuera ? 40 : 0); y: 31 + (fuera ? 26 : 22 * (1 - sale)); z: fuera ? 0 : 6 - puesto
                width: gu.cw; height: gu.ch; opacity: fuera ? 0 : sale; visible: opacity > 0.01
                Behavior on x { enabled: gu.anima && pz.sale > 0; NumberAnimation { duration: 620; easing.type: Easing.InOutCubic } }
                Behavior on opacity { enabled: gu.anima && pz.fuera; NumberAnimation { duration: 380 } }
                RectangularShadow { anchors.fill: parent; radius: 10; blur: 30; spread: 1; color: "#B0000000" }
                ArmadoMini { id: foto; anchors.fill: parent; radio: 11; url: pz.url; pide: 360; borde: pz.puesto === 0 ? 2 : 1; colorBorde: pz.puesto === 0 ? fi.tono : "#2EFFFFFF" }
                Rectangle { x: 2; width: parent.width - 4; height: 50; y: parent.height - height - 2; bottomLeftRadius: 9; bottomRightRadius: 9; gradient: Gradient {
                    GradientStop { position: 0; color: "#00060B0D" } GradientStop { position: 1; color: "#E6060B0D" } } }
                Text { x: 13; y: parent.height - 33; text: pz.nota; color: pz.puesto === 0 ? fi.tono : "#F4F5F5"; font.family: gu.familia; font.pixelSize: 21; font.weight: Font.Bold; font.features: { "tnum": 1 } }
                Text { anchors.right: parent.right; anchors.rightMargin: 12; y: parent.height - 27; text: pz.hora; color: gu.claro; font.family: gu.familia; font.pixelSize: 13; font.features: { "tnum": 1 } }
            }
        }
    }
    Fila { y: 50; titulo: "Las más bonitas"; datos: gu.gusto ? gu.gusto.f[0].slice(0, gu.cuantas) : [] }
    Fila { y: 50 + gu.ch + 49; titulo: "Las de más emoción"; mide: "cuánto de la toma, en las caras"; tono: gu.rosa; datos: gu.gusto ? gu.gusto.f[1].slice(0, gu.cuantas) : [] }

    // ================================================================ todas: un punto cada una, de la menos a la más bonita
    Item {
        id: todas
        x: gu.rx; y: 346; width: gu.width - gu.rx; height: 132; visible: v.length > 2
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
            var sube = Math.min(paso, 88 / Math.max(1, alto)), orden = p.map(function (_, k) { return k }).sort(function (a, b) { return v[b][1] - v[a][1] })
            for (i = 0; i < p.length; i++) { p[i][1] = 92 - p[i][1] * sube; p[orden[i]][2] = i }
            sitio = p
            while (puntos.count > v.length) puntos.remove(puntos.count - 1)
            while (puntos.count < v.length) puntos.append({ "k": puntos.count })
        }
        Rectangle { y: 94; width: parent.width; height: 1; color: "#33FFFFFF" }
        Repeater {
            model: puntos
            Rectangle {
                id: pt
                required property int k
                readonly property var s: todas.sitio[k] || [0, 0, 99]
                readonly property bool esta: gu.a !== null && todas.v[k] !== undefined && todas.v[k][0] === gu.a.i
                property real cae: 0
                width: 8; height: 8; radius: 4; x: s[0]; y: s[1] - 46 * (1 - cae)
                color: esta || s[2] < gu.cuantas ? gu.oro : "#7D9198"
                opacity: cae * (esta || s[2] < gu.cuantas ? 1 : 0.62); scale: esta ? 1.7 : 1; z: esta ? 2 : 0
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
        Text { y: 104; text: "cada punto, una toma"; color: gu.gris; font.family: gu.familia; font.pixelSize: 15 }
        Text { y: 104; anchors.right: parent.right; text: "las más bonitas"; color: gu.oro; font.family: gu.familia; font.pixelSize: 15; font.weight: Font.DemiBold }
    }
}
