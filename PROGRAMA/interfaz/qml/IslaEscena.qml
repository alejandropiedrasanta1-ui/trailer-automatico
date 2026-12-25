// (25-dic, estilo «Isla») LA BASE de las escenas de la página de trabajo: su sitio (804×484 en medidas de Isla), si se ve y las curvas del tiempo.
// Cada escena vive en su IslaEscena*.qml, la pide IslaTrabajo.qml y saca lo suyo de `p` (la página: sus datos, su letra y la foto que toca).
import QtQuick

Item {
    property var p: null                         // IslaTrabajo.qml
    property bool toca: true                     // es la que se ve
    readonly property real k: p ? p.k : 1
    readonly property bool quieta: !p || p.quieta
    readonly property bool vivo: toca && !!p && p.vivo && p.amplia
    readonly property string letra: p && p.i ? p.i.familia : "Segoe UI"
    readonly property real w: width / k          // en medidas de Isla
    readonly property real h: height / k
    // las fotos de una escena se leen de una en una (cada imagen, 2-6 ms de la ventana): la que toca es la de menos de `carga`
    property int carga: 0
    Timer { interval: 32; repeat: true; triggeredOnStart: true; running: carga < 14; onTriggered: carga++ }
    anchors.fill: parent
    function lim(v) { return v < 0 ? 0 : v > 1 ? 1 : v }
    function mez(a, b, f) { return a + (b - a) * f }
    function tr(t, a, b) { return lim((t - a) / (b - a)) }
    function sale(t, a, b) { var x = 1 - tr(t, a, b); return 1 - x * x * x * x }                                     // llega frenando
    function entra(t, a, b) { var x = tr(t, a, b); return x * x * x }
    function suave(t, a, b) { var x = tr(t, a, b); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(2 - 2 * x, 3) / 2 }
}
