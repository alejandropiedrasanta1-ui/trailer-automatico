// (24-dic, la persona: «menos texto, motion graphics») UNA FOTO PEQUEÑA de las demostraciones (Ajustes, Horizontal, Vertical) y lo
// que le pasa: ruido, desenfoque, movida, a cuadritos, otra luz (foto_demo.frag). Las fotos son las del Inicio (recursos/inicio_fotos,
// Unsplash, licencia libre): ninguna es de un cliente.
//   FotoDemo { width: 208; height: 117; foto: "boda_07"; grano: 1 - t }
import QtQuick

Item {
    id: fd
    property string foto: ""
    property real radio: 8
    property real zoom: 1
    property real sx: 0.5
    property real sy: 0.42             // (las caras van arriba)
    property real borroso: 0
    property real estela: 0
    property real bloque: 0
    property real grano: 0
    property real semilla: 1
    property real luz: 1
    property real gris: 0
    property real corte: 0
    property vector2d franja: Qt.vector2d(0, 1)     // solo un trozo, a lo alto, de la foto entera (con razonFranja = su ancho / alto)
    property real razonFranja: 0
    property var tinte: Qt.vector4d(1, 1, 1, 0)
    property color filo: Qt.rgba(1, 1, 1, 0.16)
    property int grande: 420           // de cuántos píxeles se lee
    // junto al programa instalado (qml/ y recursos/ en la misma carpeta) o en el código (interfaz/qml)
    readonly property string base: { var b = Qt.resolvedUrl("./").toString(); return b + (/\/interfaz\/qml\/$/.test(b) ? "../../" : "../") + "recursos/inicio_fotos/" }
    readonly property bool lista: im.status === Image.Ready
    // (no «asynchronous»: ese hilo va detrás de todos y, con el equipo ocupado armando, una foto de 30 KB tardaba segundos en salir)
    Image { id: im; visible: false; mipmap: true; sourceSize.width: fd.grande
        source: fd.foto === "" ? "" : fd.base + fd.foto + ".jpg" }
    Rectangle { anchors.fill: parent; radius: fd.radio; color: "#12191B"; visible: !fd.lista }
    ShaderEffect {
        anchors.fill: parent; visible: fd.lista
        property var src: im
        readonly property real radio: Math.min(fd.radio, width / 2, height / 2)
        readonly property real razon: im.implicitWidth / Math.max(1, im.implicitHeight)
        readonly property real px: Math.max(1, im.implicitWidth)
        readonly property real zoom: fd.zoom
        readonly property real sx: fd.sx
        readonly property real sy: fd.sy
        readonly property real borroso: fd.borroso
        readonly property real estela: fd.estela
        readonly property real bloque: fd.bloque
        readonly property real grano: fd.grano
        readonly property real semilla: fd.semilla
        readonly property real luz: fd.luz
        readonly property real gris: fd.gris
        readonly property real corte: fd.corte
        readonly property real fa: fd.franja.x
        readonly property real fb: fd.franja.y
        readonly property real rf: fd.razonFranja
        readonly property vector4d tinte: fd.tinte
        fragmentShader: "foto_demo.frag.qsb"
    }
    Rectangle { anchors.fill: parent; radius: fd.radio; color: "transparent"; border.width: 1; border.color: fd.filo; antialiasing: true }
}
