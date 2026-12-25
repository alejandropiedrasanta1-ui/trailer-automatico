// (22-dic, mejora 2621) EL JUEZ: el cuadro exacto que la IA mira y la nota que le pone. (24-dic, la persona: «menos texto es mejor, en vez de
// texto motion graphics») Se cuenta con el gesto y sin una sola frase: la mirada se cierra sobre el cuadro; el que no va recibe el sello con
// el DIBUJO de su motivo y se va a la cuenta de la derecha (los que quedan fuera), el que pasa baja a la película de abajo; a la izquierda,
// los que ya miró. Cuando cambia un plano, el de antes hace el gesto de lo que le pasa (el repetido se desdobla, el movido tiembla, el tapado
// se oscurece…), cae a un lado con su porqué en una palabra y el nuevo ocupa su hueco con su estrella; un punto dice en qué parte del video.
// Todo de `datosArmado` (datos_armado.py): juez, cuadros, cambios. Lo que llega se enseña en su orden (mismo contador de ids) y uno a uno;
// si se atrasa, se saltan los que pasaron, nunca los rechazados. (Las Pistas son para el lector de pantalla: nada sale al pasar el ratón.)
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
    readonly property color rojo: "#E5534B"

    readonly property bool m25: !!datos.con && datos.con.m2825 === true
    property string modo: ""                 // "" · mira · cambia · resumen · cuenta (hace el plan: no hay cuadro que mirar)
    readonly property bool ocupa: modo !== ""
    readonly property bool ocupado: _cola.length > 0 || turno.running || prox !== null
    property string luz: ""
    property double _luzT: 0

    property var c: ({ "id": 0, "n": 0, "v": "", "q": "", "u": "" })      // el cuadro que se ve
    property var cam: ({ "id": 0, "s": 0, "c": "", "v": "", "l": "", "ua": "", "ub": "", "b": "" })     // el cambio que se ve
    readonly property bool malo: c.n > 0 && c.n <= 4
    readonly property color tono: malo ? rojo : c.n >= 8 ? oro : blanco
    property int _visto: 0
    property var _cola: []
    property double _desde: 0
    property var tira: []                    // los que pasaron, el último primero
    property int serie: 0
    readonly property int caben: 6
    readonly property real anT: (844 - 10 * (caben - 1)) / caben      // un cuadro de la película

    function mix(a, b, f) { return a + (b - a) * f }
    function seg(v, a, b) { return Math.max(0, Math.min(1, (v - a) / (b - a))) }
    function oc(v) { return 1 - Math.pow(1 - v, 3) }
    function mayus(s) { return s ? s.charAt(0).toUpperCase() + s.slice(1) : "" }
    function mmss(s) { s = Math.max(0, Math.floor(s)); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2) }
    readonly property var como: ({ "trozo": "otro trozo de la misma toma", "toma": "otra toma de ese momento", "mejor": "una con mejor nota",
        "crece": "la de al lado dura más", "corrido": "la misma toma, unos segundos después", "foto": "una foto de ese momento",
        "dron": "una toma del dron", "queda": "se queda: no hay otra igual" })

    // ---------------------------------------------------------------- lo que llega, a la fila
    onDatosChanged: Qt.callLater(_mira)          // (lo que depende de `datos` se entera después)
    onTocaChanged: if (toca) Qt.callLater(_mira)
    function _mira() {
        var cs = datos.cuadros || [], xs = datos.cambios || [], i, k
        if (!cs.length && !xs.length) {
            if (m25 && datos.juez && (datos.juez.piensa || datos.juez.videos) && modo === "" && toca) modo = "cuenta"
            else if (m25 && datos.juez && datos.juez.planos && (modo === "" || modo === "cuenta") && toca) modo = "resumen"      // ya lo había mirado todo
            if ((_visto || modo !== "") && !datos.juez) { _visto = 0; _cola = []; turno.stop(); arranca.stop(); prox = null; tira = []; serie = 0; modo = "" }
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
        if (m25 && tope > _visto) { quieto_ = 0; callado.restart() }
        if (tope > _visto && !_cola.length) _desde = Date.now()
        _visto = tope
        _cola = cola
        if (cam.id && !cam.ub) for (i = 0; i < xs.length; i++) if (xs[i].id === cam.id && xs[i].ub) cam = xs[i]
        if (prox && prox.cambia && !prox.d.ub) for (i = 0; i < xs.length; i++) if (xs[i].id === prox.id && xs[i].ub) prox = { "id": prox.id, "cambia": true, "d": xs[i], "u": prox.u }
        if (!turno.running && !prox) _sigue()
    }
    Timer { id: turno; onTriggered: jz._sigue() }
    // sin un cuadro nuevo, el juez está haciendo el plan: el cuadro de antes no se queda como si lo mirara todavía
    property int quieto_: 0                  // segundos que lleva sin mirar
    Timer { id: callado; interval: 1000; repeat: true
        running: jz.vivo && jz.m25 && jz.modo !== "" && jz.modo !== "resumen" && (!!jz.juez.videos || !!jz.juez.piensa)
        onTriggered: { jz.quieto_++; if (jz.quieto_ >= (jz.juez.piensa ? 2 : 6) && jz.modo === "mira" && !turno.running && !jz.prox) jz.modo = "cuenta" } }

    function _sigue() {
        var cola = _cola.slice(), k
        if (m25) {                                      // lo de AHORA: tres como mucho en la fila y, de los cambios, los dos últimos
            var cc = 0
            for (k = cola.length - 1; k >= 0; k--) if (cola[k].cambia && ++cc > 2) cola.splice(k, 1)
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
            prox = cola[k]
            _cola = cola.slice(k + 1)
            arranca.van = 0; arranca.restart()
            return
        }
        _cola = cola
        if (cola.length) {                              // sin su imagen todavía: se le espera un poco
            if (Date.now() - _desde < 2500) { turno.interval = 160; turno.restart() } else { _cola = []; if (modo === "" && toca) modo = "cuenta" }      // (no se puede abrir: su mirada y sus cuentas)
        } else if (m25 && modo === "cambia" && !juez.planos) {
            modo = c.id && !juez.piensa && quieto_ < 7 ? "mira" : "cuenta"
        } else if (juez.planos && (modo === "mira" || modo === "cambia" || modo === "cuenta")) {
            modo = "resumen"; turno.interval = 3200; turno.restart()
        }
    }
    onJuezChanged: if (!turno.running && !prox && !_cola.length && juez.planos && (modo === "mira" || modo === "cambia" || modo === "cuenta")) espera.restart()
    Timer { id: espera; interval: 700; onTriggered: if (!turno.running && !jz.prox) jz._sigue() }

    function _alumbra(u) { var t = Date.now(); if (u && t - _luzT > 3800) { _luzT = t; luz = u } }

    // lo que sigue empieza cuando su imagen YA se puede ver; hasta entonces queda lo que se veía. (24-dic; VISTO con el equipo cargado: el
    // sello y la nota de un cuadro sobre la foto del anterior, y un hueco vacío que caía) Si no se puede leer, o en ocho segundos no llega, se salta
    property var prox: null
    Timer { id: arranca; interval: 30; repeat: true; property int van: 0
        onTriggered: {
            var y = jz.prox, falta = y && y.cambia && y.d.b && !y.d.ub
            if (y && ++van < 270 && (falta || saleI.status === Image.Loading || entraI.status === Image.Loading)) return
            stop()
            if (!y || falta || saleI.status !== Image.Ready || (y.cambia && y.d.b && entraI.status !== Image.Ready)) { jz.prox = null; jz._sigue(); return }
            if (y.cambia) jz._cambia(y.d); else jz._muestra(y.d)
            jz.prox = null
        } }
    component Previa: Image { visible: false; asynchronous: true; mipmap: true }
    Previa { id: saleI; source: jz.prox ? jz.prox.u : jz.modo === "cambia" ? jz.cam.ua || "" : "" }
    Previa { id: entraI; source: jz.prox ? (jz.prox.cambia ? jz.prox.d.ub || "" : "") : jz.modo === "cambia" ? jz.cam.ub || "" : "" }
    function _muestra(d) {
        if (modo === "mira" && c.id && c.u) {           // el de antes se va: a la película, o a los de fuera
            vuela.url = c.u; vuela.fuera = malo
            if (!malo) { tira = [c.u].concat(tira).slice(0, caben + 1); serie++ }
            if (vivo) { vueloA.restart(); if (!malo) correA.restart() } else { vuelo = 1; corre = 1; _cuadra() }
        }
        sello.quitar(); selloT.stop(); apaga = 0
        c = d
        modo = "mira"
        _alumbra(d.u)
        if (vivo) { nota = 0; notaA.to = d.n; notaA.restart(); entra = 0; entraA.restart() } else { nota = d.n; entra = 1 }
        if (malo) { selloT.interval = vivo ? 560 : 1; selloT.restart() }
        _desde = Date.now()
        turno.interval = m25 ? (malo ? (_cola.length > 1 ? 1150 : 1600) : (_cola.length > 1 ? 700 : 950))
                             : malo ? (_cola.length > 2 ? 1500 : 2000) : (_cola.length > 2 ? 760 : 980)
        turno.restart()
    }
    function _cambia(d) {
        caido.url = cam.id && modo === "cambia" && cam.b ? cam.ua : ""      // el que salió antes acaba de caer en los de fuera…
        quedo.url = cam.id && modo === "cambia" ? cam.ub || cam.ua : ""     // …y el que entró sigue debajo mientras llega el siguiente
        cam = d
        modo = "cambia"
        _alumbra(d.ub || d.ua)
        pego = false; llego = false
        if (vivo) { cf = 0; cfA.restart() } else { pego = true; cf = 1 }
        _desde = Date.now()
        turno.interval = _cola.length > 1 ? 2500 : 3300
        turno.restart()
    }

    property real nota: 0
    property real entra: 1
    property real apaga: 0
    property real vuelo: 1
    property real corre: 1
    property real golpe: 0
    property real cf: 1
    NumberAnimation { id: notaA; target: jz; property: "nota"; duration: 500; easing.type: Easing.OutCubic }
    NumberAnimation { id: entraA; target: jz; property: "entra"; from: 0; to: 1; duration: 420; easing.type: Easing.OutCubic }
    NumberAnimation { id: vueloA; target: jz; property: "vuelo"; from: 0; to: 1; duration: 460; easing.type: Easing.InOutCubic; onFinished: jz._cuadra() }
    NumberAnimation { id: correA; target: jz; property: "corre"; from: 0; to: 1; duration: 460; easing.type: Easing.InOutCubic }
    NumberAnimation { id: cfA; target: jz; property: "cf"; from: 0; to: 1; duration: 1700 }
    property bool pego: false                // el sello ya cayó sobre la que sale
    property bool llego: false               // y la de antes, a la cuenta de los de fuera
    onCfChanged: {
        if (cf >= 0.22 && !pego) { pego = true; golpeA.restart() }
        if (cf >= 0.15 && !llego) { llego = true; if (caido.url !== "" && vivo) rebota.restart() }
    }
    Timer { id: selloT; onTriggered: sello.poner() }
    NumberAnimation { id: apagaA; target: jz; property: "apaga"; from: 0; to: 1; duration: 260; easing.type: Easing.OutCubic }
    SequentialAnimation {
        id: golpeA
        NumberAnimation { target: jz; property: "golpe"; from: 0; to: 1; duration: 45; easing.type: Easing.OutQuad }
        NumberAnimation { target: jz; property: "golpe"; to: -0.55; duration: 80; easing.type: Easing.InOutQuad }
        NumberAnimation { target: jz; property: "golpe"; to: 0.25; duration: 80; easing.type: Easing.InOutQuad }
        NumberAnimation { target: jz; property: "golpe"; to: 0; duration: 110; easing.type: Easing.OutQuad }
    }

    // lo que se va, primero; lo que entra, después (23-dic). A dónde va lo dice targetValue: con el modo, al arrancar aún mandaban los
    // tiempos del de antes
    component Relevo: SequentialAnimation {
        id: relevo
        property bool entra_: true
        PauseAnimation { duration: relevo.entra_ ? 180 : 0 }
        NumberAnimation { duration: relevo.entra_ ? 300 : 170; easing.type: Easing.InOutQuad }
    }

    // ================================================================ LAS DOS CUENTAS: los que ya miró y los que no van
    // la de fuera sube cuando el cuadro LLEGA a ella (y, si no viene ninguno volando, sola)
    property int miradosV: 0
    property int fueraV: 0
    readonly property int fuera_: juez.fuera || 0
    readonly property int total_: juez.total || 0
    onFuera_Changed: { if (fuera_ < fueraV) fueraV = fuera_; else cuadraT.restart() }
    onTotal_Changed: miradosV = total_
    function _cuadra() { cuadraT.stop(); if (fueraV !== fuera_) { fueraV = fuera_; if (vivo) rebota.restart() } }
    Timer { id: cuadraT; interval: 1700; onTriggered: jz._cuadra() }
    property real choque: 0
    SequentialAnimation { id: rebota
        NumberAnimation { target: jz; property: "choque"; from: 0; to: 1; duration: 90; easing.type: Easing.OutQuad }
        NumberAnimation { target: jz; property: "choque"; to: 0; duration: 340; easing.type: Easing.OutBack; easing.overshoot: 2 } }
    Item {
        id: cuentas
        width: 1150; height: 650; y: jz.modo === "cuenta" ? 76 : 0          // (a la altura de lo que se mira)
        Behavior on y { enabled: jz.vivo; NumberAnimation { duration: 420; easing.type: Easing.InOutCubic } }
        opacity: jz.modo === "resumen" || jz.modo === "" ? 0 : 1; visible: opacity > 0.01
        Behavior on opacity { enabled: jz.vivo; NumberAnimation { duration: 260 } }
        Item {
            x: 24; y: 166; width: 88; height: 150; visible: jz.miradosV > 0 || jz.modo === "cuenta"
            Aro { width: 88; height: 88; estado: "va"; icono: "ojo"; grosor: 5; vivo: jz.vivo
                f: jz.modo === "cuenta" || !jz.juez.de ? -1 : Math.min(1, (jz.juez.i || 0) / jz.juez.de) }
            ArmadoNumero { anchors.horizontalCenter: parent.horizontalCenter; y: 100; valor: jz.miradosV; vivo: jz.vivo; dura: 500; font.family: jz.letra; font.pixelSize: 40; font.weight: Font.Bold; visible: jz.miradosV > 0 }
            Pista { texto: "Cuadros que el juez ya miró" }
        }
        Item {
            x: 1038; y: 166; width: 88; height: 150; opacity: jz.fueraV > 0 || jz.modo === "cambia" ? 1 : 0.28
            Behavior on opacity { enabled: jz.vivo; NumberAnimation { duration: 300 } }
            Rectangle { width: 88; height: 88; radius: 44; color: Qt.rgba(0.9, 0.33, 0.29, 0.10 + 0.25 * jz.choque); border.width: 5; border.color: jz.rojo; scale: 1 + 0.14 * jz.choque
                Image { anchors.centerIn: parent; width: 44; height: 44; source: "image://icono/x/E5534B/44"; sourceSize: Qt.size(88, 88); smooth: true } }
            ArmadoNumero { anchors.horizontalCenter: parent.horizontalCenter; y: 100; valor: jz.fueraV; vivo: jz.vivo; dura: 300; color: jz.rojo; font.family: jz.letra; font.pixelSize: 40; font.weight: Font.Bold; visible: jz.fueraV > 0 }
            Pista { texto: "Los que quedan fuera" }
        }
    }

    // ================================================================ MIRA
    Item {
        id: mira
        anchors.fill: parent
        opacity: jz.modo === "mira" ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { id: bMira; enabled: jz.vivo; Relevo { entra_: bMira.targetValue > 0.5 } }
        Item {
            id: marcoJ
            x: 153 + 9 * jz.golpe; y: 4 * jz.golpe
            width: 844; height: 475
            opacity: 0.1 + 0.9 * jz.seg(jz.entra, 0, 0.7); scale: 0.965 + 0.035 * jz.entra
            ArmadoCuadro {
                id: grande
                anchors.fill: parent
                radio: 18; entera: 1
                vivo: jz.vivo; funde: 160; acerca: 7000; cuanto: 1.08
                url: jz.c.u
                gris: 0.95 * jz.apaga; luz: 1 - 0.42 * jz.apaga
                borde: jz.malo ? 1 + 2 * jz.apaga : 1.5
                colorBorde: jz.malo && jz.apaga > 0.1 ? Qt.rgba(0.898, 0.325, 0.294, 0.95) : "#33FFFFFF"
            }
            // la mirada: las esquinas se cierran sobre el cuadro mientras le pone la nota
            Repeater {
                model: 4
                Item {
                    required property int index
                    readonly property bool der: index % 2 === 1
                    readonly property bool aba: index > 1
                    readonly property real m: 26 + 74 * (1 - jz.seg(jz.nota, 0, Math.max(1, jz.c.n)))
                    x: der ? marcoJ.width - m - 46 : m; y: aba ? marcoJ.height - m * 0.6 - 46 : m * 0.6
                    width: 46; height: 46; opacity: 0.95 * (1 - jz.apaga)
                    Rectangle { x: 0; y: parent.aba ? 42 : 0; width: 46; height: 4; radius: 2; color: jz.tono }
                    Rectangle { x: parent.der ? 42 : 0; y: 0; width: 4; height: 46; radius: 2; color: jz.tono }
                }
            }
            // su nota, de 10
            Item {
                x: (parent.width - width) / 2; y: parent.height - height - 18; width: 104; height: 104; opacity: 1 - jz.apaga; visible: opacity > 0.01
                Rectangle { anchors.fill: parent; radius: 52; color: "#D9080B0C" }
                Arco { anchors.fill: parent; radio: 44; grosor: 7; color: "#26FFFFFF"; barrido: 360 }
                Arco { anchors.fill: parent; radio: 44; grosor: 7; color: jz.tono; inicio: -90; barrido: 36 * jz.nota; visible: jz.nota > 0.05 }
                Text { anchors.centerIn: parent; text: Math.round(jz.nota); color: jz.tono; font.family: jz.letra; font.pixelSize: 46; font.weight: Font.Bold; font.features: ({ "tnum": 1 }) }
            }
            ArmadoSello { id: sello; anchors.centerIn: parent; tam: 168; palabra: true; motivo: jz.malo ? jz.c.v : ""; letra: jz.letra; vivo: jz.vivo
                onCayo: { if (jz.vivo) { golpeA.restart(); apagaA.restart() } else jz.apaga = 1 } }
            Pista { texto: jz.mayus(jz.c.q) + (jz.malo && jz.c.v ? (jz.c.q ? " · " : "") + jz.c.v : "") }
        }
        // ---- la película de los que pasan: el último entra por la izquierda y los de antes corren
        Repeater {
            model: jz.caben + 1
            ArmadoMini {
                required property int index
                x: 153 + (jz.anT + 10) * (index - 1 + jz.corre); y: 516; width: jz.anT; height: jz.anT * 0.5625; radio: 10; pide: 300; entera: 1; borde: 1; colorBorde: "#2EFFFFFF"
                url: jz.tira[index] || ""; visible: razonA > 0 && opacity > 0.01
                opacity: index === 0 && jz.vuelo < 1 && !vuela.fuera ? 0 : index >= jz.caben - 1 ? (index === jz.caben ? 1 - jz.corre : jz.mix(1, 0.45, jz.corre)) : 1
            }
        }
        ArmadoCuadro {
            id: vuela
            property bool fuera: false
            readonly property real e: jz.vuelo
            readonly property real w1: fuera ? 40 : jz.anT
            visible: jz.vuelo < 1
            vivo: false; entera: 1; gris: fuera ? 0.95 : 0; luz: fuera ? 0.58 : 1; borde: fuera ? 3 : 1; colorBorde: fuera ? "#F2E5534B" : "#33FFFFFF"
            width: jz.mix(844, w1, e); height: width * 0.5625; radio: jz.mix(18, 9, e); rotation: fuera ? 24 * e : 0
            x: jz.mix(153, fuera ? 1082 - w1 / 2 : 153, e); y: fuera ? jz.mix(0, 199, e) - 70 * Math.sin(Math.PI * e) : jz.mix(0, 516, e)
            opacity: fuera ? 1 - jz.seg(e, 0.8, 1) : 1
        }
    }

    // ================================================================ HACE EL PLAN: la mirada recorre las tomas del evento
    Item {
        id: muroJ
        anchors.fill: parent
        opacity: jz.modo === "cuenta" ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { id: bCuenta; enabled: jz.vivo; Relevo { entra_: bCuenta.targetValue > 0.5 } }
        // los cuadros que ya miró, con lo que decidió de cada uno; si son pocos, las tomas del evento
        readonly property var hojas: {
            var cs = (jz.datos.cuadros || []).filter(function (q) { return !!q.u }), fs = jz.pagina && jz.pagina.fotos ? jz.pagina.fotos : []
            return cs.length >= 12 ? cs.slice(-16).map(function (q) { return { "u": q.u, "n": q.n, "v": q.v } }) : fs.slice(0, 16).map(function (u) { return { "u": u, "n": 0, "v": "" } })
        }
        readonly property int n: hojas.length
        readonly property int cols: n > 12 ? 4 : n > 6 ? 3 : 2
        readonly property int filas: Math.max(1, Math.ceil(n / cols))
        readonly property real an: Math.min(270, (844 - 14 * (cols - 1)) / cols, ((600 - 14 * (filas - 1)) / filas) * 1.7778)
        readonly property real al: an * 0.5625
        property int va: 0                    // dónde mira
        property int paso: 0
        property real f: 1
        property int vistas: 0                // cuántas ya tienen su imagen a la vista: las demás no se dibujan
        readonly property bool toca_: jz.modo === "cuenta" && n > 0
        onToca_Changed: if (toca_) { if (jz.vivo) nacenA.restart(); else f = 1 }
        NumberAnimation { id: nacenA; target: muroJ; property: "f"; from: 0; to: 1; duration: 900 }
        Timer { interval: 940; repeat: true; running: jz.vivo && muroJ.toca_ && muroJ.n > 2 && muroJ.f >= 1
            onTriggered: { muroJ.paso++; muroJ.va = (muroJ.va + (muroJ.n % 5 === 0 ? 3 : 5)) % muroJ.n } }
        function px(i) { var r = Math.floor(i / cols), e = Math.min(cols, n - r * cols); return 575 - (e * an + (e - 1) * 14) / 2 + (i - r * cols) * (an + 14) }
        function py(i) { return (634 - filas * al - (filas - 1) * 14) / 2 + Math.floor(i / cols) * (al + 14) }
        Repeater {
            model: muroJ.n
            Item {
                id: hojaJ
                required property int index
                readonly property var q: muroJ.hojas[index] || ({ "u": "", "n": 0, "v": "" })
                readonly property bool es: muroJ.va === index && muroJ.f >= 1
                readonly property real v: jz.oc(jz.seg(muroJ.f, 0.6 * index / Math.max(1, muroJ.n), 0.6 * index / Math.max(1, muroJ.n) + 0.4))
                property real cerca: es ? 1 : 0
                Behavior on cerca { enabled: jz.vivo; NumberAnimation { duration: 420; easing.type: Easing.InOutCubic } }
                readonly property bool hay: miniJ.razonA > 0
                onHayChanged: muroJ.vistas += hay ? 1 : -1
                Component.onDestruction: if (hay) muroJ.vistas--
                property real asoma: hay ? 1 : 0
                Behavior on asoma { enabled: jz.vivo; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                x: muroJ.px(index); y: muroJ.py(index) + 22 * (1 - v); width: muroJ.an; height: muroJ.al; opacity: v * asoma; z: cerca > 0.02 ? 2 : 0; scale: 1 + 0.07 * cerca
                ArmadoMini { id: miniJ; anchors.fill: parent; radio: 11; pide: 420; entera: 1; url: hojaJ.q.u; luz: 0.42 + 0.58 * hojaJ.cerca; gris: hojaJ.q.n > 0 && hojaJ.q.n <= 4 ? 0.9 * (1 - hojaJ.cerca) : 0; colorBorde: "#33FFFFFF" }
                ArmadoSello { visible: hojaJ.q.n > 0 && hojaJ.q.n <= 4; f: 1; tam: 34; x: parent.width - 42; y: 8; motivo: hojaJ.q.v }
                ArmadoSello { visible: hojaJ.q.n >= 8; f: 1; tam: 34; x: parent.width - 42; y: 8; icono: "estrella"; tono: jz.oro }
            }
        }
        // sin ninguna imagen que recorrer (o mientras llegan), la mirada sola
        Aro { x: 575 - width / 2; y: 317 - height / 2; width: 240; height: 240; grosor: 9; estado: "va"; f: -1; icono: "ojo"; vivo: jz.vivo && jz.modo === "cuenta" && visible
            opacity: muroJ.n === 0 || muroJ.vistas === 0 ? 1 : 0; visible: opacity > 0.01
            Behavior on opacity { enabled: jz.vivo; NumberAnimation { duration: 260 } } }
        // la mirada, que salta de una a otra
        Item {
            id: ojoJ
            x: muroJ.px(muroJ.va) - 11; y: muroJ.py(muroJ.va) - 11; width: muroJ.an + 22; height: muroJ.al + 22; z: 5
            opacity: jz.seg(muroJ.f, 0.85, 1) * (muroJ.vistas > 2 ? 1 : 0); visible: opacity > 0.01
            Behavior on x { enabled: jz.vivo && muroJ.f >= 1; NumberAnimation { duration: 420; easing.type: Easing.InOutCubic } }
            Behavior on y { enabled: jz.vivo && muroJ.f >= 1; NumberAnimation { duration: 420; easing.type: Easing.InOutCubic } }
            Repeater {
                model: 4
                Item {
                    required property int index
                    readonly property bool der: index % 2 === 1
                    readonly property bool aba: index > 1
                    x: der ? ojoJ.width - 34 : 0; y: aba ? ojoJ.height - 34 : 0; width: 34; height: 34
                    Rectangle { x: 0; y: parent.aba ? 30.5 : 0; width: 34; height: 3.5; radius: 1.7; color: jz.oro }
                    Rectangle { x: parent.der ? 30.5 : 0; y: 0; width: 3.5; height: 34; radius: 1.7; color: jz.oro }
                }
            }
        }
    }

    // ================================================================ CAMBIA: la que sale hace su gesto y cae; la que entra ocupa su hueco
    component FotoGesto: ShaderEffect {
        id: fg
        property string url: ""
        property string gesto: ""             // el dibujo de su motivo
        property real g: 0
        property real apagada: 0
        property real radio: 18
        property real mezcla: 0.5             // (las dos imágenes son la misma: a medio cambio el sombreador le quita el foco)
        property real desenfoca: gesto === "enfoque" ? 2.8 * g : 0
        readonly property real razonA: imG.status === Image.Ready && imG.implicitHeight > 0 ? imG.implicitWidth / imG.implicitHeight : 0
        readonly property real razonB: razonA
        property real zoomA: 1 + (gesto === "sinpersona" || gesto === "encuadre" ? 0.34 * g : 0)
        readonly property real zoomB: zoomA
        property real entera: 1
        property real gris: 0.95 * apagada
        property real luz: 1 - Math.max((gesto === "tapada" ? 0.66 : gesto === "luna" ? 0.8 : 0.16) * g, 0.42 * apagada)
        property real borde: 1 + 2 * apagada
        property color colorBorde: Qt.rgba(0.898, 0.325, 0.294, 0.25 + 0.7 * apagada)
        property color fondo: "#0D1113"
        property color tinte: gesto === "sol" ? Qt.rgba(1, 1, 1, 0.72 * g * (1 - apagada)) : "#00000000"
        readonly property var a: imG
        readonly property var b: imG
        fragmentShader: "armado_cuadro.frag.qsb"
        blending: true
        Image { id: imG; visible: false; asynchronous: true; mipmap: true; source: fg.url }
    }
    Item {
        id: cambia
        anchors.fill: parent
        opacity: jz.modo === "cambia" ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { id: bCambia; enabled: jz.vivo; Relevo { entra_: bCambia.targetValue > 0.5 } }
        readonly property bool conOtra: !!jz.cam.b
        readonly property string motivo: selloC.icono
        readonly property real llega: jz.oc(jz.seg(jz.cf, 0, 0.12))              // la que estaba
        readonly property real gesto: jz.seg(jz.cf, 0.17, 0.42)                  // lo que le pasa
        readonly property real cae: conOtra ? jz.seg(jz.cf, 0.42, 0.66) : 0      // se va a un lado…
        readonly property real caeE: cae * cae * (3 - 2 * cae)
        readonly property real pon: conOtra ? jz.oc(jz.seg(jz.cf, 0.5, 0.78)) : 0      // …y la nueva cae en su hueco
        readonly property real brinca: jz.seg(jz.cf, 0.76, 1)

        ArmadoMini { id: quedo; x: 153; width: 844; height: 475; radio: 18; entera: 1; pide: 0; visible: url !== "" && razonA > 0 && jz.cf < 0.3 }
        ArmadoCuadro {                     // la que entra
            x: 153; width: 844; height: 475; radio: 18; entera: 1; visible: cambia.conOtra && hay
            scale: 1.08 - 0.08 * cambia.pon; opacity: cambia.pon
            vivo: jz.vivo; funde: 0; acerca: 5200; cuanto: 1.05; url: jz.cam.ub
            borde: 3; colorBorde: "#F2E2B04F"
            Pista { texto: "Entra " + (jz.como[jz.cam.c] || "otra toma") }
        }
        ArmadoSello { id: estrellaC; x: 177; y: 24; tam: 72; tono: jz.oro; icono: jz.cam.c === "foto" ? "foto" : jz.cam.c === "dron" ? "dron" : "estrella"; visible: cambia.conOtra && f > 0.01
            f: Math.min(1, cambia.brinca * 2.4); scale: 1 + 0.55 * Math.sin(Math.PI * jz.seg(cambia.brinca, 0.1, 0.8)) * (1 - cambia.brinca) }
        // la que salió antes, a la cuenta de los de fuera
        ArmadoCuadro {
            id: caido
            readonly property real e: jz.seg(jz.cf, 0, 0.16)
            visible: url !== "" && e < 1; vivo: false; entera: 1; gris: 0.95; luz: 0.58; radio: 10; borde: 2; colorBorde: "#F2E5534B"
            width: 214 * (1 - 0.82 * e); height: width * 0.5625; x: jz.mix(892, 1082, e) - (e > 0 ? width / 2 * e : 0); y: jz.mix(356, 199, e); rotation: 7 + 20 * e; opacity: 1 - jz.seg(e, 0.7, 1)
        }
        // la que sale (y su doble, si se veía dos veces)
        Repeater {
            model: 2
            FotoGesto {
                required property int index
                readonly property bool doble: index === 0
                visible: opacity > 0.01 && (!doble || cambia.motivo === "repetida")
                url: doble && cambia.motivo !== "repetida" ? "" : jz.cam.ua
                gesto: cambia.motivo; g: cambia.gesto * (1 - 0.6 * cambia.cae); apagada: cambia.conOtra ? jz.seg(jz.cf, 0.3, 0.5) : 0.6 * Math.sin(Math.PI * jz.seg(jz.cf, 0.2, 1))
                readonly property real sep: cambia.motivo === "repetida" ? (doble ? 1 : -1) * 34 * Math.sin(Math.PI / 2 * cambia.gesto) * (1 - cambia.caeE) : 0
                readonly property real tiem: cambia.motivo === "movida" ? 20 * Math.sin(cambia.gesto * 7 * Math.PI) * (1 - cambia.gesto) : 0
                readonly property real hunde: cambia.motivo === "floja" ? 16 * cambia.gesto * (1 - cambia.caeE) : 0
                width: jz.mix(844, 214, cambia.caeE); height: width * 0.5625; radio: jz.mix(18, 11, cambia.caeE)
                x: jz.mix(153, 892, cambia.caeE) + sep + tiem + 8 * jz.golpe; y: jz.mix(0, 356, cambia.cae * cambia.cae) + Math.abs(sep) * 0.35 + hunde
                rotation: 7 * cambia.caeE + sep * 0.05 + hunde * 0.12; scale: 0.97 + 0.03 * cambia.llega; opacity: razonA > 0 ? cambia.llega * (doble ? 1 - cambia.cae : 1) : 0
            }
        }
        ArmadoSello {
            id: selloC
            motivo: jz.cam.v; letra: jz.letra; vivo: jz.vivo; palabra: true
            tam: jz.mix(168, 58, cambia.caeE)
            x: jz.mix(575, 892 + 214, cambia.caeE) - tam / 2; y: jz.mix(237, 366, cambia.cae * cambia.cae) - tam / 2
            f: Math.pow(jz.seg(jz.cf, 0.11, 0.22), 3); opacity: (cambia.conOtra ? 1 : 1 - jz.seg(jz.cf, 0.6, 0.8)) * Math.min(1, f * 1.6)
        }
        // por qué salió, junto a ella
        Text { x: 999 - width / 2 - 6; y: 492 + 8 * (1 - cambia.brinca); text: selloC.dice(jz.cam.v); visible: cambia.conOtra && opacity > 0.01; opacity: jz.seg(cambia.brinca, 0.1, 0.6)
            color: "#FF8A80"; font.family: jz.letra; font.pixelSize: 24; font.weight: Font.Bold }
        // dónde pasa: un punto en el video entero, unido a su cuadro
        Item {
            id: linea
            readonly property real dur: { var m = /(\d+) ?min/i.exec(String(jz.cam.l || "")), L = (jz.datos.lineas || {})[jz.cam.l]; return L ? L.dur : m ? 60 * m[1] : 0 }
            readonly property real en: dur > 0 ? Math.max(0, Math.min(1, jz.cam.s / dur)) : 0
            readonly property var otros: (jz.datos.cambios || []).filter(function (q) { return q.l === jz.cam.l && q.id < jz.cam.id })
            x: 153; y: 560; width: 844; height: 12; visible: dur > 0
            property real va: en
            Behavior on va { enabled: jz.vivo && jz.modo === "cambia"; NumberAnimation { duration: 460; easing.type: Easing.InOutCubic } }
            Rectangle { y: 2; width: parent.width; height: 8; radius: 4; color: "#24FFFFFF" }
            Repeater {
                model: Math.min(40, linea.otros.length)
                Rectangle { required property int index; readonly property var q: linea.otros[linea.otros.length - 1 - index] || ({ "s": 0 })
                    x: linea.width * Math.min(1, q.s / Math.max(1, linea.dur)) - 4; y: 2; width: 8; height: 8; radius: 4; color: jz.oro; opacity: 0.7 }
            }
            Rectangle { x: linea.width * linea.va - 1; y: -78; width: 2; height: 74 * (cambia.conOtra ? 0.25 + 0.75 * cambia.pon : 1); color: cambia.pon > 0.9 ? jz.oro : jz.rojo; opacity: 0.8 }
            Rectangle { x: linea.width * linea.va - 11; y: -5; width: 22; height: 22; radius: 11; color: cambia.pon > 0.9 ? jz.oro : jz.rojo; border.width: 4; border.color: "#0B1214"; scale: 1 + 0.5 * Math.sin(Math.PI * jz.seg(cambia.brinca, 0, 0.7)) }
            Rectangle { x: linea.width * linea.va - width / 2; y: 6 - height / 2; width: 22 + 46 * cambia.brinca; height: width; radius: width / 2; color: "transparent"; border.width: 2; border.color: jz.oro
                opacity: 0.8 * (1 - cambia.brinca); visible: cambia.brinca > 0 && cambia.brinca < 1 }
            Pista { texto: "En el " + jz.mmss(jz.cam.s) + (jz.cam.x ? " de " + jz.cam.x : "") }
        }
    }

    // ================================================================ RESUMEN: la nota del plan y lo que cambió
    Item {
        id: resumen
        readonly property bool repasa: jz.juez.repasa === 1
        anchors.fill: parent
        opacity: jz.modo === "resumen" ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { id: bResumen; enabled: jz.vivo; Relevo { entra_: bResumen.targetValue > 0.5 } }
        // (23-dic) lo que salió y lo que entró en su lugar, de tres en tres: el repaso dura minutos y no enseñaba ni una imagen
        readonly property var pares: (jz.datos.cambios || []).filter(function (x) { return !!x.ua && !!x.ub })
        readonly property int np: Math.min(3, pares.length)
        property int hoja: 0
        Timer { interval: 4600; repeat: true; running: jz.vivo && jz.modo === "resumen" && resumen.pares.length > 3; onTriggered: resumen.hoja++ }
        readonly property bool es: jz.modo === "resumen"
        property real f: 0
        onEsChanged: if (es) { if (jz.vivo) { f = 0; fA.restart() } else f = 1 }
        NumberAnimation { id: fA; target: resumen; property: "f"; from: 0; to: 1; duration: 1300 }
        readonly property real cy: np ? 150 : 270

        // la nota del plan, de 100: el arco se llena. Mientras repasa lo que quedó en duda, otro da vueltas por fuera
        Item {
            x: 575 - width / 2; y: resumen.cy - height / 2; width: resumen.np ? 264 : 340; height: width
            Rectangle { anchors.fill: parent; anchors.margins: 16; radius: width / 2; color: "#8C0B1012" }
            Arco { anchors.fill: parent; radio: parent.width / 2 - 24; grosor: 15; color: "#1FFFFFFF"; barrido: 360 }
            Arco { anchors.fill: parent; radio: parent.width / 2 - 24; grosor: 15; color: jz.oro; inicio: -90; visible: barrido > 1; barrido: 3.6 * (jz.juez.nota || 0) * jz.oc(jz.seg(resumen.f, 0.1, 1)) }
            Arco { anchors.fill: parent; radio: parent.width / 2 - 4; grosor: 4; color: jz.blanco; barrido: 70; visible: resumen.repasa || !(jz.juez.nota > 0)
                RotationAnimation on rotation { running: jz.vivo && resumen.es && (resumen.repasa || !(jz.juez.nota > 0)); loops: Animation.Infinite; from: 0; to: 360; duration: 1500 } }
            Image { anchors.horizontalCenter: parent.horizontalCenter; y: parent.height * 0.2; visible: jz.juez.nota > 0; width: Math.round(parent.width * 0.13); height: width; source: "image://icono/estrella/E2B04F/40"; sourceSize: Qt.size(80, 80); smooth: true }
            Text { anchors.centerIn: parent; anchors.verticalCenterOffset: parent.height * 0.05; visible: jz.juez.nota > 0; text: Math.round((jz.juez.nota || 0) * jz.oc(jz.seg(resumen.f, 0.1, 1))); color: jz.blanco
                font.family: jz.letra; font.pixelSize: parent.width * 0.37; font.weight: Font.Bold; font.features: ({ "tnum": 1 }) }
            Image { anchors.centerIn: parent; visible: !(jz.juez.nota > 0); width: 90; height: 90; source: "image://icono/ojo/F4F5F5/90"; sourceSize: Qt.size(180, 180); smooth: true }
            Pista { texto: resumen.repasa ? "El juez repasa lo que quedó en duda" : "La nota del plan, de 100" }
        }
        Dato { x: 575 - (resumen.np ? 160 : 210) - width; y: resumen.cy - height / 2; icono: "pelicula"; valor: resumen.es ? jz.juez.planos || 0 : 0; tam: 60; letra: jz.letra; vivo: jz.vivo; pista: "planos revisados"; visible: (jz.juez.planos || 0) > 0 }
        Dato { x: 575 + (resumen.np ? 160 : 210); y: resumen.cy - height / 2; icono: "refrescar"; valor: resumen.es ? jz.juez.cambiados || 0 : 0; tam: 60; letra: jz.letra; vivo: jz.vivo; visible: (jz.juez.cambiados || 0) > 0
            pista: "planos cambiados por otros mejores" + (jz.juez.malos ? ", de " + jz.juez.malos + " que no gustaron" : "") }
        // cada cambio: la que salió, chica y apagada con su motivo, y encima la que quedó
        Repeater {
            model: resumen.np
            Item {
                id: par
                required property int index
                property int hoja_: 0
                property real pon: 1
                readonly property var q: resumen.pares[(index + 3 * hoja_) % Math.max(1, resumen.pares.length)] || ({})
                readonly property real v: jz.oc(jz.seg(resumen.f, 0.25 + 0.14 * index, 0.65 + 0.14 * index)) * pon
                Connections { target: resumen; function onHojaChanged() { if (jz.vivo) pasaPar.restart(); else par.hoja_ = resumen.hoja } }
                SequentialAnimation {
                    id: pasaPar
                    PauseAnimation { duration: 150 * par.index }
                    NumberAnimation { target: par; property: "pon"; to: 0; duration: 190; easing.type: Easing.InCubic }
                    ScriptAction { script: par.hoja_ = resumen.hoja }
                    NumberAnimation { target: par; property: "pon"; to: 1; duration: 460; easing.type: Easing.OutCubic }
                }
                x: 575 + (index - resumen.np / 2) * 392 + 13; y: 336 + 26 * (1 - v); width: 366; height: 262; opacity: v
                ArmadoMini { x: 38; width: 328; height: 184.5; radio: 14; pide: 480; url: par.q.ub || ""; entera: 1; borde: 2; colorBorde: "#E0E2B04F" }
                Item {
                    x: 0; y: 128; width: 172; height: 96.8; rotation: -8 + 14 * (1 - par.v)
                    ArmadoMini { anchors.fill: parent; radio: 10; pide: 260; url: par.q.ua || ""; gris: 0.95; luz: 0.62; entera: 1; borde: 2; colorBorde: "#D9E5534B" }
                }
                ArmadoSello { x: 0; y: 224; tam: 38; f: 1; chapa: true; motivo: par.q.v || ""; letra: jz.letra }
            }
        }
        // sin parejas que enseñar: por qué no gustaron, cada motivo con su dibujo y su parte de la barra
        Item {
            x: 215; y: 500; width: 720; height: 70; visible: resumen.np === 0 && todosM > 0
            readonly property var ms: jz.juez.motivos || []
            readonly property int todosM: { var s = 0; for (var i = 0; i < ms.length; i++) s += ms[i][1]; return s }
            Repeater {
                model: Math.min(5, parent.ms.length)
                Item {
                    required property int index
                    readonly property var q: parent.ms[index] || ["", 0]
                    readonly property real desde: { var s = 0; for (var i = 0; i < index; i++) s += parent.ms[i][1]; return s / Math.max(1, parent.todosM) }
                    x: 720 * desde; width: Math.max(8, 720 * q[1] / Math.max(1, parent.todosM) - 5)
                    Rectangle { y: 54; width: parent.width * jz.oc(jz.seg(resumen.f, 0.3 + 0.1 * parent.index, 0.7 + 0.1 * parent.index)); height: 12; radius: 6; color: jz.rojo; opacity: 1 - 0.16 * parent.index }
                    ArmadoSello { x: (parent.width - width) / 2; tam: 42; chapa: parent.width > 170; visible: parent.width > 46 && f > 0.01; f: jz.seg(resumen.f, 0.4 + 0.1 * parent.index, 0.7 + 0.1 * parent.index); motivo: parent.q[0]; letra: jz.letra }
                }
            }
        }
    }
}
