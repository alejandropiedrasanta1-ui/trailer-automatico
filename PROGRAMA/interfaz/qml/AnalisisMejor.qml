// (23-dic, mejora 2619) LO MEJOR DEL DÍA: cuando la IA ya miró todo el evento, sus mejores cuadros a lo ancho de la página, uno
// por momento y en el orden del día: la entrada, los anillos, el vals, el pastel… Cada uno con lo que la IA dijo que se ve, su
// nota y su hora; abajo, los momentos uno al lado de otro, que se van llenando. Los cuadros salen del video, a tamaño de
// pantalla. Todo viene de datos_analisis._Obra (_elige_mejor, _mejor): un momento sin un cuadro que lo diga, no sale.
import QtQuick
import QtQuick.Effects

Item {
    id: me
    property var pagina: null
    property var dia: null             // AnalisisDia: cada momento sale de su hora
    property var mejor: null           // {id, paso, n9, f: [{url, chico, mom, hora, frase, nota, i}]}
    property bool vivo: false
    property bool quieta: false
    property string familia: "Segoe UI"
    readonly property color oro: "#E2B04F"
    readonly property color claro: "#C9D2D5"
    readonly property var f: mejor && mejor.f ? mejor.f : []
    readonly property int n: f.length
    readonly property int paso: mejor && mejor.paso ? mejor.paso : 3400
    property real avance: 0            // de 0 a n: por qué momento va y cuánto lleva
    property int va: -1
    property var q: null               // el momento que se ve
    readonly property int tomaDe: q ? q.i : -1
    readonly property string luz: q ? q.chico : ""
    readonly property real alto: 478
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function oc(g) { return 1 - Math.pow(1 - g, 3) }

    function pasa(k) {
        if (k < 0 || k >= f.length) return
        va = k; q = f[k]
        pantalla.muestra(q.url, k, q.i)
        if (vivo && !quieta) { titulo.restart(); escribe.restart() } else { titulo.stop(); escribe.stop(); asoma = 1; letras = 1 }
    }
    onAvanceChanged: { var k = Math.min(f.length - 1, Math.floor(avance)); if (k !== va && k >= 0) pasa(k) }
    onMejorChanged: empieza()
    onVivoChanged: if (vivo && !corre.running) empieza(); else if (!vivo) corre.stop()
    Component.onCompleted: empieza()
    function empieza() {
        if (!n) return
        corre.stop(); otra.stop(); va = -1; avance = 0; pasa(0)
        if (vivo && !quieta) corre.restart()
    }
    NumberAnimation { id: corre; target: me; property: "avance"; from: 0; to: Math.max(1, me.n); duration: Math.max(1, me.n) * me.paso
        onFinished: otra.restart() }
    Timer { interval: me.paso; repeat: true; running: me.quieta && me.visible && me.n > 1; onTriggered: me.pasa((me.va + 1) % me.n) }      // con menos movimiento, cambian sin más
    Timer { id: otra; interval: 2600; onTriggered: if (me.vivo && !corre.running) me.empieza() }      // si sigue a la vista, otra vuelta
    property real asoma: 1             // el nombre del momento y su nota
    property real letras: 1
    SequentialAnimation { id: titulo
        PropertyAction { target: me; property: "asoma"; value: 0 }
        PauseAnimation { duration: 430 }         // (con el cuadro nuevo ya a la vista: antes salía sobre el de antes)
        NumberAnimation { target: me; property: "asoma"; to: 1; duration: 760 } }
    SequentialAnimation { id: escribe
        PropertyAction { target: me; property: "letras"; value: 0 }
        PauseAnimation { duration: 720 }
        NumberAnimation { target: me; property: "letras"; to: 1; duration: 820 } }

    // ---- la pantalla: cada momento sale de su hora, crece hasta llenar todo el ancho y se recorre despacio; el de antes, debajo
    AnalisisFoto {
        id: pantalla
        x: 0; y: 6; width: me.width; height: me.alto; radio: 18
        cinta: me.dia; vivo: me.vivo && !me.quieta; velo: 0.56; acerca: me.paso + 900; cuanto: 1.06; baja: true; lado: 0.66; queda: true
        Rectangle { x: 1; y: 1; width: parent.width - 2; height: 96; topLeftRadius: 17; topRightRadius: 17
            gradient: Gradient { GradientStop { position: 0; color: "#A0060B0D" } GradientStop { position: 1; color: "#00060B0D" } } }
    }

    // ---- qué es
    Text { x: 34; y: 26; text: "Lo mejor del día"; color: "#F4F5F5"; font.family: me.familia; font.pixelSize: 17; font.weight: Font.DemiBold }
    Text { anchors.right: pantalla.right; anchors.rightMargin: 34; y: 26; visible: me.mejor && me.mejor.n9 > 3
        text: me.mejor ? me.mejor.n9 + " cuadros con nota 9 o 10" : ""; color: me.claro; font.family: me.familia; font.pixelSize: 16; font.features: { "tnum": 1 } }
    Text {
        x: 34; y: 312 + 16 * (1 - me.oc(me.asoma)); opacity: me.asoma; text: me.q ? me.q.mom : ""
        color: "#FFFFFF"; font.family: me.familia; font.pixelSize: 46; font.weight: Font.Bold
    }
    Text {                             // lo que la IA vio, letra a letra (lo que falta, invisible, guarda el sitio)
        readonly property string todo: me.q ? me.q.frase : ""
        readonly property int k: Math.ceil(me.letras * todo.length)
        x: 35; y: 376; width: pantalla.width - 330; textFormat: Text.StyledText; elide: Text.ElideRight; maximumLineCount: 1
        text: todo.slice(0, k).replace(/&/g, "&amp;").replace(/</g, "&lt;") + (k < todo.length ? "<font color=\"#00000000\">" + todo.slice(k).replace(/&/g, "&amp;").replace(/</g, "&lt;") + "</font>" : "")
        color: "#E4E9EA"; font.family: me.familia; font.pixelSize: 22
    }
    AnalisisNota { id: ring; x: pantalla.width - 34 - width; y: 322; width: 78; nota: me.q ? me.q.nota : 0; va: me.asoma; familia: me.familia }
    Text {
        anchors.right: ring.left; anchors.rightMargin: 24; anchors.verticalCenter: ring.verticalCenter; opacity: me.asoma; text: me.q ? me.q.hora : ""
        color: "#F4F5F5"; font.family: me.familia; font.pixelSize: 36; font.weight: Font.DemiBold; font.features: { "tnum": 1 }
    }
    // ---- los momentos, uno al lado de otro
    Repeater {
        model: me.n
        Item {
            id: mo
            required property int index
            readonly property real w: (pantalla.width - 68 - 8 * (me.n - 1)) / Math.max(1, me.n)
            readonly property real lleno: me.quieta ? (index <= me.va ? 1 : 0) : Math.max(0, Math.min(1, me.avance - index))
            x: 34 + index * (w + 8); y: 432; width: w; height: 40
            Rectangle { width: parent.width; height: 3; radius: 1.5; color: "#48FFFFFF" }
            Rectangle { width: Math.max(3, parent.width * mo.lleno); height: 3; radius: 1.5; color: me.oro; visible: mo.lleno > 0 }
            Text { y: 10; width: parent.width; elide: Text.ElideRight; text: me.f[mo.index] ? me.f[mo.index].mom : ""
                color: mo.index === me.va ? "#FFFFFF" : me.claro; opacity: mo.index === me.va ? 1 : 0.72
                font.family: me.familia; font.pixelSize: 14; font.weight: mo.index === me.va ? Font.DemiBold : Font.Normal }
        }
    }
}
