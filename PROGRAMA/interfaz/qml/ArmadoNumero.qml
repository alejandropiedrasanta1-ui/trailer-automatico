// (22-dic) Un número que cuenta hasta su valor (y de ahí al siguiente). Con cifras del mismo ancho: no tiembla al contar.
// (24-dic) Los miles, con su punto («4.788»): como los dice el resto del programa (progreso._miles).
import QtQuick

Text {
    id: an
    property real valor: 0
    property bool vivo: true
    property int dura: 700
    property int decimales: 0
    property string antes: ""
    property string detras: ""
    property real v: 0
    property bool _listo: false
    // (29-dic, 3260) la cifra que cambia da un salto corto (si cambia sin parar, uno a la vez)
    property real _k: 1
    transform: Scale { origin.x: an.width / 2; origin.y: an.height / 2; xScale: an._k; yScale: an._k }
    SequentialAnimation { id: brinca
        NumberAnimation { target: an; property: "_k"; to: 1.14; duration: 130; easing.type: Easing.OutQuad }
        NumberAnimation { target: an; property: "_k"; to: 1; duration: 420; easing.type: Easing.OutBack; easing.overshoot: 2 } }
    onValorChanged: _ir()
    Component.onCompleted: { _listo = true; _ir() }
    function _ir() {
        if (!_listo) return
        cuenta.stop()
        if (vivo && dura > 0 && Math.abs(valor - v) > 0.0001) { cuenta.from = v; cuenta.to = valor; cuenta.restart()
            if (!brinca.running && (typeof pulido === "undefined" || pulido.m3260 !== false)) brinca.restart() } else v = valor
    }
    function desdeCero() { cuenta.stop(); v = 0; _ir() }
    NumberAnimation { id: cuenta; target: an; property: "v"; duration: an.dura; easing.type: Easing.OutCubic }
    text: antes + (decimales > 0 || v < 999.5 ? v.toFixed(decimales) : v.toFixed(0).replace(/\B(?=(\d{3})+$)/g, ".")) + detras
    color: "#F4F5F5"
    font.features: ({ "tnum": 1 })
}
