// (25-dic, estilo «Isla», la persona: «agrega más motion graphics») LO QUE HACE UN AJUSTE, visto y no contado. Al encenderlo, su icono crece hasta
// ser una foto que llena la casilla, a la foto le pasa lo que ese ajuste arregla, y vuelve a ser el icono. Los que no van de imagen (la caché,
// la API, el celular…) no llevan foto: es el propio icono el que crece y lo hace en grande (con: "").
//   IslaGestoDemo { clave: "ruido"; k: a.k; radio: 30; icono: Qt.rect(26, 24, 30, 30) }     empieza sola, dura unos 2 s y avisa: acabo()
import QtQuick
import "isla_iconos.js" as I

Item {
    id: de
    property string clave: ""
    property real k: 1
    property real radio: 30
    property rect icono: Qt.rect(26, 24, 30, 30)
    property int dura: 1200                      // lo que tarda en hacerse, ya abierta
    readonly property bool conFoto: _cual !== null
    property real abre: 0
    property real t: 0
    signal acabo()
    Component.onCompleted: va.start()
    function cierra() { if (!va.running) return; va.stop(); se.start() }
    SequentialAnimation { id: va
        ParallelAnimation {
            NumberAnimation { target: de; property: "abre"; from: 0; to: 1; duration: 420; easing.type: Easing.OutQuint }
            SequentialAnimation { PauseAnimation { duration: 260 } NumberAnimation { target: de; property: "t"; from: 0; to: 1; duration: de.dura } } }
        PauseAnimation { duration: 460 }
        ScriptAction { script: se.start() } }
    SequentialAnimation { id: se
        NumberAnimation { target: de; property: "abre"; to: 0; duration: 340; easing.type: Easing.InOutCubic }
        ScriptAction { script: de.acabo() } }

    // ---- el tiempo de cada cosa, su tramo de t
    function su(a, b) { return I.suave(t, a, b) }
    function mz(a, b, f) { return a + (b - a) * f }
    readonly property var _cual: ({ ruido: cRuido, nitidez: cNitidez, igualar: cIgualar, vert: cVert, datos: cDatos, rescate: cRescate, flujo: cFlujo, "super": cSuper, proxies: cProxies })[clave] || null

    Item {
        id: hueco
        x: de.mz(de.icono.x * de.k, 0, de.abre); y: de.mz(de.icono.y * de.k, 0, de.abre)
        width: de.mz(de.icono.width * de.k, de.width, de.abre); height: de.mz(de.icono.height * de.k, de.height, de.abre)
        opacity: Math.min(1, de.abre * 4); visible: de.conFoto && opacity > 0.01
        readonly property real r: de.mz(9, de.radio, de.abre) * de.k
        Loader { anchors.fill: parent; sourceComponent: de._cual }
        // para que el nombre se lea encima
        Rectangle { anchors.fill: parent; radius: hueco.r; antialiasing: true; opacity: de.abre
            gradient: Gradient { GradientStop { position: 0; color: "#78000000" } GradientStop { position: 0.4; color: "#14000000" } GradientStop { position: 0.62; color: "#26000000" } GradientStop { position: 1; color: "#C2000000" } } }
    }
    component Foto: FotoDemo { radio: hueco.r; filo: "transparent"; grande: 480 }

    Component { id: cRuido; Foto { foto: "boda_07"; sy: 0.6; grano: 1.25 * (1 - de.su(0.12, 0.85)); semilla: 1 + Math.floor(de.t * 18) } }
    // el foco busca, se pasa un poco y se queda
    Component { id: cNitidez; Foto { foto: "xv_26"; sy: 0.27; zoom: 1.06; borroso: (8.5 * (1 - de.su(0.05, 0.6)) + 2 * Math.sin(Math.PI * I.tr(de.t, 0.56, 0.86))) * de.k } }
    // tres tomas, cada una con su luz, que se emparejan una detrás de otra
    Component { id: cIgualar
        Item { id: tres
            Repeater { model: [["xv_28", 0.36, Qt.vector4d(0.55, 0.78, 1.25, 0.85), 1.04], ["xv_31", 1.8, Qt.vector4d(1.05, 1, 0.92, 0.3), 1.04], ["xv_30", 0.95, Qt.vector4d(1.4, 0.8, 0.38, 0.95), 1.16]]
                Foto { required property var modelData; required property int index; readonly property real f: de.su(0.08 + 0.2 * index, 0.5 + 0.22 * index); readonly property real w: (tres.width - 8 * de.k) / 3
                    x: index * (w + 4 * de.k); width: w; height: tres.height; radio: Math.min(hueco.r, 20 * de.k); foto: modelData[0]; zoom: 1.12; sy: 0.5; luz: de.mz(modelData[1], modelData[3], f)
                    tinte: Qt.vector4d(de.mz(modelData[2].x, 0.98, f), de.mz(modelData[2].y, 0.96, f), de.mz(modelData[2].z, 0.98, f), de.mz(modelData[2].w, 0.35, f)) } } } }
    // la del celular, de pie: su propia imagen llena los lados
    Component { id: cVert
        Item { id: ve
            readonly property real f: de.su(0.3, 0.95)
            Rectangle { anchors.fill: parent; radius: hueco.r; color: "#000000"; antialiasing: true }
            Foto { readonly property real an: de.mz(ve.height * 0.5, ve.width, ve.f); x: (ve.width - an) / 2; width: an; height: ve.height; foto: "xv_27"; sy: 0.45; borroso: 13 * de.k; luz: 0.8; opacity: Math.min(1, ve.f * 3) }
            Foto { readonly property real giro: -90 * (1 - de.su(0, 0.42)); width: ve.height * 0.5625; height: ve.height; x: (ve.width - width) / 2; foto: "xv_27"; sy: 0.62; zoom: 1.08; radio: 12 * de.k; rotation: giro; scale: 1 - 0.1 * Math.abs(Math.sin(giro * Math.PI / 90)) } } }
    // caen sus estrellas
    Component { id: cDatos
        Item { id: da
            Foto { anchors.fill: parent; foto: "boda_04"; sy: 0.42; zoom: 1.1; luz: de.mz(1.1, 0.7, de.su(0, 0.3)) }
            Row { anchors { horizontalCenter: parent.horizontalCenter; verticalCenter: parent.verticalCenter; verticalCenterOffset: 4 * de.k } spacing: 5 * de.k
                Repeater { model: 5
                    IslaIcono { required property int index; readonly property real f: I.tr(de.t, 0.06 + 0.14 * index, 0.5 + 0.14 * index); nombre: index < 4 ? "marcada" : "estrella"; tam: 32 * de.k * da.width / Math.max(1, de.width); grosor: 1.5; g: index < 4 ? f : 1; opacity: Math.min(1, 0.35 + f * 2) } } } } }
    // la estela se recoge y la toma deja de temblar
    Component { id: cRescate
        Foto { readonly property real f: de.su(0.12, 0.86); foto: "xv_29"; zoom: 1.32; estela: 40 * (1 - f) * de.k; sx: 0.44 + 0.05 * Math.sin(de.t * 38) * (1 - f); sy: 0.42 + 0.06 * Math.sin(de.t * 31 + 1) * (1 - f) } }
    // va a saltos; nacen los cuadros que faltaban y corre
    Component { id: cFlujo
        Foto { foto: "boda_18"; sy: 0.36; zoom: 1.5; sx: 0.34 + 0.32 * (de.t < 0.42 ? Math.floor(de.t / 0.105) / 4 * 0.42 : de.mz(0.315, 1, 0.5 - 0.5 * Math.cos(Math.PI * I.tr(de.t, 0.42, 1)))) } }
    // a cuadritos; pasa la línea y gana su detalle
    Component { id: cSuper
        Item { id: s4; readonly property real c: de.su(0.12, 0.9)
            Foto { anchors.fill: parent; foto: "boda_10"; sy: 0.3; zoom: 1.15; bloque: 11 * de.k; corte: s4.c }
            Rectangle { x: s4.width * s4.c - width / 2; width: Math.max(1.5, 2.4 * de.k); height: s4.height; color: "white"; visible: s4.c > 0.002 && s4.c < 0.998 } } }
    // la grande suelta una copia ligera, y es la que queda al frente
    Component { id: cProxies
        Item { id: px; readonly property real f: de.su(0.14, 0.8)
            Foto { anchors.fill: parent; foto: "boda_17"; sy: 0.5; luz: de.mz(1, 0.42, px.f) }
            Item { x: de.mz(0, px.width * 0.37, px.f); y: de.mz(0, px.height * 0.39, px.f); width: de.mz(px.width, px.width * 0.4, px.f); height: de.mz(px.height, px.height * 0.34, px.f); visible: px.f > 0.001
                Foto { anchors.fill: parent; foto: "boda_17"; sy: 0.5; radio: de.mz(hueco.r, 9 * de.k, px.f) }
                Rectangle { anchors.fill: parent; radius: de.mz(hueco.r, 9 * de.k, px.f); color: "transparent"; antialiasing: true; border { width: 2 * de.k; color: "white" } opacity: px.f } } } }
}
