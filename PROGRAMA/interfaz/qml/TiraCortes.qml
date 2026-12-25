// (24-dic, la persona: «menos texto, motion graphics») EL RITMO de una plantilla, dibujado: un bloque por plano, tan ancho como
// dura. Dice lo que decía «62 s · 26 planos · ritmo tranquilo». Al llegar (y con el ratón encima, si `sola`) los bloques saltan uno
// a uno, a su compás, y se quedan: quieta no pinta nada.
//   TiraCortes { width: 520; height: 34; cortes: [0.06, 0.11, …]; vivo: raiz.activa }      (donde empieza cada plano, de 0 a 1)
import QtQuick

Item {
    id: tira
    property var cortes: []
    property bool vivo: true
    property bool sola: true                // con el ratón encima, otra vez
    property int enOro: 0                   // los primeros, en oro (las fotos de la intro)
    property real brillo: 0.58              // lo claros que quedan
    property color tono: "#F4F5F5"
    property color luz: "#E2B04F"
    property int dura: 1900                 // lo que tarda en pasar entera
    property real p: 1                      // por dónde va
    property real aire: Math.max(1, Math.min(3, width / Math.max(1, n) * 0.16))
    readonly property bool _calma: typeof quieto !== "undefined" && quieto
    readonly property var ini: { var r = [0], c = cortes || []; for (var i = 0; i < c.length; i++) if (c[i] > 0 && c[i] < 1) r.push(+c[i]); return r }
    readonly property int n: ini.length
    readonly property bool hay: n > 1
    function pasa(espera) { if (_calma || !vivo) { corre.stop(); p = 1; return } p = 0; calla.duration = espera || 0; corre.restart() }
    onVivoChanged: if (!vivo && corre.running) { corre.stop(); p = 1 }
    visible: hay
    SequentialAnimation { id: corre
        PauseAnimation { id: calla; duration: 0 }
        NumberAnimation { target: tira; property: "p"; from: 0; to: 1; duration: tira.dura } }
    HoverHandler { enabled: tira.sola; onHoveredChanged: if (hovered && !corre.running) tira.pasa() }
    Repeater {
        model: tira.hay ? tira.ini : []
        Rectangle {
            readonly property real fin: index + 1 < tira.n ? tira.ini[index + 1] : 1
            // salta cuando le toca (0,11 s, se pasa un poco y vuelve) y se queda; mientras suena, en oro
            readonly property real k: { var x = Math.max(0, Math.min(1, (tira.p - modelData) * tira.dura / 110)); return tira.p >= 1 ? 1 : x <= 0 ? 0 : 1 + 2.2 * Math.pow(x - 1, 3) + 1.2 * Math.pow(x - 1, 2) }
            readonly property bool suena: tira.p < 1 && tira.p >= modelData && tira.p < fin
            x: tira.width * modelData; width: Math.max(1, tira.width * (fin - modelData) - tira.aire)
            height: Math.max(2, tira.height * (0.16 + 0.84 * k)); y: (tira.height - height) / 2; radius: Math.min(width, height) * 0.24; antialiasing: true
            color: suena || index < tira.enOro ? tira.luz : tira.tono; opacity: suena ? 1 : (index < tira.enOro ? Math.max(0.85, tira.brillo) : tira.brillo) * (0.28 + 0.72 * k)
        }
    }
}
