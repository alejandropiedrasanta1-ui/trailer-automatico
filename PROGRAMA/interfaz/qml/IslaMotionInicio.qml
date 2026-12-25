// (25-dic, la persona: «agrega más motions grafic») QUÉ HACE EL PROGRAMA, sin palabras y dentro de la pieza: cae la carpeta y se abre, sus fotos
// salen en abanico, se ponen en fila, la fila se corta al ritmo y queda el video. Todo sale de un solo reloj (`t`, en ms), así que en reposo no
// hay nada corriendo. La arranca Isla.qml con cuenta(); al acabar avisa con acabo().
import QtQuick

Item {
    id: m
    property real k: 1
    property real t: 0
    readonly property int dura: 4150
    readonly property alias corre: reloj.running
    signal acabo()
    width: 0; height: 0
    function cuenta() { t = 0; reloj.restart() }
    function calla() { reloj.stop() }
    NumberAnimation { id: reloj; target: m; property: "t"; from: 0; to: m.dura; duration: m.dura; onFinished: m.acabo() }
    // ---- los trozos de tiempo: f va de 0 a 1 entre a y b; sale() llega despacio, pasa() sale y llega despacio
    function f(a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function sale(x) { return 1 - Math.pow(1 - x, 4) }
    function pasa(x) { return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(2 - 2 * x, 3) / 2 }
    function mix(a, b, x) { return a + (b - a) * x }

    IslaPlantillaLibres { id: libres }
    readonly property var fotos: [libres.url("14"), libres.url("09"), libres.url("10"), libres.url("11"), libres.url("17")]
    readonly property var largos: [98, 58, 128, 50, 104]          // lo que dura cada una en la fila (el ritmo)
    readonly property var sitios: { var x = -largos.reduce(function (a, b) { return a + b }) / 2 - 10, r = []; for (var j = 0; j < 5; j++) { r.push(x + largos[j] / 2); x += largos[j] + 5 } return r }
    readonly property real medio: sitios[4] + largos[4] / 2       // la fila va de -medio a medio
    readonly property real cabeza: mix(-medio, medio, f(2120, 2920))

    IslaMotionCarpeta {
        k: m.k; grosor: 4.4; abre: m.pasa(m.f(560, 900))
        y: (m.mix(-210, 8, m.sale(m.f(40, 640))) + 120 * Math.pow(m.f(1120, 1460), 2)) * m.k
        opacity: m.f(40, 180) * (1 - m.f(1120, 1420)); visible: opacity > 0.004
        // (las fotos nacen dentro: entre el fondo y la tapa)
        Repeater { model: m.t < 1000 ? 5 : 0
            Foto { required property int index; j: index; nace: true } }
    }
    Repeater { model: 5
        Foto { required property int index; j: index; nace: false } }
    component Foto: IslaFoto {
        id: u
        property int j: 0
        property bool nace: false                 // la que se ve mientras está dentro de la carpeta
        readonly property real sube: m.sale(m.f(700 + j * 55, 1380 + j * 55))
        readonly property real fila: m.pasa(m.f(1580 + j * 26, 2110 + j * 10))
        readonly property real junta: m.pasa(m.f(2900, 3380))
        readonly property real giro: (j - 2) * 15 * sube * (1 - fila)
        readonly property real toca: m.t < 2110 || m.cabeza < m.sitios[j] - m.largos[j] / 2 ? 0 : 1     // ya le pasó la cabeza
        readonly property real late: toca ? Math.exp(-Math.max(0, m.cabeza - m.sitios[j] + m.largos[j] / 2) / 34) : 0
        readonly property real an: m.mix(m.mix(124, m.largos[j], fila), 236, junta)
        readonly property real al: m.mix(m.mix(84, 96, fila), 133, junta)
        readonly property real cx: m.mix(m.mix(Math.sin((j - 2) * 15 * sube * Math.PI / 180) * 236, m.sitios[j], fila), 0, junta)
        readonly property real cy: m.mix(m.mix(m.mix(26, 228 - Math.cos((j - 2) * 15 * sube * Math.PI / 180) * 236, sube), 0, fila) - 9 * late, 0, junta)
        width: an * m.k; height: al * m.k; x: cx * m.k - width / 2; y: (cy - (nace ? 8 : 0)) * m.k - height / 2; rotation: giro; scale: m.mix(0.66, 1, sube)
        z: j === 2 ? 5 : junta > 0 ? 0 : j
        radio: m.mix(13, 26, junta) * m.k; lado: 420; viva: false; funde: 0; donde: libres.caja; fuente: m.fotos[j]
        oscuro: 0.62 * m.f(1800, 2060) * (1 - (toca ? Math.min(1, 1 - late * 0.4) : 0)) * (1 - junta)
        opacity: (nace === (sube < 0.42) ? 1 : 0) * m.f(690 + j * 55, 760 + j * 55) * (j === 2 ? 1 : 1 - m.f(3200, 3380)); visible: opacity > 0.004
    }
    // la cabeza que recorre la fila
    Rectangle { z: 8; width: 4 * m.k; height: 126 * m.k; radius: width / 2; color: "white"; antialiasing: true; x: m.cabeza * m.k - width / 2; y: -height / 2; opacity: m.f(2060, 2140) * (1 - m.f(2900, 2990)); visible: opacity > 0.004 }
    // y el video, listo
    Rectangle { z: 9; readonly property real g: m.sale(m.f(3240, 3620)); width: 62 * m.k; height: width; radius: width / 2; color: "white"; antialiasing: true; x: -width / 2; y: -height / 2; opacity: g; scale: 0.7 + 0.3 * g; visible: opacity > 0.004
        IslaIcono { anchors { centerIn: parent; horizontalCenterOffset: 1.4 * m.k } nombre: "play"; tam: 29 * m.k; color: "black" } }
}
