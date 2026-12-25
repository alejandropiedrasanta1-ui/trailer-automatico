// (25-dic, estilo «Isla») LAS FOTOS LIBRES del programa en grande (recursos/isla_fotos: 12 de boda, 1280 px, Unsplash): lo que se enseña sin evento.
//   IslaPlantillaLibres { id: libres }      libres.lista = ["file:///…/boda_14.jpg", …]      libres.dePie = las que aguantan un recorte 9:16
import QtQuick

QtObject {
    // junto al programa instalado (qml/ y recursos/ en la misma carpeta) o en el código (interfaz/qml)
    readonly property string base: { var b = Qt.resolvedUrl("./").toString(); return b + (/\/interfaz\/qml\/$/.test(b) ? "../../" : "../") + "recursos/isla_fotos/" }
    function url(n) { return base + "boda_" + n + ".jpg" }
    // dónde están los novios en cada una (sus caras, sus manos o el ramo): [x, y, ancho, alto] de 0 a 1. De las del evento lo dice el análisis (Isla.qml, novios)
    readonly property var _caja: ({ "01": [0.49, 0.46, 0.17, 0.2], "05": [0.54, 0.12, 0.18, 0.26], "07": [0.64, 0.47, 0.11, 0.11], "09": [0.43, 0.09, 0.16, 0.16], "10": [0.374, 0.205, 0.208, 0.252], "11": [0.32, 0.08, 0.17, 0.184],
        "12": [0.475, 0.72, 0.065, 0.13], "13": [0.36, 0.4, 0.22, 0.24], "14": [0.47, 0.29, 0.11, 0.13], "16": [0.55, 0.22, 0.28, 0.42], "17": [0.35, 0.29, 0.11, 0.12], "18": [0.34, 0.18, 0.17, 0.17] })
    function caja(u) { var m = /boda_(\d\d)\.jpg$/.exec(String(u)); return m && _caja[m[1]] || null }
    readonly property var lista: ["14", "10", "17", "13", "09", "05", "18", "01", "11", "07", "16", "12"].map(function (n) { return url(n) })
    readonly property var dePie: ["10", "14", "13", "09", "18", "01", "17", "11", "12"].map(function (n) { return url(n) })
}
