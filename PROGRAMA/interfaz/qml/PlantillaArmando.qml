// (24-dic, la persona: «menos texto, motion graphics») UNA PLANTILLA QUE SE ARMA, mientras el programa prepara las suyas la primera
// vez (minutos): sus cortes caen uno a uno, a compás, y hacen la carta; al completarse se va al mazo y empieza la siguiente. Decía
// «Preparando tus plantillas · Automático 1: música de la plantilla «BODA 14» · lleva 0:22». Las fotos, las del Inicio (libres). Con
// «menos movimiento», la carta ya hecha.
//   PlantillaArmando { width: 900; height: 620; vivo: raiz.activa }
import QtQuick

Item {
    id: pa
    property bool vivo: true
    readonly property bool _calma: typeof quieto !== "undefined" && quieto
    readonly property bool anda: vivo && visible && !_calma
    property real t: 0.76                   // 0-1: la carta de ahora (parada, entera y con su ▶)
    property int cual: 0
    property real _ant: 0
    readonly property var fotos: ["xv_28", "xv_27", "xv_20", "xv_31", "xv_33", "xv_26", "xv_29", "xv_23"]
    // cada corte, de abajo arriba, y el golpe en que cae (largo · corto corto · medio · corto corto · largo)
    readonly property var cortes: [[0, 0.23, 0.02], [0.23, 0.33, 0.13], [0.33, 0.42, 0.18], [0.42, 0.62, 0.24], [0.62, 0.71, 0.36], [0.71, 0.81, 0.41], [0.81, 1, 0.47]]
    function seg(a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function suave(a, b) { var x = seg(a, b); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2 }
    NumberAnimation on t { running: pa.anda; from: 0; to: 1; duration: 3800; loops: Animation.Infinite }
    onTChanged: { if (t < _ant - 0.5) cual = (cual + 1) % fotos.length; _ant = t }
    onAndaChanged: if (!anda) t = 0.76

    readonly property real alto: Math.min(height, width * 0.62 * 16 / 9)
    readonly property real ancho: alto * 9 / 16
    readonly property real cx: (width - ancho * 1.24) / 2
    readonly property real se_va: suave(0.82, 1)            // de la mesa al mazo: todas se corren un puesto

    // el mazo: la de ahora cuando ya está hecha (puesto 0) y las de antes, detrás, como en la página
    Repeater { model: 4
        FotoDemo {
            readonly property int hace: 3 - index           // cuántas cartas hace que se armó
            readonly property real p: hace + pa.se_va
            readonly property bool hoy: hace === 0
            width: pa.ancho; height: pa.alto; radio: width * 0.074; grande: 420; foto: pa.fotos[(pa.cual + pa.fotos.length * 2 - hace) % pa.fotos.length]
            x: pa.cx + pa.ancho * 0.125 * p; y: (pa.height - height) / 2 + pa.alto * 0.006 * p; rotation: 4.2 * p; scale: 1 - 0.055 * p; transformOrigin: Item.Bottom
            luz: Math.max(0.16, 1 - 0.34 * p) + (hoy ? 0.45 * Math.sin(Math.PI * pa.seg(0.6, 0.74)) : 0)
            opacity: hoy ? pa.seg(0.6, 0.65) : p > 3 ? Math.max(0, 4 - p) : 1; visible: opacity > 0.01; filo: Qt.rgba(1, 1, 1, 0.3)
            Rectangle { readonly property real b: pa.seg(0.64, 0.75) - 1
                anchors.centerIn: parent; width: parent.width * 0.25; height: width; radius: width / 2; antialiasing: true; color: "#E2B04F"; visible: parent.hoy && scale > 0.01
                scale: pa.t < 0.64 ? 0 : (1 + 2.4 * b * b * b + 1.4 * b * b) * (1 - pa.se_va)
                Image { anchors.centerIn: parent; anchors.horizontalCenterOffset: parent.width * 0.04; width: Math.round(parent.width * 0.42); height: width; mipmap: true
                    source: "image://icono/play/1A1407/32"; sourceSize: Qt.size(128, 128) } } }
    }
    // el hueco de la que se arma y sus cortes, que caen
    Item {
        id: carta
        width: pa.ancho; height: pa.alto; x: pa.cx; y: (pa.height - height) / 2; opacity: Math.min(pa.seg(0, 0.05), 1 - pa.seg(0.62, 0.67)); visible: opacity > 0.01
        Rectangle { anchors.fill: parent; radius: width * 0.074; antialiasing: true; color: "#EE0C1011"; border.width: 1.6; border.color: Qt.rgba(1, 1, 1, 0.24) }
        Repeater { model: pa.cortes
            Item {
                readonly property real x_: pa.seg(modelData[2], modelData[2] + 0.095)
                readonly property real cae: x_ < 0.74 ? x_ * x_ / 0.5476 : 1 - 0.045 * Math.sin(Math.PI * (x_ - 0.74) / 0.26)
                width: carta.width; height: carta.height * (modelData[1] - modelData[0]) - 2; y: carta.height * (1 - modelData[1]) - carta.height * 0.5 * (1 - cae)
                opacity: Math.min(1, x_ * 4); visible: opacity > 0.01
                FotoDemo { anchors.fill: parent; radio: 6; grande: 420; foto: pa.fotos[pa.cual]; franja: Qt.vector2d(1 - modelData[1], 1 - modelData[0]); razonFranja: 9 / 16; filo: Qt.rgba(1, 1, 1, 0.12) }
                Rectangle { anchors.top: parent.bottom; width: parent.width; height: 3; radius: 1.5; color: "#E2B04F"; opacity: parent.x_ < 0.74 ? 0 : 1 - pa.seg(modelData[2] + 0.1, modelData[2] + 0.24) } } }
    }
}
