// (22-dic) Una tilde que se dibuja de un trazo: f = 0 nada, f = 1 puesta.
import QtQuick

Item {
    id: ti
    property real f: 1
    property color tono: "#E2B04F"
    width: 18; height: 18
    function seg(v, a, b) { return Math.max(0, Math.min(1, (v - a) / (b - a))) }
    Rectangle { x: 1; y: 9; height: 2.6; radius: 1.3; antialiasing: true; color: ti.tono; width: 7.4 * ti.seg(ti.f, 0, 0.4)
        transformOrigin: Item.Left; rotation: 45; visible: ti.f > 0.01 }
    Rectangle { x: 6; y: 14.2; height: 2.6; radius: 1.3; antialiasing: true; color: ti.tono; width: 14.4 * ti.seg(ti.f, 0.4, 1)
        transformOrigin: Item.Left; rotation: -52; visible: ti.f > 0.4 }
}
