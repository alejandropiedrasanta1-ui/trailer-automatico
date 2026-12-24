// (22-dic, mejora 2621) EL JUEZ: el cuadro exacto que la IA mira, la nota que le pone, lo que ve en él y, si lo rechaza, su
// sello; el que ya se vio vuela a la tira de abajo. Después, lo que cambió (el plano que sale y el que entra, con sus
// cuadros de verdad) y el resumen. Todo de `datosArmado` (datos_armado.py): juez, cuadros, cambios. Lo que llega se
// enseña en su orden (mismo contador de ids) y uno a uno; si se atrasa, se saltan los que pasaron, nunca los rechazados.
import QtQuick

Item {
    id: jz
    property var pagina: null
    property bool toca: false
    readonly property bool vivo: !!pagina && pagina.vivo && toca
    readonly property string letra: pagina ? pagina.familia : "Segoe UI"
    readonly property var datos: pagina && pagina.datosArmado ? pagina.datosArmado : ({})
    readonly property var juez: datos.juez ? datos.juez : ({})
    readonly property color oro: "#E2B04F"
    readonly property color blanco: "#F4F5F5"
    readonly property color gris: "#A4AEB2"
    readonly property color rojo: "#E0523F"

    // (23-dic, mejora 2825; VISTO en la boda 62: 68 minutos mirando cuadros sin decir de qué video, cuántos llevaba ni qué
    // dejaba fuera) con ella: los videos que revisa, el marcador de TODO lo que miró y el día entero, toma por toma
    readonly property bool m25: !!datos.con && datos.con.m2825 === true
    property string modo: ""                 // "" · mira · cambia · resumen · cuenta (hace el plan: no hay cuadro que mirar)
    readonly property bool ocupa: modo !== ""
    readonly property bool ocupado: _cola.length > 0 || turno.running
    property string luz: ""
    property double _luzT: 0

    property var c: ({ "id": 0, "a": "", "t": 0, "n": 0, "v": "", "q": "", "u": "" })      // el cuadro que se ve
    property var cam: ({ "id": 0, "s": 0, "c": "", "v": "", "ua": "", "ub": "", "b": "" })     // el cambio que se ve
    readonly property bool malo: c.n > 0 && c.n <= 4
    readonly property color tono: malo ? rojo : c.n >= 8 ? oro : blanco
    property int _visto: 0
    property var _cola: []
    property double _desde: 0
    property var tira: new Array(10)
    property int serie: 0
    property int cambiosVistos: 0

    function mmss(s) { s = Math.max(0, Math.floor(s)); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2) }
    function mix(a, b, f) { return a + (b - a) * f }
    function seg(v, a, b) { return Math.max(0, Math.min(1, (v - a) / (b - a))) }
    function oc(v) { return 1 - Math.pow(1 - v, 3) }
    function del(v) { return !v ? "" : /^\d/.test(v) ? "del video de " + v : "de " + v }  // «del video de 30 min», «de Horizontal 2»
    function miles(n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+$)/g, ".") }
    function mayus(s) { return s ? s.charAt(0).toUpperCase() + s.slice(1) : "" }
    readonly property var como: ({ "trozo": "otro trozo de la misma toma", "toma": "otra toma de ese momento", "mejor": "una con mejor nota",
        "crece": "la de al lado dura más", "corrido": "la misma toma, unos segundos después", "foto": "una foto de ese momento",
        "dron": "una toma del dron", "queda": "se queda: no hay otra igual" })

    // ---------------------------------------------------------------- lo que llega, a la fila
    onDatosChanged: _mira()
    onTocaChanged: if (toca) Qt.callLater(_mira)
    function _mira() {
        var cs = datos.cuadros || [], xs = datos.cambios || [], i, k
        if (!cs.length && !xs.length) {
            if (m25 && datos.juez && (datos.juez.piensa || datos.juez.videos) && modo === "" && toca) modo = "cuenta"
            else if (m25 && datos.juez && datos.juez.planos && (modo === "" || modo === "cuenta") && toca) modo = "resumen"      // ya lo había mirado todo
            if ((_visto || modo !== "") && !datos.juez) { _visto = 0; _cola = []; turno.stop(); tira = new Array(10); serie = 0; cambiosVistos = 0; modo = "" }
            return
        }
        var nuevos = []
        for (i = 0; i < cs.length; i++) nuevos.push({ "id": cs[i].id, "cambia": false, "d": cs[i], "u": cs[i].u })
        for (i = 0; i < xs.length; i++) nuevos.push({ "id": xs[i].id, "cambia": true, "d": xs[i], "u": xs[i].ua })
        nuevos.sort(function (p, q) { return p.id - q.id })
        var cola = _cola.slice(), tope = _visto
        for (i = 0; i < nuevos.length; i++) {
            if (nuevos[i].id > _visto) { cola.push(nuevos[i]); tope = Math.max(tope, nuevos[i].id) }
            else for (k = 0; k < cola.length; k++) if (cola[k].id === nuevos[i].id) cola[k] = nuevos[i]      // llegó su imagen
        }
        if (m25 && tope > _visto) { quieto = 0; callado.restart() }
        if (tope > _visto && !_cola.length) _desde = Date.now()
        _visto = tope
        _cola = cola
        if (cam.id && !cam.ub) for (i = 0; i < xs.length; i++) if (xs[i].id === cam.id && xs[i].ub) cam = xs[i]
        if (!turno.running) _sigue()
    }
    Timer { id: turno; onTriggered: jz._sigue() }
    // sin un cuadro nuevo, el juez está haciendo el plan: el cuadro de antes no se queda como si lo mirara todavía
    property int quieto: 0                   // segundos que lleva sin mirar
    Timer { id: callado; interval: 1000; repeat: true
        running: jz.vivo && jz.m25 && jz.modo !== "" && jz.modo !== "resumen" && (!!jz.juez.videos || !!jz.juez.piensa)
        onTriggered: { jz.quieto++; if (jz.quieto >= (jz.juez.piensa ? 2 : 6) && jz.modo === "mira" && !turno.running) jz.modo = "cuenta" } }

    function _sigue() {
        var cola = _cola.slice(), k
        if (m25) {                                      // lo de AHORA: tres como mucho en la fila y, de los cambios, los dos últimos
            var cc = 0
            for (k = cola.length - 1; k >= 0; k--) if (cola[k].cambia && ++cc > 2) { cola.splice(k, 1); masCambios++ }
            while (cola.length - Math.min(cc, 2) > 2) {
                for (k = 0; k < cola.length && (cola[k].cambia || cola[k].d.n <= 4); k++) {}
                if (k >= cola.length) for (k = 0; k < cola.length && cola[k].cambia; k++) {}
                cola.splice(k, 1)
            }
        }
        while (cola.length > 4) {                       // se atrasó: fuera los que pasaron, los rechazados y los cambios no
            for (k = 0; k < cola.length - 1 && (cola[k].cambia || cola[k].d.n <= 4); k++) {}
            cola.splice(k, 1)
        }
        for (k = 0; k < cola.length && !cola[k].u; k++) {}
        if (k < cola.length) {
            var y = cola[k]
            _cola = cola.slice(k + 1)
            if (y.cambia) _cambia(y.d); else _muestra(y.d)
            return
        }
        _cola = cola
        if (cola.length) {                              // sin su imagen todavía: se le espera un poco
            if (Date.now() - _desde < 2500) { turno.interval = 160; turno.restart() } else _cola = []
        } else if (m25 && modo === "cambia" && !juez.planos) {
            modo = c.id && !juez.piensa && quieto < 7 ? "mira" : "cuenta"
        } else if (juez.planos && (modo === "mira" || modo === "cambia" || modo === "cuenta")) {
            modo = "resumen"; turno.interval = 3200; turno.restart()
        }
    }
    onJuezChanged: if (!turno.running && !_cola.length && juez.planos && (modo === "mira" || modo === "cambia" || modo === "cuenta")) espera.restart()
    property int masCambios: 0
    Timer { id: espera; interval: 700; onTriggered: if (!turno.running) jz._sigue() }

    function _alumbra(u) { var t = Date.now(); if (u && t - _luzT > 3800) { _luzT = t; luz = u } }

    function _muestra(d) {
        if (modo === "mira" && c.id && c.u) {           // el de antes, a la tira
            var t = tira.slice(); t[serie % 10] = c; tira = t; serie++
            vuela.url = c.u; vuela.gris = grande.gris
            if (vivo) { vueloA.restart(); correA.restart() } else { vuelo = 1; corre = 1 }
        }
        sello.quitar(); selloT.stop(); apaga = 0
        c = d
        modo = "mira"
        _alumbra(d.u)
        frase.texto = mayus(d.q)
        if (vivo) { nota = 0; notaA.to = d.n; notaA.restart(); entra = 0; entraA.restart() } else { nota = d.n; entra = 1 }
        if (malo) { selloT.interval = vivo ? 640 : 1; selloT.restart() }
        _desde = Date.now()
        turno.interval = m25 ? (malo ? (_cola.length > 1 ? 1050 : 1500) : (_cola.length > 1 ? 620 : 900))
                             : malo ? (_cola.length > 2 ? 1500 : 2000) : (_cola.length > 2 ? 760 : 980)
        turno.restart()
    }
    function _cambia(d) {
        cam = d
        cambiosVistos++
        modo = "cambia"
        _alumbra(d.ub || d.ua)
        if (vivo) { cf = 0; cfA.restart() } else cf = 1
        _desde = Date.now()
        turno.interval = _cola.length > 2 ? 1700 : 2500
        turno.restart()
    }

    property real nota: 0
    property real entra: 1
    property real apaga: 0
    property real vuelo: 1
    property real corre: 1
    property real golpe: 0
    property real cf: 1
    NumberAnimation { id: notaA; target: jz; property: "nota"; duration: 560; easing.type: Easing.OutCubic }
    NumberAnimation { id: entraA; target: jz; property: "entra"; from: 0; to: 1; duration: 460; easing.type: Easing.OutCubic }
    NumberAnimation { id: vueloA; target: jz; property: "vuelo"; from: 0; to: 1; duration: 480; easing.type: Easing.InOutCubic }
    NumberAnimation { id: correA; target: jz; property: "corre"; from: 0; to: 1; duration: 480; easing.type: Easing.InOutCubic }
    NumberAnimation { id: cfA; target: jz; property: "cf"; from: 0; to: 1; duration: 1250 }
    Timer { id: selloT; onTriggered: sello.poner() }
    NumberAnimation { id: apagaA; target: jz; property: "apaga"; from: 0; to: 1; duration: 260; easing.type: Easing.OutCubic }
    SequentialAnimation {
        id: golpeA
        NumberAnimation { target: jz; property: "golpe"; from: 0; to: 1; duration: 45; easing.type: Easing.OutQuad }
        NumberAnimation { target: jz; property: "golpe"; to: -0.55; duration: 80; easing.type: Easing.InOutQuad }
        NumberAnimation { target: jz; property: "golpe"; to: 0.25; duration: 80; easing.type: Easing.InOutQuad }
        NumberAnimation { target: jz; property: "golpe"; to: 0; duration: 110; easing.type: Easing.OutQuad }
    }

    // lo que se va, primero; lo que entra, después: a la vez se leían encimados (23-dic; VISTO: «126 planos revisados» sobre el
    // cuadro que aún estaba entero). A dónde va lo dice targetValue: con el modo, al arrancar aún mandaban los tiempos del de antes
    component Relevo: SequentialAnimation {
        id: relevo
        property bool entra: true
        PauseAnimation { duration: relevo.entra ? 200 : 0 }
        NumberAnimation { duration: relevo.entra ? 320 : 190; easing.type: Easing.InOutQuad }
    }
    component Dato: Text { color: jz.gris; font.family: jz.letra; font.pixelSize: 16 }

    // ================================================================ MIRA
    Item {
        id: mira
        y: 20; width: 1150; height: 630
        opacity: jz.modo === "mira" ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { id: bMira; enabled: jz.vivo; Relevo { entra: bMira.targetValue > 0.5 } }

        readonly property real an: jz.m25 ? 632 : 720
        readonly property real al: jz.m25 ? 356 : 405
        Dato { y: 5; text: "El juez mira cada cuadro"; color: jz.blanco; font.pixelSize: 22; font.weight: Font.DemiBold }
        Dato { x: mira.an - width; y: jz.m25 ? 13 : 9; visible: (jz.juez.de || 0) > 0
            text: (jz.juez.i || 0) + " de " + (jz.juez.de || 0) + (jz.m25 ? " en este repaso" : ""); color: jz.blanco
            font.features: ({ "tnum": 1 }) }
        Rectangle { y: 40; width: mira.an; height: 3; radius: 1.5; color: "#1CFFFFFF" }
        Rectangle { y: 40; height: 3; radius: 1.5; color: jz.oro; visible: width > 1
            width: mira.an * Math.min(1, (jz.juez.i || 0) / Math.max(1, jz.juez.de || 1))
            Behavior on width { enabled: jz.vivo; NumberAnimation { duration: 600; easing.type: Easing.OutCubic } } }

        // ---- el cuadro que mira
        Item {
            id: marcoJ
            x: 9 * jz.golpe + 46 * (1 - jz.entra); y: 60 + 4 * jz.golpe
            width: mira.an; height: mira.al
            opacity: 0.15 + 0.85 * jz.seg(jz.entra, 0, 0.7)
            ArmadoCuadro {
                id: grande
                anchors.fill: parent
                radio: 18; entera: 1
                vivo: jz.vivo; funde: 200; acerca: 7000; cuanto: 1.08
                url: jz.c.u
                gris: 0.95 * jz.apaga; luz: 1 - 0.42 * jz.apaga
                borde: jz.malo ? 1 + 2 * jz.apaga : 1.5
                colorBorde: jz.malo && jz.apaga > 0.1 ? Qt.rgba(0.878, 0.322, 0.247, 0.95) : "#33FFFFFF"
            }
            // las esquinas con las que enfoca: se cierran al poner la nota
            Repeater {
                model: 4
                Item {
                    required property int index
                    readonly property bool der: index % 2 === 1
                    readonly property bool aba: index > 1
                    readonly property real m: 20 + 26 * (1 - jz.seg(jz.nota, 0, Math.max(1, jz.c.n)))
                    x: der ? marcoJ.width - m - 30 : m; y: aba ? marcoJ.height - m - 30 : m
                    width: 30; height: 30; opacity: 0.9 * (1 - jz.apaga)
                    Rectangle { x: 0; y: parent.aba ? 27 : 0; width: 30; height: 3; radius: 1.5; color: jz.tono }
                    Rectangle { x: parent.der ? 27 : 0; y: 0; width: 3; height: 30; radius: 1.5; color: jz.tono }
                }
            }
            ArmadoSello { id: sello; anchors.centerIn: parent; tam: 58; texto: "FUERA"; letra: jz.letra; vivo: jz.vivo
                onCayo: { if (jz.vivo) { golpeA.restart(); apagaA.restart() } else jz.apaga = 1 } }
        }

        // ---- la nota y lo que ve
        Item {
            id: lado
            readonly property real an: jz.m25 ? 478 : 388
            x: jz.m25 ? 672 : 762; y: jz.m25 ? 44 : 60; width: an; height: 405
            Item {
                width: 160; height: 160
                Arco { anchors.fill: parent; radio: 70; grosor: 10; color: "#1FFFFFFF"; barrido: 360 }
                Arco { anchors.fill: parent; radio: 70; grosor: 10; color: jz.tono; inicio: -90; barrido: 36 * jz.nota; visible: jz.nota > 0.05 }
                Text { anchors.centerIn: parent; anchors.verticalCenterOffset: -8; text: Math.round(jz.nota); color: jz.tono
                    font.family: jz.letra; font.pixelSize: 68; font.weight: Font.Bold; font.features: ({ "tnum": 1 }) }
                Dato { anchors.horizontalCenter: parent.horizontalCenter; y: 111; text: "de 10"; font.pixelSize: 14 }
            }
            Text { x: 184; y: 44; text: jz.malo ? "Fuera" : "Pasa"; color: jz.malo ? jz.rojo : jz.blanco
                opacity: jz.seg(jz.nota, jz.c.n * 0.75, Math.max(1, jz.c.n)); transform: Translate { x: 14 * (1 - jz.seg(jz.nota, jz.c.n * 0.75, Math.max(1, jz.c.n))) }
                font.family: jz.letra; font.pixelSize: 46; font.weight: Font.Bold }
            Dato { x: 187; y: 102; width: lado.an - 187; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                text: jz.malo ? jz.c.v : ""; color: jz.blanco; font.pixelSize: 18; opacity: jz.seg(jz.nota, jz.c.n * 0.75, Math.max(1, jz.c.n)) }

            ArmadoFrase { id: frase; y: 192; width: lado.an; letra: jz.letra; tam: 30; peso: Font.DemiBold; vivo: jz.vivo }

            // de qué toma es y en qué parte de ella: el mapa de lo que sirve (oro) y lo que se recorta (rojo)
            Dato { y: jz.m25 ? 330 : 344; width: lado.an; elide: Text.ElideRight
                text: (jz.c.m ? jz.mayus(String(jz.c.m).toLowerCase()) + "  ·  " : "") + jz.mmss(jz.c.t) + (jz.c.d ? " de " + jz.mmss(jz.c.d) : "") }
            Item {
                y: jz.m25 ? 362 : 378; width: lado.an; height: 8; visible: !!jz.c.tr && jz.c.tr.length > 0
                Repeater {
                    model: jz.c.tr ? jz.c.tr.slice(0, 40) : []
                    Rectangle {
                        required property var modelData
                        x: lado.an * modelData[1]; width: Math.max(2, lado.an * modelData[2] - 1.5); height: 8; radius: 3
                        color: modelData[0] === "b" ? jz.oro : jz.rojo; opacity: modelData[0] === "b" ? 0.75 : 0.6
                    }
                }
                Rectangle { x: lado.an * Math.min(1, jz.c.t / Math.max(1, jz.c.d || 1)) - 2; y: -7; width: 4; height: 22; radius: 2; color: "#FFFFFF"
                    Behavior on x { enabled: jz.vivo; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } } }
            }
        }

        // ---- la tira: los que ya miró
        Repeater {
            model: 10
            Item {
                id: vieja
                required property int index
                readonly property int edad: ((jz.serie - 1 - index) % 10 + 10) % 10
                readonly property var d: jz.tira[index]
                readonly property bool mala: !!d && d.n <= 4
                readonly property real w: jz.m25 ? 107.8 : 116
                // (23-dic) el último entra por la izquierda, justo debajo de donde se miró; los de antes corren a la derecha
                x: jz.m25 ? (w + 8) * (edad - 1 + jz.corre) : 1150 - w - (w + 10) * (edad - 1 + jz.corre); y: jz.m25 ? 438 : 500
                width: w; height: jz.m25 ? 60.6 : 65
                visible: !!d && opacity > 0.01
                opacity: edad === 9 ? 1 - jz.corre : edad === 0 && jz.vuelo < 1 ? 0 : 1
                ArmadoMini { anchors.fill: parent; radio: 9; url: vieja.d ? vieja.d.u : ""; pide: 240; entera: 1
                    gris: vieja.mala ? 0.95 : 0; luz: vieja.mala ? 0.5 : 0.92
                    borde: vieja.mala ? 2 : 1; colorBorde: vieja.mala ? "#CCE0523F" : "#2EFFFFFF" }
                Rectangle { x: 6; y: vieja.height - 28; width: 24; height: 22; radius: 7; color: "#B3080B0C"
                    Text { anchors.centerIn: parent; text: vieja.d ? vieja.d.n : ""; color: vieja.mala ? "#FF7A66" : vieja.d && vieja.d.n >= 8 ? jz.oro : jz.blanco
                        font.family: jz.letra; font.pixelSize: 14; font.weight: Font.Bold } }
            }
        }
        ArmadoCuadro {
            id: vuela
            readonly property real e: jz.vuelo
            visible: jz.vuelo < 1
            vivo: false; entera: 1; luz: 1 - 0.3 * gris
            x: jz.mix(0, jz.m25 ? 0 : 1034, e); y: jz.mix(60, jz.m25 ? 438 : 500, e)
            width: jz.mix(mira.an, jz.m25 ? 107.8 : 116, e); height: jz.mix(mira.al, jz.m25 ? 60.6 : 65, e); radio: jz.mix(18, 9, e)
        }
    }

    // ================================================================ (2825) LOS VIDEOS QUE REVISA, EL MARCADOR Y EL DÍA
    // ---- qué video se planea ahora, cuáles ya pasaron y qué vuelta es (los dice motor._juez_adelantado al empezar cada uno)
    Item {
        id: lista
        readonly property var vs: jz.juez.videos || []
        readonly property int va: jz.juez.vk || 0
        readonly property int desde: Math.max(0, Math.min(vs.length - 6, va - 2))
        visible: jz.m25 && vs.length > 0 && (jz.modo === "mira" || jz.modo === "cuenta" || jz.modo === "cambia")
        width: 1150; height: 24; y: -6
        Row {
            spacing: 26
            Repeater {
                model: Math.min(6, lista.vs.length)
                Row {
                    required property int index
                    readonly property int cual: lista.desde + index
                    readonly property bool ya: cual < lista.va || (jz.juez.vv || 1) > 1
                    readonly property bool va: cual === lista.va
                    spacing: 8
                    Rectangle { y: 6; width: 11; height: 11; radius: 5.5; color: parent.va ? jz.oro : "transparent"; border.width: 2; border.color: parent.va || parent.ya ? jz.oro : "#5A6A70" }
                    Text { text: lista.vs[parent.cual] || ""; color: parent.va ? jz.blanco : parent.ya ? "#C9D2D5" : "#7F8C91"; font.family: jz.letra; font.pixelSize: 16
                        font.weight: parent.va ? Font.Bold : Font.Normal }
                }
            }
        }
        Dato { x: 1150 - width; text: (jz.juez.vv || 1) > 1 ? "vuelta " + jz.juez.vv + ": lo que cambió" : "video " + (lista.va + 1) + " de " + lista.vs.length }
    }
    // ---- el día entero: cada toma, sus cuadros buenos hacia arriba y los que quedan fuera hacia abajo
    Item {
        id: dia
        readonly property var d: jz.datos.dia || null
        readonly property var n: jz.datos.porToma || null
        readonly property int cuantas: d ? d.n : 0
        readonly property bool ancha: jz.modo === "cuenta"
        readonly property real tope: { var m = 4, i; if (n) for (i = 0; i < n.b.length; i++) m = Math.max(m, n.b[i], n.m[i]); return Math.pow(m, 0.42) }
        visible: jz.m25 && cuantas > 0 && n !== null && opacity > 0.01
        opacity: jz.modo === "mira" || jz.modo === "cuenta" ? 1 : 0
        Behavior on opacity { enabled: jz.vivo; NumberAnimation { duration: 300 } }
        property real g: ancha ? 1 : 0
        Behavior on g { enabled: jz.vivo; NumberAnimation { duration: 620; easing.type: Easing.InOutCubic } }
        y: jz.mix(536, 356, g); width: jz.mix(660, 1150, g); height: jz.mix(104, 238, g)
        readonly property real eje: height * 0.60
        readonly property real paso: width / Math.max(1, cuantas)
        Rectangle { y: dia.eje; width: parent.width; height: 1; color: "#30FFFFFF" }
        Repeater {
            model: dia.cuantas
            Item {
                id: col
                required property int index
                readonly property int bien: dia.n ? dia.n.b[index] : 0
                readonly property int mal: dia.n ? dia.n.m[index] : 0
                readonly property bool es: index === (jz.juez.ti === undefined ? -1 : jz.juez.ti) && jz.modo === "mira"
                property real vb: Math.pow(bien, 0.42) / dia.tope
                property real vm: Math.pow(mal, 0.42) / dia.tope
                Behavior on vb { enabled: jz.vivo; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
                Behavior on vm { enabled: jz.vivo; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
                x: index * dia.paso; width: Math.max(1.5, dia.paso - 1.6)
                Rectangle { width: parent.width; height: bien ? Math.max(2, (dia.eje - 6) * vb) : 1; y: dia.eje - height - 1; radius: Math.min(2, width / 2)
                    color: col.es ? "#FFFFFF" : col.bien ? jz.oro : "#33FFFFFF"; opacity: col.es ? 1 : 0.86 }
                Rectangle { visible: col.mal > 0; width: parent.width; height: Math.max(2, (dia.height - dia.eje - 22) * vm); y: dia.eje + 2; radius: Math.min(2, width / 2); color: jz.rojo }
            }
        }
        Repeater {
            model: dia.d ? dia.d.g.length : 0
            Item {
                required property int index
                readonly property var q: dia.d.g[index]
                x: q[1] * dia.paso; y: dia.height - 15; width: q[2] * dia.paso
                Rectangle { visible: index > 0; x: -1; y: -dia.height + 30; width: 1; height: dia.height - 20; color: "#26FFFFFF" }
                Text { x: 1; width: parent.width - 4; elide: Text.ElideRight; visible: parent.width > 40; text: jz.mayus(String(q[0] || "otras").toLowerCase()); color: "#9AA6AA"
                    font.family: jz.letra; font.pixelSize: 13 }
            }
        }
    }
    // ---- el marcador: todo lo que miró, lo que dejó fuera y por qué
    Item {
        id: marca
        visible: jz.m25 && (jz.juez.total || 0) > 0 && opacity > 0.01
        opacity: jz.modo === "mira" || jz.modo === "cuenta" ? 1 : 0
        Behavior on opacity { enabled: jz.vivo; NumberAnimation { duration: 300 } }
        readonly property real g: dia.g
        readonly property var porque: jz.juez.porque || []
        x: jz.mix(694, 0, g); y: jz.mix(528, 146, g)
        Row {
            spacing: jz.mix(18, 60, marca.g)
            Repeater {
                model: 2
                Item {
                    required property int index
                    width: Math.max(cifra.implicitWidth, rot.implicitWidth); height: 60
                    ArmadoNumero { id: cifra; valor: parent.index ? jz.juez.fuera || 0 : jz.juez.total || 0; vivo: jz.vivo; dura: 600
                        text: jz.miles(v); color: parent.index ? jz.rojo : jz.blanco; font.family: jz.letra; font.pixelSize: jz.mix(34, 96, marca.g); font.weight: Font.Bold }
                    Dato { id: rot; x: 2; y: jz.mix(43, 118, marca.g); text: parent.index ? "fuera" : "cuadros mirados"; font.pixelSize: jz.mix(14, 18, marca.g); color: "#C9D2D5" }
                }
            }
        }
        // por qué: los motivos de más a menos
        Column {
            x: jz.mix(238, 640, marca.g); y: jz.mix(4, 10, marca.g); spacing: jz.mix(5, 14, marca.g)
            Repeater {
                model: Math.min(4, marca.porque.length)
                Item {
                    required property int index
                    readonly property var q: marca.porque[index] || ["", 0]
                    readonly property real an: jz.mix(218, 510, marca.g)
                    width: an; height: jz.mix(20, 28, marca.g)
                    Dato { text: jz.mayus(q[0]); font.pixelSize: jz.mix(13, 18, marca.g); width: parent.an - 50; elide: Text.ElideRight; color: "#DDE3E5" }
                    Dato { x: parent.an - width; text: jz.miles(q[1]); font.pixelSize: jz.mix(13, 18, marca.g); color: jz.blanco; font.weight: Font.DemiBold; font.features: ({ "tnum": 1 }) }
                    Rectangle { y: parent.height - 3; width: parent.an; height: 2; radius: 1; color: "#18FFFFFF" }
                    Rectangle { y: parent.height - 3; height: 2; radius: 1; color: jz.rojo; width: parent.an * q[1] / Math.max(1, marca.porque[0] ? marca.porque[0][1] : 1)
                        Behavior on width { enabled: jz.vivo; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } } }
                }
            }
        }
    }
    // ---- entre un repaso y otro no mira nada: hace el plan con lo que ya vio
    Item {
        y: 34; width: 1150; height: 80
        opacity: jz.modo === "cuenta" ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { id: bCuenta; enabled: jz.vivo; Relevo { entra: bCuenta.targetValue > 0.5 } }
        // el primer plan, sin ningún cuadro mirado todavía: las tomas de este evento, entre las que va a elegir (VISTO: once
        // segundos con el título y todo lo demás vacío)
        Item {
          id: entre
          readonly property var fotos: (jz.juez.total || 0) === 0 && jz.pagina && jz.pagina.fotos ? jz.pagina.fotos.slice(0, 14) : []
          property real f: 0
          readonly property bool toca: jz.modo === "cuenta" && fotos.length > 5
          onTocaChanged: if (!toca) { entreA.stop(); f = 0 } else if (jz.vivo) entreA.restart(); else f = 1
          NumberAnimation { id: entreA; target: entre; property: "f"; from: 0; to: 1; duration: 1500 }
          Repeater {
            model: entre.toca ? entre.fotos.length : 0
            ArmadoMini {
                required property int index
                readonly property real v: jz.oc(jz.seg(entre.f, 0.05 * index, 0.05 * index + 0.35))
                readonly property int porFila: Math.ceil(entre.fotos.length / 2)
                x: (index % porFila) * (1150 + 12) / porFila; y: 92 + Math.floor(index / porFila) * (height + 12) + 18 * (1 - v)
                width: (1150 + 12) / porFila - 12; height: width * 0.5625; radio: 11; pide: 340; entera: 1; luz: 0.8; opacity: v
                url: entre.fotos[index] || ""; colorBorde: "#40FFFFFF"
            }
          }
        }
        Text { y: 8; width: jz.quieto >= 5 ? 1010 : 1150; color: jz.blanco; font.family: jz.letra; font.pixelSize: 40; font.weight: Font.Bold; font.letterSpacing: -0.5
            elide: Text.ElideRight; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 26
            text: { var v = (jz.juez.videos || [])[jz.juez.vk || 0]
                return "Elige las tomas " + jz.del(v) + ((jz.juez.total || 0) > 0 ? (v ? " con" : "con") + " lo que ya vio" : "") } }
        Dato { x: 1150 - width; y: 34; visible: jz.quieto >= 5; text: "lleva " + jz.mmss(jz.quieto); font.pixelSize: 18; font.features: ({ "tnum": 1 }) }
    }

    // ================================================================ CAMBIA: lo que sale y lo que entra
    Item {
        id: cambia
        y: 20; width: 1150; height: 630
        opacity: jz.modo === "cambia" ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { id: bCambia; enabled: jz.vivo; Relevo { entra: bCambia.targetValue > 0.5 } }
        readonly property real sale: jz.oc(jz.seg(jz.cf, 0, 0.26))
        readonly property real cae: jz.oc(jz.seg(jz.cf, 0.3, 0.5))
        readonly property real entraC: jz.oc(jz.seg(jz.cf, 0.44, 0.86))
        readonly property bool conOtra: !!jz.cam.b

        EscenaTitulo { y: 28; letra: jz.letra; vivo: jz.vivo; texto: "El juez cambia un plano"
            detalle: jz.m25 && jz.cam.x ? "en el " + jz.mmss(jz.cam.s) + " " + jz.del(jz.cam.x) : "en el segundo " + jz.mmss(jz.cam.s) + " de tu video" }

        ArmadoCuadro {
            x: (cambia.conOtra ? 0 : 305) - 40 * (1 - cambia.sale); y: 124 + 20 * cambia.cae; width: 540; height: 304; radio: 16; entera: 1
            rotation: -2.2 * cambia.cae; opacity: cambia.sale
            vivo: jz.vivo; funde: 0; url: jz.cam.ua; gris: 0.95 * cambia.cae; luz: 1 - 0.45 * cambia.cae
            borde: 1 + 2 * cambia.cae; colorBorde: cambia.cae > 0.1 ? "#F2E0523F" : "#33FFFFFF"
        }
        ArmadoCuadro {
            visible: cambia.conOtra
            x: 610 + 70 * (1 - cambia.entraC); y: 124; width: 540; height: 304; radio: 16; entera: 1
            scale: 1.07 - 0.07 * cambia.entraC; opacity: cambia.entraC
            vivo: jz.vivo; funde: 200; acerca: 3600; url: jz.cam.ub
            borde: 2.5; colorBorde: "#F2E2B04F"
        }
        Item {
            y: 470; width: 540; x: cambia.conOtra ? 0 : 305; opacity: cambia.cae
            transform: Translate { y: 12 * (1 - cambia.cae) }
            Dato { y: -5; text: "Sale"; color: jz.rojo; font.pixelSize: 18; font.weight: Font.DemiBold }
            Text { y: 20; width: 540; text: jz.mayus(jz.cam.v); color: jz.blanco; font.family: jz.letra; font.pixelSize: 26; font.weight: Font.DemiBold; elide: Text.ElideRight }
        }
        Item {
            y: 470; x: 610; width: 540; visible: cambia.conOtra; opacity: cambia.entraC
            transform: Translate { y: 12 * (1 - cambia.entraC) }
            Dato { y: -5; text: "Entra"; color: jz.oro; font.pixelSize: 18; font.weight: Font.DemiBold }
            Text { y: 20; width: 540; text: jz.mayus(jz.como[jz.cam.c] || "otra toma"); color: jz.blanco; font.family: jz.letra; font.pixelSize: 26; font.weight: Font.DemiBold; elide: Text.ElideRight }
        }
        Dato { x: 305; width: 540; y: 545; horizontalAlignment: Text.AlignHCenter; visible: !cambia.conOtra; text: jz.mayus(jz.como[jz.cam.c] || ""); font.pixelSize: 20; opacity: cambia.cae }
    }

    // ================================================================ RESUMEN
    Item {
        id: resumen
        readonly property bool repasa: jz.juez.repasa === 1
        y: 20; width: 1150; height: 630
        opacity: jz.modo === "resumen" ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { id: bResumen; enabled: jz.vivo; Relevo { entra: bResumen.targetValue > 0.5 } }
        readonly property var motivos: jz.juez.motivos ? jz.juez.motivos.slice(0, pares.length ? 3 : 4) : []
        // (23-dic) lo que salió y lo que entró en su lugar, de tres en tres: el repaso dura minutos y no enseñaba ni una imagen
        readonly property var pares: (jz.datos.cambios || []).filter(function (x) { return !!x.ua && !!x.ub })
        property int hoja: 0
        Timer { interval: 4200; repeat: true; running: jz.vivo && jz.modo === "resumen" && resumen.pares.length > 3; onTriggered: resumen.hoja++ }
        Repeater {
            model: Math.min(3, resumen.pares.length)
            Item {
                id: par
                required property int index
                property int hoja: 0
                property real pon: 1
                readonly property var q: resumen.pares[(index + 3 * hoja) % Math.max(1, resumen.pares.length)] || ({})
                readonly property real v: jz.oc(jz.seg(resumen.f, 0.4 + 0.14 * index, 0.8 + 0.1 * index)) * pon
                Connections { target: resumen; function onHojaChanged() { if (jz.vivo) pasaPar.restart(); else par.hoja = resumen.hoja } }
                SequentialAnimation {
                    id: pasaPar
                    PauseAnimation { duration: 170 * par.index }
                    NumberAnimation { target: par; property: "pon"; to: 0; duration: 200; easing.type: Easing.InCubic }
                    ScriptAction { script: par.hoja = resumen.hoja }
                    NumberAnimation { target: par; property: "pon"; to: 1; duration: 460; easing.type: Easing.OutCubic }
                }
                x: index * 392; y: 482 + 14 * (1 - v); width: 366; height: 122; opacity: v
                ArmadoMini { width: 166; height: 94; radio: 10; url: par.q.ua || ""; gris: 0.95; luz: 0.62; entera: 1; borde: 1.5; colorBorde: "#C0E0523F" }
                Text { x: 166; width: 34; y: 34; horizontalAlignment: Text.AlignHCenter; text: "→"; color: jz.oro; font.family: jz.letra; font.pixelSize: 20 }
                ArmadoMini { x: 200; width: 166; height: 94; radio: 10; url: par.q.ub || ""; entera: 1; borde: 1.5; colorBorde: "#E0E2B04F" }
                Dato { y: 100; width: 366; elide: Text.ElideRight; font.pixelSize: 15; color: "#C9D2D5"
                    text: "en el " + jz.mmss(par.q.s || 0) + "  ·  " + (par.q.v || "") }
            }
        }
        readonly property real cual: jz.modo === "resumen" ? 1 : 0
        property real f: 0
        onCualChanged: if (cual) { if (jz.vivo) { f = 0; fA.restart() } else f = 1 }
        NumberAnimation { id: fA; target: resumen; property: "f"; from: 0; to: 1; duration: 1100; easing.type: Easing.OutCubic }

        EscenaTitulo { y: 6; letra: jz.letra; vivo: jz.vivo; texto: resumen.repasa ? "El juez repasa lo que quedó en duda" : "El juez terminó"; detalle: jz.juez.x ? String(jz.juez.x) : "" }
        Repeater {
            model: [{ "n": jz.juez.planos || 0, "t": "planos revisados", "c": "" + jz.blanco },
                    { "n": jz.juez.malos || 0, "t": jz.juez.malos === 1 ? "no le gustó" : "no le gustaron", "c": "" + jz.rojo },
                    { "n": jz.juez.cambiados || 0, "t": jz.juez.cambiados === 1 ? "ya es otro mejor" : "ya son otros mejores", "c": "" + jz.oro }]
            Item {
                required property int index
                required property var modelData
                x: 250 * index; y: 70
                Text { text: Math.round(modelData.n * jz.seg(resumen.f, 0, 0.8)); color: modelData.c; font.family: jz.letra; font.pixelSize: 108; font.weight: Font.Bold; font.features: ({ "tnum": 1 }) }
                Dato { x: 5; y: 134; text: modelData.t; font.pixelSize: 19; color: "#C9D2D5" }
            }
        }
        Repeater {
            model: resumen.motivos
            Item {
                required property int index
                required property var modelData
                readonly property real v: jz.oc(jz.seg(resumen.f, 0.25 + 0.12 * index, 0.7 + 0.1 * index))
                x: 4; y: 296 + 56 * index; width: 690; opacity: v
                Text { text: jz.mayus(modelData[0]); color: jz.blanco; font.family: jz.letra; font.pixelSize: 20 }
                Text { x: 690 - width; text: modelData[1]; color: jz.blanco; font.family: jz.letra; font.pixelSize: 20; font.weight: Font.Bold }
                Rectangle { y: 33; width: 690; height: 4; radius: 2; color: "#1CFFFFFF" }
                Rectangle { y: 33; height: 4; radius: 2; color: jz.rojo; width: 690 * parent.v * modelData[1] / Math.max(1, resumen.motivos.length ? resumen.motivos[0][1] : 1) }
            }
        }
        Item {
            x: 830; y: 150; width: 300; height: 300; visible: (jz.juez.nota || 0) > 0
            Arco { anchors.fill: parent; radio: 132; grosor: 14; color: "#1CFFFFFF"; barrido: 360 }
            Arco { anchors.fill: parent; radio: 132; grosor: 14; color: jz.oro; inicio: -90; barrido: 3.6 * (jz.juez.nota || 0) * jz.seg(resumen.f, 0.1, 1); visible: barrido > 1 }
            Text { anchors.centerIn: parent; anchors.verticalCenterOffset: -12; text: Math.round((jz.juez.nota || 0) * jz.seg(resumen.f, 0.1, 1)); color: jz.blanco
                font.family: jz.letra; font.pixelSize: 112; font.weight: Font.Bold; font.features: ({ "tnum": 1 }) }
            Dato { anchors.horizontalCenter: parent.horizontalCenter; y: 200; text: "nota del plan, de 100" ; font.pixelSize: 19; color: "#C9D2D5" }
        }
    }
}
