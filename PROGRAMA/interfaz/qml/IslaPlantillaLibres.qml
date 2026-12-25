// (25-dic, estilo «Isla») LAS FOTOS LIBRES del programa en grande (recursos/isla_fotos: 12 de boda, 1280 px, Unsplash): lo que se enseña sin evento.
//   IslaPlantillaLibres { id: libres }      libres.lista = ["file:///…/boda_14.jpg", …]      libres.dePie = las que aguantan un recorte 9:16
import QtQuick

QtObject {
    // junto al programa instalado (qml/ y recursos/ en la misma carpeta) o en el código (interfaz/qml)
    readonly property string base: { var b = Qt.resolvedUrl("./").toString(); return b + (/\/interfaz\/qml\/$/.test(b) ? "../../" : "../") + "recursos/isla_fotos/" }
    function url(n) { return base + "boda_" + n + ".jpg" }
    readonly property var lista: ["14", "10", "17", "13", "09", "05", "18", "01", "11", "07", "16", "12"].map(function (n) { return url(n) })
    readonly property var dePie: ["10", "14", "13", "09", "18", "01", "17", "11", "12"].map(function (n) { return url(n) })
}
