// (25-dic, estilo «Isla») LAS FOTOS LIBRES del programa en grande (recursos/isla_fotos: 12 de boda, 1280 px, Unsplash): lo que se enseña sin evento.
//   IslaPlantillaLibres { id: libres }      libres.lista = ["file:///…/boda_14.jpg", …]      libres.dePie = las que aguantan un recorte 9:16
import QtQuick

QtObject {
    // junto al programa instalado (qml/ y recursos/ en la misma carpeta) o en el código (interfaz/qml)
    readonly property string base: { var b = Qt.resolvedUrl("./").toString(); return b + (/\/interfaz\/qml\/$/.test(b) ? "../../" : "../") + "recursos/isla_fotos/" }
    function url(n) { return base + "boda_" + n + ".jpg" }
    // a qué altura del ancho están los novios (0-1): al recortar de pie, ahí se mira. Las del evento, en medio
    readonly property var _donde: ({ "01": 0.57, "05": 0.6, "07": 0.7, "09": 0.5, "10": 0.45, "11": 0.42, "12": 0.51, "13": 0.45, "14": 0.53, "16": 0.7, "17": 0.42, "18": 0.42 })
    function novios(u) { var m = /boda_(\d\d)\.jpg$/.exec(String(u)); return m && _donde[m[1]] !== undefined ? _donde[m[1]] : 0.5 }
    readonly property var lista: ["14", "10", "17", "13", "09", "05", "18", "01", "11", "07", "16", "12"].map(function (n) { return url(n) })
    readonly property var dePie: ["10", "14", "13", "09", "18", "01", "17", "11", "12"].map(function (n) { return url(n) })
}
