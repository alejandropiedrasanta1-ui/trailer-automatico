// (25-dic, estilo «Isla») CON LA CARPETA SOLTADA: el nombre, los videos que salen y Empezar. La foto grande la pone Isla.qml, y lo que trae la
// carpeta, IslaMotionCuenta.qml (llega de «Mirando»).
import QtQuick

IslaPagina {
    id: s
    readonly property var e: i ? i.e : ({})
    readonly property real k: i ? i.k : 1
    readonly property var cp: e.carpetas || []
    readonly property var sal: e.salidas || []
    readonly property bool contando: !!e.contando
    readonly property real x0: 836
    readonly property real ancho: 452
    // --- el nombre (el lápiz dice que se puede cambiar). Cuanto más largo, más chico y con las letras menos juntas; y el renglón nunca acaba en «&», «de» o «y»
    readonly property real tamN: { var n = String(e.nombre || "").length; return n > 34 ? 42 : n > 12 ? 50 : 64 }
    function une(t) { return String(t).split(/\s+/).map(function (w, j, l) { return w + (j === l.length - 1 ? "" : /^(&|y|e|de|del|la|las|los|xv)$/i.test(w) ? "\u00A0" : " ") }).join("") }
    IslaLlega {
        pg: s; n: 0; x: i.ex(s.x0 - 3); y: i.ey(160); width: (s.ancho + 3) * k; height: 128 * k
        Text {
            id: nom; width: parent.width - 48 * k; height: parent.height; text: s.e.nombre ? s.une(s.e.nombre) : qsTr("Pon el nombre"); color: s.e.nombre ? "white" : "#9A9AA1"
            font { family: i.familia; pixelSize: Math.max(1, s.tamN * k); weight: Font.DemiBold; letterSpacing: -0.033 * s.tamN * k }
            textFormat: Text.PlainText; wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight; fontSizeMode: Text.Fit; minimumPixelSize: Math.max(1, 26 * k); verticalAlignment: Text.AlignVCenter; lineHeight: 0.94
            scale: mn.pressed ? 0.985 : 1; transformOrigin: Item.Left; Behavior on scale { NumberAnimation { duration: 140 } }
        }
        IslaIcono { anchors { right: parent.right; verticalCenter: parent.verticalCenter } nombre: "lapiz"; tam: 26 * k; color: mn.containsMouse ? "white" : "#7A7A82"; Behavior on color { ColorAnimation { duration: 140 } } }
        MouseArea { id: mn; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: i.pide("nombre", 0) }
        Accessible.role: Accessible.Button; Accessible.name: s.e.nombre || nom.text; Accessible.onPressAction: i.pide("nombre", 0)
    }
    // --- lo que lleva el análisis, que corre mientras se elige: un aro al final del renglón de lo que trae; completo, su palomita
    IslaLlega {
        id: previo; readonly property real va: s.e.analiza === undefined || s.e.analiza === null ? -1 : Number(s.e.analiza)
        property bool hecho: va >= 0.999
        pg: s; n: 2; x: i.ex(s.x0 + s.ancho - 27); y: i.ey(299); width: 28 * k; height: width; visible: va >= 0
        property real lleva: Math.max(0, va); Behavior on lleva { enabled: s.activa && !!i && i.vivo; NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
        property real pone: hecho ? 1 : 0; Behavior on pone { enabled: !!i && i.vivo; NumberAnimation { duration: 460; easing.type: Easing.OutCubic } }
        IslaArco { anchors.fill: parent; grosor: Math.max(1.4, 2.8 * k); riel: "#2C2C31"; f: previo.lleva; opacity: 1 - previo.pone }
        IslaIcono { anchors.centerIn: parent; nombre: "ok"; tam: 28 * k; grosor: 2; color: "#9A9AA1"; dibuja: previo.pone; visible: previo.pone > 0.02 }
    }
    // --- qué videos salen: cada duración y, cerrando la rejilla, los de celular. Las columnas se eligen para que no quede ninguno suelto
    readonly property int celdas: sal.length + 1
    readonly property int cols: celdas === 4 ? 4 : celdas <= 6 ? 3 : celdas <= 8 ? 4 : 5
    readonly property int filas: Math.ceil(celdas / cols)
    readonly property real cada: (ancho - 10 * (cols - 1)) / cols
    readonly property real altoP: filas * 64 + (filas - 1) * 10
    readonly property real yP: 330 + (222 - altoP - 33) / 2
    readonly property bool prepara: !!e.prepara && sal.length === 0
    IslaLlega {
        pg: s; n: 2; x: i.ex(s.x0); y: i.ey(s.yP); width: s.ancho * k; height: s.altoP * k; visible: !s.prepara
        Repeater { model: s.sal.length           // (por cuántas y no por la lista: al pulsar no se rehacen, y se ve cómo cambia)
            IslaBoton { required property int index; readonly property var o: s.sal[index] || ({}); x: (index % s.cols) * (s.cada + 10) * k; y: Math.floor(index / s.cols) * 74 * k; width: s.cada * k; height: 64 * k
                k: s.k; familia: i.familia; texto: o.txt || ""; unidad: s.cols < 5 && texto.indexOf(":") < 0 ? "min" : ""; encendido: !!o.si; alterna: true; nombre: texto + " min"; tam: 26; onClic: i.pide("salida", o.clave) } }
        // (el teléfono llega acostado y se pone de pie: lo de aquí sale en vertical)
        IslaBoton { readonly property int c: s.sal.length % s.cols; x: c * (s.cada + 10) * k; y: Math.floor(s.sal.length / s.cols) * 74 * k; width: ((s.cols - c) * (s.cada + 10) - 10) * k; height: 64 * k
            k: s.k; familia: i.familia; icono: "pie"; giro: 90 * (1 - s.g(9)); texto: (s.e.verticales || 0) > 0 ? String(s.e.verticales) : ""; encendido: (s.e.verticales || 0) > 0; tam: 26; onClic: i.pide("ir", "Plantillas") }
    }
    IslaLlega { pg: s; n: 3; x: i.ex(s.x0); y: i.ey(s.yP + s.altoP + 26); width: s.ancho * k; height: 7 * k; visible: !s.prepara && s.sal.length > 0
        IslaMotionLargo { width: parent.width; k: s.k; salidas: s.sal; vivo: s.activa && !!i && i.vivo } }
    // (en un equipo nuevo, el primer rato: aún no hay cuáles elegir; «Empezar» funciona igual)
    IslaLlega { pg: s; n: 2; x: i.ex(s.x0); y: i.ey(424); width: s.ancho * k; height: 34 * k; visible: s.prepara
        Row { spacing: 16 * k; anchors.verticalCenter: parent.verticalCenter
            IslaPuntos { k: s.k; vivo: s.activa && s.prepara && !!i && i.vivo; anchors.verticalCenter: parent.verticalCenter }
            Text { text: qsTr("Preparando tus plantillas"); color: "#9A9AA1"; font { family: i.familia; pixelSize: Math.max(1, 22 * k); weight: Font.Medium } anchors.verticalCenter: parent.verticalCenter } } }
    // --- Empezar: mientras cuenta lo que trae, apagado y latiendo; ya contado, se enciende
    IslaLlega {
        pg: s; n: 4; x: i.ex(s.x0); y: i.ey(552); width: s.ancho * k; height: 96 * k
        IslaBoton { anchors.fill: parent; k: s.k; familia: i.familia; texto: s.contando ? "" : qsTr("Empezar"); encendido: !s.contando; tam: 32; onClic: if (!s.contando) i.pide("empezar", 0) }
        IslaPuntos { anchors.centerIn: parent; k: s.k; opacity: s.contando ? 1 : 0; visible: opacity > 0.01; vivo: s.contando && s.activa && !!i && i.vivo; Behavior on opacity { NumberAnimation { duration: 140 } } }
    }
    // --- sobre la foto: sumar otra carpeta, cuáles hay y quitarlas
    IslaLlega {
        pg: s; n: 5; x: i.ex(288); y: i.ey(156); width: 492 * k; height: 492 * k
        IslaRedondo { anchors { right: parent.right; top: parent.top; margins: 24 * k } k: s.k; icono: "mas"; nombre: qsTr("Agregar otra carpeta"); onClic: i.pide("agregar", 0) }
        Column {
            anchors { left: parent.left; bottom: parent.bottom; margins: 26 * k } spacing: 8 * k
            Repeater { model: s.cp.length > 6 ? s.cp.slice(0, 5).concat([{ nombre: "+" + (s.cp.length - 5), ruta: "" }]) : s.cp
                Rectangle {
                    id: ficha; required property var modelData
                    height: 48 * k; width: Math.min(440 * k, tc.width + (modelData.ruta ? 76 : 40) * k); radius: height / 2; color: "#B8101012"; antialiasing: true
                    Text { id: tc; x: 20 * k; anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, 364 * k); elide: Text.ElideRight; text: ficha.modelData.nombre; color: "white"; font { family: i.familia; pixelSize: Math.max(1, 22 * k); weight: Font.Medium } }
                    Item { visible: !!ficha.modelData.ruta; width: 48 * k; height: parent.height; anchors.right: parent.right; scale: mq.pressed ? 0.88 : 1; Behavior on scale { NumberAnimation { duration: 140 } }
                        IslaIcono { anchors.centerIn: parent; nombre: "x"; tam: 21 * k; color: "white"; opacity: mq.containsMouse ? 1 : 0.7; Behavior on opacity { NumberAnimation { duration: 140 } } }
                        MouseArea { id: mq; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: i.pide("quitar", ficha.modelData.ruta) }
                        Accessible.role: Accessible.Button; Accessible.name: qsTr("Quitar") + " " + ficha.modelData.nombre; Accessible.onPressAction: i.pide("quitar", ficha.modelData.ruta) }
                } }
        }
    }
}
