// (22-dic, mejora 2614) EL OÍDO: la onda de verdad de cada toma (el volumen que se le midió), teñida por lo que se oye en cada
// rato, y debajo un carril por sonido: risas, aplausos, vítores, llanto, campanas, voces y música, con lo que el oído
// contestó ventana a ventana. La imagen la dibuja datos_analisis._Obra._partitura.
// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») Cada sonido es su dibujo: late en su carril con el
// volumen de ese segundo y, mientras suena, salta de la onda y sube por delante de la imagen, como las reacciones de un en vivo. A la
// derecha, en cuántas tomas va saliendo. Encima, la toma entera cuadro a cuadro: el de ese segundo crece y los demás le hacen sitio.
import QtQuick
import QtQuick.Effects

Item {
    id: oi
    property var pagina: null
    property var oido: null            // {id, i, pista, luz, dur, img, onda, vol, de: [[clave, nombre, color, [[desde, hasta]], salta, dibujo]], fotos: [[u, url]]}
    property var cuentas: null         // {k, n, de: {clave: tomas}}
    property bool vivo: false
    property bool quieta: false
    property string familia: "Segoe UI"
    readonly property color oro: "#E2B04F"
    readonly property var de: oido && oido.de ? oido.de : []
    readonly property var fotos: oido && oido.fotos ? oido.fotos : []
    readonly property int tomaDe: oido ? oido.i : -1
    readonly property string luz: oido ? oido.luz || "" : ""      // (por su archivo: la página la pide desde otro hilo)
    readonly property real ox: 70
    readonly property real ow: 1000
    // con menos de cuatro sonidos sobra sitio abajo: para la onda (la dibuja más alta _oido) y para el cuadro
    readonly property real onda: oido && oido.onda ? oido.onda : 126
    readonly property real marcoH: 238 + 18 * Math.max(0, 4 - de.length)
    // lo fuerte que suena donde va la cabeza (0 a 1, medido) y el color de lo que se oye ahí
    readonly property string volumen: oido && oido.vol ? oido.vol : ""
    readonly property string letras: "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    readonly property real suena: pos <= 0 || pos >= 1 || volumen === "" ? 0 : Math.max(0, letras.indexOf(volumen.charAt(Math.min(volumen.length - 1, Math.floor(pos * volumen.length))))) / 61
    property real golpe: suena
    Behavior on golpe { enabled: oi.vivo && !oi.quieta; NumberAnimation { duration: 130; easing.type: Easing.OutQuad } }
    readonly property color deQue: { for (var i = 0; i < de.length; i++) if (de[i][4] === 1 && ahora(i)) return de[i][2]; return "#C9D2D5" }
    readonly property real oy: fotos.length ? marcoH + 16 : (556 - alto) / 2       // sin sus cuadros, la onda al centro
    readonly property real alto: onda + 14 + de.length * 40     // como la dibuja _partitura (ONDA, CARRIL)
    property real pos: 0
    property real entra: 0
    // cuál es el cuadro grande (3,4 = del cuarto al quinto): se queda en cada uno y pasa al siguiente a mitad de camino entre los dos
    readonly property real cual: {
        for (var i = 0; i + 1 < fotos.length; i++)
            if (pos < fotos[i + 1][0]) { var t = seg(pos, fotos[i][0], fotos[i + 1][0]), u = seg(t, 0.3, 0.7); return i + u * u * (3 - 2 * u) }
        return fotos.length - 1
    }
    readonly property real hueco: 9
    readonly property real grande: Math.round(marcoH * 16 / 9)
    readonly property real chico: fotos.length > 1 ? Math.min(0.6 * grande, (ow - grande - hueco * (fotos.length - 1)) / (fotos.length - 1)) : 0
    readonly property real hilera: grande + (chico + hueco) * (fotos.length - 1)
    function crece(i) { return Math.max(0, 1 - Math.abs(cual - i)) }
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function ob(g) { var u = g - 1; return 1 + 2.7 * u * u * u + 1.7 * u * u }
    function ahora(i) {                // ¿se oye ese sonido donde va la cabeza?
        var q = de[i] ? de[i][3] : []
        for (var k = 0; k < q.length; k++) if (pos >= q[k][0] - 0.002 && pos <= q[k][1] + 0.002) return true
        return false
    }

    onOidoChanged: empieza()
    Component.onCompleted: empieza()
    property bool sinCorrer: false     // llegó con la escena aún escondida (la cinta bajando): corre al salir
    onVivoChanged: if (vivo && oido && (pos < 1 || sinCorrer) && !corre.running) empieza()
    function empieza() {
        if (!oido) return
        corre.stop(); ultimo = ({})
        sinCorrer = !vivo && !quieta
        if (quieta || !vivo) { pos = 1; entra = 1; return }
        pos = 0; entra = 0; corre.restart()
    }
    SequentialAnimation {
        id: corre
        NumberAnimation { target: oi; property: "entra"; to: 1; duration: 520; easing.type: Easing.OutCubic }
        NumberAnimation { target: oi; property: "pos"; to: 1; duration: 6900 }
    }
    // ---- lo que se oye salta de la onda al pasar la cabeza, y otra vez mientras siga sonando
    property var ultimo: ({})
    property int sigue: 0
    onPosChanged: {
        if (!vivo || quieta || pos <= 0 || pos >= 1) return
        for (var i = 0; i < de.length; i++) {
            if (de[i][4] !== 1 || !ahora(i) || ultimo[i] !== undefined && pos - ultimo[i] < 0.058) continue
            ultimo[i] = pos
            var s = saltos.itemAt(sigue % saltos.count)
            if (s) s.salta(i, sigue)
            sigue += 1
        }
    }

    // ---- la partitura: apagada entera, y encendida hasta la cabeza
    Item {
        id: hojas
        x: oi.ox; y: oi.oy; width: oi.ow; height: oi.alto; opacity: oi.entra
        Image { id: dibujo; visible: false; cache: false; source: oi.oido ? oi.oido.img : "" }      // (de memoria, image://analisis: nunca «asynchronous»)
        ShaderEffect {
            anchors.fill: parent; blending: true; visible: dibujo.status === Image.Ready
            readonly property var hoja: dibujo
            readonly property real pos: oi.pos
            readonly property real corte: oi.onda / Math.max(1, oi.alto)
            readonly property real apagada: 0.2
            readonly property real salta: oi.pos > 0 && oi.pos < 1 ? 1 : 0
            fragmentShader: "analisis_onda.frag.qsb"
        }
    }
    // ---- cada carril: su dibujo, que late mientras suena, y en cuántas tomas va
    Repeater {
        model: oi.de.length
        Item {
            id: carril
            required property int index
            readonly property var q: oi.de[index] || ["", "", "#FFFFFF", [], 0, "nota"]
            readonly property string tinte: String(q[2]).slice(1).toUpperCase()
            readonly property bool suena: oi.pos > 0 && oi.pos < 1 && oi.ahora(index)
            readonly property int tomas: oi.cuentas && oi.cuentas.de && oi.cuentas.de[q[0]] ? oi.cuentas.de[q[0]] : 0
            property real prende: oi.quieta || suena || oi.pos >= 1 ? 1 : 0      // (al acabar, encendido lo que se oyó en ella)
            Behavior on prende { enabled: oi.vivo; NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
            y: oi.oy + oi.onda + 14 + index * 40; width: oi.width; height: 40; opacity: oi.entra
            Item {
                x: oi.ox - 48; y: 5; width: 30; height: 30; scale: 0.9 + carril.prende * (0.08 + 0.42 * oi.golpe)
                Image { anchors.fill: parent; source: "image://icono/" + carril.q[5] + "/8E9A9E/18"; sourceSize: Qt.size(60, 60); smooth: true; mipmap: true; opacity: 0.8 * (1 - carril.prende) }
                Image { anchors.fill: parent; source: "image://icono/" + carril.q[5] + "/" + carril.tinte + "/18"; sourceSize: Qt.size(60, 60); smooth: true; mipmap: true; opacity: carril.prende }
            }
            ArmadoNumero { x: oi.ox + oi.ow + 16; anchors.verticalCenter: parent.verticalCenter; visible: carril.tomas > 0; valor: carril.tomas; vivo: oi.vivo && !oi.quieta
                font.family: oi.familia; font.pixelSize: 25; font.weight: Font.Bold }
            Rectangle {                 // la nota: brilla sobre su carril mientras suena
                x: oi.ox + oi.pos * oi.ow - 7; y: 12; width: 14; height: 14; radius: 7; color: carril.q[2]; z: 3
                opacity: carril.suena ? 1 : 0; scale: carril.suena ? 1 : 0.3; visible: opacity > 0.01
                Behavior on opacity { enabled: oi.vivo; NumberAnimation { duration: 160 } }
                Behavior on scale { enabled: oi.vivo && !oi.quieta; NumberAnimation { duration: 260; easing.type: Easing.OutBack } }
                RectangularShadow { anchors.fill: parent; radius: 7; blur: 26; spread: 5; color: carril.q[2]; opacity: 0.6; z: -1 }
            }
            Pista { texto: carril.q[1] + (carril.tomas > 0 ? " en " + carril.tomas + (carril.tomas === 1 ? " toma" : " tomas") : "") }
        }
    }

    // ---- la cabeza y la toma, cuadro a cuadro: el de ese momento, en grande
    Rectangle {
        id: cabeza
        x: oi.ox + oi.pos * oi.ow - 1; y: oi.oy - 16; z: 4; width: 2; height: oi.alto + 20; radius: 1; color: oi.oro
        opacity: oi.entra * (oi.pos < 1 ? 1 : 0)
        Behavior on opacity { enabled: oi.vivo && oi.pos >= 1; NumberAnimation { duration: 420 } }
    }
    Item {
        x: oi.ox + (oi.ow - oi.hilera) / 2; width: oi.hilera; height: oi.marcoH; z: 5; opacity: oi.entra
        Repeater {
            model: oi.fotos.length
            Item {
                id: cuadro
                required property int index
                readonly property real k: oi.crece(index)
                readonly property real antes: { var s = 0; for (var i = 0; i < index; i++) s += oi.crece(i); return s }      // (cuánto le ha dado ya la grande a los de su izquierda)
                x: index * (oi.chico + oi.hueco) + (oi.grande - oi.chico) * antes; width: oi.chico + (oi.grande - oi.chico) * k
                height: width * 9 / 16; y: oi.marcoH - height; z: k
                // lo que suena en ese segundo, medido: los aros se abren con el volumen y llevan el color de lo que se oye
                Repeater {
                    model: cuadro.k > 0.5 ? 3 : 0
                    Rectangle {
                        required property int index
                        readonly property real g: Math.max(0, oi.golpe - 0.16 * index) * (2 * cuadro.k - 1)
                        anchors.centerIn: parent; width: cuadro.width + 2 * (3 + (7 + 9 * index) * g); height: cuadro.height + 2 * (3 + (7 + 9 * index) * g)
                        radius: 14 + (7 + 9 * index) * g; color: "transparent"; border.width: 2.4 - 0.6 * index; border.color: oi.deQue
                        opacity: (0.62 - 0.17 * index) * Math.min(1, 1.5 * g); visible: opacity > 0.01
                    }
                }
                AnalisisMini { anchors.fill: parent; radio: 7 + 7 * cuadro.k; url: oi.fotos[cuadro.index] ? oi.fotos[cuadro.index][1] : ""
                    luz: 0.42 + 0.58 * cuadro.k; colorBorde: "#40FFFFFF" }
            }
        }
        Pista { texto: oi.oido ? oi.oido.pista || "" : "" }
    }
    Repeater {
        id: saltos
        model: 14
        Item {
            id: salto
            property string que: ""
            property real x0: 0
            property real va: 0
            property real f: 1
            readonly property real sube: 1 - Math.pow(1 - f, 2.2)
            function salta(i, n) {
                var q = oi.de[i]
                que = "image://icono/" + q[5] + "/" + String(q[2]).slice(1).toUpperCase() + "/31"
                va = [-46, 30, -12, 58, -74, 14][n % 6]; x0 = Math.max(oi.ox + 40, Math.min(oi.ox + oi.ow - 40, oi.ox + oi.pos * oi.ow + 44 * (i % 2 ? 1 : -1)))
                vuela.restart()
            }
            NumberAnimation { id: vuela; target: salto; property: "f"; from: 0; to: 1; duration: 1500 }
            visible: f < 1 && f > 0; z: 7; width: 52; height: 52
            x: x0 - 26 + va * sube + 9 * Math.sin(5 * f + va); y: oi.oy + oi.onda * 0.42 - 26 - (oi.oy + oi.onda * 0.3 - 44) * sube
            opacity: oi.seg(f, 0, 0.08) * (1 - oi.seg(f, 0.62, 1)); scale: Math.max(0, oi.ob(oi.seg(f, 0, 0.24))) * (1.05 - 0.3 * f)
            Rectangle { anchors.centerIn: parent; width: 68; height: 68; radius: 34; color: "#8C0A1214" }      // (sobre una foto clara, el dibujo se perdía)
            Image { anchors.fill: parent; anchors.margins: 4; source: salto.que; sourceSize: Qt.size(104, 104); smooth: true }
        }
    }
}