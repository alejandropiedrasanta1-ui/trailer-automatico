// (25-dic, boceto 3 de la 1.9.148, elegido por la persona) LOS CRÉDITOS: al tocar el enlace de la esquina de Ajustes suben, como al final de una
// película, y las últimas líneas se colocan en la hoja que se abre (recursos/licencias/LICENCIAS.txt: todo lo que el programa lleva de otros).
// Sin letras: son líneas. Un clic, y se abre ya. Los dos estilos de ventana (Popup.qml, forma «creditos»).
import QtQuick

Item {
    id: cr
    property real e: 0.6                         // la escala de la ventana
    property string logo: ""
    property bool vivo: false                    // el aviso, abierto
    signal acabo()
    height: 640 * e; clip: true

    property real g: 0                           // por dónde va, 0-1
    function u(v) { return v * e }
    function mix(a, b, f) { return a + (b - a) * f }
    function suave(a, b) { var x = Math.max(0, Math.min(1, (g - a) / (b - a))); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(2 - 2 * x, 3) / 2 }
    // cada línea: [ancho, ¿es el oficio (gris y fina)?]. Las once últimas acaban en la hoja
    readonly property var filas: [[110, 1], [300, 0], [220, 0], [130, 1], [380, 0], [96, 1], [260, 0], [340, 0], [120, 1], [300, 0], [200, 0],
                                  [240, 0], [360, 0], [170, 1], [400, 0], [280, 0], [330, 0], [130, 1], [360, 0], [250, 0], [310, 0], [160, 0]]
    readonly property int dentro: 11             // desde cuál van a la hoja
    readonly property real paso: 46
    readonly property real sube: { var x = Math.min(1, g / 0.7); return x < 0.12 ? x * x / 0.24 : x > 0.8 ? 1 - Math.pow(1 - x, 2) / 0.4 * 1.0 : x - 0.06 }      // arranca y frena despacio; en medio, parejo
    readonly property real corre: mix(500, -(320 + 11 * paso) + 60, Math.max(0, Math.min(1, sube)))      // dónde va el logo (en la maqueta)
    readonly property real junta: suave(0.64, 0.86)
    NumberAnimation { id: an; target: cr; property: "g"; from: 0; to: 1; duration: 3600; onFinished: cr.acabo() }
    Timer { id: espera; interval: 320; onTriggered: an.start() }
    onVivoChanged: if (vivo) { g = 0; espera.restart() } else { espera.stop(); an.stop() }
    Component.onCompleted: if (vivo) espera.restart()

    // la hoja
    Rectangle {
        id: hoja
        width: cr.u(340); height: cr.u(452); radius: cr.u(26); antialiasing: true; color: "#FFFFFF"
        x: (cr.width - width) / 2; y: (cr.height - height) / 2 + cr.u(70) * (1 - cr.junta); opacity: Math.min(1, cr.junta * 1.5); visible: opacity > 0.01
    }
    Image { source: cr.logo; width: cr.u(132); height: width; x: (cr.width - width) / 2; y: cr.u(cr.corre); sourceSize: Qt.size(264, 264); mipmap: true; smooth: true
        readonly property real lejos: Math.abs(y + height / 2 - cr.height / 2) / (cr.height / 2); opacity: Math.max(0, Math.min(1, (1.08 - lejos) * 3)); visible: opacity > 0.01 }
    Repeater {
        model: cr.filas.length
        Rectangle {
            required property int index
            readonly property var f: cr.filas[index]
            readonly property int j: index - cr.dentro                          // cuál es de la hoja
            readonly property real q: j < 0 ? 0 : Math.max(0, Math.min(1, cr.junta * 1.5 - 0.05 * j))      // y se coloca una tras otra
            readonly property real yo: cr.u(cr.corre + 176 + index * cr.paso + (f[1] ? 10 : 0))
            readonly property real lejos: Math.abs(yo - cr.height / 2) / (cr.height / 2)
            height: cr.u(cr.mix(f[1] ? 11 : 17, j === 0 ? 20 : 11, q)); radius: height / 2; antialiasing: true
            width: cr.u(cr.mix(f[0], j === 0 ? 168 : j === 10 ? 150 : [264, 236, 258, 214, 262, 244, 206, 260, 232][Math.max(0, j - 1) % 9], q))
            x: cr.mix((cr.width - width) / 2, hoja.x + cr.u(38), q)
            y: cr.mix(yo, hoja.y + cr.u(j === 0 ? 48 : 60 + 34 * j), q)
            color: Qt.rgba(cr.mix(1, j === 0 ? 0.07 : 0.82, q), cr.mix(1, j === 0 ? 0.07 : 0.82, q), cr.mix(1, j === 0 ? 0.08 : 0.84, q), 1)
            opacity: cr.mix(Math.max(0, Math.min(1, (1.02 - lejos) * 1.9)) * (f[1] ? 0.42 : 0.94), 1, q); visible: opacity > 0.01
        }
    }
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { an.stop(); cr.acabo() } }
    Accessible.role: Accessible.Graphic; Accessible.name: qsTr("Créditos")
}
