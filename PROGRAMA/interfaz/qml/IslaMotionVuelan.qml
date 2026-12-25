// (25-dic, la persona: «agrega más motions grafic») LAS FOTOS LLEGAN: en cuanto la sala tiene las del evento, salen de donde se cuentan, dan vuelta en
// el aire y caen una sobre otra en su sitio; la última es la grande (la pinta Isla.qml, con pose(4)).
import QtQuick

Item {
    id: v
    property var i: null                         // Isla.qml
    property var sitio: [288, 156, 492, 492, 70]
    readonly property real k: i ? i.k : 1
    readonly property var fotos: i ? i.fotosE : []
    readonly property bool enSala: !!i && i.modo === "sala"
    property real t: 0                           // ms
    readonly property bool va: reloj.running
    property bool espera: false                  // ya hay fotos y se están leyendo
    property bool _habia: false
    anchors.fill: parent
    // (en cuanto se asientan los dos: las fotos y la sala pueden llegar a la vez, y según cuál se supiera antes no volaban)
    onFotosChanged: Qt.callLater(_mira)
    onEnSalaChanged: { if (!enSala) { reloj.stop(); espera = false; tope.stop() } Qt.callLater(_mira) }
    function _mira() {
        var hay = fotos.length > 0
        if (hay && !_habia && enSala && i.vivo) { espera = true; tope.restart(); Qt.callLater(_sale) }
        if (!hay) { reloj.stop(); espera = false }
        _habia = hay }
    function _sale() { if (!espera) return; for (var j = 0; j < 4; j++) { var x = cartas.itemAt(j); if (x && x.pide && !x.lista) return } espera = false; tope.stop(); t = 0; reloj.restart() }
    Timer { id: tope; interval: 450; onTriggered: if (v.espera) { v.espera = false; v.t = 0; reloj.restart() } }
    NumberAnimation { id: reloj; target: v; property: "t"; from: 0; to: 1320; duration: 1320 }
    // la foto j (0-4) ahora mismo: [centro x, centro y, lado, giro, opacidad]
    function pose(j) {
        var f = Math.max(0, Math.min(1, (t - j * 110) / 880)), e = 1 - Math.pow(1 - f, 5), c = 1 - Math.pow(1 - f, 2.6), n = sitio[0] + sitio[2] / 2, m = sitio[1] + sitio[3] / 2
        return [848 + (n - 848) * e, 313 + (m - 313) * c - 60 * Math.sin(Math.PI * c), sitio[2] * (0.08 + 0.92 * c), [-22, 17, -13, 18, -11][j] * (1 - c), Math.min(1, f * 9)] }
    Repeater { id: cartas; model: v.enSala && (v.espera || v.va) ? 4 : 0
        IslaFoto {
            id: u; required property int index
            readonly property bool pide: fuente !== ""
            readonly property var q: v.va ? v.pose(index) : [0, 0, 0, 0, 0]
            fuente: v.fotos.length > 1 ? String(v.fotos[(4 - index) % v.fotos.length]) : ""; lado: 620; viva: false; funde: 0; donde: v.i.novios
            onListaChanged: Qt.callLater(v._sale)
            width: q[2] * v.k; height: width; radio: width * 70 / 492; x: v.i.ex(q[0]) - width / 2; y: v.i.ey(q[1]) - height / 2; rotation: q[3]; opacity: q[4]; visible: opacity > 0.004
        } }
}
