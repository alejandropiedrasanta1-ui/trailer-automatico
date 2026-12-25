// (25-dic, estilo «Isla») PASAR de una plantilla a otra encima de la foto: con la rueda o arrastrando. Va DETRÁS (z: -1): delante se queda los clics de los botones.
import QtQuick

Item {
    id: gesto
    property bool vivo: true
    signal pasa(int cuanto)
    property real suma: 0
    property real cuando: 0
    property bool hecho: false
    WheelHandler { enabled: gesto.vivo; acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        onWheel: function (w) {
            var ya = Date.now(); if (ya - gesto.cuando > 600) gesto.suma = 0
            gesto.suma += w.angleDelta.y || w.angleDelta.x
            if (Math.abs(gesto.suma) >= 100 && ya - gesto.cuando > 150) { gesto.pasa(gesto.suma > 0 ? -1 : 1); gesto.suma = 0; gesto.cuando = ya }
        } }
    DragHandler { enabled: gesto.vivo; target: null; yAxis.enabled: false; onActiveChanged: gesto.hecho = false
        onActiveTranslationChanged: if (!gesto.hecho && Math.abs(activeTranslation.x) > 46) { gesto.hecho = true; gesto.pasa(activeTranslation.x < 0 ? 1 : -1) } }
}
