// (25-dic, estilo «Isla») CON LA CARPETA SOLTADA: el nombre, lo que trae, los videos que salen y Empezar. La foto grande la pone Isla.qml.
import QtQuick

IslaPagina {
    id: s
    readonly property var e: i ? i.e : ({})
    readonly property real k: i ? i.k : 1
    readonly property var cp: e.carpetas || []
    readonly property real x0: 856
    // --- el nombre
    IslaLlega {
        pg: s; n: 0; x: i.ex(s.x0 - 3); y: i.ey(168); width: 416 * k; height: 124 * k
        Text {
            id: nom; anchors.fill: parent; text: s.e.nombre || qsTr("Pon el nombre"); color: s.e.nombre ? "white" : "#8E8E95"
            font { family: i.familia; pixelSize: Math.max(1, 66 * k); weight: Font.DemiBold; letterSpacing: -2.2 * k }
            wrapMode: Text.WordWrap; maximumLineCount: 2; fontSizeMode: Text.Fit; minimumPixelSize: Math.max(1, 26 * k); verticalAlignment: Text.AlignVCenter; lineHeight: 0.94
            opacity: mn.containsMouse ? 0.82 : 1; Behavior on opacity { NumberAnimation { duration: 140 } }
        }
        MouseArea { id: mn; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: i.pide("nombre", 0) }
        Accessible.role: Accessible.Button; Accessible.name: nom.text; Accessible.onPressAction: i.pide("nombre", 0)
    }
    // --- lo que trae
    IslaLlega {
        pg: s; n: 1; x: i.ex(s.x0); y: i.ey(300); width: 412 * k; height: 34 * k
        Row {
            spacing: 26 * k; anchors.verticalCenter: parent.verticalCenter
            Repeater { model: [["foto", s.e.foto], ["video", s.e.video], ["dron", s.e.dron]]
                Row { required property var modelData; spacing: 9 * k; visible: (modelData[1] || 0) > 0
                    IslaIcono { nombre: modelData[0]; tam: 24 * k; color: "#8E8E95"; anchors.verticalCenter: parent.verticalCenter }
                    Text { text: modelData[1] || 0; color: "#C9C9CE"; font { family: i.familia; pixelSize: Math.max(1, 25 * k); weight: Font.Medium } anchors.verticalCenter: parent.verticalCenter } } }
        }
    }
    // --- qué videos salen: cada duración, y el celular
    IslaLlega {
        pg: s; n: 2; x: i.ex(s.x0); y: i.ey(364); width: 418 * k; height: 150 * k
        // (en un equipo nuevo, el primer rato: aún no hay cuáles elegir; «Empezar» funciona igual)
        Row {
            visible: !!s.e.prepara; y: 78 * k; spacing: 14 * k
            IslaPuntos { k: s.k; vivo: s.activa && parent.visible; anchors.verticalCenter: parent.verticalCenter }
            Text { text: qsTr("Preparando tus plantillas"); color: "#8E8E95"; font { family: i.familia; pixelSize: Math.max(1, 23 * k); weight: Font.Medium } anchors.verticalCenter: parent.verticalCenter }
        }
        Flow {
            anchors.fill: parent; spacing: 9 * k
            Repeater { model: s.e.salidas || []
                IslaBoton { required property var modelData; k: s.k; familia: i.familia; texto: modelData.txt; encendido: !!modelData.si; aire: 0; tam: 26; height: 64 * k; width: Math.max(73 * k, implicitTxt.width + 34 * k); onClic: i.pide("salida", modelData.clave)
                    TextMetrics { id: implicitTxt; font { family: i.familia; pixelSize: Math.max(1, 26 * k); weight: Font.DemiBold } text: modelData.txt } } }
            IslaBoton { k: s.k; familia: i.familia; icono: "pie"; texto: (s.e.verticales || 0) > 1 ? String(s.e.verticales) : ""; encendido: (s.e.verticales || 0) > 0; aire: texto === "" ? 0 : 20; tam: 26; height: 64 * k; onClic: i.pide("ir", "Plantillas") }
        }
    }
    // --- Empezar
    IslaLlega {
        pg: s; n: 3; x: i.ex(s.x0); y: i.ey(544); width: 412 * k; height: 96 * k
        IslaBoton { anchors.fill: parent; k: s.k; familia: i.familia; texto: s.e.contando ? "" : qsTr("Empezar"); encendido: true; tam: 32; apagado: !!s.e.contando; onClic: i.pide("empezar", 0) }
        IslaPuntos { anchors.centerIn: parent; k: s.k; visible: !!s.e.contando; vivo: visible && s.activa; color: "black" }
    }
    // --- sobre la foto: sumar otra carpeta y quitar
    IslaLlega {
        pg: s; n: 4; x: i.ex(308); y: i.ey(156); width: 492 * k; height: 492 * k
        Row {
            anchors { right: parent.right; top: parent.top; margins: 22 * k } spacing: 10 * k
            Repeater { model: s.cp.length === 1 ? ["mas", "x"] : ["mas"]
                IslaRedondo { required property string modelData; k: s.k; icono: modelData; onClic: modelData === "mas" ? i.pide("agregar", 0) : i.pide("quitar", s.cp[0].ruta) } }
        }
        Column {
            anchors { left: parent.left; bottom: parent.bottom; margins: 22 * k } spacing: 8 * k
            Repeater { model: s.cp.length > 1 ? s.cp.slice(0, 4) : []
                Rectangle {
                    required property var modelData
                    height: 48 * k; width: Math.min(448 * k, tc.width + 74 * k); radius: height / 2; color: "#B8101012"; antialiasing: true
                    Text { id: tc; x: 20 * k; anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, 374 * k); elide: Text.ElideRight; text: modelData.nombre; color: "white"; font { family: i.familia; pixelSize: Math.max(1, 21 * k); weight: Font.Medium } }
                    IslaIcono { anchors { right: parent.right; rightMargin: 14 * k; verticalCenter: parent.verticalCenter } nombre: "x"; tam: 20 * k; color: "white"; opacity: mq.containsMouse ? 1 : 0.65 }
                    MouseArea { id: mq; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; width: 52 * k; height: parent.height; anchors.right: parent.right; onClicked: i.pide("quitar", modelData.ruta) }
                } }
        }
    }
}
