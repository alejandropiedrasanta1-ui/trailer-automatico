// (1.7, parte 4) Pagina Ajustes. (1.9.29, 1-dic, la persona eligio la propuesta 10 de 10 «Tablero») Arriba cuatro
// MEDIDORES (Programa: version y buscar actualizaciones · Licencia · Salida: lo que sale y cuanto pesa · Cache: lo que
// ocupa y «Borrar»); debajo, «Interruptores» con la Voz original a la derecha y TODOS los interruptores (los 9 de
// Video y los 3 de Rendimiento) en fichas de a tres, cada una con su icono y lo que hace.
// Python (PaginaQML) pone d = {interruptores: [{clave, texto, si}], rendimiento: [{clave, texto, nota, si}],
// voz: [{clave, texto, si}], cache: {texto, frac, borrando}, version, act, buscando, licencia, proxies_ruta} y hace
// accion("interruptor"|"voz"|"borrar_cache"|"buscar"|"licencia"|"abrir_proxies", valor).
import QtQuick

Item {
    id: raiz
    // (1.8.4, auditoria) la pagina se ve (barra_qml.PaginaQML.sincronizar): sin esto sus animaciones infinitas
    // seguian con la pestaña escondida
    property bool activa: true
    property real escala: 0.6
    property string familia: "Segoe UI"
    property var d: ({})
    signal accion(string nombre, var valor)
    signal soltado(var urls)
    // las listas solo se renuevan si cambian (si no, el Repeater rehace las fichas y repite su entrada)
    property var interruptoresL: []
    property var vozL: []
    property var rendL: []
    onDChanged: {
        if (JSON.stringify(d.interruptores || []) !== JSON.stringify(interruptoresL)) interruptoresL = d.interruptores || []
        if (JSON.stringify(d.voz || []) !== JSON.stringify(vozL)) vozL = d.voz || []
        if (JSON.stringify(d.rendimiento || []) !== JSON.stringify(rendL)) rendL = d.rendimiento || []
    }
    readonly property var todos: interruptoresL.concat(rendL)
    // (15-dic, mejora 1088, VISTO al tocar un interruptor) cada clic cambia «si» en los datos, «todos» es otra lista y
    // el Repeater rehacía las 16 fichas un cuadro después: la perilla saltaba al final sin deslizarse y la ficha bajaba
    // los 3 px de «al pasar el ratón». Ahora el Repeater va por las CLAVES (solo cambia si entra o sale una ficha) y
    // cada ficha lee su dato de «porClave»
    readonly property bool cruza: typeof pulido !== "undefined" && !!pulido.m1088
    property var clavesL: []
    onTodosChanged: { var c = todos.map(function (x) { return x.clave }); if (JSON.stringify(c) !== JSON.stringify(clavesL)) clavesL = c }
    readonly property var porClave: { var m = {}; for (var i = 0; i < todos.length; i++) m[todos[i].clave] = todos[i]; return m }
    function px(v) { return Math.round(v * escala) }
    // (1.8.4) con movimiento reducido entra solo fundiendose (sin deslizar); «entro» avisa a las piezas que
    // escalonan su entrada (antes se animaban al crearse la pagina, escondida, y nunca se veia)
    signal entro()
    function entrar(dx) { var q = typeof quieto !== "undefined" && quieto
        opacity = 0; baja.x = q ? 0 : (dx || 0) * px(60); baja.y = (q || dx) ? 0 : px(14); entra.restart(); entro() }   // (1.7.8) dx: +1 entra desde la derecha (pestaña de mas adelante), -1 desde la izquierda
    transform: Translate { id: baja }
    ParallelAnimation { id: entra
        NumberAnimation { target: raiz; property: "opacity"; to: 1; duration: 200; easing.type: Easing.OutCubic }
        NumberAnimation { target: baja; property: "y"; to: 0; duration: 280; easing.type: Easing.OutQuint }
        NumberAnimation { target: baja; property: "x"; to: 0; duration: 300; easing.type: Easing.OutQuint } }

    implicitHeight: col.implicitHeight + px(40)

    // ---------------------------------------------------------------- lo que dice cada medidor
    readonly property bool es4k: { for (var i = 0; i < interruptoresL.length; i++) if (interruptoresL[i].clave === "4k") return !!interruptoresL[i].si; return false }
    readonly property string versionNum: { var m = /(\d+(\.\d+)+)/.exec(d.version || ""); return m ? m[1] : "…" }
    readonly property string versionDetalle: {
        if (d.buscando) return "Buscando actualizaciones…"
        if (d.act) return d.act
        var p = (d.version || "").split("·"); return (p.length > 1 ? p[1].trim() + " · " : "") + "buscar actualizaciones"
    }
    // d.licencia = licencia.resumen(): «Licencia TA-ABCD-…-WXYZ · activa en 1 de 2 equipos» (o sin licencia / omitida)
    readonly property var lic: {
        var s = d.licencia || ""
        if (/omitida/i.test(s)) return ["Sin pedir", "Desde el código"]
        if (/sin licencia/i.test(s)) return ["Sin licencia", "Toca para activar"]
        var m = /·\s*(activa|por verificar)(\s+en\s+(\d+)\s+de\s+(\d+)\s+equipos)?/i.exec(s)
        if (!m) return ["Tu clave", "Toca para verla o activarla"]
        var clave = s.replace(/^Licencia\s+/, "").split("·")[0].trim()
        return [m[1].charAt(0).toUpperCase() + m[1].slice(1), m[3] ? "En " + m[3] + " de " + m[4] + " equipos" : clave]
    }
    readonly property string cacheValor: { var m = /([\d.,]+\s*[KMGT]?B)/i.exec((d.cache || {}).texto || ""); return m ? m[1] : "…" }
    // lo que hace cada interruptor, en una linea (los de Rendimiento traen su nota de Python)
    readonly property var ayuda: ({
        "igualar": "Color natural limpio en cada toma",
        "ruido": "UltraNR en todas las tomas", "nitidez": "UltraSharpen (IA) en el nodo 2",
        "vert": "Los del celular entran al horizontal", "datos": "Momento y calidad en el archivo",
        "proxies": "En Videos › PROXIES", "cache": "DaVinci fluido al retocar",
        "rescate": "Motion Deblur en lo clave" })
    // (5-dic) lo que cuestan en el render, MEDIDO (armado/calidad.py)
    readonly property var ayudaSi: ({
        "flujo": "Speed Warp: render +47 % donde inventa", "super": "IA solo en las tomas agrandadas" })
    readonly property var ayudaNo: ({
        "flujo": "Movimiento fluido sin saltos", "super": "Más detalle en lo vertical" })
    // en la ficha, los nombres largos en corto (el de Python sigue igual)
    readonly property var corto: ({ "datos": "Etiquetas y estrellas", "cache": "Caché de render",
                                    "rescate": "Rescatar movidas", "api": "API · MCP", "celular": "Aviso al celular",
                                    "super": "Super Scale x2" })
    readonly property var iconos: ({
        "igualar": "pincel", "ruido": "onda", "nitidez": "brillo", "vert": "claqueta",
        "datos": "lapiz", "4k": "max", "proxies": "pelicula", "cache": "disco",
        "liberar": "x", "rescate": "brillo", "api": "engrane", "flujo": "refrescar", "super": "chip",
        "celular": "info", "quieto": "reloj" })
    // (15-dic, mejora 2203) sin iconos repetidos (engrane, disco, brillo) y el de 4K que ya no parece una casilla vacía:
    // los nuevos van dibujados con la regla de Lucide (piezas._FINOS)
    readonly property bool p2203: typeof pulido !== "undefined" && !!pulido.m2203
    readonly property var iconosNuevos: ({ "4k": "pantalla4k", "api": "codigo", "ingles": "idioma", "cache": "avance",
                                           "rescate": "movida", "celular": "celular" })
    function iconoDe(clave) { return (p2203 && iconosNuevos[clave]) || iconos[clave] || "engrane" }
    // (15-dic, mejora 2202) la ayuda de una ficha que no cabe en una línea va en dos (antes se cortaba con «…»:
    // «Claude Code u otro programa le …», «Google, Photoshop, Spotify y otr…»)
    readonly property bool p2202: typeof pulido !== "undefined" && !!pulido.m2202
    readonly property bool p2832: typeof pulido !== "undefined" && !!pulido.m2832
    readonly property bool p2342: typeof pulido !== "undefined" && !!pulido.m2342
    // (15-dic, mejora 1105) el gesto del icono al encender su ficha: cuánto gira cada uno (los demás solo crecen y vuelven)
    readonly property bool p1105: typeof pulido !== "undefined" && !!pulido.m1105
    function giroIcono(clave) { return ({ "flujo": 60, "quieto": 30, "super": 45, "nitidez": 20 })[clave] || 0 }
    function textoAyuda(m) {
        if (m.clave === "4k") return m.si ? "3840 × 2160 a 80 Mbps" : "Hoy: 1080p H.265 a 25 Mbps"
        if (ayudaSi[m.clave]) return m.si ? ayudaSi[m.clave] : ayudaNo[m.clave]
        if (m.nota) return m.nota.charAt(0).toUpperCase() + m.nota.slice(1)
        return ayuda[m.clave] || ""
    }

    Column {
        id: col
        width: raiz.width
        spacing: px(26)

        // ---------------------------------------------------------------- los cuatro medidores
        Row {
            id: medidores
            spacing: px(24)
            readonly property real ancho: (col.width - spacing * 3) / 4
            Medidor {
                width: medidores.ancho; retraso: 0
                titulo: "Programa"; icono: "engrane"; valor: raiz.versionNum
                detalle: raiz.versionDetalle; detalleColor: raiz.d.act ? "#E2B04F" : "#9DB0B6"
                ocupado: !!raiz.d.buscando
                onClic: raiz.accion("buscar", 0)
            }
            Medidor {
                width: medidores.ancho; retraso: 50
                titulo: "Licencia"; icono: "check"; valor: raiz.lic[0]; detalle: raiz.lic[1]
                valorColor: raiz.lic[0] === "Activa" ? "#FFFFFF" : (raiz.lic[0] === "Sin licencia" ? "#F2B84B" : "white")
                onClic: raiz.accion("licencia", 0)
            }
            Medidor {
                width: medidores.ancho; retraso: 100
                titulo: "Salida"; icono: "video"; valor: raiz.es4k ? "4K · H.265" : "1080p · H.265"; valorColor: "white"
                detalle: raiz.es4k ? "80 Mbps · ≈ 580 MB/min" : "25 Mbps · ≈ 180 MB/min"
                clicable: false
            }
            Medidor {
                id: medCache
                width: medidores.ancho; retraso: 150
                readonly property bool borrando: (raiz.d.cache || {}).borrando === true
                titulo: "Caché"; icono: "disco"; valor: raiz.cacheValor; valorColor: "#E2B04F"
                detalle: borrando ? "Borrando…" : "No toca tu material"
                enlace: borrando ? "" : "Borrar"
                barra: (raiz.d.cache || {}).frac || 0
                clicable: false
                onEnlaceClic: raiz.accion("borrar_cache", 0)
            }
        }

        // ---------------------------------------------------------------- «Interruptores» y la voz original
        Item {
            width: col.width; height: px(76)
            Row {
                anchors.verticalCenter: parent.verticalCenter; spacing: px(16)
                Image { anchors.verticalCenter: parent.verticalCenter; width: px(32); height: width
                    source: "image://icono/rayo/E2B04F/" + width; sourceSize: Qt.size(width * 4, height * 4) }
                Text { anchors.verticalCenter: parent.verticalCenter; text: qsTr("Interruptores"); color: "#E2B04F"
                    font.family: raiz.familia; font.pixelSize: px(28); font.weight: Font.DemiBold
                    font.capitalization: Font.AllUppercase; font.letterSpacing: px(5) }
            }
            // (1.9.28) la voz original de quien habla de corrido: en que duraciones
            // (1.9.33, la persona: «elimina eso») ya no se ve: quedan los de siempre (voz en 15 y 30 min)
            Row {
                visible: false
                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                spacing: px(10)
                Text { anchors.verticalCenter: parent.verticalCenter; text: qsTr("Voz original en"); color: "#9DB0B6"
                    font.family: raiz.familia; font.pixelSize: px(28); rightPadding: px(8) }
                Repeater {
                    model: raiz.vozL
                    Rectangle {
                        id: pv
                        property bool v: modelData.si
                        width: tv.implicitWidth + px(48); height: px(62); radius: height / 2
                        color: "transparent"      // (1.7.8) vidrio liquido
                        Vidrio { anchors.fill: parent; radio: parent.radius; tinte: pv.v ? "#FFFFFF" : "white"; tinteA: pv.v ? 0.85 : 0.05; brillo: "#FFFFFF"; brilloA: pv.v ? 0.35 : 0; filo: pv.v ? 1.0 : 0.7; encima: zv.containsMouse; apretado: zv.pressed }
                        scale: zv.pressed ? 0.95 : 1
                        Behavior on scale { NumberAnimation { duration: zv.pressed ? 90 : 300; easing.type: zv.pressed || (typeof quieto !== "undefined" && quieto) ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.2 } }
                        // (1.7.8, auditoria) texto oscuro sobre verde y el mismo peso: la pastilla no cambia de ancho
                        Text { id: tv; anchors.centerIn: parent; text: qsTr(modelData.texto)
                            color: pv.v ? "#04150D" : "white"
                            Behavior on color { ColorAnimation { duration: 180 } }
                            font.family: raiz.familia; font.pixelSize: px(26); font.weight: Font.DemiBold }
                        MouseArea { id: zv; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: { pv.v = !pv.v; raiz.accion("voz", { "clave": modelData.clave, "si": pv.v }) } }
                    }
                }
            }
        }

        // ---------------------------------------------------------------- todos los interruptores, de a tres
        Grid {
            id: fichas
            columns: 3
            columnSpacing: px(22); rowSpacing: px(18)
            readonly property real ancho: (col.width - columnSpacing * 2) / 3
            Repeater {
                model: raiz.cruza ? raiz.clavesL : raiz.todos
                Ficha { width: fichas.ancho; dato: raiz.cruza ? (raiz.porClave[modelData] || ({})) : modelData; retraso: 120 + index * 25 }
            }
        }
    }

    // ------------------------------------------------------------------ un medidor de arriba
    component Medidor: Rectangle {
        id: md
        property string titulo: ""
        property string icono: ""
        property string valor: ""
        property color valorColor: "#FFFFFF"
        property string detalle: ""
        property color detalleColor: "#9DB0B6"
        property string enlace: ""
        property real barra: -1
        property bool clicable: true
        property bool ocupado: false
        property int retraso: 0
        signal clic()
        signal enlaceClic()
        // (23-dic, mejora 2832) con el teclado: la tarjeta que se pulsa y el «Borrar» de la caché
        activeFocusOnTab: raiz.p2832 && clicable
        Keys.onReturnPressed: if (clicable && !ocupado) clic()
        Keys.onEnterPressed: if (clicable && !ocupado) clic()
        Keys.onSpacePressed: if (clicable && !ocupado) clic()
        Anillo { de: md; aire: 0; grosor: px(3) }       // (por dentro: arriba no hay sitio)
        height: px(206); radius: px(30)
        color: clicable && zonaMd.containsMouse ? Qt.rgba(1, 1, 1, 0.07) : Qt.rgba(14 / 255, 24 / 255, 26 / 255, 0.62)
        Behavior on color { ColorAnimation { duration: 180 } }
        border.width: 1; border.color: Qt.rgba(1, 1, 1, clicable && zonaMd.containsMouse ? 0.20 : 0.09)
        scale: clicable && zonaMd.pressed ? 0.98 : 1
        Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
        // (8-dic, mejora 85) al pasar el ratón se eleva 3 px (se asienta al apretar); con «quieto», no
        transform: Translate { y: md.clicable && zonaMd.containsMouse && !zonaMd.pressed && !quieto ? -px(3) : 0
            Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } } }
        Entrada { objetivo: md; retraso: md.retraso }
        Row {
            x: px(30); y: px(28); spacing: px(16)
            Rectangle { width: px(58); height: width; radius: px(16); color: Qt.rgba(1, 1, 1, 0.06)
                Image { anchors.centerIn: parent; width: px(30); height: width
                    source: "image://icono/" + md.icono + "/E2B04F/" + width; sourceSize: Qt.size(width * 4, height * 4)
                    // (el de «Programa» gira mientras busca)
                    RotationAnimation on rotation { running: md.ocupado && raiz.activa; loops: Animation.Infinite; from: 0; to: 360; duration: 1400 } } }
            Text { anchors.verticalCenter: parent.verticalCenter; text: qsTr(md.titulo); color: "#9DB0B6"
                font.family: raiz.familia; font.pixelSize: px(26) }
        }
        // (15-dic, mejora 1088) el valor y su detalle cruzan al cambiar («1080p · H.265» ↔ «4K · H.265», la caché al borrar)
        TextoCruce { x: px(30); y: px(100); width: parent.width - px(60); elide: Text.ElideRight
            base: qsTr(md.valor); color: md.valorColor; font.family: raiz.familia; font.pixelSize: px(48); font.weight: Font.Bold }
        TextoCruce { x: px(30); y: px(158); width: parent.width - px(60) - (lnk.visible ? lnk.width + px(16) : 0); elide: Text.ElideRight
            base: qsTr(md.detalle); color: md.detalleColor; font.family: raiz.familia; font.pixelSize: px(23) }
        // la barra de lo que ocupa (solo en «Caché»), arriba a la derecha
        Rectangle {
            visible: md.barra >= 0
            x: parent.width - width - px(30); y: px(52); width: parent.width * 0.38; height: px(14); radius: height / 2
            color: Qt.rgba(1, 1, 1, 0.08); clip: true
            Rectangle { height: parent.height; radius: height / 2
                width: Math.max(height, parent.width * Math.min(1, Math.max(0, md.barra)))
                Behavior on width { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
                gradient: Gradient { orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "#E2B04F" } GradientStop { position: 1; color: "#F6D27A" } } }
        }
        MouseArea { id: zonaMd; anchors.fill: parent; hoverEnabled: md.clicable; enabled: md.clicable && !md.ocupado
            cursorShape: md.clicable ? Qt.PointingHandCursor : Qt.ArrowCursor; onClicked: md.clic() }
        Text {
            id: lnk
            visible: md.enlace !== ""
            anchors.right: parent.right; anchors.rightMargin: px(30); y: px(156)
            text: qsTr(md.enlace); color: zl.containsMouse ? "#E2B04F" : "#FFFFFF"
            font.family: raiz.familia; font.pixelSize: px(25); font.weight: Font.Bold; font.underline: zl.containsMouse
            Behavior on color { ColorAnimation { duration: 150 } }
            activeFocusOnTab: raiz.p2832
            Keys.onReturnPressed: md.enlaceClic()
            Keys.onEnterPressed: md.enlaceClic()
            Keys.onSpacePressed: md.enlaceClic()
            Anillo { de: lnk; aire: px(9); grosor: px(3) }
            scale: zl.pressed ? 0.95 : 1
            MouseArea { id: zl; anchors.fill: parent; anchors.margins: -px(12); hoverEnabled: true
                cursorShape: Qt.PointingHandCursor; onClicked: md.enlaceClic() }
        }
    }

    // ------------------------------------------------------------------ una ficha con su interruptor
    component Ficha: Rectangle {
        id: f
        property var dato: ({})
        property int retraso: 0
        readonly property bool encendida: sw.v
        height: px(118); radius: px(26)
        color: zonaF.containsMouse ? Qt.rgba(1, 1, 1, 0.07) : Qt.rgba(14 / 255, 24 / 255, 26 / 255, 0.55)
        Behavior on color { ColorAnimation { duration: 180 } }
        border.width: 1
        border.color: f.encendida ? Qt.rgba(1, 1, 1, 0.32) : Qt.rgba(1, 1, 1, 0.07)
        Behavior on border.color { ColorAnimation { duration: 220 } }
        scale: zonaF.pressed ? 0.985 : 1
        Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
        transform: Translate { y: zonaF.containsMouse && !zonaF.pressed && !quieto ? -px(3) : 0     // (mejora 85)
            Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } } }
        Entrada { objetivo: f; retraso: f.retraso }
        // toda la ficha cambia el interruptor
        MouseArea { id: zonaF; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            onClicked: { sw.v = !sw.v; f.gesto(sw.v); raiz.accion("interruptor", { "clave": f.dato.clave, "si": sw.v }) } }
        Rectangle {
            id: caja
            x: px(22); anchors.verticalCenter: parent.verticalCenter
            width: px(58); height: width; radius: px(16)
            color: f.encendida ? Qt.rgba(1, 1, 1, 0.14) : Qt.rgba(1, 1, 1, 0.06)
            Behavior on color { ColorAnimation { duration: 220 } }
            Image { id: icoF; anchors.centerIn: parent; width: px(32); height: width
                source: "image://icono/" + raiz.iconoDe(f.dato.clave) + "/" + (f.encendida ? "FFFFFF" : "9DB0B6") + "/" + width
                sourceSize: Qt.size(width * 4, height * 4)
                // (15-dic, mejora 1105) al ENCENDER la ficha con un clic, su icono hace un gesto UNA vez: crece un poco y
                // vuelve con resorte; los que giran (flujo, reloj, chip, brillo) además giran un poco. Nunca en bucle;
                // con «quieto» o al llegar datos de Python, nada
                SequentialAnimation { id: gestoF
                    ParallelAnimation {
                        NumberAnimation { target: icoF; property: "scale"; to: 1.22; duration: 150; easing.type: Easing.OutCubic }
                        NumberAnimation { target: icoF; property: "rotation"; to: raiz.giroIcono(f.dato.clave); duration: 360; easing.type: Easing.OutCubic } }
                    ParallelAnimation {
                        NumberAnimation { target: icoF; property: "scale"; to: 1; duration: 360; easing.type: Easing.OutBack; easing.overshoot: 2.2 }
                        NumberAnimation { target: icoF; property: "rotation"; to: 0; duration: 380; easing.type: Easing.OutCubic } } }
            }
        }
        function gesto(si) { if (si && raiz.p1105 && !(typeof quieto !== "undefined" && quieto)) gestoF.restart() }
        Column {
            id: textosF
            x: caja.x + caja.width + px(16)
            // (17-dic, mejora 2342) VISTO: centrada, la ficha con la ayuda en DOS líneas subía su título y en la misma
            // fila quedaban a distinta altura («Caché de render» y «API · MCP»). Ahora TODAS se centran como si la ayuda
            // fuera de línea y media: el título siempre a la misma altura y la segunda línea, si la hay, cabe con aire
            anchors.verticalCenter: raiz.p2342 ? undefined : parent.verticalCenter
            y: Math.max(px(10), Math.round((f.height - tituloF.height - spacing
                                            - 1.5 * ayudaT.height / Math.max(1, ayudaT.lineCount)) / 2))
            width: sw.x - x - px(16)
            spacing: px(2)
            Text { id: tituloF; width: parent.width; elide: Text.ElideRight; text: qsTr(raiz.corto[f.dato.clave] || f.dato.texto || ""); color: "#F1F5F6"
                font.family: raiz.familia; font.pixelSize: px(26) }
            Text {
                id: ayudaT
                width: parent.width; elide: Text.ElideRight; color: "#9DB0B6"
                font.family: raiz.familia; font.pixelSize: px(19)
                wrapMode: raiz.p2202 ? Text.WordWrap : Text.NoWrap
                maximumLineCount: raiz.p2202 ? 2 : 2147483647       // (sin la mejora, el de Qt: sin tope)
                lineHeight: raiz.p2202 ? 0.94 : 1.0
                // los proxies: con ellos encendidos, «Abrir» lleva a su carpeta
                readonly property bool conAbrir: f.dato.clave === "proxies" && f.encendida && (raiz.d.proxies_ruta || "") !== ""
                textFormat: Text.StyledText
                // (15-dic, mejora 1088) la ayuda sigue al interruptor al instante (antes esperaba a Python y cambiaba en
                // seco: «Movimiento fluido sin saltos» ↔ «Speed Warp: render +47 %…») y CRUZA: se apaga y entra la nueva
                readonly property string base: qsTr(raiz.textoAyuda(raiz.cruza ? ({ "clave": f.dato.clave, "si": f.encendida, "nota": f.dato.nota }) : f.dato))
                property string visto: ""
                Component.onCompleted: visto = base
                onBaseChanged: {
                    if (!raiz.cruza || visto === "" || !raiz.activa || (typeof quieto !== "undefined" && quieto)) { cruceAy.stop(); opacity = 1; visto = base }
                    else cruceAy.restart()
                }
                SequentialAnimation { id: cruceAy
                    NumberAnimation { target: ayudaT; property: "opacity"; to: 0; duration: 90; easing.type: Easing.OutQuad }
                    ScriptAction { script: ayudaT.visto = ayudaT.base }
                    NumberAnimation { target: ayudaT; property: "opacity"; to: 1; duration: 180; easing.type: Easing.OutCubic } }
                text: (raiz.cruza ? visto : base) + (conAbrir ? "  ·  <font color='" + (za.containsMouse ? "#E2B04F" : "#FFFFFF") + "'><b>" + qsTr("Abrir") + "</b></font>" : "")
                MouseArea { id: za; anchors.fill: parent; enabled: parent.conAbrir; hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor; onClicked: raiz.accion("abrir_proxies", 0) }
            }
        }
        Interruptor {
            id: sw
            anchors.right: parent.right; anchors.rightMargin: px(24); anchors.verticalCenter: parent.verticalCenter
            escala: raiz.escala * 0.82; si: !!f.dato.si
            onCambiado: (si) => { f.gesto(si); raiz.accion("interruptor", { "clave": f.dato.clave, "si": si }) }
        }
    }

    // ------------------------------------------------------------------ (15-dic, mejora 1088) un texto que cruza
    // al cambiar: el de antes se apaga (90 ms) y entra el nuevo (180 ms). Sin la mejora, con «quieto» o con la página
    // escondida, cambia como siempre
    component TextoCruce: Text {
        id: tc
        property string base: ""
        property string visto: ""
        text: raiz.cruza ? visto : base
        Component.onCompleted: visto = base
        onBaseChanged: {
            if (!raiz.cruza || visto === "" || !raiz.activa || (typeof quieto !== "undefined" && quieto)) { anim.stop(); opacity = 1; visto = base }
            else anim.restart()
        }
        SequentialAnimation { id: anim
            NumberAnimation { target: tc; property: "opacity"; to: 0; duration: 90; easing.type: Easing.OutQuad }
            ScriptAction { script: tc.visto = tc.base }
            NumberAnimation { target: tc; property: "opacity"; to: 1; duration: 180; easing.type: Easing.OutCubic } }
    }

    // ------------------------------------------------------------------ la entrada escalonada de cada pieza
    // (cada vez que se entra a la pagina: «entro»; con movimiento reducido, solo el fundido)
    component Entrada: QtObject {
        property Item objetivo
        property int retraso: 0
        property var _anim: SequentialAnimation {
            PauseAnimation { duration: retraso }
            NumberAnimation { target: objetivo; property: "opacity"; from: 0; to: 1; duration: 240; easing.type: Easing.OutCubic } }
        property var _con: Connections { target: raiz; function onEntro() { if (objetivo) { objetivo.opacity = 0; _anim.restart() } } }
    }
}
