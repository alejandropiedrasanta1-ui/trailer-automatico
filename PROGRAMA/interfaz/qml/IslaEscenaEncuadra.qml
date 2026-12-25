// (25-dic, estilo «Isla») ENCUADRAR: sobre la toma entera se cierra un cuadro a su medida —de pie, si el video es vertical—, lo de fuera se apaga y lo de
// dentro crece hasta ser la toma. (datosArmado.haciendo: «encuadrando a quien habla y las aéreas») El cuadro va a los novios en las tomas en las que se sabe
// dónde están (Isla.qml, novios: se enseñan esas); en las demás, al medio.
import QtQuick

IslaEscena {
    id: e
    readonly property var l: p ? p.tomas : []
    readonly property bool depie: !!(p && p.lineaDato && p.lineaDato.vertical)
    readonly property real dura: 10000
    property int n: p ? p.vuelta * 2 : 0
    property real t: 0
    readonly property real cierra: suave(t, 0.10, 0.42)
    readonly property real crece: suave(t, 0.56, 0.82)
    // el cuadro, dentro de la toma entera (0-1)
    readonly property real cw: depie ? 0.318 : 0.62
    readonly property real ch: depie ? 0.94 : 0.62
    // en qué parte de lo que se ve están: ahí va el cuadro
    readonly property var novios: p && p.i ? p.i.novios || null : null
    readonly property var quien: novios && fuente !== "" ? novios(fuente) : null
    readonly property point foco: quien ? Qt.point(quien[0] + quien[2] / 2, quien[1] + quien[3] / 2 + 0.03) : Qt.point(0.5, 0.42)
    readonly property point cae: quien && toda.lista ? toda.cae(quien[0] + quien[2] / 2, quien[1] + quien[3] / 2) : Qt.point(0.5, depie ? 0.5 : 0.34)
    readonly property real pelo: quien && toda.lista ? toda.cae(0, quien[1] - 0.45 * quien[3]).y : 0      // (de muy cerca, que no les corte la cabeza)
    property real cx: Math.max(cw / 2, Math.min(1 - cw / 2, cae.x)); Behavior on cx { enabled: e.vivo && e.cierra > 0; NumberAnimation { duration: 520; easing.type: Easing.InOutCubic } }
    property real cy: depie ? 0.5 : Math.max(ch / 2, Math.min(1 - ch / 2, cae.y + 0.08, quien ? pelo + ch / 2 : 1)); Behavior on cy { enabled: e.vivo && e.cierra > 0; NumberAnimation { duration: 520; easing.type: Easing.InOutCubic } }
    // donde acaba: entero en su sitio
    readonly property real fw: depie ? 272 : w
    SequentialAnimation {
        running: e.vivo && !e.quieta && e.l.length > 0; loops: Animation.Infinite
        NumberAnimation { target: e; property: "t"; from: 0; to: 1; duration: 5000 }
        ScriptAction { script: { e.n++; e._otra() } }
    }
    Component.onCompleted: { _otra(); if (quieta) t = 0.5 }
    onLChanged: if (fuente === "") _otra()
    property string fuente: ""                   // la de esta vuelta (aunque lleguen más, no cambia a medio encuadrar)
    function _otra() {
        var con = novios ? l.filter(function (u) { return e.novios(String(u)) !== null }) : []
        fuente = con.length > 1 ? String(con[n % con.length]) : l.length ? String(l[(n * 5 + 1) % l.length]) : ""
    }
    // la toma entera, que se apaga
    IslaEscenaFoto { id: toda; anchors.fill: parent; radio: 74 * e.k; fuente: e.fuente; funde: 0; foco: e.foco; oscuro: 0.66 * e.cierra; opacity: 1 - e.crece }
    // lo de dentro: el mismo trozo de la toma, que después crece
    IslaEscenaFoto {
        id: c
        readonly property real an: e.mez(e.w * e.mez(1, e.cw, e.cierra), e.fw, e.crece)
        readonly property real al: e.mez(e.h * e.mez(1, e.ch, e.cierra), e.h, e.crece)
        readonly property real u: e.mez(1, e.cw, e.cierra)
        readonly property real v: e.mez(1, e.ch, e.cierra)
        readonly property real vx: e.mez(0.5, e.cx, e.cierra)
        readonly property real vy: e.mez(0.5, e.cy, e.cierra)
        width: an * e.k; height: al * e.k; x: e.mez(vx, 0.5, e.crece) * e.width - width / 2; y: e.mez(vy, 0.5, e.crece) * e.height - height / 2; visible: e.cierra > 0
        marco: Qt.size(e.width, e.height); corte: Qt.rect(vx - u / 2, vy - v / 2, u, v); fuente: e.fuente; funde: 0; foco: e.foco
        radio: e.mez(e.mez(74, 12, e.cierra), e.depie ? 52 : 74, e.crece) * e.k
    }
    // su filo y sus esquinas
    Rectangle { x: c.x; y: c.y; width: c.width; height: c.height; radius: c.radio; color: "transparent"; antialiasing: true; border { width: Math.max(1.6, 3 * e.k); color: "white" } opacity: e.tr(e.cierra, 0, 0.3) * (1 - e.tr(e.t, 0.8, 0.88)) }
}
