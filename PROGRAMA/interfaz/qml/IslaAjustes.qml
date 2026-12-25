// (25-dic, estilo «Isla») AJUSTES: una rejilla de 5 × 4 sin huecos. Arriba, la versión, la licencia, la caché y los dos estilos de la ventana, cada
// uno con su medidor; abajo, los interruptores. Las casillas de las puntas llevan su esquina de fuera a 60: la de la pieza (96) menos el aire (36).
// (25-dic, la persona: «agrega más motion graphics») cada icono HACE lo que significa: al entrar, uno tras otro; al encenderlo, entero (con su foto si
// arregla la imagen: IslaGestoDemo); apagado, se queda como es la cosa SIN ese ajuste (IslaIcono con «guarda»).
import QtQuick
import "isla_iconos.js" as I

IslaPagina {
    id: a
    readonly property var d: i ? i.da || ({}) : ({})
    readonly property real k: i ? i.k : 1
    // ---- la rejilla
    readonly property real an: 236 * k
    function cx(c) { return i.ex(186 + c * 248) }
    function cy(f) { return i.ey(192 + f * 176) }
    // los interruptores, en tres filas sin huecos: cinco en cada una, y la última casilla se estira hasta el borde (en Mac son catorce). Con
    // dieciséis o con doce, las filas se reparten: 5, 5 y 6; 4, 4 y 4
    function enFila(f) { var n = casillas.count, b = Math.floor(n / 3); return n >= 13 && n <= 15 ? 5 : Math.max(1, b + (f >= 3 - n % 3 ? 1 : 0)) }
    function sitio(j) { var f = 0, fin = j === casillas.count - 1; while (f < 2 && j >= enFila(f)) { j -= enFila(f); f++ } var c = 1240 / enFila(f); return [f, j, j * c, (fin ? 1240 - j * c : c) - 12] }      // fila, columna, dónde empieza y su ancho
    // el nombre corto y el dibujo de cada uno (los de fábrica son largos)
    readonly property var nombres: ({ igualar: [qsTr("Igualar luz"), "sol"], ruido: [qsTr("Quitar ruido"), "ruido"], nitidez: [qsTr("Nitidez"), "enfoque"], vert: [qsTr("Videos verticales"), "pie"], datos: [qsTr("Estrellas"), "marcada"],
        rescate: [qsTr("Rescatar movidas"), "estable"], flujo: ["Optical Flow", "cuadros"], "super": ["Super Scale x2", "pantalla4k"], proxies: ["Proxies", "proxies"], cache: [qsTr("Caché de render"), "cache"], api: ["API · MCP", "api"],
        celular: [qsTr("Aviso al celular"), "suena"], quieto: [qsTr("Menos movimiento"), "calma"], ingles: ["English", "idioma"], liberar: [qsTr("Cerrar lo pesado"), "rayo"] })
    // los interruptores por su clave: la lista solo se rehace si cambia CUÁLES hay (con la lista entera de modelo, tocar uno rehacía los quince y ninguno llegaba a moverse)
    readonly property var lista: (d.interruptores || []).concat(d.rendimiento || [])
    readonly property string claves: lista.map(function (x) { return x.clave }).join(",")
    readonly property var estados: { var o = {}; for (var j = 0; j < lista.length; j++) o[lista[j].clave] = lista[j]; return o }
    property string tocada: ""                   // el que acaba de tocar la persona: ese se enseña

    // ---- al entrar, en cascada (la casilla llega con IslaLlega; su icono, un poco después)
    function cuando(n) { return espera + n * 55 + 230 }
    function cascada() {
        if (!i || i.quieto_) return
        iVer.icono.haz(cuando(0)); iLic.icono.haz(cuando(1)); iCac.icono.haz(cuando(2)); segm.restart(); mini.restart()
        for (var n = 0; n < casillas.count; n++) { var c = casillas.itemAt(n); if (c) c.entra() }
    }
    onActivaChanged: if (activa) { tocada = ""; elegido = estiloYa; cascada() }
    on_NacidasChanged: if (activa) cascada()

    component Medidor: IslaLlega {
        id: me
        property int col: 0
        property string grande: ""
        property string dibujo: ""
        property alias icono: imd
        property bool claro: false               // blanca: hay algo que hacer
        property bool vivo: true                 // si se puede pulsar
        property bool flojo: false               // el dato, en gris (se está mirando o vaciando)
        readonly property color tinta: claro ? "black" : "white"
        default property alias medida: abajo.data
        signal clic()
        pg: a; n: col; x: a.cx(col); y: i.ey(76); width: a.an; height: 104 * a.k
        Rectangle { anchors.fill: parent; radius: 30 * a.k; topLeftRadius: (me.col === 0 ? 60 : 30) * a.k; antialiasing: true; color: me.claro ? (mm.containsMouse ? "#E6E6EA" : "#FFFFFF") : mm.containsMouse && me.vivo ? "#1C1C1F" : "#141417"; Behavior on color { ColorAnimation { duration: 240 } } }
        Item { anchors.fill: parent; scale: mm.pressed ? 0.97 : 1; Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
            IslaIcono { id: imd; x: 26 * a.k; y: 34 * a.k; nombre: me.dibujo; tam: 30 * a.k; color: me.claro ? "black" : "#9A9AA1"; Behavior on color { ColorAnimation { duration: 240 } } }
            Text { x: 70 * a.k; y: 49 * a.k - height / 2; width: parent.width - 84 * a.k; elide: Text.ElideRight; text: me.grande; color: me.tinta; opacity: me.flojo ? 0.5 : 1; Behavior on opacity { NumberAnimation { duration: 240 } }
                fontSizeMode: Text.HorizontalFit; minimumPixelSize: 11; font { family: i.familia; pixelSize: Math.max(1, 32 * a.k); weight: Font.DemiBold; letterSpacing: -0.7 * a.k; features: ({ "tnum": 1 }) } }
            Item { id: abajo; x: 26 * a.k; y: 82 * a.k; width: parent.width - 52 * a.k; height: 4 * a.k } }
        MouseArea { id: mm; anchors.fill: parent; enabled: me.vivo; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: me.clic() }
        Accessible.role: Accessible.Button; Accessible.name: me.grande; Accessible.onPressAction: me.clic()
    }
    // una barra fina: cuánto
    component Barra: Rectangle { property real f: 0; property color tono: "white"; anchors.fill: parent; radius: height / 2; color: "#2C2C31"; antialiasing: true
        Rectangle { width: Math.max(parent.height, parent.width * Math.min(1, parent.f)); height: parent.height; radius: height / 2; color: parent.tono; antialiasing: true; visible: parent.f > 0.004 } }

    // ---- la versión: se busca (media vuelta tras media vuelta, y acaba en su sitio), se baja (la barra) y, lista, la casilla se pone blanca
    readonly property string num: { var m = /(\d+(\.\d+)+)/.exec(d.version || ""); return m ? m[1] : "—" }
    readonly property var _bajando: /^Bajando la versi[oó]n [\d.]+…\s*(?:(\d+)\s*%)?/.exec(d.act || "")
    readonly property var _nueva: /^(?:Versi[oó]n|Hay una versi[oó]n nueva:?) \(?(\d+(?:\.\d+)+)/.exec(d.act || "")
    readonly property string vQue: _bajando ? "baja" : d.buscando || /^Buscando/.test(d.act || "") ? "busca" : _nueva ? "lista" : ""
    readonly property real vF: _bajando ? Number(_bajando[1] || 0) / 100 : vQue === "lista" ? 1 : 0
    property bool alDia: false                   // recién buscada y no hay otra: su palomita, un momento
    property string _vAntes: ""
    onVQueChanged: { if (_vAntes === "busca" && vQue === "" && /^Al d[ií]a/.test(d.act || "")) { alDia = true; yaVista.restart() } _vAntes = vQue; if (activa) iVer.icono.haz(60) }
    Timer { id: yaVista; interval: 2400; onTriggered: a.alDia = false }
    Medidor { id: iVer; col: 0; grande: a.vQue === "baja" ? Math.round(100 * a.vF) + " %" : a.vQue === "lista" ? a._nueva[1] : a.num; claro: a.vQue === "lista"; flojo: a.vQue === "busca"
        dibujo: a.alDia ? "ok" : a.vQue === "baja" || a.vQue === "lista" ? "descarga" : "refrescar"; onDibujoChanged: if (a.activa) icono.haz(0); onClic: i.pide("a:buscar", 0)
        Connections { target: iVer.icono; enabled: a.activa; function onHecho() { if (a.vQue === "busca") iVer.icono.haz(60) } }
        Barra { f: vista; property real vista: a.vF; Behavior on vista { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } } opacity: a.vQue === "baja" ? 1 : 0; visible: opacity > 0.01; Behavior on opacity { NumberAnimation { duration: 240 } } } }

    // ---- la licencia: los días de prueba que quedan (tres tramos) o en cuántas computadoras está
    readonly property string licencia: { var s = d.licencia || "", m; if ((m = /^Prueba gratis\s*·\s*(.+)$/.exec(s))) return m[1] === "terminada" ? qsTr("Activar") : qsTr(m[1]); if (/sin licencia/i.test(s)) return qsTr("Activar"); if (/^\d+ (d[ií]as?|h|min)$/.test(s)) return qsTr(s); if (/activa\s+en\s+\d+/i.test(s)) return qsTr("Activa"); return qsTr("Licencia") }
    readonly property var tramos: { var s = d.licencia || "", m; if ((m = /activa\s+en\s+(\d+)\s+de\s+(\d+)/i.exec(s))) return [Math.min(6, Number(m[2])), Number(m[1])]
        if ((m = /^Prueba gratis\s*·\s*(\d+)\s*(\S+)/.exec(s)) || (m = /^(\d+)\s*(d[ií]as?|h|min)/.exec(s))) return [3, /^d/i.test(m[2]) ? Number(m[1]) : Math.max(0.12, /^h/i.test(m[2]) ? Number(m[1]) / 24 : 0.05)]
        return /^Prueba gratis/.test(s) ? [3, 0] : [0, 0] }
    property real llena: 1
    NumberAnimation { id: segm; target: a; property: "llena"; from: 0; to: 1; duration: 1500 }
    Medidor { id: iLic; col: 1; grande: a.licencia; dibujo: "llave"; onClic: { icono.haz(0); i.pide("a:licencia", 0) }
        Row { anchors.fill: parent; spacing: 6 * a.k
            Repeater { model: a.tramos[0]
                Barra { required property int index; anchors.fill: undefined; width: (parent.width - (a.tramos[0] - 1) * 6 * a.k) / Math.max(1, a.tramos[0]); height: parent.height; f: Math.max(0, Math.min(1, a.tramos[1] - index)) * I.suave(a.llena, 0.3 + 0.16 * index, 0.62 + 0.16 * index) } } } }

    // ---- la caché: cuánto hay, y al vaciarla la cifra y la barra bajan de verdad hasta lo que quede
    readonly property var cache: d.cache || ({})
    readonly property bool vacia: !!cache.borrando
    readonly property var _gb: /([\d.,]+) ?([KMGT])B/.exec(cache.texto || "")
    readonly property real mb: _gb ? Number(_gb[1].replace(",", ".")) * ({ K: 0.001, M: 1, G: 1000, T: 1e6 })[_gb[2]] : -1
    property real mbVisto: -1
    onMbChanged: if (mb >= 0) { if (mbVisto < 0 || !activa || i.quieto_) { cuenta.stop(); mbVisto = mb } else { cuenta.to = mb; cuenta.restart(); iCac.icono.haz(0) } }
    NumberAnimation { id: cuenta; target: a; property: "mbVisto"; duration: 1100; easing.type: Easing.InOutCubic }
    Medidor { id: iCac; col: 2; dibujo: "papelera"; vivo: !a.vacia; flojo: a.vacia || a.mbVisto < 0
        grande: a.mbVisto < 0 ? "—" : a.mbVisto < 1 ? "0 GB" : !cuenta.running && a._gb ? a._gb[0] : a.mbVisto >= 1000 ? (a.mbVisto / 1000).toFixed(1) + " GB" : Math.round(a.mbVisto) + " MB"; onClic: i.pide("a:borrar_cache", 0)
        readonly property bool sigue: a.vacia && a.activa; onSigueChanged: if (sigue) icono.haz(0)
        Connections { target: iCac.icono; function onHecho() { if (iCac.sigue) iCac.icono.haz(420) } }       // (mientras se vacía, una y otra vez)
        Barra { f: Math.max(0, a.mbVisto) / 30000 * I.suave(a.llena, 0.4, 1); tono: a.vacia ? "#7A7A82" : "white" } }

    // ---- el estilo de la ventana: el aro viaja al elegido, su muestra se abre y entonces cambia
    readonly property string estiloYa: d.estilo_ventana || "isla"
    property string elegido: estiloYa
    onEstiloYaChanged: elegido = estiloYa
    property real tEstilo: 1
    NumberAnimation { id: mini; target: a; property: "tEstilo"; from: -0.45; to: 1; duration: 1350 }
    Timer { id: cambia; interval: 380; onTriggered: i.pide("a:estilo_ventana", a.elegido) }
    function estilo(m) { if (m === elegido || cambia.running) return; elegido = m; tEstilo = 1; if (i.quieto_) i.pide("a:estilo_ventana", m); else cambia.restart() }
    Repeater { model: ["clasico", "isla"]
        IslaLlega { id: es; required property string modelData; required property int index; readonly property bool si: a.elegido === modelData
            pg: a; n: 3 + index; x: a.cx(3 + index); y: i.ey(76); width: a.an; height: 104 * a.k
            Rectangle { anchors.fill: parent; radius: 30 * a.k; topRightRadius: (es.index ? 60 : 30) * a.k; antialiasing: true; color: me2.containsMouse ? "#1C1C1F" : "#141417"; Behavior on color { ColorAnimation { duration: 240 } } }
            IslaGestoEstilo { anchors.centerIn: parent; width: 124 * a.k; height: 70 * a.k; k: a.k; cual: es.modelData; t: Math.max(0, a.tEstilo); opacity: es.si ? 1 : 0.55; scale: me2.pressed ? 0.97 : 1; Behavior on opacity { NumberAnimation { duration: 240 } } Behavior on scale { NumberAnimation { duration: 140 } } }
            MouseArea { id: me2; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: a.estilo(es.modelData) }
            Accessible.role: Accessible.RadioButton; Accessible.name: modelData === "isla" ? "Isla" : qsTr("De siempre"); Accessible.checked: si; Accessible.onPressAction: a.estilo(modelData) } }
    IslaLlega { pg: a; n: 4; width: 136 * a.k; height: 82 * a.k; x: a.cx(3 + donde) + (a.an - width) / 2; y: i.ey(76) + (104 * a.k - height) / 2
        property real donde: a.elegido === "isla" ? 1 : 0; Behavior on donde { enabled: a.activa && !a.i.quieto_; NumberAnimation { duration: 320; easing.type: Easing.OutQuint } }
        Rectangle { anchors.fill: parent; radius: 21 * a.k; color: "transparent"; antialiasing: true; border { width: 2.4 * a.k; color: "white" } } }

    // ---- los interruptores
    Repeater {
        id: casillas
        model: a.claves === "" ? [] : a.claves.split(",")
        IslaLlega {
            id: it; required property string modelData; required property int index
            readonly property var dato: a.estados[modelData] || ({})
            readonly property bool si: !!dato.si
            readonly property var con: a.nombres[modelData] || [qsTr(dato.texto || ""), modelData === "editor" ? "corte" : "ajustes"]      // (el editor: el nombre del suyo)
            readonly property bool fijo: !!dato.fijo          // solo dice cuál hay: sin interruptor
            readonly property var donde: a.sitio(index)
            readonly property int fila: donde[0]
            readonly property int columna: donde[1]
            readonly property bool ultima: index === casillas.count - 1
            readonly property real grande: demo.item && !demo.item.conFoto ? demo.item.abre : 0      // el icono, creciendo
            readonly property real foto: demo.item && demo.item.conFoto ? demo.item.abre : 0
            pg: a; n: 2 + fila + columna; x: a.cx(0) + donde[2] * a.k; y: a.cy(fila); width: donde[3] * a.k; height: 164 * a.k
            function entra() { dib.haz(a.cuando(n), !si) }                          // (el apagado enseña lo que haría y vuelve)
            property bool _lista: false
            Component.onCompleted: _lista = true
            onSiChanged: if (_lista && a.tocada === modelData && a.activa && !(typeof quieto !== "undefined" && quieto)) { if (si) { demo.active = false; demo.active = true } else if (demo.item) demo.item.cierra() }
            function toca() { a.tocada = modelData; i.pide("a:interruptor", { "clave": modelData, "si": !si }) }
            Rectangle { anchors.fill: parent; radius: 30 * a.k; bottomLeftRadius: (it.fila === 2 && it.columna === 0 ? 60 : 30) * a.k; bottomRightRadius: (it.ultima && it.fila === 2 ? 60 : 30) * a.k; antialiasing: true; color: mi.containsMouse ? "#1C1C1F" : "#141417"; Behavior on color { ColorAnimation { duration: 240 } } }
            Loader { id: demo; anchors.fill: parent; active: false; sourceComponent: IslaGestoDemo { clave: it.modelData; k: a.k; dura: conFoto ? 1200 : 1.3 * I.dura(it.con[1]); onAcabo: Qt.callLater(function () { demo.active = false }) } }
            IslaIcono { id: dib; nombre: it.con[1]; guarda: true; gesto: it.si; siempre: it.modelData === "quieto"; ritmo: it.grande > 0 ? 1.4 : 1; cada: demo.active ? 0 : 33
                x: (26 + (it.width / a.k / 2 - 39 - 26) * it.grande) * a.k; y: (24 + (60 - 24) * it.grande) * a.k; tam: (30 + 48 * it.grande) * a.k; grosor: 1.7 - 0.4 * it.grande
                color: it.si ? "white" : "#7A7A82"; Behavior on color { ColorAnimation { duration: 240 } } }
            IslaInterruptor { id: llave; visible: !it.fijo; anchors { right: parent.right; rightMargin: 22 * a.k } y: 21 * a.k; k: a.k; si: it.si; aprieta: mi.pressed }
            Text { x: 26 * a.k; y: 114 * a.k; width: parent.width - 44 * a.k; elide: Text.ElideRight; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 11; text: it.con[0]; color: it.si ? "white" : "#9A9AA1"; opacity: 1 - it.grande
                font { family: i.familia; pixelSize: Math.max(1, 22 * a.k); weight: Font.Medium; letterSpacing: -0.2 * a.k } Behavior on color { ColorAnimation { duration: 240 } } }
            MouseArea { id: mi; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: it.toca() }
            // los proxies ya hechos: abrir su carpeta
            Item { visible: it.modelData === "proxies" && it.si; opacity: 1 - it.foto; anchors { right: llave.left; rightMargin: 8 * a.k } y: 18 * a.k; width: 42 * a.k; height: 42 * a.k
                Rectangle { anchors.fill: parent; radius: width / 2; antialiasing: true; color: mc.containsMouse ? "#333338" : "transparent"; Behavior on color { ColorAnimation { duration: 140 } } }
                IslaIcono { id: carp; anchors.centerIn: parent; nombre: "carpeta"; tam: 24 * a.k; color: "#9A9AA1" }
                MouseArea { id: mc; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { carp.haz(0); i.pide("a:abrir_proxies", 0) } }
                Accessible.role: Accessible.Button; Accessible.name: qsTr("Abrir carpeta"); Accessible.onPressAction: i.pide("a:abrir_proxies", 0) }
            Accessible.role: it.fijo ? Accessible.Button : Accessible.CheckBox; Accessible.name: it.fijo && it.dato.nota ? it.dato.nota : it.con[0]; Accessible.checked: it.si; Accessible.onPressAction: it.toca()
        }
    }
}
