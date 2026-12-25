// (25-dic, estilo «Isla») TODAS LAS PLANTILLAS en una fila. Si no caben, se desliza con la rueda, arrastrando o pasando con las flechas: la que se
// mira (sobre) queda siempre a la vista, y su aro —uno solo— viaja de una a otra. Por los lados se pierde en el negro.
import QtQuick

Item {
    id: tira
    default property alias piezas: caja.data
    property Item sobre: null
    property real k: 1
    property real aire: 13
    property real esquina: 0                     // radio del aro (0 = redondo)
    property bool vivo: true
    readonly property real margen: 8 * k         // el aro no se corta
    readonly property real largo: caja.width + 2 * margen
    readonly property real tope: Math.max(0, largo - width)
    property real meta: 0
    function lleva(x, ms) {
        viaja.stop(); meta = Math.max(0, Math.min(tope, x))
        if (!vivo || ms <= 0) corre.contentX = meta; else { viaja.duration = ms; viaja.to = meta; viaja.start() }
    }
    function asoma(ms) { if (sobre) lleva(margen + sobre.x + sobre.width / 2 - width / 2, ms) }
    onSobreChanged: asoma(620)
    onTopeChanged: asoma(0)
    NumberAnimation { id: viaja; target: corre; property: "contentX"; easing.type: Easing.OutQuint }
    Flickable {
        id: corre; anchors.fill: parent; contentWidth: tira.largo; contentHeight: height; flickableDirection: Flickable.HorizontalFlick; boundsBehavior: Flickable.StopAtBounds; interactive: tira.tope > 0; clip: tira.tope > 0
        onDragStarted: viaja.stop()
        Rectangle {
            visible: tira.sobre !== null; x: tira.sobre ? caja.x + tira.sobre.x - 5 * tira.k : 0; width: tira.sobre ? tira.sobre.width + 10 * tira.k : 0; height: tira.sobre ? tira.sobre.height + 10 * tira.k : 0; anchors.verticalCenter: parent.verticalCenter
            radius: tira.esquina > 0 ? tira.esquina : height / 2; color: "transparent"; antialiasing: true; border { width: 2.2 * tira.k; color: "white" }
            Behavior on x { enabled: tira.vivo; NumberAnimation { duration: 620; easing.type: Easing.OutQuint } }
            Behavior on width { enabled: tira.vivo; NumberAnimation { duration: 620; easing.type: Easing.OutQuint } }
        }
        Row { id: caja; x: tira.margen; anchors.verticalCenter: parent.verticalCenter; spacing: tira.aire * tira.k }
    }
    WheelHandler { enabled: tira.tope > 0; acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        onWheel: function (w) { tira.lleva((viaja.running ? tira.meta : corre.contentX) - (w.angleDelta.y || w.angleDelta.x) * 1.5 * tira.k, 420) } }
    Repeater { model: 2
        Rectangle { required property int index; x: index ? tira.width - width : 0; width: 74 * tira.k; height: tira.height; opacity: (index ? corre.contentX < tira.tope - 1 : corre.contentX > 1) ? 1 : 0; visible: opacity > 0.01; Behavior on opacity { NumberAnimation { duration: 200 } }
            gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: index ? 1 : 0; color: "#FF000000" } GradientStop { position: index ? 0 : 1; color: "#00000000" } } } }
}
