// (23-dic, mejora 2619) LO MEJOR DEL DÍA: cuando la IA ya miró todo el evento, sus mejores cuadros a lo ancho de la página, uno
// por momento y en el orden del día: la entrada, los anillos, el vals, el pastel… Los cuadros salen del video, a tamaño de
// pantalla. Todo viene de datos_analisis._Obra (_elige_mejor, _mejor): un momento sin un cuadro que lo diga, no sale.
// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») El momento, en su dibujo y una palabra; la nota, en su
// aro; abajo, los dibujos de todos, que se encienden según pasan.
import QtQuick
import QtQuick.Effects

Item {
    id: me
    property var pagina: null
    property var dia: null             // AnalisisDia: cada momento sale de su hora
    property var mejor: null           // {id, paso, f: [{url, chico, mom, icono, nota, i, pista}]}
    property bool vivo: false
    property bool quieta: false
    property string familia: "Segoe UI"
    readonly property color oro: "#E2B04F"
    readonly property var f: mejor && mejor.f ? mejor.f : []
    readonly property int n: f.length
    readonly property int paso: mejor && mejor.paso ? mejor.paso : 3400
    property real avance: 0            // de 0 a n: por qué momento va y cuánto lleva
    property int va: -1
    property var q: null               // el momento que se ve
    readonly property int tomaDe: q ? q.i : -1
    readonly property string luz: q ? q.chico : ""
    readonly property real alto: 550
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function oc(g) { return 1 - Math.pow(1 - g, 3) }
    function ob(g) { var u = g - 1; return 1 + 2.7 * u * u * u + 1.7 * u * u }

    function pasa(k) {
        if (k < 0 || k >= f.length) return
        va = k; q = f[k]
        pantalla.muestra(q.url, k, q.i)
        if (vivo && !quieta) titulo.restart(); else { titulo.stop(); asoma = 1 }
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
    property real asoma: 1             // el momento y su nota
    SequentialAnimation { id: titulo
        PropertyAction { target: me; property: "asoma"; value: 0 }
        PauseAnimation { duration: 430 }         // (con el cuadro nuevo ya a la vista: antes salía sobre el de antes)
        NumberAnimation { target: me; property: "asoma"; to: 1; duration: 760 } }

    // ---- la pantalla: cada momento sale de su hora, crece hasta llenar todo el ancho y se recorre despacio; el de antes, debajo
    AnalisisFoto {
        id: pantalla
        x: 0; y: 2; width: me.width; height: me.alto; radio: 20
        cinta: me.dia; vivo: me.vivo && !me.quieta; velo: 0.46; acerca: me.paso + 900; cuanto: 1.06; baja: true; lado: 0.6; queda: true
        Pista { texto: me.q ? me.q.pista || "" : "" }
    }
    // ---- qué momento es y qué nota le puso
    Item {
        x: 40; y: me.alto - 152; opacity: Math.min(1, 1.6 * me.asoma)
        Image { width: 58; height: 58; scale: Math.max(0, me.ob(me.seg(me.asoma, 0, 0.6))); source: me.q ? "image://icono/" + me.q.icono + "/E2B04F/35" : ""; sourceSize: Qt.size(116, 116); smooth: true }
        Text { x: 78 - 18 * (1 - me.oc(me.asoma)); anchors.verticalCenter: parent.top; anchors.verticalCenterOffset: 28; text: me.q ? qsTr(me.q.mom) : ""
            color: "#FFFFFF"; font.family: me.familia; font.pixelSize: 56; font.weight: Font.Bold; font.letterSpacing: -0.8 }
    }
    AnalisisNota { x: me.width - 40 - width; y: me.alto - 166; width: 84; nota: me.q ? me.q.nota : 0; va: me.asoma; familia: me.familia }
    // ---- los momentos, uno al lado de otro: cada uno se llena mientras se ve
    Repeater {
        model: me.n
        Item {
            id: mo
            required property int index
            readonly property real w: (me.width - 80 - 12 * (me.n - 1)) / Math.max(1, me.n)
            readonly property real lleno: me.quieta ? (index <= me.va ? 1 : 0) : Math.max(0, Math.min(1, me.avance - index))
            readonly property bool ahora: index === me.va
            readonly property string dibujo: me.f[index] ? me.f[index].icono : "brillo"
            x: 40 + index * (w + 12); y: me.alto - 62; width: w; height: 50
            Rectangle { y: 40; width: parent.width; height: 4; radius: 2; color: "#48FFFFFF" }
            Rectangle { y: 40; width: Math.max(4, parent.width * mo.lleno); height: 4; radius: 2; color: me.oro; visible: mo.lleno > 0 }
            Image { width: 24; height: 24; y: 5; source: "image://icono/" + mo.dibujo + "/FFFFFF/14"; sourceSize: Qt.size(48, 48); smooth: true; opacity: mo.lleno > 0 ? 0 : 0.5 }
            Image { width: 24; height: 24; y: 5; source: "image://icono/" + mo.dibujo + "/E2B04F/14"; sourceSize: Qt.size(48, 48); smooth: true; opacity: mo.lleno > 0 ? 1 : 0
                transformOrigin: Item.BottomLeft; scale: mo.ahora ? 1.25 : 1
                Behavior on scale { enabled: me.vivo && !me.quieta; NumberAnimation { duration: 320; easing.type: Easing.OutBack } } }
        }
    }
}