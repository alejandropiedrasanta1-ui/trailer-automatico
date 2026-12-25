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
        case "vacio": return cuenta ? [530, 322, 540, 256, 92] : [590, 404, 420, 92, 46]
        case "cerca": return [530, 322, 540, 256, 92]
        case "mirando": return e.copia ? [490, 398, 620, 104, 52] : [560, 398, 480, 104, 52]
        case "sala": return [260, 128, 1080, 548, 96]
        case "fino": return [240, 376, 1120, 148, 74]
        case "amplio": return [370, 62, 860, 676, 100]
        case "final": return fi.pieza
        case "error": return [420, 250, 760, 344, 92]
        case "horizontal": return [150, 70, 1300, 664, 98]
        case "vertical": return [150, 70, 1300, 664, 98]
        default: return [150, 40, 1300, 704, 96] } }
    readonly property var formaFoto: { switch (modo) {
        case "sala": return [288, 156, 492, 492, 70]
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
    property bool _mismo: false              // cambia de forma sin cambiar de pantalla (el cuento del inicio): lo de fuera no se entera
    function _cambia() {
        if (String(forma) === String(_a) && String(formaFoto) === String(_fa)) return
        var q = _ahora(), f = _ahoraF(), estira = modo === "fino" || _modoAntes === "fino"
        viaje.stop(); _de = q; _fde = f; _a = forma; _fa = formaFoto; p = 0
        if (quieto_ || !activa) { p = 1 } else { viaje.duration = modo === "cerca" || _modoAntes === "cerca" && modo === "vacio" ? 420 : modo === "vacio" && _modoAntes === "vacio" ? 620 : 860; viaje.easing.bezierCurve = estira ? [0.72, 0, 0.18, 1, 1, 1] : [0.2, 0.9, 0.24, 1, 1, 1]; viaje.start() }
        if (modo === "fino" && _modoAntes === "sala" && !quieto_ && activa) siembra.restart()
        _mismo = modo === _modoAntes; _modoAntes = modo
    }
    onFormaChanged: _cambia()
    onFormaFotoChanged: _cambia()
    NumberAnimation { id: viaje; target: raiz; property: "p"; to: 1; easing.type: Easing.BezierSpline; easing.bezierCurve: [0.2, 0.9, 0.24, 1, 1, 1] }
    // ---- el inicio cuenta qué hace el programa (IslaMotionInicio): a los 2,6 s de estar vacío y luego cada 10, hasta ocho veces; en reposo, nada se mueve
    property bool cuenta: false
    property int _contadas: 0
    Timer { interval: raiz._contadas ? 10000 : 2600; running: raiz.vivo && raiz.modo === "vacio" && !raiz.cuenta && !viaje.running && raiz._contadas < 8 && !pulsa.containsMouse && !aviso.ver
        onTriggered: { cuento.active = true; raiz._contadas++; raiz.cuenta = true; cuento.item.cuenta() } }
    onModoChanged: { cuenta = false; _contadas = 0; if (modo === "sala") _turno = 0; if (cuento && cuento.item) cuento.item.calla(); if (modo !== "vacio" && modo !== "cerca") suelta_.restart() }
    onVivoChanged: if (!vivo) { cuenta = false; if (cuento && cuento.item) cuento.item.calla() }
    Timer { id: suelta_; interval: 700; onTriggered: if (raiz.modo !== "vacio") cuento.active = false }       // (sus fotos no se quedan en memoria)
    // ---- con la carpeta encima: se abre la boca de la carpeta de trazo
    property real boca: modo === "cerca" ? 1 : 0; Behavior on boca { enabled: raiz.vivo; NumberAnimation { duration: 420; easing.type: Easing.OutQuint } }
    property real cercania: arrastra ? Math.max(0, 1 - Math.sqrt(tira.x * tira.x + tira.y * tira.y)) : 1; Behavior on cercania { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
    // ---- «Empezar»: 1 mientras la línea blanca viaja a su sitio; luego baja a 0 y queda el avance
    property real semilla: 0
    SequentialAnimation { id: siembra; PropertyAction { target: raiz; property: "semilla"; value: 1 } PauseAnimation { duration: 640 } NumberAnimation { target: raiz; property: "semilla"; to: 0; duration: 380; easing.type: Easing.OutCubic } }
    // con la carpeta encima, la pieza se inclina hacia ella
    property point im: Qt.point(arrastra ? tira.x * 16 : 0, arrastra ? tira.y * 12 : 0)
    Behavior on im { PropertyAnimation { duration: 260; easing.type: Easing.OutCubic } }
    property real toca: modo !== "vacio" ? 0 : pulsa.pressed ? -3 : pulsa.containsMouse ? 5 : 0
    Behavior on toca { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
    readonly property rect isla: Qt.rect(ex(_mix(_de[0], _a[0], p) + im.x - toca * 1.6), ey(_mix(_de[1], _a[1], p) + im.y - toca), (_mix(_de[2], _a[2], p) + toca * 3.2) * k, (_mix(_de[3], _a[3], p) + toca * 2) * k)
    readonly property real islaR: (_mix(_de[4], _a[4], p) + toca) * k

    // ---- el fondo, y mover la ventana desde él
    Rectangle { anchors.fill: parent; gradient: Gradient { GradientStop { position: 0; color: "#F6F6F8" } GradientStop { position: 1; color: "#E4E4E9" } } }
    function sueltaFondo() { fondo.visible = false; fondo.visible = true }      // (Mac: el sistema mueve la ventana y se queda con el «soltar»)
    MouseArea { id: fondo; anchors.fill: parent; onPressed: function (m) { if (m.y < Math.max(56, raiz.isla.y)) raiz.pide("mover", 0) } onDoubleClicked: function (m) { if (m.y < 64) raiz.pide("max", 0) } }

    // ---- dónde están los novios en una foto: novios("file:///…") = [x, y, ancho, alto] de 0 a 1, o null (sin dato, al centro). De las del evento lo dice el proceso
    // que las analiza (datos_analisis: «@novios»); de las libres, IslaPlantillaLibres. (Una función nueva con cada dato: quien la usa se entera)
    IslaPlantillaLibres { id: libres }
    readonly property var _nov: t && t.datosAnalisis && t.datosAnalisis.novios ? t.datosAnalisis.novios : null
    readonly property var novios: { var n = _nov || ({}); return function (u) { return n[u] || libres.caja(u) } }
    function enFoto() { return heroe.caja() }    // en la foto grande, en sus puntos (o null)

    // ---- la pieza y su sombra
    IslaForma { readonly property real mete: Math.min(16 * raiz.k, raiz.isla.height * 0.12); caja: Qt.rect(raiz.isla.x + mete, raiz.isla.y + mete * 0.6, raiz.isla.width - 2 * mete, raiz.isla.height - mete * 2.1); radio: raiz.islaR; sombra: 104 * raiz.k; fuerza: 0.25; color: "transparent" }
    IslaForma { caja: raiz.isla; radio: raiz.islaR; sombra: 1; fuerza: 0 }
    // ---- lo de dentro no se sale de ella
    Item {
        id: dentro; x: raiz.isla.x; y: raiz.isla.y; width: raiz.isla.width; height: raiz.isla.height; clip: true
        Item {
            x: -dentro.x; y: -dentro.y; width: raiz.width; height: raiz.height
            // las palabras de la pieza cerrada
            Text {
                id: suelta
                readonly property bool toca: raiz.modo === "vacio" && !raiz.cuenta || raiz.modo === "cerca"
                x: raiz.isla.x + (raiz.isla.width - width) / 2; y: raiz.isla.y + (raiz.isla.height - height) / 2 + raiz.boca * 74 * raiz.k; text: qsTr("Suelta tu carpeta"); color: "white"; opacity: toca ? 1 : 0; visible: opacity > 0.01
                font { family: raiz.familia; pixelSize: Math.max(1, 32 * raiz.k); weight: Font.Medium; letterSpacing: -0.7 * raiz.k } Behavior on opacity { id: bs; SequentialAnimation { PauseAnimation { duration: bs.targetValue > 0.5 && raiz.modo === "vacio" ? 260 : 0 } NumberAnimation { duration: bs.targetValue > 0.5 ? 260 : 110 } } }      // (targetValue y no `toca`: salía con la duración de antes y se leía encima de la carpeta)
            }
            // (con la carpeta encima: la boca se abre más cuanto más cerca del centro está)
            IslaMotionCarpeta { x: raiz.isla.x + raiz.isla.width / 2; y: raiz.isla.y + raiz.isla.height / 2 - 34 * raiz.boca * raiz.k; k: raiz.k * (0.5 + 0.42 * raiz.boca); abre: raiz.boca * (0.35 + 0.65 * raiz.cercania); opacity: raiz.boca; visible: opacity > 0.01 }
            Loader { id: cuento; active: false; x: raiz.isla.x + raiz.isla.width / 2; y: raiz.isla.y + raiz.isla.height / 2; opacity: raiz.cuenta ? 1 : 0; visible: opacity > 0.01; Behavior on opacity { id: bc; NumberAnimation { duration: bc.targetValue > 0.5 ? 1 : 200 } }
                sourceComponent: IslaMotionInicio { k: raiz.k; onAcabo: raiz.cuenta = false } }
            IslaMotionCuenta { i: raiz; sala: sala; x0: 836; y0: 313 }
            // (copiando de una memoria USB: tarda, y se puede cancelar)
            IslaRedondo { readonly property bool toca: raiz.modo === "mirando" && !!raiz.e.copia; opacity: toca ? 1 : 0; visible: opacity > 0.01; Behavior on opacity { NumberAnimation { duration: 240 } } enabled: toca
                k: raiz.k; icono: "x"; fondo: "#232327"; nombre: qsTr("Cancelar la copia"); x: raiz.isla.x + raiz.isla.width - width - 26 * raiz.k; y: raiz.isla.y + (raiz.isla.height - height) / 2; onClic: raiz.pide("cancelar_copia", 0) }
            IslaMotionVuelan { id: vuelan; i: raiz; sitio: [288, 156, 492, 492, 70] }
            IslaFoto {
                id: heroe
                readonly property real f0: raiz._mix(raiz._fde[0], raiz._fa[0], raiz.p)
                readonly property var vu: vuelan.va ? vuelan.pose(4) : null
                x: vu ? raiz.ex(vu[0]) - width / 2 : raiz.ex(f0 + raiz.im.x); y: vu ? raiz.ey(vu[1]) - height / 2 : raiz.ey(raiz._mix(raiz._fde[1], raiz._fa[1], raiz.p) + raiz.im.y); width: (vu ? vu[2] : raiz._mix(raiz._fde[2], raiz._fa[2], raiz.p)) * raiz.k; height: vu ? width : raiz._mix(raiz._fde[3], raiz._fa[3], raiz.p) * raiz.k; radio: vu ? width * 70 / 492 : raiz._mix(raiz._fde[4], raiz._fa[4], raiz.p) * raiz.k
                rotation: vu ? vu[3] : 0
                fuente: raiz.modo === "horizontal" ? ho.portada : raiz.modo === "final" ? fi.principal : raiz.trabaja ? tr.toma || raiz.fotoE : raiz.fotoE
                opacity: raiz.conFoto && fuente !== "" && !vuelan.espera && !(raiz.modo === "horizontal" && ho.tapa) ? (vu ? vu[4] : 1) : 0; visible: opacity > 0.004; Behavior on opacity { id: bh; enabled: !vuelan.va && !vuelan.espera; NumberAnimation { duration: bh.targetValue > 0.5 ? 260 : 130 } }
                donde: raiz.novios; cerca: Math.max(0, Math.min(1, (300 * raiz.k - width) / (170 * raiz.k)))
                viva: raiz.vivo; funde: raiz.modo === "horizontal" ? ho.funde : raiz.modo === "fino" || raiz.modo === "amplio" ? 260 : 460; pie: raiz.modo === "final" ? 1 : raiz.modo === "amplio" ? 0.55 : 0; Behavior on pie { NumberAnimation { duration: 300 } }
            }
            // sin fotos todavía: su hueco
            Rectangle { x: raiz.ex(raiz._mix(raiz._fde[0], raiz._fa[0], raiz.p)); y: raiz.ey(raiz._mix(raiz._fde[1], raiz._fa[1], raiz.p)); width: raiz._mix(raiz._fde[2], raiz._fa[2], raiz.p) * raiz.k; height: raiz._mix(raiz._fde[3], raiz._fa[3], raiz.p) * raiz.k; radius: raiz._mix(raiz._fde[4], raiz._fa[4], raiz.p) * raiz.k; color: "#17171A"; antialiasing: true; opacity: Math.max(0, Math.min(1, raiz.p * 2.6 - 0.8)); visible: raiz.conFoto && (heroe.fuente === "" || !heroe.lista || vuelan.va || vuelan.espera); z: -1
                IslaIcono { anchors.centerIn: parent; nombre: "video"; tam: Math.min(parent.width, parent.height) * 0.24; color: "#4A4A50"; grosor: 1.3 } }
            IslaSala { id: sala; i: raiz; activa: raiz.modo === "sala" }
            IslaTrabajo { id: tr; i: raiz; activa: raiz.modo === "fino" || raiz.modo === "amplio" }
            IslaFinal { id: fi; i: raiz; activa: raiz.modo === "final" || raiz.modo === "error" }
            IslaHorizontal { id: ho; i: raiz; activa: raiz.modo === "horizontal" }
            IslaVertical { id: ve; i: raiz; activa: raiz.modo === "vertical" }
            IslaAjustes { i: raiz; activa: raiz.modo === "ajustes" }
            // «Empezar»: lo blanco del botón se recoge en una línea que viaja a donde empieza el avance (la onda de IslaTrabajo) y se queda en lo hecho
            Rectangle {
                readonly property real baja: 1 - Math.pow(1 - Math.min(1, raiz.p * 2.2), 3)
                readonly property real an: raiz._mix(raiz._mix(452, 400, raiz.p), 14, 1 - raiz.semilla)
                visible: raiz.semilla > 0.004; color: "white"; antialiasing: true; opacity: Math.min(1, raiz.semilla * 2)
                width: an * raiz.k; height: raiz._mix(96, 6, baja) * raiz.k; radius: height / 2; x: raiz.ex(raiz._mix(836, 700, raiz.p)); y: raiz.ey(raiz._mix(600, 450, raiz.p)) - height / 2
                Text { anchors.centerIn: parent; text: qsTr("Empezar"); color: "black"; opacity: Math.max(0, 1 - raiz.p * 9); visible: opacity > 0.01; font { family: raiz.familia; pixelSize: Math.max(1, 32 * raiz.k); weight: Font.DemiBold; letterSpacing: -0.64 * raiz.k } }
            }
        }
    }
    MouseArea { id: pulsa; visible: raiz.modo === "vacio"; x: raiz.isla.x; y: raiz.isla.y; width: raiz.isla.width; height: raiz.isla.height; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: raiz.pide("agregar", 0); Accessible.role: Accessible.Button; Accessible.name: qsTr("Suelta tu carpeta"); Accessible.onPressAction: raiz.pide("agregar", 0) }

    // ---- las fotos del evento: se turnan solas
    property int _turno: 0
    readonly property var fotosE: e.fotos || []
    readonly property string fotoE: fotosE.length ? String(fotosE[_turno % fotosE.length]) : ""
    onFotosEChanged: _turno = 0
    Timer { interval: 5200; repeat: true; running: raiz.vivo && raiz.modo === "sala" && raiz.fotosE.length > 1 && raiz._turno < 2 * raiz.fotosE.length; onTriggered: raiz._turno++ }      // (vistas dos veces, se quedan quietas: no toda la noche)

    // ---- lo ya hecho: ver, retocar o sacar de nuevo
    Row {
        id: hecho
        readonly property var l: (raiz.e.hecho || [])
        anchors.horizontalCenter: parent.horizontalCenter; y: raiz.ey(703.5); spacing: 10 * raiz.k
        opacity: l.length && (raiz.modo === "vacio" || raiz.modo === "sala") && (raiz.p > 0.6 || raiz._mismo) ? 1 : 0; visible: opacity > 0.01; Behavior on opacity { NumberAnimation { duration: 240 } }
        Repeater { model: hecho.l
            IslaBoton { required property var modelData; k: raiz.k; familia: raiz.familia; texto: modelData[1]; icono: modelData[2]; oscuro: "#FFFFFF"; gris: "#2A2A2E"; tam: 22; aire: 22; height: 52 * raiz.k; peso: Font.Medium; onClic: raiz.pide(modelData[0], 0) } }
    }

    // ---- los eventos que esperan en la cola: el que sigue y cuántos más; sale de detrás del menú. Un clic, la cola entera (sumar, ordenar, vaciar)
    IslaBoton {
        readonly property var l: raiz.e.cola || []
        property string dice: ""
        onLChanged: if (l.length) dice = (String(l[0]).length > 22 ? String(l[0]).slice(0, 21) + "…" : l[0]) + (l.length > 1 ? "  +" + (l.length - 1) : "")
        property real sale: l.length ? 1 : 0; Behavior on sale { enabled: raiz.vivo; NumberAnimation { duration: 520; easing.type: Easing.OutQuint } }
        k: raiz.k; familia: raiz.familia; oscuro: "#000000"; gris: "#FFFFFF"; tam: 22; aire: 22; height: 54 * raiz.k; peso: Font.Medium; icono: "capas"; texto: dice; nombre: qsTr("Cola de eventos") + ": " + l.join(", ")
        x: menu.x + menu.width + (14 - (1 - sale) * 90) * raiz.k; y: menu.y + (menu.height - height) / 2; opacity: Math.min(1, sale * 1.6); visible: sale > 0.01; onClic: raiz.pide("cola", 0)
    }

    // ---- las cuatro páginas
    Rectangle {
        id: menu
        width: 332 * raiz.k; height: 78 * raiz.k; radius: height / 2; color: "black"; antialiasing: true; anchors.horizontalCenter: parent.horizontalCenter; y: raiz.ey(822) - height / 2
        // (dónde estás: una luz que viaja de una a otra)
        Rectangle { property real va: [0, 4, 5, 3].indexOf(raiz.pagina); Behavior on va { enabled: raiz.vivo; NumberAnimation { duration: 520; easing.type: Easing.OutQuint } }
            width: 66 * raiz.k; height: 54 * raiz.k; radius: height / 2; antialiasing: true; color: "#2A2A2E"; x: (18 + va * 74 + 4) * raiz.k; anchors.verticalCenter: parent.verticalCenter }
        Repeater { model: [["casa", 0, "Inicio", qsTr("Inicio")], ["ap", 4, "Tráilers", qsTr("Horizontal")], ["pie", 5, "Plantillas", qsTr("Vertical")], ["aj", 3, "Ajustes", qsTr("Ajustes")]]
            Item {
                required property var modelData; required property int index
                readonly property bool es: raiz.pagina === modelData[1]
                width: 74 * raiz.k; height: menu.height; x: (18 + index * 74) * raiz.k
                onEsChanged: if (es && raiz.vivo && (index === 1 || index === 2)) seGira.restart()
                NumberAnimation { id: seGira; target: dib; property: "rotation"; from: 90; to: 0; duration: 620; easing.type: Easing.OutQuint }
                IslaIcono { id: dib; anchors.centerIn: parent; nombre: modelData[0]; tam: 29 * raiz.k; color: "white"; opacity: es ? 1 : mn.containsMouse ? 0.9 : 0.55; scale: mn.pressed ? 0.9 : 1; Behavior on opacity { NumberAnimation { duration: 140 } } Behavior on scale { NumberAnimation { duration: 140 } } }
                // trabajando y mirando otra página: el avance, alrededor de la casa
                IslaArco { anchors.centerIn: parent; width: 56 * raiz.k; height: width; grosor: 2.6 * raiz.k; f: raiz.t ? raiz.t.progreso : 0; opacity: index === 0 && raiz.trabaja && raiz.fin === "" && raiz.pagina !== 0 ? 1 : 0; visible: opacity > 0.01; Behavior on opacity { NumberAnimation { duration: 260 } } }
                MouseArea { id: mn; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: raiz.pide("ir", modelData[2]) }
                Accessible.role: Accessible.PageTab; Accessible.name: modelData[3]; Accessible.selected: es; Accessible.onPressAction: raiz.pide("ir", modelData[2])
            } }
    }

    // ---- lo que el programa lleva de otros: chiquito, en la esquina de Ajustes
    Text {
        id: cred; readonly property bool toca: raiz.modo === "ajustes"
        anchors { right: parent.right; bottom: parent.bottom; rightMargin: 26; bottomMargin: 20 } text: qsTr("Créditos"); color: mcr.containsMouse ? "#111114" : "#75757D"; Behavior on color { ColorAnimation { duration: 140 } }
        opacity: toca ? 1 : 0; visible: opacity > 0.01; enabled: toca; scale: mcr.pressed ? 0.95 : 1; Behavior on opacity { NumberAnimation { duration: 260 } } font { family: raiz.familia; pixelSize: Math.max(12, 19 * raiz.k); weight: Font.Medium }
        MouseArea { id: mcr; anchors { fill: parent; margins: -10 } hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: raiz.pide("a:creditos", 0) }
        Accessible.role: Accessible.Button; Accessible.name: text; Accessible.onPressAction: raiz.pide("a:creditos", 0)
    }

    // ---- la ventana: el menú del programa y sus tres botones
    component Cristal: Item { id: cr; property string icono: ""; property real m: 20; property bool rojo: false; property bool punto: false; signal clic(); width: 44; height: 44
        // (en una ventana baja la pieza llega hasta aquí arriba: el icono, gris oscuro sobre negro, no se veía)
        readonly property bool negro: { var q = raiz.isla, r = raiz.islaR, c = mapToItem(raiz, width / 2, height / 2), dx = Math.max(q.x + r - c.x, c.x - q.x - q.width + r), dy = Math.max(q.y + r - c.y, c.y - q.y - q.height + r); return raiz.width > 0 && Math.max(dx, dy) < r && !(dx > 0 && dy > 0 && dx * dx + dy * dy > r * r) }
        Rectangle { anchors { fill: parent; margins: 3 } radius: width / 2; antialiasing: true; color: cr.rojo && mc.containsMouse ? "#E5484D" : "black"; opacity: cr.rojo && mc.containsMouse ? 1 : mc.containsMouse ? 0.08 : 0; Behavior on opacity { NumberAnimation { duration: 130 } } }
        IslaIcono { anchors.centerIn: parent; nombre: cr.icono; tam: cr.m; color: cr.rojo && mc.containsMouse ? "white" : cr.negro ? "#D6D6DB" : "#3A3A3F"; grosor: 1.6 }
        Rectangle { visible: cr.punto; x: parent.width - 14; y: 9; width: 8; height: 8; radius: 4; color: "#E5484D"; antialiasing: true }
        MouseArea { id: mc; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: cr.clic() }
        Accessible.role: Accessible.Button; Accessible.name: ({ "registro": qsTr("Registro"), "min": qsTr("Minimizar"), "max": qsTr("Maximizar"), "x": qsTr("Cerrar") })[cr.icono]; Accessible.onPressAction: cr.clic() }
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
        anchors.horizontalCenter: parent.horizontalCenter; y: -height - 12 + baja * (height + 30); height: Math.max(alto, ta.height + 24); radius: Math.min(height / 2, alto / 2); color: "black"; antialiasing: true; border { width: Math.max(1, 1.5 * raiz.k); color: "#3A3A3F" }      // (el filo: encima de la pieza abierta era negro con negro)
        width: Math.min(raiz.width * 0.62, fav.width + 2 * alto * 0.42 + (bav.visible ? 0 : 0)); visible: baja > 0.001
        // (25-dic) se anima lo que baja, no su sitio: al abrir o estirar la ventana cambiaba su alto y asomaba un hilo negro arriba
        property real baja: ver ? 1 : 0
        Behavior on baja { NumberAnimation { duration: aviso.ver ? 520 : 260; easing.type: aviso.ver ? Easing.OutQuint : Easing.InCubic } }
        Row { id: fav; anchors.centerIn: parent; spacing: 14 * Math.max(0.72, raiz.k)
            IslaIcono { anchors.verticalCenter: parent.verticalCenter; nombre: raiz.avisoQ && raiz.avisoQ.tipo === "ok" ? "ok" : raiz.avisoQ && (raiz.avisoQ.tipo === "warn" || raiz.avisoQ.tipo === "error") ? "aviso" : "campana"; tam: 24 * Math.max(0.72, raiz.k); color: raiz.avisoQ && raiz.avisoQ.tipo === "error" ? "#FF7A7F" : "white" }
            Text { id: ta; anchors.verticalCenter: parent.verticalCenter; text: raiz.avisoQ ? raiz.avisoQ.t : ""; color: "white"; wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight; width: Math.min(implicitWidth, raiz.width * 0.62 - 90 - (bav.visible ? bav.width : 0)); font { family: raiz.familia; pixelSize: Math.round(22 * Math.max(0.72, raiz.k)); weight: Font.Medium } }
            IslaBoton { id: bav; visible: !!(raiz.avisoQ && raiz.avisoQ.boton); anchors.verticalCenter: parent.verticalCenter; k: Math.max(0.72, raiz.k); familia: raiz.familia; encendido: true; texto: raiz.avisoQ ? raiz.avisoQ.boton || "" : ""; tam: 22; aire: 20; height: 44 * k; onClic: { raiz.calla(); raiz.pide("aviso_boton", 0) } } }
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
