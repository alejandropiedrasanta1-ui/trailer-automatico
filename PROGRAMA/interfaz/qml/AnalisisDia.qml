// (22-dic, mejora 2611) EL DÍA: cada toma en su hora real y con lo que dura, una fila por cámara. Se enciende con su propio
// color en cuanto se mide; al clasificar salen los momentos. Abajo en todas las escenas de «Analizar» e «IA y oído»
// (`grande` 0) o a página entera con sus fotos y sus cifras (`grande` 1). Los datos: datos_analisis._Obra._dia.
// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») cada cámara es su dibujo, cada momento el suyo, y de las
// horas solo cuándo empieza y cuándo acaba el día, a los lados. (Los Pista de estas escenas, solo para el lector de pantalla.)
import QtQuick
import QtQuick.Effects

Item {
    id: cinta
    property var pagina: null
    property var dato: null            // {tandas: [[x, ancho, desde, hasta]], cams: [[nombre, dibujo]], t: [[x, ancho, fila, medida, color, momento, tipo]], m: momentos}
    property int activa: -1            // la toma que se está mirando
    property var marcas: []            // las tomas donde sale la festejada (AnalisisCaras): un punto de oro sobre cada una
    property real grande: 0
    property bool vivo: false
    property string familia: "Segoe UI"
    readonly property var t: dato && dato.t ? dato.t : []
    readonly property var tandas: dato && dato.tandas ? dato.tandas : []
    readonly property var cams: dato && dato.cams ? dato.cams : []
    readonly property var moms: dato && dato.m ? dato.m : []
    readonly property int filas: Math.max(1, cams.length)
    readonly property int primera: tandas.length > 1 && tandas[0][2] === "" ? 1 : 0      // delante pueden ir las de una cámara sin reloj: el día empieza en la siguiente
    readonly property real eje: primera ? 34 : 88        // a la izquierda, con qué se grabó y a qué hora empieza
    readonly property real ancho: width - eje - 54       // y a la derecha, a qué hora acaba
    readonly property real alto: mix(filas > 2 ? 12 : 17, filas > 2 ? 30 : 46, grande)
    readonly property real paso: alto + mix(5, 10, grande)
    readonly property real y0: 5                         // donde empieza la primera fila
    readonly property real fin: y0 + filas * paso        // donde acaban las filas
    readonly property real medio: y0 + (filas * paso - mix(5, 10, grande)) / 2
    readonly property color oro: "#E2B04F"
    readonly property color claro: "#C9D2D5"
    readonly property var coloresMomento: ({ M: "#9B7BF2", I: "#2FBF71", F: "#E46FA8" })
    readonly property var dibujoMomento: ({ M: "pincel", I: "iglesia", F: "fiesta" })      // datos_analisis.ICONO_MOMENTO
    // cada toma lleva un número suyo (dato.u) que no cambia; su sitio en la hilera, sí: el día crece mientras se mide
    readonly property var sitio: {
        var d = {}, u = dato && dato.u ? dato.u : [], i
        for (i = 0; i < u.length; i++) d[u[i]] = i
        return d
    }
    function de(u) { return sitio[u] === undefined ? null : t[sitio[u]] || null }
    readonly property var activo: activa >= 0 ? de(activa) : null
    // sitio -> en qué orden entra su raya (-1: ya la tenía); null: ninguna marcada, todas iguales
    property var marcada: null
    property var marcaYa: ({})
    property string marcaV: ""
    property real marcaF: 1
    NumberAnimation { id: marcaN; target: cinta; property: "marcaF"; from: 0; to: 1; duration: 1600 }
    function marca() {
        var v = marcas && marcas.length ? marcas.join() + "|" + t.length : ""      // (avisan «cambió» en cada cuadro aunque sean las mismas)
        if (v === marcaV) return
        marcaV = v
        if (v === "") { marcada = null; marcaYa = ({}); return }
        var d = {}, ya = {}, i, k = 0
        for (i = 0; i < marcas.length; i++) { d[sitio[marcas[i]]] = marcaYa[marcas[i]] ? -1 : ++k; ya[marcas[i]] = true }
        marcada = d; marcaYa = ya
        if (k) { if (vivo) marcaN.restart(); else { marcaN.stop(); marcaF = 1 } }
    }
    onMarcasChanged: marca()
    onSitioChanged: marca()
    // el centro de una toma, en esta pieza (ahí aterriza su película)
    function centro(u) {
        var q = de(u)
        if (!q) return Qt.point(eje + ancho / 2, y0 + alto / 2)
        return Qt.point(eje + (q[0] + q[1] / 2) * ancho, y0 + q[2] * paso + alto / 2)
    }
    function mix(a, b, f) { return a + (b - a) * f }

    // ---- con qué se grabó cada fila (con una sola cámara no hace falta)
    Repeater {
        model: cinta.cams.length > 1 ? cinta.cams.length : 0
        Image {
            required property int index
            readonly property var q: cinta.cams[index] || ["", "video"]
            // siempre a la izquierda de la hora, sin pisarla nunca (con una letra más ancha, si no caben los dos, manda la hora)
            width: cinta.mix(cinta.filas > 2 ? 13 : 16, 24, cinta.grande); height: width; x: (cinta.primera ? cinta.eje : empieza.x) - 9 - width; visible: x >= -2
            y: cinta.y0 + index * cinta.paso + (cinta.alto - height) / 2
            source: "image://icono/" + q[1] + "/A4AEB2/14"; sourceSize: Qt.size(48, 48); smooth: true; mipmap: true
            Pista { texto: parent.q[0] }
        }
    }
    // ---- a qué hora empieza y a qué hora acaba
    component Hora: Text {
        y: cinta.medio - height / 2; color: cinta.claro
        font.family: cinta.familia; font.pixelSize: cinta.mix(13, 17, cinta.grande); font.weight: Font.DemiBold; font.features: ({ "tnum": 1 })
    }
    Hora { id: empieza; x: cinta.eje + (cinta.tandas.length ? cinta.tandas[cinta.primera][0] : 0) * cinta.ancho - 9 - width; text: cinta.tandas.length ? cinta.tandas[cinta.primera][2] : "" }
    Hora { x: cinta.eje + cinta.ancho + 10; text: cinta.tandas.length ? cinta.tandas[cinta.tandas.length - 1][3] : "" }
    // ---- las tandas del día (seguidas; entre una y otra, el rato en que no se grabó, encogido)
    Repeater {
        model: cinta.tandas.length
        Rectangle {
            required property int index
            readonly property var q: cinta.tandas[index] || [0, 0, "", ""]
            x: cinta.eje + q[0] * cinta.ancho - 3; width: q[1] * cinta.ancho + 6
            y: cinta.y0 - 5; height: cinta.filas * cinta.paso + 5; radius: 8; color: "#FFFFFF"; opacity: 0.045
            Behavior on x { enabled: cinta.vivo; NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
            Behavior on width { enabled: cinta.vivo; NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
        }
    }
    // ---- cada toma: hueca hasta que se mide; después, con el color medio de su imagen (la hilera solo crece: con un
    // número por modelo, cada toma nueva rehacía todas)
    ListModel { id: hilera }
    function crece() {
        if (t.length < hilera.count) hilera.clear()
        while (hilera.count < t.length) hilera.append({ "k": hilera.count })
    }
    onTChanged: crece()
    Component.onCompleted: crece()
    Repeater {
        id: tomas
        model: hilera
        Rectangle {
            required property int index
            readonly property var q: cinta.t[index] || [0, 0, 0, 0, "", "", "v"]
            readonly property bool foto: q[6] === "f"
            x: cinta.eje + q[0] * cinta.ancho; width: Math.max(foto ? 1.4 : 2.4, q[1] * cinta.ancho)
            y: cinta.y0 + q[2] * cinta.paso + (foto ? cinta.alto * 0.24 : 0); height: foto ? cinta.alto * 0.52 : cinta.alto
            radius: Math.min(4, width / 2)
            color: q[3] ? (q[4] !== "" ? q[4] : "#8C979C") : "#26FFFFFF"
            Behavior on x { enabled: cinta.vivo && cinta.t.length < 160; NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
            Behavior on width { enabled: cinta.vivo && cinta.t.length < 160; NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
            opacity: !cinta.marcada || cinta.marcada[index] ? 1 : 0.3
            Behavior on color { enabled: cinta.vivo; ColorAnimation { duration: 520 } }
            Behavior on opacity { enabled: cinta.vivo && cinta.t.length < 160; NumberAnimation { duration: 420 } }
            // la raya de oro de las marcadas, dentro de su toma. (23-dic, MEDIDO: una pieza nueva por marca eran 63 de golpe, un
            // parón de 117 ms justo al juntarse las caras)
            Rectangle {
                readonly property int orden: cinta.marcada ? cinta.marcada[parent.index] || 0 : 0
                visible: orden !== 0; width: Math.max(4, parent.width); height: 3; radius: 1.5; color: cinta.oro
                x: (parent.width - width) / 2; y: cinta.alto + 1 - (parent.foto ? cinta.alto * 0.24 : 0)
                scale: {
                    if (orden <= 0) return 1
                    var u = Math.max(0, Math.min(1, (cinta.marcaF * 1600 - Math.min(1200, 40 * orden)) / 380)) - 1
                    return 1 + 2.7 * u * u * u + 1.7 * u * u
                }
            }
        }
    }
    // ---- los momentos (al clasificar): cada uno bajo sus tomas, con su dibujo; a página entera, además, en una palabra
    Repeater {
        model: cinta.moms.length
        Item {
            id: mom
            required property int index
            readonly property var q: cinta.moms[index] || [0, 0, "", "", ""]
            readonly property color tono: cinta.coloresMomento[q[2]] || cinta.oro
            readonly property string dibujo: "image://icono/" + (cinta.dibujoMomento[q[2]] || "brillo") + "/" + String(tono).slice(1).toUpperCase() + "/17"
            property real sale: 0
            Component.onCompleted: sale = 1
            Behavior on sale { enabled: cinta.vivo; SequentialAnimation { PauseAnimation { duration: 260 * mom.index } NumberAnimation { duration: 760; easing.type: Easing.OutCubic } } }
            readonly property real llega: { var u = Math.max(0, Math.min(1, (sale - 0.45) / 0.55)) - 1; return 1 + 2.7 * u * u * u + 1.7 * u * u }      // (el dibujo cae cuando su raya ya va a medias)
            x: cinta.eje + q[0] * cinta.ancho; y: cinta.fin + cinta.mix(2, 8, cinta.grande)
            width: q[1] * cinta.ancho; height: cinta.mix(12, 58, cinta.grande)
            Rectangle { width: parent.width * mom.sale; height: cinta.mix(3, 5, cinta.grande); radius: height / 2; color: mom.tono }
            Rectangle {                 // chico: sobre su raya
                visible: opacity > 0.01; opacity: 1 - cinta.mix(0, 1, Math.min(1, 2 * cinta.grande)); scale: Math.max(0, mom.llega)
                width: 28; height: 20; radius: 10; x: (parent.width - width) / 2; y: -8; color: "#0A1315"
                Image { anchors.centerIn: parent; width: 16; height: 16; source: mom.dibujo; sourceSize: Qt.size(56, 56); smooth: true; mipmap: true }
            }
            Item {                      // a página entera: con su nombre
                visible: opacity > 0.01; opacity: Math.max(0, 2 * cinta.grande - 1) * Math.min(1, 1.6 * mom.sale)
                x: ((mom.q[5] === undefined ? mom.q[0] : mom.q[5]) - mom.q[0]) * cinta.ancho; y: 15      // si es corto, lo suyo se aparta del de al lado
                Image { y: 1; width: 28; height: 28; scale: Math.max(0, mom.llega); source: mom.dibujo; sourceSize: Qt.size(56, 56); smooth: true; mipmap: true }
                Text { x: 38; anchors.verticalCenter: parent.top; anchors.verticalCenterOffset: 15; text: qsTr(mom.q[3]); color: "#F4F5F5"
                    font.family: cinta.familia; font.pixelSize: 23; font.weight: Font.DemiBold }
            }
            Pista { texto: mom.q[3] + (mom.q[4] !== "" ? ": " + mom.q[4] : "") }
        }
    }

    // ---- la que se está mirando: su aro y su luz
    Item {
        id: aro
        visible: opacity > 0.01
        opacity: cinta.activo ? 1 : 0
        Behavior on opacity { enabled: cinta.vivo; NumberAnimation { duration: 260 } }
        readonly property real xx: cinta.activo ? cinta.eje + cinta.activo[0] * cinta.ancho : cinta.eje
        readonly property real aa: cinta.activo ? Math.max(3, cinta.activo[1] * cinta.ancho) : 3
        x: xx - 3; y: cinta.y0 + (cinta.activo ? cinta.activo[2] * cinta.paso : 0) - 3
        width: aa + 6; height: cinta.alto + 6
        Behavior on x { enabled: cinta.vivo; NumberAnimation { duration: 460; easing.type: Easing.InOutCubic } }
        Behavior on y { enabled: cinta.vivo; NumberAnimation { duration: 460; easing.type: Easing.InOutCubic } }
        Behavior on width { enabled: cinta.vivo; NumberAnimation { duration: 460; easing.type: Easing.InOutCubic } }
        RectangularShadow { anchors.fill: parent; radius: 6; blur: 20; spread: 1; color: "#A0E2B04F" }
        Rectangle { anchors.fill: parent; radius: 6; color: "transparent"; border.width: 1.6; border.color: "#FFF1CF" }
    }
    // ---- el destello al aterrizar una película en su sitio
    function destella(u) {
        var p = centro(u)
        golpe.x = p.x; golpe.y = p.y
        golpea.restart()
    }
    Item {
        id: golpe
        property real f: 1
        visible: f < 1
        NumberAnimation { id: golpea; target: golpe; property: "f"; from: 0; to: 1; duration: 620; easing.type: Easing.OutCubic }
        RectangularShadow { x: -10 - 26 * golpe.f; y: -10; width: 20 + 52 * golpe.f; height: 20; radius: 10; blur: 34; spread: 3
            color: "#FFE2A0"; opacity: 1 - golpe.f }
        Rectangle { x: -width / 2; y: -height / 2; width: 14 + 60 * golpe.f; height: width; radius: width / 2
            color: "transparent"; border.width: 2 * (1 - golpe.f) + 0.4; border.color: "#FFF1CF"; opacity: 0.9 * (1 - golpe.f) }
    }
}