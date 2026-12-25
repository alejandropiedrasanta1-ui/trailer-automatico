// (25-dic, estilo «Isla») SIN PLANTILLAS: una frase y un botón. Mientras el programa hace las suyas (prepara), en vez de contarlo se ve: la música, en
// barras, y la cabeza que la recorre poniendo los cortes; debajo, cuál va y su reloj.
import QtQuick

Item {
    id: inv
    property string prepara: ""
    property bool vivo: true
    property real k: 1
    property real tam: 54
    property string familia: "Segoe UI"
    readonly property bool haciendo: prepara !== ""
    // «Automático 1: música de… · lleva 0:12» -> «Automático 1  ·  0:12»
    readonly property string cual: { var m = /^(.*?)\s*·\s*lleva (\d+:\d\d)$/.exec(prepara), t = m ? m[1] : prepara, q = /^([^:]+): (.+)$/.exec(t); return (q ? qsTr(q[1]) : "") + (q && m ? "  ·  " : "") + (m ? m[2] : "") }
    signal clic()
    height: boton.y + boton.height
    Text { id: frase; width: parent.width; text: inv.haciendo ? qsTr("Preparando") : qsTr("Sube un video que te guste"); color: "white"; wrapMode: Text.WordWrap; lineHeight: 0.96
        font { family: inv.familia; pixelSize: Math.max(1, inv.tam * inv.k); weight: Font.DemiBold; letterSpacing: -0.033 * inv.tam * inv.k } }
    Item {
        id: ondas
        readonly property int n: 26
        readonly property var altos: [0.34, 0.5, 0.42, 0.74, 0.9, 0.6, 0.46, 0.7, 1, 0.8, 0.52, 0.38, 0.62, 0.86, 0.96, 0.7, 0.5, 0.42, 0.66, 0.92, 0.78, 0.56, 0.4, 0.6, 0.48, 0.32]
        readonly property var cortes: [4, 8, 14, 19, 23]        // donde cae un corte
        property real v: 0
        visible: inv.haciendo; y: frase.height + 26 * inv.k; width: parent.width; height: 84 * inv.k
        NumberAnimation on v { running: ondas.visible && inv.vivo && !(typeof quieto !== "undefined" && quieto); loops: Animation.Infinite; from: 0; to: 1.25; duration: 4200 }
        Repeater {
            model: ondas.n
            Rectangle {
                required property int index
                readonly property bool corte: ondas.cortes.indexOf(index) >= 0
                readonly property real pasa: Math.max(0, ondas.v * ondas.n - index)      // hace cuánto pasó la cabeza (en barras)
                readonly property real golpe: pasa > 0 ? Math.exp(-pasa / (corte ? 5 : 2)) : 0
                width: Math.max(2, 5 * inv.k); radius: width / 2; antialiasing: true
                height: ondas.height * ondas.altos[index] * (0.72 + 0.28 * golpe); x: (ondas.width - width) * index / (ondas.n - 1); y: (ondas.height - height) / 2
                color: corte && pasa > 0 ? "white" : Qt.rgba(1, 1, 1, 0.22 + 0.5 * golpe)
            }
        }
        Rectangle { width: Math.max(2, 4 * inv.k); radius: width / 2; height: parent.height + 20 * inv.k; y: -10 * inv.k; color: "white"; x: ondas.width * Math.min(1, ondas.v); opacity: ondas.v >= 1 || ondas.v <= 0 ? 0 : 1 }
    }
    Row { id: detalle; visible: inv.haciendo; y: ondas.y + ondas.height + 20 * inv.k; spacing: 16 * inv.k
        Text { width: inv.width; text: inv.cual; color: "#9A9AA1"; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; font { family: inv.familia; pixelSize: Math.max(1, 22 * inv.k); weight: Font.Medium } } }
    IslaBoton { id: boton; y: (inv.haciendo ? detalle.y + detalle.height : frase.height) + 30 * inv.k; width: parent.width; height: 88 * inv.k; k: inv.k; familia: inv.familia; tam: 32; icono: "subir"; texto: qsTr("Elegir video"); encendido: !inv.haciendo; gris: "white"; onClic: inv.clic() }
}
