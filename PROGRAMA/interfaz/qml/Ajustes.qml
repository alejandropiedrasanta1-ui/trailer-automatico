// (1.7, parte 4) Pagina Ajustes. (1.9.29, 1-dic, la persona eligio la propuesta 10 de 10 «Tablero») Cuatro MEDIDORES (Programa:
// version y buscar actualizaciones · Licencia · Salida · Cache y «Borrar») y TODOS los interruptores.
// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») Las quince explicaciones y los rótulos ya no están:
// cada interruptor es una pantallita que ENSEÑA lo que hace (AjusteDemo.qml: apagado, lo que pasa sin él; encendido, lo que deja),
// con su nombre debajo; cada medidor, un aro con su dibujo, su valor y lo que cuenta sin palabras (los equipos de la licencia, los
// días de la prueba, cuánto del disco). Nada escrito sale al pasar el ratón (la persona, 1-dic): solo se mueve la pantallita. En una
// ventana ultraancha los medidores van en columna a la izquierda y las pantallitas crecen.
// Python (PaginaQML) pone d = {interruptores: [{clave, texto, si, nota?}], rendimiento: [{clave, texto, nota, si}],
// cache: {texto, frac, borrando}, version, act, buscando, licencia, proxies_ruta} y hace
// accion("interruptor"|"borrar_cache"|"buscar"|"licencia"|"abrir_proxies", valor).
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
    readonly property bool _calma: typeof quieto !== "undefined" && quieto
    // la lista solo se renueva si cambia (si no, el Repeater rehace las fichas y repite su entrada). (24-dic) Las dos de Python en
    // UNA: puestas de una en una, las quince fichas se hacían dos veces al abrir
    property var todos: []
    onDChanged: {
        var t = (d.interruptores || []).concat(d.rendimiento || [])
        if (JSON.stringify(t) !== JSON.stringify(todos)) todos = t
        var m = /([\d.,]+)\s*([KMGT]?B)/i.exec((d.cache || {}).texto || "")
        if (m) { cacheN = parseFloat(m[1].replace(",", ".")); cacheU = m[2]; cacheHay = true }      // (mientras mide o borra, la última)
    }
    // (15-dic, mejora 1088, VISTO al tocar un interruptor) cada clic cambia «si» en los datos, «todos» es otra lista y
    // el Repeater rehacía las 16 fichas un cuadro después: la perilla saltaba al final sin deslizarse. Ahora va por las CLAVES
    // (solo cambia si entra o sale una ficha) y cada ficha lee su dato de «porClave»
    property var clavesL: []
    onTodosChanged: { var c = todos.map(function (x) { return x.clave }); if (JSON.stringify(c) !== JSON.stringify(clavesL)) clavesL = c }
    readonly property var porClave: { var m = {}; for (var i = 0; i < todos.length; i++) m[todos[i].clave] = todos[i]; return m }
    function px(v) { return Math.round(v * escala) }
    // (1.8.4) con movimiento reducido entra solo fundiendose (sin deslizar); «entro» avisa a las piezas que
    // escalonan su entrada (antes se animaban al crearse la pagina, escondida, y nunca se veia)
    signal entro()
    property real barre: 1                 // los aros se llenan al entrar, una vez
    function entrar(dx, espera) { aguarda.duration = espera || 0
        // (24-dic: 14 y no 60 como las otras: esta llena su pieza a lo ancho y la columna de la derecha llegaba cortada, sin borde)
        opacity = 0; baja.x = _calma ? 0 : (dx || 0) * px(14); baja.y = (_calma || dx) ? 0 : px(14); entra.restart()
        if (_calma) { barreA.stop(); barre = 1 } else { barre = 0; barreA.restart() }
        entro() }   // (1.7.8) dx: +1 entra desde la derecha (pestaña de mas adelante), -1 desde la izquierda
    transform: Translate { id: baja }
    // (24-dic, mejora 2930) espera a que se vaya la página de antes, si la hay (barra_qml.PaginaQML.entra_ya)
    SequentialAnimation { id: entra
        PauseAnimation { id: aguarda; duration: 0 }
        ParallelAnimation {
            NumberAnimation { target: raiz; property: "opacity"; to: 1; duration: 200; easing.type: Easing.OutCubic }
            NumberAnimation { target: baja; property: "y"; to: 0; duration: 280; easing.type: Easing.OutQuint }
            NumberAnimation { target: baja; property: "x"; to: 0; duration: 300; easing.type: Easing.OutQuint } } }
    SequentialAnimation { id: barreA
        PauseAnimation { duration: 160 + aguarda.duration }
        NumberAnimation { target: raiz; property: "barre"; to: 1; duration: 760; easing.type: Easing.OutCubic } }
    // (24-dic, mejora 2931, VISTO cuadro a cuadro: las 15 fichas salían de una en una, 0,8 s) entran en diagonal, todas en 0,4 s
    readonly property bool _p2931: typeof pulido !== "undefined" && !!pulido.m2931
    function turno(i) { return _p2931 ? 60 + 26 * (Math.floor(i / 5) + i % 5) : 120 + i * 25 }
    // (29-dic, mejora 3280) al encender un ajuste, una luz le da la vuelta a su tarjeta (una sola pieza para todas: va a la que toca)
    readonly property bool _p3280: typeof pulido !== "undefined" && !!pulido.m3280
    property var _sellos: ({})
    function sellado(i, s) { var a = _sellos[i]; _sellos[i] = s; return a !== undefined && a !== s && s !== "" && _p3280 && activa && barre >= 1 }
    function luce(f) { if (_p3280 && f.encendida) { filoA.de = f; filoA.da() } }
    // (OJO: nunca llenando `raiz`. El alto de la página sale de lo que lleva dentro, barra_qml._alto_real: con ella puesta de lado a lado, repintaba con cada dato)
    Filo { id: filoA; property Item de: null; parent: de || raiz; width: de ? de.width : 0; height: de ? de.height : 0; radio: de ? de.radius : 0; vivo: raiz.activa; aire: raiz.px(18); linea: Math.max(1.4, raiz.px(3)); dura: 700 }
    readonly property bool p2832: typeof pulido !== "undefined" && !!pulido.m2832

    // ---------------------------------------------------------------- el reparto: medidores arriba, o en columna si sobra ancho
    readonly property real wM: width / Math.max(0.01, escala)          // el ancho, en medidas de la maqueta
    readonly property bool ancha: wM > 2250
    readonly property int altoTodo: px(1036)
    readonly property int aire: px(20)
    readonly property int anchoMed: ancha ? px(530) : Math.floor((width - 4 * aire) / 5)      // (25-dic) cinco: también el estilo de la ventana
    readonly property int altoMed: ancha ? Math.floor((altoTodo - 4 * aire) / 5) : px(150)
    readonly property int fichasX: ancha ? anchoMed + px(30) : 0
    readonly property int fichasY: ancha ? 0 : altoMed + px(26)
    readonly property int anchoF: Math.floor((width - fichasX - 4 * aire) / 5)
    readonly property int altoF: Math.floor((altoTodo - fichasY - 2 * aire) / 3)
    // (25-dic) tres filas de cinco; con dieciséis o con doce se reparten sin huecos: 5, 5 y 6; 4, 4 y 4
    function enFila(f) { var n = clavesL.length, b = Math.floor(n / 3); return n >= 13 && n <= 15 ? 5 : Math.max(1, b + (f >= 3 - n % 3 ? 1 : 0)) }
    function sitioF(j) { var f = 0; while (f < 2 && j >= enFila(f)) { j -= enFila(f); f++ } var c = enFila(f); return [f, j, c === 5 ? anchoF : Math.floor((width - fichasX - (c - 1) * aire) / c)] }
    implicitHeight: altoTodo + px(50)

    // ---------------------------------------------------------------- lo que dice cada medidor
    readonly property bool todo4k: (porClave["4k"] || {}).si === true
    readonly property bool es4k: todo4k || d.sale4k === true          // (28-dic) los horizontales salen en 4K aunque el interruptor de antes esté apagado
    readonly property string versionNum: { var m = /(\d+(\.\d+)+)/.exec(d.version || ""); return m ? m[1] : "…" }
    // lo que dice Python de las actualizaciones (l_act), en su estado: aro que gira, que avanza, cerrado o rojo
    readonly property var prog: {
        var a = d.act || "", m
        if (d.buscando || /^Buscando/.test(a)) return { estado: "va", f: -1, valor: versionNum, pista: "Buscando actualizaciones…" }
        if ((m = /^Bajando la versión (\d+(?:\.\d+)+)…\s*(?:(\d+)\s*%)?/.exec(a))) return { estado: "va", f: m[2] ? m[2] / 100 : -1, valor: m[1], pista: a }
        if ((m = /^Versión (\d+(?:\.\d+)+) lista/.exec(a))) return { estado: "nueva", valor: m[1], nota: "Al cerrar", pista: a }
        if ((m = /^Hay una versión nueva:? \(?(\d+(?:\.\d+)+)/.exec(a))) return { estado: "nueva", valor: m[1], nota: "Nueva", pista: a }
        if (/^(No se pudo|Actualizaciones:)/.test(a)) return { estado: "mal", valor: versionNum, nota: "No se pudo", pista: a }      // (al lado, la vuelta: probar otra vez)
        return { estado: "listo", valor: versionNum, pista: "Al día: buscar actualizaciones" }
    }
    // d.licencia = licencia.resumen(): «Licencia TA-ABCD-…-WXYZ · activa en 1 de 2 equipos», «Prueba gratis · 2 días» (u horas,
    // «terminada», «en pausa»), sin licencia u omitida. dias: los arcos encendidos de la prueba (3, uno por día)
    readonly property var lic: {
        var s = d.licencia || "", m = /^Prueba gratis\s*·\s*(.+)$/.exec(s)
        if (m) {
            var q = m[1].trim(), n = /^(\d+)\s+(\S+)/.exec(q)
            if (n) return { caso: "prueba", valor: q, nota: "Prueba", dias: /^hora/.test(n[2]) ? n[1] / 24 : +n[1], pista: s }
            if (/pausa/.test(q)) return { caso: "pausa", valor: "Prueba", nota: "Corrige la fecha", dias: 0, pista: s }       // (el reloj del equipo se atrasó)
            return { caso: "termino", valor: "Prueba", boton: "Activar", dias: 0, pista: s }
        }
        if (/sin licencia/i.test(s)) return { caso: "falta", valor: "Licencia", boton: "Activar", pista: s }
        m = /·\s*(activa|por verificar)(?:\s+en\s+(\d+)\s+de\s+(\d+)\s+equipos)?/i.exec(s)
        if (!m) return { caso: "libre", valor: "Licencia", pista: s }             // (desde el código no se pide)
        var si = /^activa/i.test(m[1])
        return { caso: si ? "activa" : "duda", valor: "Licencia", nota: si ? "" : "Por verificar", usados: m[2] ? +m[2] : 0, equipos: si && m[3] ? Math.min(6, +m[3]) : 0, pista: s }
    }
    property real cacheN: 0
    property string cacheU: "GB"
    property bool cacheHay: false

    // en la ficha, los nombres largos en corto (el de Python sigue igual)
    // (25-dic, la persona: «menos texto») una palabra: lo demás lo enseña su escena
    readonly property var corto: ({ "igualar": "Luz", "ruido": "Sin ruido", "vert": "Verticales", "datos": "Estrellas", "cache": "Caché", "rescate": "Rescate",
                                    "api": "API", "celular": "Celular", "super": "Super Scale", "proxies": "Proxies", "quieto": "Quieto", "liberar": "Liberar" })
    // un nombre que no cabe, en dos renglones parejos («Igualar luz / y color», no «Igualar luz y / color»)
    function parte(t) {
        var p = t.split(" "), bien = t, m = 1e9
        for (var i = 1; i < p.length; i++) {
            var a = p.slice(0, i).join(" "), b = p.slice(i).join(" "), q = Math.max(a.length, b.length) + (/^(y|al|de|lo|la|para|and|to|the|of|for)$/i.test(p[i - 1]) ? 2.5 : 0)
            if (q < m) { m = q; bien = a + "\n" + b }
        }
        return bien
    }
    // lo que hace cada uno: solo para el lector de pantalla (a la vista lo cuenta su escena).
    // (5-dic) lo que cuestan en el render, MEDIDO (armado/calidad.py)
    function ayuda(m) {
        var t = { "igualar": "Color natural limpio en cada toma", "ruido": "UltraNR en todas las tomas", "nitidez": "UltraSharpen (IA) en el nodo 2",
            "vert": "Los del celular entran al horizontal", "datos": "Momento y calidad en el archivo", "proxies": "En Videos › PROXIES",
            "cache": "DaVinci fluido al retocar", "rescate": "Motion Deblur en lo clave", "editor": m.nota || "",
            "flujo": m.si ? "Speed Warp: render +47 % donde inventa" : "Movimiento fluido sin saltos",
            "super": m.si ? "IA solo en las tomas agrandadas" : "Más detalle en lo vertical",
            "4k": m.si ? "3840 × 2160 a 80 Mbps" : "Hoy: 1080p H.265 a 25 Mbps" }[m.clave] || m.nota || ""
        return qsTr(m.texto || "") + (t ? ". " + qsTr(t.charAt(0).toUpperCase() + t.slice(1)) : "")
    }

    // ---------------------------------------------------------------- los medidores
    Medidor {
        i: 0; icono: "claqueta"; pista: raiz.prog.pista
        estado: raiz.prog.estado; lleno: raiz.prog.f === undefined ? 1 : raiz.prog.f
        tono: ({ "listo": "#5CD69A", "mal": "#E5534B" })[raiz.prog.estado] || "#E2B04F"
        sello: ({ "listo": "palomita", "mal": "x", "nueva": "descarga" })[raiz.prog.estado] || ""
        valor: raiz.prog.valor; valorTono: raiz.prog.estado === "nueva" ? "#E2B04F" : "#FFFFFF"
        ocupado: !!raiz.d.buscando
        onClic: raiz.accion("buscar", 0)
        id: mProg
        Row {
            spacing: mProg.m(14)
            Rectangle { width: mProg.m(50); height: width; radius: width / 2; antialiasing: true; opacity: mProg.ocupado ? 0.35 : 1
                color: Qt.rgba(1, 1, 1, mProg.encima ? 0.14 : 0.05); border.width: 1; border.color: Qt.rgba(1, 1, 1, mProg.encima ? 0.42 : 0.2)
                Behavior on color { ColorAnimation { duration: 150 } }
                Image { anchors.centerIn: parent; width: mProg.m(27); height: width; mipmap: true
                    source: "image://icono/refrescar/F4F5F5/" + Math.max(8, width); sourceSize: Qt.size(width * 4, height * 4)
                    rotation: mProg.encima && !raiz._calma ? 180 : 0
                    Behavior on rotation { NumberAnimation { duration: 460; easing.type: Easing.OutCubic } } } }
            Nota { anchors.verticalCenter: parent.verticalCenter; tam: mProg.m(26); base: qsTr(raiz.prog.nota || ""); color: raiz.prog.estado === "mal" ? "#FF8A80" : "#E2B04F" }
        }
    }
    Medidor {
        id: mLic
        readonly property var l: raiz.lic
        i: 1; icono: l.caso === "pausa" ? "" : "llave"; pista: l.pista
        estado: ({ "activa": "listo", "duda": "va", "libre": "listo", "termino": "mal" })[l.caso] || "espera"
        lleno: l.caso === "duda" ? 0.72 : 1            // (por verificar puede durar días sin internet: a medias, no girando)
        dias: l.dias === undefined ? -1 : l.dias
        tono: ({ "activa": "#5CD69A", "termino": "#E5534B", "libre": "#C9D2D5" })[l.caso] || "#E2B04F"
        sello: ({ "activa": "palomita", "termino": "x" })[l.caso] || ""
        valor: qsTr(l.valor)
        onClic: raiz.accion("licencia", 0)
        conCuenta: (l.equipos || 0) > 0 || !!l.nota || !!l.boton
        Row {
            spacing: mLic.m(14)
            // los equipos de la licencia: el que la usa, encendido
            Repeater { model: mLic.l.equipos || 0
                Item { width: mLic.m(44); height: mLic.m(38); opacity: usa ? 1 : 0.34
                    readonly property bool usa: index < (mLic.l.usados || 0)
                    Rectangle { width: parent.width; height: mLic.m(29); radius: mLic.m(6); antialiasing: true; color: parent.usa ? Qt.rgba(92 / 255, 214 / 255, 154 / 255, 0.26) : "transparent"
                        border.width: Math.max(1.2, mLic.m(3)); border.color: parent.usa ? "#5CD69A" : "#F4F5F5" }
                    Rectangle { anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; width: mLic.m(22); height: Math.max(1.5, mLic.m(4)); radius: height / 2; color: parent.usa ? "#5CD69A" : "#F4F5F5" } } }
            Nota { tam: mLic.m(27); base: qsTr(mLic.l.nota || ""); color: mLic.l.caso === "prueba" ? "#9DB0B6" : "#E2B04F"; font.weight: mLic.l.caso === "prueba" ? Font.Normal : Font.DemiBold }
            // lo que toca hacer (pulsa la tarjeta entera)
            Rectangle { visible: !!mLic.l.boton; width: actT.implicitWidth + mLic.m(40); height: mLic.m(50); radius: height / 2; antialiasing: true; color: "#E2B04F"
                Text { id: actT; anchors.centerIn: parent; text: qsTr(mLic.l.boton || ""); color: "#1A1407"; font.family: raiz.familia; font.pixelSize: mLic.m(26); font.weight: Font.Bold } }
        }
    }
    Medidor {
        id: mSal
        // (el aro: lo que pesa cada minuto; entero, en 4K)
        i: 2; clicable: false; estado: "va"; lleno: raiz.todo4k ? 1 : raiz.es4k ? 0.64 : 0.31; tono: "#E9EEEF"
        pista: raiz.todo4k ? "H.265, 80 Mbps" : raiz.es4k ? qsTr("Verticales en HD") : "H.265, 25 Mbps"
        valor: raiz.es4k ? "4K" : "1080p"
        // el cuadro que sale, dentro del de 4K
        dibujo: Item { anchors.centerIn: parent; width: mSal.m(62); height: mSal.m(35)
            Rectangle { anchors.fill: parent; radius: mSal.m(5); color: "transparent"; border.width: Math.max(1, mSal.m(2.4)); border.color: Qt.rgba(1, 1, 1, 0.38); antialiasing: true }
            Rectangle { property real k: raiz.es4k ? 1 : 0.5; Behavior on k { enabled: !raiz._calma; NumberAnimation { duration: 520; easing.type: Easing.InOutCubic } }
                x: 0; y: parent.height * (1 - k); width: parent.width * k; height: parent.height * k; radius: mSal.m(5); color: "#F4F5F5"; antialiasing: true } }
        Nota { tam: mSal.m(28); base: raiz.todo4k ? "580 MB/min" : raiz.es4k ? "370 MB/min" : "180 MB/min"; color: "#9DB0B6" }
    }
    Medidor {
        id: mCache
        readonly property bool borrando: (raiz.d.cache || {}).borrando === true
        readonly property bool midiendo: /^(Midiendo|Revisando|Borrando)/.test((raiz.d.cache || {}).texto || "")
        i: 3; clicable: false; icono: "disco"; tono: "#E2B04F"; estado: "va"; lleno: midiendo ? -1 : (raiz.d.cache || {}).frac || 0
        pista: midiendo ? raiz.d.cache.texto : "Caché: no toca tu material"
        valor: raiz.cacheHay ? "" : "…"; numero: raiz.cacheN; unidad: " " + raiz.cacheU; valorTono: "#E2B04F"
        // (lo que se borra se pregunta antes: trailer_xv._borrar_cache)
        Rectangle {
            id: bor
            width: borT.implicitWidth + mCache.m(38); height: mCache.m(50); radius: height / 2; antialiasing: true; opacity: mCache.borrando ? 0.35 : 1
            color: zonaB.containsMouse ? Qt.rgba(1, 1, 1, 0.14) : Qt.rgba(1, 1, 1, 0.05); border.width: 1; border.color: Qt.rgba(1, 1, 1, zonaB.containsMouse ? 0.42 : 0.2)
            Behavior on color { ColorAnimation { duration: 150 } }
            Behavior on opacity { NumberAnimation { duration: 180 } }
            scale: zonaB.pressed ? 0.95 : 1
            Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
            activeFocusOnTab: raiz.p2832
            Keys.onReturnPressed: raiz.accion("borrar_cache", 0)
            Keys.onEnterPressed: raiz.accion("borrar_cache", 0)
            Keys.onSpacePressed: raiz.accion("borrar_cache", 0)
            Anillo { de: bor; aire: raiz.px(6); grosor: raiz.px(3) }
            Text { id: borT; anchors.centerIn: parent; text: qsTr("Borrar"); color: "#FFFFFF"; font.family: raiz.familia; font.pixelSize: mCache.m(25); font.weight: Font.DemiBold }
            // (15-dic, mejora 1156) 24 px de clic como mínimo, aunque la ventana sea chica
            MouseArea { id: zonaB; anchors.centerIn: parent; width: parent.width + raiz.px(12); height: Math.max(24, parent.height + raiz.px(8)); hoverEnabled: true
                enabled: !mCache.borrando; cursorShape: Qt.PointingHandCursor; onClicked: raiz.accion("borrar_cache", 0) }
        }
    }

    // ---- (25-dic, la persona: «déjalo en ajustes como interfaz de estilo por si me quedo con el que tengo») el estilo de la ventana: el de
    // siempre o «Isla» (Isla.qml), dibujados; el puesto, con su aro
    Rectangle {
        id: est
        objectName: "medidor_estilo"
        x: raiz.ancha ? 0 : 4 * (raiz.anchoMed + raiz.aire); y: raiz.ancha ? 4 * (raiz.altoMed + raiz.aire) : 0
        width: raiz.anchoMed; height: raiz.altoMed; radius: raiz.px(30)
        color: Qt.rgba(14 / 255, 24 / 255, 26 / 255, 0.62); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.09)
        Entrada { objetivo: est; retraso: (raiz._p2931 ? 25 : 50) * 4 }
        readonly property real margen: raiz.px(18)
        readonly property real anchoE: (width - 3 * margen) / 2
        Repeater { model: ["clasico", "isla"]
            Item {
                id: opE; required property string modelData; required property int index
                readonly property bool es: (raiz.d.estilo_ventana || "clasico") === modelData
                objectName: "estilo_" + modelData
                x: est.margen + index * (est.anchoE + est.margen); y: est.margen; width: est.anchoE; height: est.height - 2 * est.margen
                activeFocusOnTab: raiz.p2832
                Keys.onReturnPressed: raiz.accion("estilo_ventana", modelData)
                Keys.onSpacePressed: raiz.accion("estilo_ventana", modelData)
                Accessible.role: Accessible.RadioButton; Accessible.name: modelData === "isla" ? "Isla" : qsTr("De siempre"); Accessible.checked: es; Accessible.onPressAction: raiz.accion("estilo_ventana", modelData)
                IslaEstilo { anchors.fill: parent; k: 1; radio: raiz.px(18); cual: opE.modelData; opacity: opE.es ? 1 : zE.containsMouse ? 0.95 : 0.62; scale: zE.pressed ? 0.96 : 1
                    Behavior on opacity { NumberAnimation { duration: 160 } } Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } } }
                Rectangle { anchors { fill: parent; margins: -raiz.px(5) } radius: raiz.px(23); color: "transparent"; antialiasing: true; border.width: Math.max(1.5, raiz.px(3)); border.color: "#E2B04F"; opacity: opE.es ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 200 } } }
                MouseArea { id: zE; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: raiz.accion("estilo_ventana", opE.modelData) }
            }
        }
    }

    // ---------------------------------------------------------------- los interruptores: cinco pantallitas por fila
    Repeater {
        model: raiz.clavesL
        Ficha { objectName: "ficha_" + modelData; dato: raiz.porClave[modelData] || ({}); retraso: raiz.turno(index)
            readonly property var donde: raiz.sitioF(index)
            x: raiz.fichasX + donde[1] * (width + raiz.aire); y: raiz.fichasY + donde[0] * (raiz.altoF + raiz.aire)
            width: donde[2]; height: raiz.altoF }
    }

    // ------------------------------------------------------------------ un medidor: su aro y su dibujo, el valor y una cosa más
    component Medidor: Rectangle {
        id: md
        property int i: 0
        property string icono: ""
        property string estado: "listo"          // listo · va (lleno 0-1; < 0 gira) · nueva · espera · mal
        property real lleno: 1
        property real dias: -1                   // la prueba: tres arcos, uno por día (-1 = no es la prueba)
        property color tono: "#5CD69A"
        property string sello: ""
        property string valor: ""
        property real numero: 0
        property string unidad: ""
        property color valorTono: "#FFFFFF"
        property string pista: ""
        property bool clicable: true
        property bool ocupado: false
        property bool conCuenta: true
        property Component dibujo: null
        readonly property bool encima: sobreM.hovered
        default property alias dentro: cuenta.data
        signal clic()
        function m(v) { return Math.round(v * (raiz.ancha ? 1.16 : 0.84) * raiz.escala) }
        objectName: "medidor_" + i
        x: raiz.ancha ? 0 : i * (raiz.anchoMed + raiz.aire); y: raiz.ancha ? i * (raiz.altoMed + raiz.aire) : 0
        width: raiz.anchoMed; height: raiz.altoMed; radius: raiz.px(30)
        // (23-dic, mejora 2832) con el teclado: la tarjeta que se pulsa y el «Borrar» de la caché
        activeFocusOnTab: raiz.p2832 && clicable
        Keys.onReturnPressed: if (clicable && !ocupado) clic()
        Keys.onEnterPressed: if (clicable && !ocupado) clic()
        Keys.onSpacePressed: if (clicable && !ocupado) clic()
        Anillo { de: md; aire: 0; grosor: raiz.px(3) }       // (por dentro: arriba no hay sitio)
        color: clicable && encima ? Qt.rgba(1, 1, 1, 0.07) : Qt.rgba(14 / 255, 24 / 255, 26 / 255, 0.62)
        Behavior on color { ColorAnimation { duration: 180 } }
        border.width: 1; border.color: Qt.rgba(1, 1, 1, clicable && encima ? 0.20 : 0.09)
        scale: zonaMd.pressed ? 0.98 : 1
        Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
        // (8-dic, mejora 85) al pasar el ratón se eleva 3 px (se asienta al apretar); con «quieto», no
        transform: Translate { y: md.clicable && md.encima && !zonaMd.pressed && !raiz._calma ? -raiz.px(3) : 0
            Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } } }
        Entrada { objetivo: md; retraso: (raiz._p2931 ? 25 : 50) * md.i }
        HoverHandler { id: sobreM }
        MouseArea { id: zonaMd; anchors.fill: parent; enabled: md.clicable && !md.ocupado
            cursorShape: md.clicable ? Qt.PointingHandCursor : Qt.ArrowCursor; onClicked: md.clic() }
        Item {
            id: aroM
            x: md.m(26); anchors.verticalCenter: parent.verticalCenter; width: md.m(118); height: width
            readonly property real grueso: Math.max(2.5, md.m(8))
            property real ff: md.estado === "va" ? Math.max(0, md.lleno) : 1
            Behavior on ff { enabled: !raiz._calma; NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
            Traza { med: aroM; color: "white"; opacity: 0.12; visible: md.dias < 0; barrido: 360 }
            Traza { med: aroM; color: md.tono; visible: md.dias < 0 && md.estado !== "espera" && barrido > 0.5; barrido: 360 * aroM.ff * raiz.barre }
            Traza { med: aroM; color: md.tono; visible: md.estado === "va" && md.lleno < 0; barrido: 90
                RotationAnimation on rotation { running: md.estado === "va" && md.lleno < 0 && raiz.activa && !raiz._calma; loops: Animation.Infinite; from: 0; to: 360; duration: 1200 } }
            Repeater { model: md.dias >= 0 ? 3 : 0
                Item { anchors.fill: parent
                    readonly property real gastado: Math.max(0, Math.min(1, 3 - md.dias - index))      // (se vacían como en su aviso, LicenciaAro.qml: el primero, antes)
                    Traza { med: aroM; color: md.estado === "mal" ? md.tono : "#FFFFFF"; opacity: md.estado === "mal" ? 0.5 : 0.14; inicio: -90 + 120 * index + 11; barrido: 98 }
                    Traza { med: aroM; color: md.tono; visible: barrido > 1; inicio: -90 + 120 * index + 11 + 98 * parent.gastado; barrido: 98 * (1 - parent.gastado) * Math.max(0, Math.min(1, raiz.barre * 3 - index)) } } }
            Image { anchors.centerIn: parent; visible: md.icono !== ""; width: md.m(46); height: width; mipmap: true
                source: md.icono === "" ? "" : "image://icono/" + md.icono + "/F4F5F5/" + Math.max(8, width); sourceSize: Qt.size(width * 4, height * 4) }
            Row { anchors.centerIn: parent; spacing: md.m(11); visible: md.icono === "" && md.dibujo === null      // en pausa
                Repeater { model: 2; Rectangle { width: md.m(10); height: md.m(38); radius: width / 3; color: "#F4F5F5"; antialiasing: true } } }
            Loader { anchors.centerIn: parent; sourceComponent: md.dibujo }
            // el sello: al día, algo nuevo, falló
            Rectangle {
                x: parent.width - width * 0.84; y: parent.height - height * 0.92; width: md.m(42); height: width; radius: width / 2; antialiasing: true
                color: md.tono; border.width: Math.max(2, md.m(5)); border.color: "#0E1516"; visible: md.sello !== "" && scale > 0.01
                scale: Math.max(0, Math.min(1, raiz.barre * 2.6 - 1.6))
                Image { anchors.centerIn: parent; width: Math.round(parent.width * 0.56); height: width; mipmap: true
                    source: md.sello === "" ? "" : "image://icono/" + md.sello + "/0B1211/" + Math.max(6, width); sourceSize: Qt.size(width * 4, height * 4) }
                // (29-dic, mejora 3280) el sello que cambia (al día, licencia puesta) estalla
                Estallido { id: chispaM; anchors.centerIn: parent; width: md.m(190); height: width; vivo: raiz.activa; uno: md.tono } }
            // (VISTO al medir: los medidores se rehacen con cada dato que llega, cada 0,4 s, y estallaba sin haber cambiado nada: se recuerda cuál tenía)
            function mira() { if (raiz.sellado(md.i, md.sello)) chispaM.da(120) }
            Component.onCompleted: mira()
            Connections { target: md; function onSelloChanged() { aroM.mira() } }
        }
        Column {
            x: aroM.x + aroM.width + md.m(24); anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - md.m(18); spacing: md.m(8)
            Item { width: parent.width; height: md.m(62)
                TextoCruce { visible: md.valor !== ""; anchors.fill: parent; verticalAlignment: Text.AlignVCenter; fontSizeMode: Text.HorizontalFit; minimumPixelSize: md.m(24)
                    base: md.valor; color: md.valorTono; font.family: raiz.familia; font.pixelSize: md.m(52); font.weight: Font.Bold; font.features: ({ "tnum": 1 }) }
                ArmadoNumero { visible: md.valor === ""; anchors.verticalCenter: parent.verticalCenter; valor: md.numero; detras: md.unidad; decimales: md.numero % 1 ? 1 : 0; vivo: raiz.activa && !raiz._calma; dura: 900
                    color: md.valorTono; font.family: raiz.familia; font.pixelSize: md.m(52); font.weight: Font.Bold } }
            Item { id: cuenta; width: parent.width; height: md.m(50); visible: md.conCuenta }
        }
        Pista { texto: md.pista }
    }
    component Traza: Arco { property Item med; anchors.fill: parent; anchors.margins: -2; grosor: med.grueso; radio: med.width / 2 - grosor / 2 }      // (con aire: pegada al borde salía recortada)
    component Nota: TextoCruce { property real tam: 20; font.family: raiz.familia; font.pixelSize: tam; visible: text !== "" }

    // ------------------------------------------------------------------ un interruptor: su pantallita, su nombre y la perilla
    component Ficha: Rectangle {
        id: f
        property var dato: ({})
        property int retraso: 0
        readonly property bool encendida: sw.v
        readonly property bool fija: !!dato.fijo         // (25-dic) solo dice cuál hay (el editor): sin interruptor
        radius: raiz.px(26)
        color: sobreF.hovered ? Qt.rgba(1, 1, 1, 0.075) : f.encendida ? Qt.rgba(22 / 255, 34 / 255, 36 / 255, 0.62) : Qt.rgba(12 / 255, 19 / 255, 21 / 255, 0.5)
        Behavior on color { ColorAnimation { duration: 180 } }
        border.width: 1
        border.color: f.encendida ? Qt.rgba(1, 1, 1, 0.30) : Qt.rgba(1, 1, 1, 0.07)
        Behavior on border.color { ColorAnimation { duration: 220 } }
        scale: zonaF.pressed ? 0.985 : 1
        Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
        transform: Translate { y: sobreF.hovered && !zonaF.pressed && !raiz._calma ? -raiz.px(3) : 0     // (mejora 85)
            Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } } }
        Entrada { objetivo: f; retraso: f.retraso }
        HoverHandler { id: sobreF }
        // toda la ficha cambia el interruptor
        MouseArea { id: zonaF; anchors.fill: parent; cursorShape: Qt.PointingHandCursor
            onClicked: { if (!f.fija) { sw.v = !sw.v; raiz.luce(f) } raiz.accion("interruptor", { "clave": f.dato.clave, "si": sw.v }) } }
        AjusteDemo {
            x: raiz.px(14); y: raiz.px(14); width: f.width - 2 * x; height: f.height - y - raiz.px(81)
            clave: f.dato.clave || ""; si: f.encendida; encima: sobreF.hovered; conTeclado: sw.activeFocus; vivo: raiz.activa
        }
        Text {
            id: nombreF
            readonly property string base: qsTr(raiz.corto[f.dato.clave] || f.dato.texto || "")
            x: raiz.px(22); y: f.height - raiz.px(45) - height / 2; width: (f.fija ? f.width - raiz.px(16) : sw.x) - x - raiz.px(8)
            text: mideF.advanceWidth <= width ? base : raiz.parte(base); color: f.encendida ? "#F4F5F5" : "#9DAAAE"; lineHeight: 0.94
            Behavior on color { ColorAnimation { duration: 220 } }
            font.family: raiz.familia; font.pixelSize: raiz.px(raiz.ancha ? 30 : 25); font.weight: Font.Medium
            TextMetrics { id: mideF; font: nombreF.font; text: nombreF.base }
        }
        Interruptor {
            id: sw
            visible: !f.fija
            anchors.right: parent.right; anchors.rightMargin: raiz.px(20); y: f.height - raiz.px(45) - height / 2
            escala: raiz.escala * 0.8; si: !!f.dato.si
            Accessible.name: f.dato.texto || ""
            onCambiado: (si) => { raiz.luce(f); raiz.accion("interruptor", { "clave": f.dato.clave, "si": si }) }
        }
        // los proxies: con ellos encendidos, la carpeta donde están
        Rectangle {
            id: abre
            visible: f.dato.clave === "proxies" && f.encendida && (raiz.d.proxies_ruta || "") !== ""
            anchors.right: parent.right; anchors.rightMargin: raiz.px(16); y: raiz.px(16); width: Math.max(24, raiz.px(50)); height: width; radius: width / 2; antialiasing: true
            color: zonaA.containsMouse ? "#E2B04F" : "#1B2426"; border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.26)
            Behavior on color { ColorAnimation { duration: 150 } }
            Accessible.role: Accessible.Button; Accessible.name: qsTr("Abrir")
            Image { anchors.centerIn: parent; width: Math.round(parent.width * 0.5); height: width; mipmap: true
                source: "image://icono/carpeta/" + (zonaA.containsMouse ? "1A1407" : "F4F5F5") + "/" + width; sourceSize: Qt.size(width * 4, height * 4) }
            MouseArea { id: zonaA; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: raiz.accion("abrir_proxies", 0) }
        }
        Pista { texto: raiz.ayuda({ "clave": f.dato.clave, "si": f.encendida, "nota": f.dato.nota, "texto": f.dato.texto }) }
    }

    // ------------------------------------------------------------------ (15-dic, mejora 1088) un texto que cruza
    // al cambiar: el de antes se apaga (90 ms) y entra el nuevo (180 ms). Con «quieto» o con la página escondida, de una vez
    component TextoCruce: Text {
        id: tc
        property string base: ""
        property string visto: ""
        text: visto
        Component.onCompleted: visto = base
        onBaseChanged: {
            if (visto === "" || !raiz.activa || raiz._calma) { anim.stop(); opacity = 1; visto = base }
            else anim.restart()
        }
        SequentialAnimation { id: anim
            NumberAnimation { target: tc; property: "opacity"; to: 0; duration: 90; easing.type: Easing.OutQuad }
            ScriptAction { script: tc.visto = tc.base }
            NumberAnimation { target: tc; property: "opacity"; to: 1; duration: 180; easing.type: Easing.OutCubic } }
    }

    // ------------------------------------------------------------------ (25-dic) lo que el programa lleva de otros: chiquito, en la esquina
    Text {
        id: credT
        anchors.right: parent.right; y: raiz.altoTodo + raiz.px(14)
        text: qsTr("Créditos"); color: zCred.containsMouse ? "#DCE4E6" : "#7F8B8F"; Behavior on color { ColorAnimation { duration: 140 } }
        font.family: raiz.familia; font.pixelSize: Math.max(10, raiz.px(22)); scale: zCred.pressed ? 0.95 : 1
        MouseArea { id: zCred; anchors.fill: parent; anchors.margins: -raiz.px(10); hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: raiz.accion("creditos", 0) }
        Accessible.role: Accessible.Link; Accessible.name: text; Accessible.onPressAction: raiz.accion("creditos", 0)
        Entrada { objetivo: credT; retraso: 420 }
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
