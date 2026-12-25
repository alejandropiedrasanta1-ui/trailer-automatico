// (25-dic, estilo «Isla») EL SELLO: un redondo blanco con su dibujo, que se traza al llegar. La palomita de lo que pasa, la cruz de lo que no, o lo que
// se oye. Cada `cuenta` nueva lo vuelve a trazar; sin `icono`, se va.
import QtQuick

Item {
    id: s
    property real k: 1
    property real lado: 88
    property string icono: ""
    property int cuenta: 0
    property bool oscuro: false          // lo que no sirve: negro, con el dibujo en blanco
    property bool quieta: false
    property real f: 0
    property string _puesto: ""
    width: lado * k; height: width; visible: f > 0.004; opacity: Math.min(1, f * 2.2); scale: 0.82 + 0.18 * f
    function _llega() { if (icono === "") { se.stop(); if (f > 0) va.restart(); return } va.stop(); _puesto = icono; if (quieta) f = 1; else se.restart() }
    onCuentaChanged: _llega()
    onIconoChanged: _llega()
    Component.onCompleted: _llega()
    NumberAnimation { id: se; target: s; property: "f"; from: 0; to: 1; duration: 460; easing.type: Easing.OutCubic }
    NumberAnimation { id: va; target: s; property: "f"; to: 0; duration: 180; easing.type: Easing.InQuad }
    Rectangle { anchors.fill: parent; radius: width / 2; antialiasing: true; color: s.oscuro ? "#D9101012" : "white" }
    IslaIcono { anchors.centerIn: parent; nombre: s._puesto; tam: s.lado * 0.48 * s.k; grosor: 2.1; dibuja: s.f; color: s.oscuro ? "white" : "black" }
}
