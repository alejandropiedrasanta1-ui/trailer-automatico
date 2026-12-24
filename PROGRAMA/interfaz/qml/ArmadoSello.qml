// (22-dic) El sello del juez: cae de golpe sobre el cuadro, girado, y se queda.
import QtQuick

Item {
    id: se
    property string texto: "FUERA"
    property string letra: "Segoe UI"
    property color tono: "#E0523F"
    property int tam: 40
    property bool vivo: true
    property real f: 0                 // 0 = no está · 1 = puesto
    signal cayo()
    width: t.implicitWidth + tam * 0.9; height: tam * 1.55
    visible: f > 0.01
    opacity: Math.min(1, f * 1.6)
    scale: 1 + 0.9 * (1 - f)
    rotation: -8
    function poner() { if (vivo) cae.restart(); else { f = 1; cayo() } }
    function quitar() { cae.stop(); f = 0 }
    SequentialAnimation {
        id: cae
        NumberAnimation { target: se; property: "f"; from: 0; to: 1; duration: 190; easing.type: Easing.InCubic }
        ScriptAction { script: se.cayo() }
    }
    Rectangle { anchors.fill: parent; radius: 8; color: "#66100605"; border.width: Math.max(3, se.tam * 0.1); border.color: se.tono; antialiasing: true }
    Text { id: t; anchors.centerIn: parent; text: se.texto; color: se.tono
        font.family: se.letra; font.pixelSize: se.tam; font.weight: Font.Black; font.letterSpacing: se.tam * 0.14 }
}
