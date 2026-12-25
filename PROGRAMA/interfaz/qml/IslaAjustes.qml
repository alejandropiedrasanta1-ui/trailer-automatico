// (25-dic, estilo «Isla») AJUSTES: cuatro medidores (versión, licencia, caché y el estilo de la ventana) y los interruptores, en rejilla.
import QtQuick

IslaPagina {
    id: a
    readonly property var d: i ? i.da || ({}) : ({})
    readonly property real k: i ? i.k : 1
    // el nombre corto y el dibujo de cada uno (los de fábrica son largos)
    readonly property var nombres: ({ igualar: [qsTr("Igualar luz y color"), "sol"], ruido: [qsTr("Quitar ruido"), "pulso"], nitidez: [qsTr("Nitidez"), "enfoque"], vert: [qsTr("Usar videos verticales"), "pie"], datos: [qsTr("Etiquetas y estrellas"), "estrella"],
        rescate: [qsTr("Rescatar movidas"), "movida"], flujo: ["Optical Flow", "avance"], "super": ["Super Scale x2", "pantalla4k"], proxies: [qsTr("Proxies para editar"), "video"], cache: [qsTr("Caché de render"), "disco"], api: ["API · MCP", "codigo"],
        celular: [qsTr("Aviso al celular"), "celular"], quieto: [qsTr("Menos movimiento"), "lenta"], ingles: ["English", "idioma"], liberar: [qsTr("Cerrar lo pesado"), "x"] })
    readonly property string num: { var m = /(\d+(\.\d+)+)/.exec(d.version || ""); return m ? m[1] : "—" }
    readonly property var version: { var x = d.act || "", m; if (d.buscando || /^Buscando/.test(x)) return [num, true]; if ((m = /^Bajando la versi[oó]n [\d.]+…\s*(?:(\d+)\s*%)?/.exec(x))) return [(m[1] || 0) + " %", true]
        if ((m = /^Versi[oó]n (\d+(?:\.\d+)+) lista/.exec(x)) || (m = /^Hay una versi[oó]n nueva:? \(?(\d+(?:\.\d+)+)/.exec(x))) return [m[1] + " ↓", false]; return [num, false] }
    readonly property string licencia: { var s = d.licencia || "", m; if ((m = /^Prueba gratis\s*·\s*(.+)$/.exec(s))) return m[1].replace(/^terminada$/, qsTr("Activar")); if (/sin licencia/i.test(s)) return qsTr("Activar"); if ((m = /activa\s+en\s+(\d+)\s+de\s+(\d+)/i.exec(s))) return qsTr("Activa") + " " + m[1] + "/" + m[2]; return qsTr("Licencia") }
    readonly property var lista: (d.interruptores || []).concat((d.rendimiento || []))
    readonly property var columnas: [192, 506, 820, 1134]
    component Medidor: IslaLlega {
        id: me
        property string grande: ""
        property string icono: ""
        property string boton: ""
        property bool gira: false
        property bool vivo: true                 // si se puede pulsar
        signal clic()
        pg: a; y: i.ey(76); width: 290 * a.k; height: 96 * a.k
        Rectangle { anchors.fill: parent; radius: 30 * a.k; antialiasing: true; color: mm.containsMouse && me.vivo ? "#232327" : "#19191C"; Behavior on color { ColorAnimation { duration: 140 } } }
        IslaIcono { id: imd; x: 26 * a.k; anchors.verticalCenter: parent.verticalCenter; nombre: me.icono; tam: 30 * a.k; color: "#8E8E95"; RotationAnimation on rotation { running: me.gira && a.activa; from: 0; to: 360; duration: 1100; loops: Animation.Infinite; onRunningChanged: if (!running) imd.rotation = 0 } }
        Text { x: 72 * a.k; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 90 * a.k; elide: Text.ElideRight; text: me.grande; color: "white"; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 11; font { family: i.familia; pixelSize: Math.max(1, 33 * a.k); weight: Font.DemiBold; letterSpacing: -0.7 * a.k } }
        MouseArea { id: mm; anchors.fill: parent; enabled: me.vivo; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: me.clic() }
        Accessible.role: Accessible.Button; Accessible.name: me.grande; Accessible.onPressAction: me.clic()
    }
    Medidor { n: 0; x: i.ex(a.columnas[0]); grande: a.version[0]; icono: "refrescar"; gira: a.version[1]; onClic: i.pide("a:buscar", 0) }
    Medidor { n: 1; x: i.ex(a.columnas[1]); grande: qsTr(a.licencia); icono: "llave"; onClic: i.pide("a:licencia", 0) }
    Medidor { n: 2; x: i.ex(a.columnas[2]); grande: { var m = /[\d.,]+ ?[KMGT]B/.exec((a.d.cache || {}).texto || ""); return m ? m[0] : "0 GB" } icono: "papelera"; vivo: !(a.d.cache || {}).borrando; onClic: i.pide("a:borrar_cache", 0) }
    // ---- el estilo de la ventana: el de siempre o Isla
    IslaLlega {
        pg: a; n: 3; x: i.ex(a.columnas[3]); y: i.ey(76); width: 290 * a.k; height: 96 * a.k
        Row { spacing: 10 * a.k
            Repeater { model: ["clasico", "isla"]
                Item { required property string modelData; readonly property bool es: (a.d.estilo_ventana || "isla") === modelData; width: 140 * a.k; height: 96 * a.k
                    IslaEstilo { anchors.fill: parent; k: a.k; cual: modelData; opacity: es ? 1 : me2.containsMouse ? 0.9 : 0.6; Behavior on opacity { NumberAnimation { duration: 150 } } }
                    Rectangle { anchors { fill: parent; margins: -4 * a.k } radius: 28 * a.k; color: "transparent"; antialiasing: true; border { width: 2.4 * a.k; color: "white" } opacity: es ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 200 } } }
                    MouseArea { id: me2; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: i.pide("a:estilo_ventana", modelData) }
                    Accessible.role: Accessible.RadioButton; Accessible.name: modelData === "isla" ? "Isla" : qsTr("De siempre"); Accessible.checked: es; Accessible.onPressAction: i.pide("a:estilo_ventana", modelData) } } }
    }
    // ---- los interruptores
    Repeater {
        model: a.lista
        IslaLlega {
            id: it; required property var modelData; required property int index
            readonly property var con: a.nombres[modelData.clave] || [modelData.texto, "ajustes"]
            pg: a; n: 3 + Math.floor(index / 4) + (index % 4) * 0.5; x: i.ex(a.columnas[index % 4]); y: i.ey(204 + Math.floor(index / 4) * 132); width: 290 * a.k; height: 118 * a.k
            Rectangle { anchors.fill: parent; radius: 30 * a.k; antialiasing: true; color: mi.containsMouse ? "#19191C" : "transparent"; Behavior on color { ColorAnimation { duration: 140 } } }
            IslaIcono { x: 26 * a.k; y: 24 * a.k; nombre: it.con[1]; tam: 30 * a.k; color: it.modelData.si ? "white" : "#6E6E76"; Behavior on color { ColorAnimation { duration: 200 } } }
            IslaInterruptor { id: ultimo; anchors { right: parent.right; rightMargin: 24 * a.k } y: 21 * a.k; k: a.k; si: !!it.modelData.si }
            Text { x: 26 * a.k; y: 68 * a.k; width: parent.width - 46 * a.k; height: 38 * a.k; elide: Text.ElideRight; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 11; text: it.con[0]; color: it.modelData.si ? "white" : "#8E8E95"; font { family: i.familia; pixelSize: Math.max(1, 25 * a.k); weight: Font.Medium } Behavior on color { ColorAnimation { duration: 200 } } }
            MouseArea { id: mi; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: i.pide("a:interruptor", { "clave": it.modelData.clave, "si": !it.modelData.si }) }
            // los proxies ya hechos: abrir su carpeta
            Item { visible: it.modelData.clave === "proxies" && !!it.modelData.si; anchors { right: ultimo.left; rightMargin: 8 * a.k } y: 14 * a.k; width: 42 * a.k; height: 42 * a.k
                Rectangle { anchors.fill: parent; radius: width / 2; antialiasing: true; color: mc.containsMouse ? "#333338" : "transparent"; Behavior on color { ColorAnimation { duration: 140 } } }
                IslaIcono { anchors.centerIn: parent; nombre: "carpeta"; tam: 25 * a.k; color: "#C9C9CE" }
                MouseArea { id: mc; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: i.pide("a:abrir_proxies", 0) }
                Accessible.role: Accessible.Button; Accessible.name: qsTr("Abrir carpeta"); Accessible.onPressAction: i.pide("a:abrir_proxies", 0) }
            Accessible.role: Accessible.CheckBox; Accessible.name: it.con[0]; Accessible.checked: !!modelData.si; Accessible.onPressAction: i.pide("a:interruptor", { "clave": modelData.clave, "si": !modelData.si })
        }
    }
}
