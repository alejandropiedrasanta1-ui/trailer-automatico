// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») CÓMO VA ALGO, sin escribirlo («En espera», «Armando…»,
// «Listo», «42 %»). El mismo aro en todas las páginas:
//   espera  un aro fino y apagado         va   el arco de oro que avanza (f 0-1; f < 0 = no se sabe cuánto: gira)
//   listo   el aro se cierra, se llena y se traza la palomita        mal  rojo, con su cruz y un temblor
//   Aro { width: raiz.u(28); height: width; estado: "va"; f: 0.42; vivo: raiz.vivo }
import QtQuick
import QtQuick.Shapes

Item {
    id: aro
    property string estado: "espera"
    property real f: 0
    property bool vivo: true
    property color oro: "#E2B04F"
    property color bien: "#5CD69A"
    property color rojo: "#E5534B"
    property real grosor: Math.max(1.5, width * 0.095)
    property bool estalla: true          // (29-dic, 3260) al cerrarse con su palomita
    property string icono: ""            // lo que lleva dentro mientras espera o avanza (opcional)
    readonly property bool _calma: typeof quieto !== "undefined" && quieto
    readonly property bool _anima: vivo && !_calma
    property real _f: 0                  // el arco, suavizado
    property real _lleno: 0              // 0-1: el disco de «listo» o «mal»
    property real _traza: 0              // 0-1: la palomita o la cruz
    implicitWidth: 28; implicitHeight: 28
    function _pon(ya) {
        var fin = estado === "listo" || estado === "mal"
        var meta = estado === "va" ? Math.max(0, Math.min(1, f)) : fin ? 1 : 0
        if (ya || !_anima) { avanza.stop(); cierra.stop(); _f = meta; _lleno = fin ? 1 : 0; _traza = fin ? 1 : 0; return }
        if (fin) { avanza.stop(); if (_lleno < 1 && !cierra.running) cierra.restart(); return }
        cierra.stop(); _lleno = 0; _traza = 0
        if (Math.abs(meta - _f) > 0.0005) { avanza.to = meta; avanza.restart() } else avanza.stop()      // (dos cambios en el mismo instante: el de antes seguía y lo dejaba lleno)
    }
    onEstadoChanged: _pon(false)
    onFChanged: if (estado === "va") _pon(false)
    Component.onCompleted: _pon(true)
    NumberAnimation { id: avanza; target: aro; property: "_f"; duration: 420; easing.type: Easing.OutCubic }
    SequentialAnimation {
        id: cierra
        NumberAnimation { target: aro; property: "_f"; to: 1; duration: 260; easing.type: Easing.OutCubic }
        ScriptAction { script: if (aro.estalla && aro.estado === "listo") chispaA.da() }
        ParallelAnimation {
            NumberAnimation { target: aro; property: "_lleno"; to: 1; duration: 240; easing.type: Easing.OutCubic }
            NumberAnimation { target: aro; property: "_traza"; to: 1; duration: 320; easing.type: Easing.InOutCubic }
            SequentialAnimation {
                NumberAnimation { target: aro; property: "scale"; to: 1.14; duration: 110; easing.type: Easing.OutQuad }
                NumberAnimation { target: aro; property: "scale"; to: 1; duration: 300; easing.type: Easing.OutBack; easing.overshoot: 2 }
            }
            SequentialAnimation {
                NumberAnimation { target: tiembla; property: "x"; to: aro.estado === "mal" ? aro.width * 0.16 : 0; duration: 55 }
                NumberAnimation { target: tiembla; property: "x"; to: aro.estado === "mal" ? -aro.width * 0.12 : 0; duration: 80 }
                NumberAnimation { target: tiembla; property: "x"; to: 0; duration: 100; easing.type: Easing.OutQuad }
            }
        }
    }
    transform: Translate { id: tiembla }
    readonly property color _c: estado === "mal" ? rojo : estado === "listo" ? bien : oro
    Estallido { id: chispaA; anchors.centerIn: parent; width: Math.min(620, Math.max(90, aro.width * 4.4)); height: width; n: 16; uno: aro.bien; dos: "#F4FFF9"; vivo: aro._anima }
    Arco { anchors.fill: parent; grosor: aro.grosor; color: "white"; opacity: aro.estado === "espera" ? 0.2 : 0.12; inicio: -90; barrido: 360 }
    Arco { anchors.fill: parent; grosor: aro.grosor; color: aro._c; visible: aro._f > 0.002; inicio: -90; barrido: 360 * aro._f }
    Arco {      // no se sabe cuánto falta: un trozo que gira
        anchors.fill: parent; grosor: aro.grosor; color: aro.oro
        visible: aro.estado === "va" && aro.f < 0; inicio: -90; barrido: 80
        RotationAnimation on rotation { running: aro.estado === "va" && aro.f < 0 && aro._anima && aro.visible; loops: Animation.Infinite; from: 0; to: 360; duration: 1100 }
    }
    Rectangle { anchors.centerIn: parent; width: (parent.width - aro.grosor) * aro._lleno; height: width; radius: width / 2; color: aro._c; opacity: 0.2 * aro._lleno }
    Image {
        visible: aro.icono !== "" && aro._traza < 0.02
        anchors.centerIn: parent; width: Math.round(parent.width * 0.5); height: width; opacity: aro.estado === "espera" ? 0.4 : 1
        source: aro.icono === "" ? "" : "image://icono/" + aro.icono + "/FFFFFF/" + Math.max(8, width); sourceSize: Qt.size(width * 2, height * 2); smooth: true
    }
    Shape {     // la palomita (o la cruz), que se traza
        id: marca
        anchors.fill: parent; visible: aro._traza > 0.01
        readonly property real s: width
        readonly property bool x_: aro.estado === "mal"
        function en(ax, ay, bx, by, t) { return Qt.point((ax + (bx - ax) * t) * s, (ay + (by - ay) * t) * s) }
        readonly property real t1: Math.min(1, aro._traza / 0.4)
        readonly property real t2: Math.max(0, (aro._traza - 0.4) / 0.6)
        readonly property point p1: x_ ? en(0.36, 0.36, 0.64, 0.64, t1) : en(0.31, 0.52, 0.45, 0.65, t1)
        readonly property point p2: x_ ? en(0.64, 0.36, 0.36, 0.64, t2) : en(0.45, 0.65, 0.70, 0.38, t2)
        ShapePath {
            strokeColor: aro._c; strokeWidth: aro.grosor * 1.05; fillColor: "transparent"; capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
            startX: marca.s * (marca.x_ ? 0.36 : 0.31); startY: marca.s * (marca.x_ ? 0.36 : 0.52)
            PathLine { x: marca.p1.x; y: marca.p1.y }
        }
        ShapePath {
            strokeColor: marca.t2 > 0 ? aro._c : "transparent"; strokeWidth: aro.grosor * 1.05; fillColor: "transparent"; capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
            startX: marca.s * (marca.x_ ? 0.64 : 0.45); startY: marca.s * (marca.x_ ? 0.36 : 0.65)
            PathLine { x: marca.p2.x; y: marca.p2.y }
        }
    }
}
