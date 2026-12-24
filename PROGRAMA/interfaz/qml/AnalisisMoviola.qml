// (22-dic, mejora 2610) LA MOVIOLA: cada toma recién medida entra como una tira de película con tres de sus cuadros; la
// cabeza la recorre y va descubriendo lo MEDIDO cada medio segundo (nitidez, pulso, luz y sonido) con sus números; los
// trozos que el armado no usaría se ponen rojos, se desprenden con su motivo, lo bueno se junta y, cuando llega la
// siguiente, la tira vuela a su hora del día. La película y las trazas las dibuja datos_analisis._Obra (dos imágenes): aquí
// solo se mueven. Dos tiras que se turnan: una se va mientras la otra entra.
import QtQuick
import QtQuick.Effects

Item {
    id: mov
    property var pagina: null
    property var tomas: []             // las últimas que mandó Python, con `id` que crece
    property var dia: null             // la pieza AnalisisDia: ahí aterriza
    property bool vivo: false
    property bool quieta: false        // «menos movimiento»: cada toma, ya cortada y sin viaje
    property string familia: "Segoe UI"
    property var cola: []
    property int visto: 0
    property bool turnoA: false
    readonly property var q: (turnoA ? tiraA : tiraB).q       // la que está en pantalla
    readonly property string luz: q ? q.luz || "" : ""
    readonly property int tomaDe: q ? q.i : -1
    readonly property real tira: 1000  // ancho de la película (datos_analisis._Obra.ANCHO, ALTO, PISTAS)
    readonly property real alto: 236
    readonly property real altoTraza: 208
    readonly property var pistas: [["NITIDEZ", 0, 52], ["PULSO", 64, 46], ["LUZ", 122, 22], ["SONIDO", 156, 52]]
    readonly property real x0: (width - tira) / 2
    readonly property real yPelicula: 42
    readonly property real yTraza: yPelicula + alto + 16
    readonly property color oro: "#E2B04F"
    readonly property color claro: "#C9D2D5"
    readonly property color gris: "#A4AEB2"
    readonly property color rojo: "#E0523F"
    readonly property string letras: "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function mix(a, b, g) { return a + (b - a) * g }
    function oc(g) { return 1 - Math.pow(1 - g, 3) }
    function io(g) { return g < 0.5 ? 4 * g * g * g : 1 - Math.pow(-2 * g + 2, 3) / 2 }
    function lee(s, u) { return s && s.length ? Math.max(0, letras.indexOf(s.charAt(Math.min(s.length - 1, Math.floor(u * s.length))))) / 61 : -1 }
    function reloj(s) { var m = Math.floor(s / 60), x = Math.floor(s % 60); return m + ":" + (x < 10 ? "0" : "") + x }
    function tiempo(s) { s = Math.round(s); return s < 60 ? s + " s" : reloj(s) }

    onTomasChanged: recoge()
    // (la primera se pone con la escena aún escondida, mientras la cinta baja: su lectura corre al salir)
    onVivoChanged: if (vivo) { var va = turnoA ? tiraA : tiraB; if (va.sinLeer) va.lee(); sigue() }
    Component.onCompleted: recoge()
    function recoge() {
        for (var i = 0; i < tomas.length; i++)
            if (tomas[i].id > visto) { visto = tomas[i].id; cola.push(tomas[i]) }
        while (cola.length > 2) cola.shift()          // si se atrasa, va a las más nuevas
        sigue()
    }
    // la siguiente, cuando la de ahora ya se leyó y se cortó: la de ahora vuela a su hora y la nueva entra
    function sigue() {
        var va = turnoA ? tiraA : tiraB
        if (!cola.length || (vivo && !quieta && va.leyendo)) return
        va.irse()
        turnoA = !turnoA
        ;(turnoA ? tiraA : tiraB).poner(cola.shift())
    }

    // ---- qué es cada traza
    Repeater {
        model: mov.pistas
        Text {
            required property var modelData
            x: 0; width: mov.x0 - 10; horizontalAlignment: Text.AlignRight
            y: mov.yTraza + modelData[1] + (modelData[2] - height) / 2
            text: modelData[0]; color: mov.gris; font.family: mov.familia; font.pixelSize: 11; font.letterSpacing: 1.4
        }
    }

    component Tira: Item {
        id: tr
        property var q: null
        property bool leyendo: false
        property real f: 0             // entra · la cabeza la recorre · se corta y se junta
        property real g: 0             // vuela a su hora
        property real pega: 0          // el destello de cada corte al juntarse lo bueno
        readonly property real entra: mov.quieta ? 1 : mov.seg(f, 0, 0.19)
        readonly property real cabeza: mov.quieta ? 1 : mov.seg(f, 0.15, 0.70)
        readonly property bool nada: q !== null && q.bueno < 0.25      // no sirve entera (quieta se queda, en rojo)
        readonly property real cae: mov.quieta ? (nada ? 0 : 1) : mov.seg(f, 0.72, 1)
        readonly property real cierra: mov.quieta ? (nada ? 0 : 1) : mov.io(mov.seg(f, 0.79, 1))
        readonly property var trozos: q ? q.trozos : []
        readonly property var malos: q ? q.trozos.filter(function (p) { return p.malo }) : []
        readonly property bool cortada: cae > 0 && malos.length > 0
        property bool turno: false     // quieta no hay viaje: solo se ve la de ahora
        anchors.fill: parent
        visible: q !== null && (mov.quieta ? turno : g < 1)
        function poner(n) {
            var p = [], a = 0, m = n.malos || [], k, fuera = 0, resto = Math.max(0.0005, 0.35 / Math.max(1, n.dur))
            for (k = 0; k < m.length; k++) {           // los trozos: bueno, malo, bueno… (un resto de 0,35 s no es un trozo)
                if (m[k][0] > a + resto) { p.push({ a: a, b: m[k][0], malo: false, que: "", s: "" }); a = m[k][0] }
                p.push({ a: a, b: m[k][1], malo: true, que: m[k][2], s: m[k][3] })
                a = m[k][1]
            }
            if (a < 1 - resto || !p.length) p.push({ a: a, b: 1, malo: false, que: "", s: "" }); else p[p.length - 1].b = 1
            for (k = 0; k < p.length; k++) {           // cuánto se corre cada trozo bueno al quitar los malos
                p[k].corre = fuera; p[k].n = k
                if (p[k].malo) fuera += p[k].b - p[k].a
            }
            n.trozos = p; n.quitado = fuera
            vuelo.stop(); lectura.stop()
            q = n; g = 0
            if (mov.vivo && !mov.quieta) lee(); else { f = 1; leyendo = false; sinLeer = !mov.quieta }
        }
        property bool sinLeer: false
        function lee() { sinLeer = false; if (q === null) return; f = 0; leyendo = true; lectura.restart() }
        function irse() {
            sinLeer = false
            if (q === null) return
            lectura.stop(); leyendo = false
            if (mov.vivo && !mov.quieta) vuelo.restart(); else if (!mov.quieta) g = 1
        }
        SequentialAnimation {
            id: lectura
            NumberAnimation { target: tr; property: "f"; from: 0; to: 1; duration: mov.cola.length ? 2700 : 3500 }
            NumberAnimation { target: tr; property: "pega"; from: 1; to: 0; duration: 360; easing.type: Easing.OutQuad }
            ScriptAction { script: { tr.leyendo = false; mov.sigue() } }
        }
        SequentialAnimation {
            id: vuelo
            NumberAnimation { target: tr; property: "g"; from: 0; to: 1; duration: 620 }
            ScriptAction { script: if (tr.q && mov.dia) mov.dia.destella(tr.q.i) }
        }

        // ---- la hora, el nombre y la cámara; a la derecha, lo que sirve
        Item {
            x: mov.x0; width: mov.tira; height: 36
            opacity: mov.seg(tr.entra, 0.3, 1) * (1 - mov.seg(tr.g, 0, 0.3))
            Text { id: hora; text: tr.q ? tr.q.hora : ""; color: "#F4F5F5"; font.family: mov.familia; font.pixelSize: 26; font.weight: Font.DemiBold
                font.features: { "tnum": 1 } }
            Text { id: nombre; anchors.left: hora.right; anchors.leftMargin: hora.text ? 14 : 0; anchors.baseline: hora.baseline
                text: tr.q ? tr.q.nombre : ""; color: mov.claro; font.family: mov.familia; font.pixelSize: 15; elide: Text.ElideMiddle; width: Math.min(implicitWidth, 420) }
            Text { anchors.left: nombre.right; anchors.leftMargin: 14; anchors.baseline: hora.baseline
                text: tr.q ? [tr.q.cam, tr.q.ficha].filter(function (x) { return x !== "" }).join("  ·  ") : ""
                color: mov.gris; font.family: mov.familia; font.pixelSize: 14 }
            Text { anchors.right: parent.right; anchors.baseline: hora.baseline
                readonly property bool todo: tr.q !== null && tr.q.bueno >= tr.q.dur - 0.25
                opacity: mov.quieta ? 1 : mov.seg(tr.f, 0.66, 0.74)
                text: !tr.q ? "" : todo ? "sirve entera  ·  " + mov.tiempo(tr.q.dur) : tr.nada ? "no sirve  ·  " + mov.tiempo(tr.q.dur)
                                        : "sirven " + mov.tiempo(mov.mix(tr.q.dur, tr.q.bueno, tr.cierra)) + " de " + mov.tiempo(tr.q.dur)
                color: todo ? "#F4F5F5" : tr.nada ? mov.rojo : mov.oro; font.family: mov.familia; font.pixelSize: 18; font.weight: Font.DemiBold; font.features: { "tnum": 1 } }
        }

        // ---- lo que vale cada traza bajo la cabeza
        Item {
            x: mov.x0 + mov.tira + 10; y: mov.yTraza; width: 70
            opacity: mov.seg(tr.f, 0.15, 0.21) * (1 - mov.seg(tr.f, 0.70, 0.78))
            visible: opacity > 0.01 && !mov.quieta
            readonly property real u: Math.floor(tr.cabeza * 20) / 20 * 0.999     // (a unas 10 por segundo: más no se leen)
            readonly property real nit: tr.q ? mov.lee(tr.q.nit, u) : -1
            readonly property real pul: tr.q ? mov.lee(tr.q.pul, u) * 5 : -1
            readonly property real son: tr.q ? mov.lee(tr.q.son, u) : -1
            Text { y: 26 - height / 2; text: parent.nit < 0 ? "" : Math.round(100 * parent.nit) + " %"; color: "#F4F5F5"; font.family: mov.familia; font.pixelSize: 16; font.features: { "tnum": 1 } }
            Text { y: 87 - height / 2; text: parent.pul < 0 ? "" : parent.pul > 2.6 ? "tiembla" : parent.pul > 1.3 ? "se mueve" : "firme"
                color: parent.pul > 2.6 ? mov.rojo : "#F4F5F5"; font.family: mov.familia; font.pixelSize: 14 }
            Text { y: 182 - height / 2; text: parent.son < 0 ? "" : String(Math.round(parent.son * 60 - 60)).replace("-", "−") + " dB"; color: "#F4F5F5"; font.family: mov.familia; font.pixelSize: 16; font.features: { "tnum": 1 } }
        }

        // ---- la tira. Mientras se lee va de UNA pieza (22-dic, MEDIDO: con cada trozo recortado, cada cuadro costaba
        // más); los trozos, cada uno con su parte de la película y de las trazas, salen al cortarse. Las dos imágenes
        // vienen de memoria (image://analisis): nunca con «asynchronous»
        Item {
            id: cuerpo
            readonly property point meta: mov.dia && tr.q ? mov.dia.mapToItem(mov, mov.dia.centro(tr.q.i).x, mov.dia.centro(tr.q.i).y) : Qt.point(width / 2, 0)
            readonly property real v: mov.io(tr.g)
            readonly property real junto: 1 - (tr.q ? tr.q.quitado : 0) * tr.cierra      // lo que queda de ancho
            width: mov.tira; height: mov.alto
            x: mov.x0; y: mov.yPelicula
            opacity: mov.seg(tr.entra, 0, 0.4) * (1 - mov.seg(tr.g, 0.78, 1))
            transform: [
                Rotation { origin.x: 500; origin.y: 118; axis { x: 0; y: 1; z: 0 } angle: -38 * (1 - mov.oc(tr.entra)) },
                Scale { xScale: mov.mix(1, 0.03, cuerpo.v); yScale: mov.mix(1, 0.05, cuerpo.v) },
                Translate { x: (1 - mov.oc(tr.entra)) * 620 + (cuerpo.meta.x - mov.x0 - 15) * cuerpo.v
                            y: (cuerpo.meta.y - mov.yPelicula - 7) * cuerpo.v - 70 * Math.sin(Math.PI * cuerpo.v) }
            ]
            Item {
                x: (1 - cuerpo.junto) * mov.tira / 2       // lo que queda, al centro
                width: mov.tira; height: parent.height
                RectangularShadow { y: 4; width: mov.tira * cuerpo.junto; height: mov.alto - 4; radius: 8; blur: 34; spread: 2; color: "#B0000000"
                    opacity: tr.nada ? 1 - mov.seg(tr.cae, 0, 0.4) : 1; visible: opacity > 0.01 }      // (se cae entera: su sombra se va con ella)
                Item {
                    width: mov.tira; height: mov.alto; visible: !tr.cortada
                    Image { width: mov.tira; height: mov.alto; source: tr.q ? tr.q.pelicula : "" }
                    // lo que la cabeza aún no miró, a media luz
                    Rectangle { x: tr.cabeza * mov.tira; width: mov.tira - x; height: mov.alto; color: "#000000"; opacity: 0.46; visible: width > 0 }
                    Repeater {                  // la cabeza ya llegó a su final: se sabe que no sirve
                        model: tr.malos
                        Rectangle {
                            required property var modelData
                            readonly property real fin: Math.min(modelData.b, 0.96)
                            x: Math.round(modelData.a * mov.tira); width: Math.round(modelData.b * mov.tira) - x; height: mov.alto
                            color: mov.rojo; opacity: 0.40 * mov.seg(tr.cabeza, fin, fin + 0.04); visible: opacity > 0
                        }
                    }
                }
                Item {
                    y: mov.yTraza - mov.yPelicula; width: tr.cabeza * mov.tira; height: mov.altoTraza; clip: tr.cabeza < 1
                    visible: !tr.cortada && width > 0
                    opacity: 1 - mov.seg(tr.g, 0, 0.35)
                    Image { width: mov.tira; height: mov.altoTraza; source: tr.q ? tr.q.traza : "" }
                }
                Repeater {
                    model: tr.trozos
                    Item {
                        id: trozo
                        required property var modelData
                        readonly property var p: modelData
                        readonly property int xx: Math.round(p.a * mov.tira)
                        readonly property real tarda: Math.min(0.28, 0.05 * p.n)      // uno tras otro (y todos acaban de caer)
                        readonly property real c: p.malo ? mov.seg(tr.cae, tarda, 0.72 + tarda) : 0
                        x: xx - p.corre * mov.tira * tr.cierra; width: Math.round(p.b * mov.tira) - xx; height: parent.height
                        z: p.malo ? 2 : 0
                        visible: tr.cortada && (!p.malo || c < 1)
                        Item {
                            width: parent.width; height: mov.alto; clip: tr.trozos.length > 1     // (entera: nada que recortar)
                            y: 360 * trozo.c * trozo.c; rotation: (trozo.p.n % 4 === 1 ? 1 : -1) * 15 * trozo.c
                            opacity: 1 - mov.seg(trozo.c, 0.5, 1)
                            Image { x: -trozo.xx; width: mov.tira; height: mov.alto; source: tr.q ? tr.q.pelicula : "" }
                            Rectangle { anchors.fill: parent; color: mov.rojo; opacity: 0.40; visible: trozo.p.malo }
                        }
                        Item {
                            y: mov.yTraza - mov.yPelicula + 26 * trozo.c; width: parent.width; height: mov.altoTraza; clip: tr.trozos.length > 1
                            opacity: (1 - mov.seg(trozo.c, 0, 0.6)) * (1 - mov.seg(tr.g, 0, 0.35))
                            Image { x: -trozo.xx; width: mov.tira; height: mov.altoTraza; source: tr.q ? tr.q.traza : "" }
                        }
                    }
                }
                // donde se juntan dos trozos buenos: un destello, y queda una sola toma
                Repeater {
                    model: tr.malos
                    Item {
                        required property var modelData
                        z: 6; x: (modelData.a - modelData.corre) * mov.tira; visible: tr.pega > 0.01 && modelData.a > 0.001 && modelData.b < 0.999; opacity: tr.pega
                        RectangularShadow { x: -2; width: 4; height: mov.alto; radius: 2; blur: 30 * tr.pega; spread: 3; color: "#FFE2A0" }
                        Rectangle { x: -1; width: 2; height: mov.alto; color: "#FFF6E0" }
                    }
                }
                // por qué se va: su motivo y sus segundos (se queda un momento cuando el trozo ya cayó)
                Repeater {
                    model: tr.malos
                    Rectangle {
                        id: chapa
                        required property var modelData
                        readonly property var p: modelData
                        readonly property real sabe: !mov.quieta || tr.nada ? mov.seg(tr.cabeza, Math.min(p.b, 0.95), Math.min(p.b, 0.95) + 0.05) : 0
                        z: 5
                        visible: opacity > 0.01
                        opacity: sabe * (1 - mov.seg(tr.cierra, 0.05, 0.5))
                        x: Math.max(6, Math.min(mov.tira - width - 6, (p.a + p.b) / 2 * mov.tira - width / 2))
                        y: 62 + 38 * (Math.floor(p.n / 2) % 3) + 10 * (1 - mov.oc(sabe))
                        width: letra.implicitWidth + 26; height: 30; radius: 15; color: "#F2140C0B"; border.width: 1.2; border.color: mov.rojo
                        Text { id: letra; anchors.centerIn: parent; text: chapa.p.que + "  ·  " + chapa.p.s + " s"; color: "#FFD9D3"
                            font.family: mov.familia; font.pixelSize: 14; font.weight: Font.DemiBold }
                    }
                }
            }
        }

        // ---- la cabeza que lee: una raya de luz con el segundo exacto
        Item {
            x: mov.x0 + tr.cabeza * mov.tira
            opacity: mov.seg(tr.f, 0.12, 0.17) * (1 - mov.seg(tr.f, 0.70, 0.75))
            visible: opacity > 0.01 && !mov.quieta
            readonly property real largo: mov.yTraza + mov.altoTraza - mov.yPelicula + 14
            RectangularShadow { x: -3; y: mov.yPelicula - 6; width: 6; height: parent.largo - 2; radius: 3; blur: 26; spread: 2; color: "#D0E2B04F" }
            Rectangle { x: -1; y: mov.yPelicula - 7; width: 2; height: parent.largo; radius: 1; color: "#FFF6E0" }
            Rectangle {
                x: -width / 2; y: mov.yPelicula + parent.largo - 8
                width: segundo.implicitWidth + 18; height: 22; radius: 11; color: mov.oro
                Text { id: segundo; anchors.centerIn: parent; text: tr.q ? mov.reloj(Math.round(tr.cabeza * 30) / 30 * tr.q.dur) : ""
                    color: "#17120A"; font.family: mov.familia; font.pixelSize: 13; font.weight: Font.Bold; font.features: { "tnum": 1 } }
            }
        }
    }

    onQuietaChanged: if (!quieta) (turnoA ? tiraB : tiraA).g = 1      // (vuelve el movimiento: la de antes ya no está)
    Tira { id: tiraA; turno: mov.turnoA }
    Tira { id: tiraB; turno: !mov.turnoA }
}
