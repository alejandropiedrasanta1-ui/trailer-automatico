// (25-dic, la persona, entre diez diseños: «me gustó el 3, pero déjalo en ajustes como interfaz de estilo por si me quedo con el que tengo»)
// EL ESTILO «ISLA» DE LA VENTANA: fondo claro y UNA pieza negra que cambia de forma. Todo pasa dentro de ella: soltar la carpeta, elegir,
// trabajar, las plantillas y los ajustes. Se elige en Ajustes; el de siempre sigue debajo, entero, y es quien hace el trabajo.
// Python (interfaz/isla.py) pone `e` (lo que hay), `dh`, `dv` y `da` (los mismos datos de las páginas de siempre) y `t` (la raíz de Trabajo.qml,
// de donde sale todo lo del armado), y atiende `pide(acción, valor)`: «empezar», «h:…», «v:…», «a:…» = las acciones de cada página.
import QtQuick

Item {
    id: raiz
    property string familia: "Segoe UI"
    property var e: ({})
    property var dh: ({})
    property var dv: ({})
    property var da: ({})
    property var t: null
    property bool arrastra: false            // hay una carpeta encima
    property point tira: Qt.point(0, 0)      // hacia dónde la lleva el ratón (de -1 a 1)
    property bool fluido: true
    property bool activa: true               // Python: el estilo está puesto y la ventana se ve
    signal pide(string accion, var valor)
    readonly property bool quieto_: typeof quieto !== "undefined" && quieto
    readonly property bool vivo: activa && !quieto_
    // ---- medidas: se piensa en 1600×900 y se centra en la ventana
    readonly property real k: Math.max(0.36, Math.min(width / 1600, height / 900))
    function ex(v) { return width / 2 + (v - 800) * k }
    function ey(v) { return height / 2 + (v - 450) * k }

    // ---- qué se ve
    readonly property int pagina: e.pagina || 0
    readonly property bool trabaja: !!e.trabajo && t !== null
    readonly property string fin: trabaja ? t.final : ""
    readonly property bool hay: (e.carpetas || []).length > 0
    readonly property string modo: pagina === 4 ? "horizontal" : pagina === 5 ? "vertical" : pagina === 3 ? "ajustes"
        : trabaja ? (fin === "error" ? "error" : fin !== "" ? "final" : fino ? "fino" : "amplio")
        : e.mirando ? "mirando" : hay ? (arrastra ? "sala" : "sala") : arrastra ? "cerca" : "vacio"
    // trabajando: fina al empezar y en cada paso nuevo; luego se abre sola. Un clic en ella la deja como quieras
    property bool fino: true
    property bool _mano: false
    readonly property string pasoYa: tr.clave
    function tocaTrabajo() { _mano = true; fino = !fino; abre.stop() }
    onPasoYaChanged: if (trabaja && !_mano) { fino = true; abre.restart() }
    onTrabajaChanged: if (trabaja) { _mano = false; fino = true; abre.restart() }
    Timer { id: abre; interval: 3000; onTriggered: if (!raiz._mano) raiz.fino = false }

    // ---- la pieza: [x, y, ancho, alto, radio] y, dentro, el sitio de la foto. Las dos viajan juntas, desde donde estén
    readonly property var forma: { switch (modo) {
        case "vacio": return [590, 404, 420, 92, 46]
        case "cerca": return [530, 388, 540, 124, 62]
        case "mirando": return [610, 404, 380, 92, 46]
        case "sala": return [280, 128, 1040, 548, 96]
        case "fino": return [240, 376, 1120, 148, 74]
        case "amplio": return [370, 62, 860, 676, 100]
        case "final": return fi.pieza
        case "error": return [420, 250, 760, 344, 92]
        case "horizontal": return [150, 70, 1300, 664, 98]
        case "vertical": return [150, 70, 1300, 664, 98]
        default: return [150, 40, 1300, 704, 96] } }
    readonly property var formaFoto: { switch (modo) {
        case "sala": return [308, 156, 492, 492, 70]
        case "fino": return [262, 398, 104, 104, 52]
        case "amplio": return [398, 90, 804, 484, 74]
        case "final": return fi.grande
        case "horizontal": return [180, 100, 832, 468, 70]
        case "vertical": return [180, 100, 340, 604, 64]
        case "ajustes": case "error": return [760, 410, 80, 80, 40]
        default: return [764, 414, 72, 72, 36] } }
    readonly property bool conFoto: ["sala", "fino", "amplio", "final", "horizontal"].indexOf(modo) >= 0
    property var _de: forma
    property var _a: forma
    property var _fde: formaFoto
    property var _fa: formaFoto
    property real p: 1
    function _mix(a, b, f) { return a + (b - a) * f }
    function _ahora() { return [0, 1, 2, 3, 4].map(function (j) { return _mix(_de[j], _a[j], p) }) }
    function _ahoraF() { return [0, 1, 2, 3, 4].map(function (j) { return _mix(_fde[j], _fa[j], p) }) }
    property string _modoAntes: ""
    function _cambia() {
        if (String(forma) === String(_a) && String(formaFoto) === String(_fa)) return
        var q = _ahora(), f = _ahoraF(), estira = modo === "fino" || _modoAntes === "fino"
        viaje.stop(); _de = q; _fde = f; _a = forma; _fa = formaFoto; p = 0
        if (quieto_ || !activa) { p = 1 } else { viaje.duration = modo === "cerca" || _modoAntes === "cerca" && modo === "vacio" ? 320 : 860; viaje.easing.bezierCurve = estira ? [0.72, 0, 0.18, 1, 1, 1] : [0.2, 0.9, 0.24, 1, 1, 1]; viaje.start() }
        _modoAntes = modo
    }
    onFormaChanged: _cambia()
    onFormaFotoChanged: _cambia()
    NumberAnimation { id: viaje; target: raiz; property: "p"; to: 1; easing.type: Easing.BezierSpline; easing.bezierCurve: [0.2, 0.9, 0.24, 1, 1, 1] }
    // con la carpeta encima, la pieza se inclina hacia ella
    property point im: Qt.point(arrastra ? tira.x * 16 : 0, arrastra ? tira.y * 12 : 0)
    Behavior on im { PropertyAnimation { duration: 260; easing.type: Easing.OutCubic } }
    readonly property rect isla: Qt.rect(ex(_mix(_de[0], _a[0], p) + im.x), ey(_mix(_de[1], _a[1], p) + im.y), _mix(_de[2], _a[2], p) * k, _mix(_de[3], _a[3], p) * k)
    readonly property real islaR: _mix(_de[4], _a[4], p) * k

    // ---- el fondo, y mover la ventana desde él
    Rectangle { anchors.fill: parent; gradient: Gradient { GradientStop { position: 0; color: "#F6F6F8" } GradientStop { position: 1; color: "#E4E4E9" } } }
    function sueltaFondo() { fondo.visible = false; fondo.visible = true }      // (Mac: el sistema mueve la ventana y se queda con el «soltar»)
    MouseArea { id: fondo; anchors.fill: parent; onPressed: function (m) { if (m.y < Math.max(56, raiz.isla.y)) raiz.pide("mover", 0) } onDoubleClicked: function (m) { if (m.y < 64) raiz.pide("max", 0) } }

    // ---- la pieza y su sombra
    IslaForma { caja: raiz.isla; radio: raiz.islaR; sombra: 100 * raiz.k }
    // ---- lo de dentro no se sale de ella
    Item {
        id: dentro; x: raiz.isla.x; y: raiz.isla.y; width: raiz.isla.width; height: raiz.isla.height; clip: true
        Item {
            x: -dentro.x; y: -dentro.y; width: raiz.width; height: raiz.height
            // las palabras de la pieza cerrada
            Text {
                readonly property bool toca: raiz.modo === "vacio" || raiz.modo === "cerca"
                x: raiz.isla.x + (raiz.isla.width - width) / 2; y: raiz.isla.y + (raiz.isla.height - height) / 2; text: qsTr("Suelta tu carpeta"); color: "white"; opacity: toca ? 1 : 0; visible: opacity > 0.01
                font { family: raiz.familia; pixelSize: Math.max(1, 32 * raiz.k); weight: Font.Medium; letterSpacing: -0.7 * raiz.k } Behavior on opacity { NumberAnimation { duration: parent && parent.toca ? 260 : 100 } }
            }
            Row {
                readonly property bool toca: raiz.modo === "mirando"
                x: raiz.isla.x + (raiz.isla.width - width) / 2; y: raiz.isla.y + (raiz.isla.height - height) / 2; spacing: 20 * raiz.k; opacity: toca ? 1 : 0; visible: opacity > 0.01; Behavior on opacity { NumberAnimation { duration: 180 } }
                Text { text: raiz.e.mirando || ""; color: "white"; font { family: raiz.familia; pixelSize: Math.max(1, 31 * raiz.k); weight: Font.Medium } anchors.verticalCenter: parent.verticalCenter }
                IslaPuntos { k: raiz.k; vivo: parent.toca; anchors.verticalCenter: parent.verticalCenter }
            }
            IslaFoto {
                id: heroe
                readonly property real f0: raiz._mix(raiz._fde[0], raiz._fa[0], raiz.p)
                x: raiz.ex(f0 + raiz.im.x); y: raiz.ey(raiz._mix(raiz._fde[1], raiz._fa[1], raiz.p) + raiz.im.y); width: raiz._mix(raiz._fde[2], raiz._fa[2], raiz.p) * raiz.k; height: raiz._mix(raiz._fde[3], raiz._fa[3], raiz.p) * raiz.k; radio: raiz._mix(raiz._fde[4], raiz._fa[4], raiz.p) * raiz.k
                fuente: raiz.modo === "horizontal" ? ho.portada : raiz.modo === "final" ? fi.principal : raiz.trabaja ? tr.toma || raiz.fotoE : raiz.fotoE
                opacity: raiz.conFoto && fuente !== "" ? 1 : 0; visible: opacity > 0.004; Behavior on opacity { NumberAnimation { duration: raiz.conFoto ? 260 : 130 } }
                viva: raiz.vivo; funde: raiz.modo === "horizontal" ? ho.funde : raiz.modo === "fino" || raiz.modo === "amplio" ? 260 : 460; pie: raiz.modo === "final" ? 1 : raiz.modo === "amplio" ? 0.55 : 0; Behavior on pie { NumberAnimation { duration: 300 } }
            }
            // sin fotos todavía: su hueco
            Rectangle { x: heroe.x; y: heroe.y; width: heroe.width; height: heroe.height; radius: heroe.radio; color: "#19191C"; antialiasing: true; visible: raiz.conFoto && (heroe.fuente === "" || !heroe.lista); z: -1
                IslaIcono { anchors.centerIn: parent; nombre: "video"; tam: Math.min(parent.width, parent.height) * 0.24; color: "#4A4A50"; grosor: 1.3 } }
            IslaSala { i: raiz; activa: raiz.modo === "sala" }
            IslaTrabajo { id: tr; i: raiz; activa: raiz.modo === "fino" || raiz.modo === "amplio" }
            IslaFinal { id: fi; i: raiz; activa: raiz.modo === "final" || raiz.modo === "error" }
            IslaHorizontal { id: ho; i: raiz; activa: raiz.modo === "horizontal" }
            IslaVertical { id: ve; i: raiz; activa: raiz.modo === "vertical" }
            IslaAjustes { i: raiz; activa: raiz.modo === "ajustes" }
        }
    }
    MouseArea { visible: raiz.modo === "vacio"; x: raiz.isla.x; y: raiz.isla.y; width: raiz.isla.width; height: raiz.isla.height; cursorShape: Qt.PointingHandCursor; onClicked: raiz.pide("agregar", 0); Accessible.role: Accessible.Button; Accessible.name: qsTr("Suelta tu carpeta"); Accessible.onPressAction: raiz.pide("agregar", 0) }

    // ---- las fotos del evento: se turnan solas
    property int _turno: 0
    readonly property var fotosE: e.fotos || []
    readonly property string fotoE: fotosE.length ? String(fotosE[_turno % fotosE.length]) : ""
    onFotosEChanged: _turno = 0
    Timer { interval: 5200; repeat: true; running: raiz.vivo && raiz.modo === "sala" && raiz.fotosE.length > 1; onTriggered: raiz._turno++ }

    // ---- lo ya hecho: ver, retocar o sacar de nuevo
    Row {
        id: hecho
        readonly property var l: (raiz.e.hecho || [])
        anchors.horizontalCenter: parent.horizontalCenter; y: raiz.isla.y + raiz.isla.height + 24 * raiz.k; spacing: 10 * raiz.k
        opacity: l.length && (raiz.modo === "vacio" || raiz.modo === "sala" && raiz.k > 0) && raiz.p > 0.6 ? 1 : 0; visible: opacity > 0.01; Behavior on opacity { NumberAnimation { duration: 240 } }
        Repeater { model: hecho.l
            IslaBoton { required property var modelData; k: raiz.k; familia: raiz.familia; texto: modelData[1]; icono: modelData[2]; oscuro: "#FFFFFF"; gris: "#2A2A2E"; tam: 21; aire: 22; height: 52 * raiz.k; peso: Font.Medium; onClic: raiz.pide(modelData[0], 0) } }
    }

    // ---- las cuatro páginas
    Rectangle {
        id: menu
        width: 332 * raiz.k; height: 78 * raiz.k; radius: height / 2; color: "black"; antialiasing: true; anchors.horizontalCenter: parent.horizontalCenter; y: raiz.ey(822) - height / 2
        Repeater { model: [["casa", 0, "Inicio", qsTr("Inicio")], ["ap", 4, "Tráilers", qsTr("Horizontal")], ["pie", 5, "Plantillas", qsTr("Vertical")], ["aj", 3, "Ajustes", qsTr("Ajustes")]]
            Item {
                required property var modelData; required property int index
                readonly property bool es: raiz.pagina === modelData[1]
                width: 74 * raiz.k; height: menu.height; x: (18 + index * 74) * raiz.k
                IslaIcono { anchors.centerIn: parent; nombre: modelData[0]; tam: 29 * raiz.k; color: "white"; opacity: es ? 1 : mn.containsMouse ? 0.85 : 0.46; scale: mn.pressed ? 0.9 : 1; Behavior on opacity { NumberAnimation { duration: 160 } } Behavior on scale { NumberAnimation { duration: 120 } } }
                // trabajando y mirando otra página: el avance, alrededor de la casa
                IslaArco { anchors.centerIn: parent; width: 56 * raiz.k; height: width; grosor: 2.6 * raiz.k; f: raiz.t ? raiz.t.progreso : 0; opacity: index === 0 && raiz.trabaja && raiz.fin === "" && raiz.pagina !== 0 ? 1 : 0; visible: opacity > 0.01; Behavior on opacity { NumberAnimation { duration: 260 } } }
                MouseArea { id: mn; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: raiz.pide("ir", modelData[2]) }
                Accessible.role: Accessible.PageTab; Accessible.name: modelData[3]; Accessible.selected: es; Accessible.onPressAction: raiz.pide("ir", modelData[2])
            } }
    }

    // ---- la ventana: el menú del programa y sus tres botones
    component Cristal: Item { id: cr; property string icono: ""; property real m: 20; property bool rojo: false; property bool punto: false; signal clic(); width: 44; height: 44
        Rectangle { anchors { fill: parent; margins: 3 } radius: width / 2; antialiasing: true; color: cr.rojo && mc.containsMouse ? "#E5484D" : "black"; opacity: cr.rojo && mc.containsMouse ? 1 : mc.containsMouse ? 0.08 : 0; Behavior on opacity { NumberAnimation { duration: 130 } } }
        IslaIcono { anchors.centerIn: parent; nombre: cr.icono; tam: cr.m; color: cr.rojo && mc.containsMouse ? "white" : "#3A3A3F"; grosor: 1.6 }
        Rectangle { visible: cr.punto; x: parent.width - 14; y: 9; width: 8; height: 8; radius: 4; color: "#E5484D"; antialiasing: true }
        MouseArea { id: mc; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: cr.clic() }
        Accessible.role: Accessible.Button; Accessible.name: cr.icono; Accessible.onPressAction: cr.clic() }
    Image { id: logo; x: 20; y: 16; width: 36; height: 36; source: raiz.e.logo || ""; sourceSize: Qt.size(72, 72); smooth: true; mipmap: true; scale: ml.pressed ? 0.92 : ml.containsMouse ? 1.06 : 1; Behavior on scale { NumberAnimation { duration: 140 } }
        MouseArea { id: ml; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: raiz.pide("menu", 0) } Accessible.role: Accessible.Button; Accessible.name: qsTr("Más"); Accessible.onPressAction: raiz.pide("menu", 0) }
    Row { anchors { right: parent.right; rightMargin: 14; top: parent.top; topMargin: 12 }
        Cristal { icono: "registro"; punto: !!raiz.e.errores; onClic: raiz.pide("registro", 0) }
        Cristal { icono: "min"; onClic: raiz.pide("min", 0) } Cristal { icono: "max"; m: 18; onClic: raiz.pide("max", 0) } Cristal { icono: "x"; rojo: true; onClic: raiz.pide("cerrar", 0) } }

    // ---- los avisos: una pastilla que baja, dice una cosa y se va
    property var avisoQ: null                // {t, tipo, boton, queda, n}
    function avisa(a) { avisoQ = a; aviso.ver = true; if (a && a.queda) quita.stop(); else { quita.interval = a && a.boton ? 20000 : a && (a.tipo === "warn" || a.tipo === "error") ? 14000 : 6500; quita.restart() } }
    function calla() { aviso.ver = false }
    Timer { id: quita; onTriggered: aviso.ver = false }
    Rectangle {
        id: aviso; property bool ver: false
        readonly property real alto: 62 * Math.max(0.72, raiz.k)
        anchors.horizontalCenter: parent.horizontalCenter; y: -height - 12 + baja * (height + 30); height: Math.max(alto, ta.height + 24); radius: Math.min(height / 2, alto / 2); color: "black"; antialiasing: true
        width: Math.min(raiz.width * 0.62, fav.width + 2 * alto * 0.42 + (bav.visible ? 0 : 0)); visible: baja > 0.001
        // (25-dic) se anima lo que baja, no su sitio: al abrir o estirar la ventana cambiaba su alto y asomaba un hilo negro arriba
        property real baja: ver ? 1 : 0
        Behavior on baja { NumberAnimation { duration: aviso.ver ? 520 : 260; easing.type: aviso.ver ? Easing.OutQuint : Easing.InCubic } }
        Row { id: fav; anchors.centerIn: parent; spacing: 14 * Math.max(0.72, raiz.k)
            IslaIcono { anchors.verticalCenter: parent.verticalCenter; nombre: raiz.avisoQ && raiz.avisoQ.tipo === "ok" ? "ok" : raiz.avisoQ && (raiz.avisoQ.tipo === "warn" || raiz.avisoQ.tipo === "error") ? "aviso" : "campana"; tam: 24 * Math.max(0.72, raiz.k); color: raiz.avisoQ && raiz.avisoQ.tipo === "error" ? "#FF7A7F" : "white" }
            Text { id: ta; anchors.verticalCenter: parent.verticalCenter; text: raiz.avisoQ ? raiz.avisoQ.t : ""; color: "white"; wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight; width: Math.min(implicitWidth, raiz.width * 0.62 - 90 - (bav.visible ? bav.width : 0)); font { family: raiz.familia; pixelSize: Math.round(23 * Math.max(0.72, raiz.k)); weight: Font.Medium } }
            IslaBoton { id: bav; visible: !!(raiz.avisoQ && raiz.avisoQ.boton); anchors.verticalCenter: parent.verticalCenter; k: Math.max(0.72, raiz.k); familia: raiz.familia; encendido: true; texto: raiz.avisoQ ? raiz.avisoQ.boton || "" : ""; tam: 21; aire: 20; height: 44 * k; onClic: { raiz.calla(); raiz.pide("aviso_boton", 0) } } }
        MouseArea { anchors.fill: parent; z: -1; cursorShape: raiz.avisoQ && raiz.avisoQ.mas ? Qt.PointingHandCursor : Qt.ArrowCursor; onClicked: if (raiz.avisoQ && raiz.avisoQ.mas) raiz.pide("aviso_mas", 0); else raiz.calla() }
    }

    // ---- recién puesto el estilo: la pieza nace en el centro y se abre
    property int nacidas: 0
    function nace() { nacidas++; viaje.stop(); _de = [785, 435, 30, 30, 15]; _fde = [790, 440, 20, 20, 10]; _a = forma; _fa = formaFoto; p = 0; viaje.duration = 900; viaje.easing.bezierCurve = [0.2, 0.9, 0.24, 1, 1, 1]; viaje.start() }

    // ---- con el teclado: flechas en las plantillas
    focus: true
    Keys.onLeftPressed: modo === "horizontal" ? ho.mueve(-1) : modo === "vertical" ? ve.mueve(-1) : undefined
    Keys.onRightPressed: modo === "horizontal" ? ho.mueve(1) : modo === "vertical" ? ve.mueve(1) : undefined
    // (como en las páginas de siempre: Enter la usa, Espacio la enseña)
    Keys.onReturnPressed: modo === "horizontal" ? ho.teclaUsa() : modo === "vertical" ? ve.teclaUsa() : undefined
    Keys.onEnterPressed: modo === "horizontal" ? ho.teclaUsa() : modo === "vertical" ? ve.teclaUsa() : undefined
    Keys.onSpacePressed: modo === "horizontal" ? ho.mira() : modo === "vertical" ? ve.mira() : undefined
}
