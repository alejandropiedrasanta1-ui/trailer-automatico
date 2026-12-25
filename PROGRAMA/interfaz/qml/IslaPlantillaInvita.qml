// (25-dic, estilo «Isla») SIN PLANTILLAS: una frase y un botón. Mientras el programa hace las suyas (prepara), cuál va.
import QtQuick

Item {
    id: inv
    property string prepara: ""
    property bool vivo: true
    property real k: 1
    property real tam: 54
    property string familia: "Segoe UI"
    readonly property bool haciendo: prepara !== ""
    // «Automático 1: música de… · lleva 0:12» -> traducible y más corto: «Automático 1: música de… · 0:12»
    readonly property string cual: { var m = /^(.*?)\s*·\s*lleva (\d+:\d\d)$/.exec(prepara), t = m ? m[1] : prepara, q = /^([^:]+): (.+)$/.exec(t); return (q ? qsTr(q[1]) + ": " + qsTr(q[2]) : qsTr(t)) + (m ? "  ·  " + m[2] : "") }
    signal clic()
    height: boton.y + boton.height
    Text { id: frase; width: parent.width; text: inv.haciendo ? qsTr("Preparando tus plantillas") : qsTr("Sube un video que te guste"); color: "white"; wrapMode: Text.WordWrap; lineHeight: 0.96
        font { family: inv.familia; pixelSize: Math.max(1, inv.tam * inv.k); weight: Font.DemiBold; letterSpacing: -0.033 * inv.tam * inv.k } }
    Row { id: detalle; visible: inv.haciendo; y: frase.height + 18 * inv.k; spacing: 16 * inv.k
        IslaPuntos { anchors.verticalCenter: parent.verticalCenter; k: inv.k * 0.8; vivo: inv.vivo && inv.haciendo }
        Text { width: inv.width - 70 * inv.k; text: inv.cual; color: "#8E8E95"; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; font { family: inv.familia; pixelSize: Math.max(1, 21 * inv.k); weight: Font.Medium } } }
    IslaBoton { id: boton; y: (inv.haciendo ? detalle.y + detalle.height : frase.height) + 30 * inv.k; width: parent.width; height: 88 * inv.k; k: inv.k; familia: inv.familia; tam: 30; icono: "subir"; texto: qsTr("Elegir video"); encendido: !inv.haciendo; gris: "white"; onClic: inv.clic() }
}
