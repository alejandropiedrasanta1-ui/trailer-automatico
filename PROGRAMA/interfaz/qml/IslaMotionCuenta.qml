// (25-dic, la persona: «agrega más motions grafic») LO QUE TRAE LA CARPETA: foto, video y dron. En «Mirando» laten uno tras otro; al abrirse la sala
// los tres viajan a su renglón y sus cifras suben hasta lo que hay (y desde lo que había, si se suma otra carpeta).
import QtQuick

Item {
    id: c
    property var i: null                         // Isla.qml
    property var sala: null                      // IslaSala: de ella, su turno de entrada
    property real x0: 836                        // el renglón de la sala
    property real y0: 313
    readonly property real k: i ? i.k : 1
    readonly property string modo: i ? i.modo : ""
    readonly property bool mira: modo === "mirando"
    readonly property bool enSala: modo === "sala"
    readonly property bool cuenta: mira || !!i && !!i.e.contando
    readonly property var hay: i ? [i.e.foto || 0, i.e.video || 0, i.e.dron || 0] : [0, 0, 0]
    property var _de: [0, 0, 0]
    property var _a: [0, 0, 0]
    property real sube: 1
    property bool viene: false                   // de «Mirando» a la sala, sin cortarse
    property real va: 1                          // 0 = en «Mirando», 1 = en la sala
    readonly property string dice: i && i.e.mirando ? String(i.e.mirando) : _dijo
    property string _dijo: ""
    onDiceChanged: _dijo = dice
    function falta(t) { return enSala && !!i && (i.e.faltan || []).indexOf(t) >= 0 }      // (sin videos no se arma: su 0, en ámbar)
    function cifra(j) { return Math.round(_de[j] + (_a[j] - _de[j]) * sube) }
    // (en estos avisos se mira `modo` y no lo que sale de él: aún no se ha vuelto a calcular)
    function _sube(a) { if (String(a) === String(_a)) return; _de = [cifra(0), cifra(1), cifra(2)]; _a = a; cuentaYa.stop(); if (i.vivo) { sube = 0; cuentaYa.start() } else sube = 1 }
    onHayChanged: if (i && i.modo === "sala") _sube(hay)
    onModoChanged: {
        asomando.stop(); yendo.stop()
        if (modo === "sala") ve = 1; else if (modo === "mirando") asomando.start(); else if (ve > 0) yendo.start()
        if (modo === "mirando") { viene = true; viaja.stop(); va = 0; cuentaYa.stop(); _de = [0, 0, 0]; _a = [0, 0, 0]; sube = 1 }
        else if (modo === "sala") { if (viene && i.vivo) viaja.restart(); else { viene = false; va = 1 } if (!viene && String(_a) === "0,0,0") { _de = hay; _a = hay; sube = 1 } else _sube(hay) }
        else { viene = false; if (modo === "vacio" || modo === "cerca") { _de = [0, 0, 0]; _a = [0, 0, 0] } } }
    NumberAnimation { id: viaja; target: c; property: "va"; from: 0; to: 1; duration: 860; easing.type: Easing.BezierSpline; easing.bezierCurve: [0.2, 0.9, 0.24, 1, 1, 1] }
    SequentialAnimation { id: cuentaYa; PauseAnimation { duration: 240 } NumberAnimation { target: c; property: "sube"; from: 0; to: 1; duration: 1350; easing.type: Easing.OutCubic } }
    property real luce: enSala && !cuenta ? 1 : 0; Behavior on luce { enabled: !!c.i && c.i.vivo; NumberAnimation { duration: 240 } }        // las cifras
    property real late: 0                        // el turno de los tres
    NumberAnimation on late { running: c.cuenta && !!c.i && c.i.vivo; from: 0; to: 1; duration: 1260; loops: Animation.Infinite }
    // ---- dónde va cada uno en su renglón (con la cifra final: al subir no se empujan)
    FontMetrics { id: medida; font { family: c.i ? c.i.familia : "Segoe UI"; pixelSize: Math.max(1, 26 * c.k); weight: Font.Medium } }
    readonly property var renglon: { var r = [], x = 0; for (var j = 0; j < 3; j++) { r.push(x); if (c.cuenta) x += 24 + 26; else if (_a[j] > 0 || falta(["foto", "video", "dron"][j])) x += 24 + 9 + medida.advanceWidth(String(_a[j])) / Math.max(0.01, k) + 26 } return r }
    readonly property real largo: letra.implicitWidth / Math.max(0.01, k) + 30 + 3 * 30 + 2 * 24         // lo de «Mirando», centrado
    readonly property real corre: i && i.e.copia ? -34 : 0
    readonly property real asoma: mira ? 1 : enSala ? (viene ? 1 : sala ? sala.g(1) : 1) : 0
    // (la carpeta de trazo se cierra y, donde estaba, salen los tres; al irse, se van de golpe)
    property real ve: 0
    Component.onCompleted: ve = modo === "mirando" || modo === "sala" ? 1 : 0
    SequentialAnimation { id: asomando; PauseAnimation { duration: 170 } NumberAnimation { target: c; property: "ve"; to: 1; duration: 260 } }
    NumberAnimation { id: yendo; target: c; property: "ve"; to: 0; duration: 110 }
    Text { id: letra; text: c.dice; color: "white"; opacity: c.mira ? c.ve : 0; visible: opacity > 0.01; Behavior on opacity { NumberAnimation { duration: 120 } }
        x: c.i ? c.i.ex(800 - c.largo / 2 + c.corre + c.i.im.x) : 0; y: c.i ? c.i.ey(450) - height / 2 : 0; font { family: c.i ? c.i.familia : "Segoe UI"; pixelSize: Math.max(1, 32 * c.k); weight: Font.Medium; letterSpacing: -0.6 * c.k } }
    Repeater { model: ["foto", "video", "dron"]
        Item {
            id: u; required property string modelData; required property int index
            readonly property bool falta: c.falta(modelData)
            readonly property bool sobra: !c.cuenta && c._a[index] === 0 && !falta       // no trae de esos
            property real px: c.renglon[index]; Behavior on px { enabled: c.enSala && c.va > 0.02 && !!c.i && c.i.vivo; NumberAnimation { duration: 520; easing.type: Easing.OutQuint } }
            readonly property real cx: (800 + c.largo / 2 - 138 + 15 + c.corre + index * 54) * (1 - c.va) + (c.x0 + 12 + px) * c.va
            readonly property real cy: 450 * (1 - c.va) + c.y0 * c.va
            x: c.i ? c.i.ex(cx) : 0; y: c.i ? c.i.ey(cy) + (c.enSala && !c.viene && c.sala ? (1 - c.sala.g(1)) * 26 * c.k : 0) : 0
            opacity: c.ve * c.asoma * (sobra ? 0 : 1); visible: opacity > 0.01; Behavior on opacity { enabled: u.sobra; NumberAnimation { duration: 240 } }
            // (la luz pasa de uno al siguiente, y vuelta)
            readonly property real luz: c.cuenta ? Math.max(0, Math.sin(((c.late - index * 0.22 + 1) % 1) * Math.PI * 1.6)) : 0
            IslaIcono { x: -width / 2; y: -height / 2; nombre: u.modelData; tam: (30 - 6 * c.va) * c.k; color: u.falta ? "#F2B84B" : "white"; opacity: c.cuenta ? 0.34 + 0.66 * (((c.late - u.index * 0.22 + 1) % 1) < 0.625 ? u.luz : 0) : 0.62; Behavior on opacity { enabled: !c.cuenta; NumberAnimation { duration: 240 } } }
            Text { x: (12 + 9) * c.k; y: -height / 2; text: c.cifra(u.index); color: u.falta ? "#F2B84B" : "white"; opacity: c.luce * Math.min(1, c.va * 1.3); visible: opacity > 0.01      // (sin Behavior: con la cuenta en marcha volvía a empezar en cada cuadro y no se veían subir)
                font { family: c.i ? c.i.familia : "Segoe UI"; pixelSize: Math.max(1, 26 * c.k); weight: Font.Medium; features: ({ "tnum": 1 }) } }
        } }
}
