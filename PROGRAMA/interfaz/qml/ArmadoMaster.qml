// (22-dic, mejora 2626) MASTERIZAR: cada video ya renderizado, en su renglón, con lo que va pasando (imagen sin cuadros negros,
// sonido sin clics, su nota, lo que vio la IA). Cuando a uno le toca el sonido, su curva de volumen REAL ocupa la escena: en
// gris como salió de DaVinci y, al pasar la raya, en oro como quedó, entrando a los -14 LUFS.
// De `datosArmado`: final, master {antes, ahora, pa, pb, a, b}, pruebas, fotos.
import QtQuick

Item {
    id: ma
    property var pagina: null
    property bool toca: false
    opacity: toca && ocupa ? 1 : 0
    visible: opacity > 0.01
    Behavior on opacity { enabled: !!ma.pagina && ma.pagina.vivo; NumberAnimation { duration: 380; easing.type: Easing.InOutQuad } }
    readonly property bool vivo: !!pagina && pagina.vivo && toca
    readonly property string letra: pagina ? pagina.familia : "Segoe UI"
    readonly property var datos: pagina && pagina.datosArmado ? pagina.datosArmado : ({})
    readonly property color oro: "#E2B04F"
    readonly property color blanco: "#F4F5F5"
    readonly property color gris: "#A4AEB2"
    readonly property color claro: "#C9D2D5"
    readonly property color plomo: "#7D9198"

    readonly property var videos: datos.final ? datos.final : []
    readonly property bool ocupa: videos.length > 0
    readonly property bool ocupado: curva !== null
    property string luz: ""

    // (23-dic, mejora 2828; VISTO en la boda 62: siete videos y solo cinco renglones, con lo de cada uno encimado, y minutos
    // sin decir en qué iba) todos los videos, lo que se le hace a cada uno AHORA y, en ámbar, lo que pide mirarse
    readonly property bool m28: !!datos.con && datos.con.m2828 === true
    readonly property color ambar: "#F2A541"
    function numeros(f) { var ms = datos.master || []; for (var i = 0; i < ms.length; i++) if (ms[i].f === f) return ms[i]; return null }
    // lo que pasa ahora: a cada uno, primero la imagen y luego el volumen (a veces a varios a la vez); con todos listos, la
    // última mirada de la IA
    function ajusta(f) { var p = (datos.pruebas || {})[base(f)] || {}; return m28 && !!(p.imagen || p.mal) && !numeros(f) }
    readonly property var ahora: {
        var i, p, ps = datos.pruebas || {}, sinNota = 0
        if (!m28) return ({ "f": "", "x": "" })
        for (i = 0; i < videos.length; i++) {
            p = ps[base(videos[i].f)] || {}
            if (ajusta(videos[i].f)) return ({ "f": "+", "x": "ajusta su volumen" })
            if (!p.nota) sinNota++
        }
        if (sinNota === 0) for (i = 0; i < videos.length; i++) { p = ps[base(videos[i].f)] || {}; if (!p.ia && !p.porMirar) return ({ "f": "*", "x": "la última mirada, cuadro a cuadro" }) }
        return ({ "f": "", "x": "" })
    }
    property var desde: ({})                 // cuándo le empezó el ajuste a cada uno
    function _desde() {
        var d = {}, n = false
        for (var i = 0; i < videos.length; i++) { var f = videos[i].f; if (ajusta(f)) { d[f] = desde[f] || Date.now(); if (!desde[f]) n = true } }
        if (n || Object.keys(d).length !== Object.keys(desde).length) desde = d
    }
    function llevaDe(f) { var s = lleva >= 0 && desde[f] ? Math.round((Date.now() - desde[f]) / 1000) : 0; return s >= 5 ? "  ·  " + mmss(s) : "" }
    readonly property string haceClave: ahora.f + ahora.x
    onHaceClaveChanged: { lleva = 0; cuentaT.restart() }
    property int lleva: 0
    Timer { id: cuentaT; interval: 1000; repeat: true; running: ma.vivo && ma.haceClave !== ""; onTriggered: ma.lleva++ }
    property var curva: null                 // el video que se masteriza a la vista ({x, antes, ahora, pa, pb, a, b})
    property var _cola: []
    property int _ult: 0
    property var ga: []                      // sus barras (0-1): como salió y como quedó
    property var gb: []
    property real f: 0                       // la raya: 0 = como salió · 1 = como quedó
    property real nace: 0
    readonly property int nb: 120

    function seg(v, a, b) { return Math.max(0, Math.min(1, (v - a) / (b - a))) }
    function oc(v) { return 1 - Math.pow(1 - v, 3) }
    function mmss(s) { s = Math.max(0, Math.round(s)); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2) }
    function dec(v) { return Number(v).toFixed(1).replace(".", ",").replace("-", "−") }
    function alto(db) { return Math.max(0.012, Math.min(1, (db + 30) / 24)) }      // de -30 a -6 LUFS del momento
    function barras(vs, n) {
        var out = []
        for (var i = 0; i < n; i++) {
            var a = Math.floor(i * vs.length / n), b = Math.max(a + 1, Math.floor((i + 1) * vs.length / n)), s = 0
            for (var k = a; k < b; k++) s += vs[k]
            out.push(alto(s / (b - a)))
        }
        return out
    }
    function base(f) { return String(f).replace(/\.\w{3,4}$/, "") }
    function fotoDe(v) {
        var fs = (datos.fotos || {})[v.e] || [], n = fs.length
        for (var i = 0; i < n; i++) { var u = fs[(Math.floor(n * 0.3) + i) % n]; if (u) return u }
        if (v.cuadros && v.cuadros.length) return v.cuadros[0]
        // (23-dic; VISTO: el de dron, sin imagen hasta el final) mientras llega, la miniatura de siempre de una toma suya
        var L = (datos.lineas || {})[v.e], c = L ? L.clips : []
        for (i = 0; i < c.length; i++) { u = pagina ? pagina.fotoDe(c[i].n) : ""; if (u) return u }
        return ""
    }
    function peso(mb) { return mb >= 1000 ? (mb / 1024).toFixed(1).replace(".", ",") + " GB" : mb + " MB" }

    onDatosChanged: _mira()
    onTocaChanged: if (toca) { espera.restart(); Qt.callLater(_mira) } else { espera.stop(); muestra.stop(); curva = null }
    // la primera curva llega un instante antes que su paso, y el nombre del paso (en grande) tapa su primer segundo
    Timer { id: espera; interval: 1500; onTriggered: ma._mira() }
    function _mira() {
        if (m28) _desde()
        var ms = datos.master || [], i, ya = Date.now()
        if (!ms.length) { _ult = 0; _cola = []; muestra.stop(); curva = null; return }
        for (i = 0; i < ms.length; i++)
            if (ms[i].id > _ult) { _ult = ms[i].id; if (ms[i].b.length) _cola = _cola.concat([{ "c": ms[i], "t": ya }]).slice(-6) }
        if (!toca || !pagina) return
        if (!pagina.vivo) _cola = []
        if (m28 && _cola.length > 1) _cola = _cola.slice(-1)                 // el de ahora: los de antes ya están en su renglón
        if (m28 && curva && _cola.length && f >= 1) { muestra.stop(); return _sigue() }
        if (!curva && _cola.length && !espera.running) _sigue()
        for (i = videos.length - 1; i >= 0 && !curva; i--) { var u = fotoDe(videos[i]); if (u) { luz = u; break } }
    }
    function _sigue() {
        var ya = Date.now()
        _cola = _cola.filter(function (q) { return ya - q.t < 25000 })       // si la página no se veía, lo viejo no se repite
        if (!_cola.length) { curva = null; return }
        var c = _cola[0].c
        _cola = _cola.slice(1)
        ga = barras(c.a.length ? c.a : c.b, nb); gb = barras(c.b, nb)
        f = 0; nace = 0
        curva = c
        for (var i = 0; i < videos.length; i++) if (videos[i].f === c.f) luz = fotoDe(videos[i])
        muestra.restart()
    }
    SequentialAnimation {
        id: muestra
        NumberAnimation { target: ma; property: "nace"; from: 0; to: 1; duration: 620; easing.type: Easing.OutCubic }
        PauseAnimation { duration: 260 }
        NumberAnimation { target: ma; property: "f"; from: 0; to: 1; duration: 1900; easing.type: Easing.InOutSine }
        PauseAnimation { duration: ma.m28 ? 1300 : 2000 }
        ScriptAction { script: ma._sigue() }
    }

    component Dato: Text { color: ma.gris; font.family: ma.letra; font.pixelSize: 16 }
    function enMedidor(v) { return seg(v, -26, -6) }      // dónde cae ese volumen en el medidor de cada renglón (de −26 a −6 LUFS)

    // ================================================================ LOS VIDEOS, EN SU RENGLÓN
    Item {
        id: tabla
        anchors.fill: parent
        opacity: ma.curva ? 0 : 1
        visible: opacity > 0.01
        Behavior on opacity { enabled: ma.vivo; NumberAnimation { duration: 320; easing.type: Easing.InOutQuad } }
        EscenaTitulo { y: 32; width: 760; letra: ma.letra; vivo: ma.vivo; tam: 38
            texto: ma.videos.length === 1 ? "Tu video, a su volumen y revisado" : "Cada video, a su volumen y revisado" }
        // la meta de todos: el punto de cada video llega a esta raya desde donde sonaba
        Item {
            readonly property int con: { var k = 0, ms = ma.datos.master || []; for (var i = 0; i < ms.length; i++) if (!ms[i].b || !ms[i].b.length) k++; return k }
            x: 356 + 130 * ma.enMedidor(-14); y: 112; visible: tabla.junto && opacity > 0.01; opacity: con > 0 ? 1 : 0
            Behavior on opacity { enabled: ma.vivo; NumberAnimation { duration: 420 } }
            Rectangle { x: -0.75; y: 16; width: 1.5; height: tabla.n * tabla.alto - 12; color: "#3DFFFFFF" }
            Dato { x: -width / 2; y: -8; text: "−14"; font.pixelSize: 14; color: ma.claro }
        }
        // lo que se hace en este momento, y cuánto lleva
        Dato { x: 1150 - width; y: 54; font.pixelSize: 20; font.weight: Font.DemiBold; color: ma.oro; visible: ma.m28 && ma.ahora.f === "*"
            text: "Falta " + ma.ahora.x + (ma.lleva >= 5 ? "  ·  " + ma.mmss(ma.lleva) : "") }
        readonly property bool junto: ma.m28 && ma.videos.length > 4       // muchos: cada uno en una sola línea
        readonly property int n: Math.min(ma.m28 ? 9 : 5, ma.videos.length)
        readonly property real alto: Math.min(148, 440 / Math.max(1, n))
        readonly property bool conFotos: { for (var i = 0; i < n; i++) if (ma.fotoDe(ma.videos[i]) !== "") return true; return false }
        Repeater {
            model: tabla.n
            Item {
                id: reng
                required property int index
                readonly property var v: ma.videos[index] || ({})
                readonly property var p: (ma.datos.pruebas || {})[ma.base(v.f)] || ({})
                readonly property var m: {
                    var ms = ma.datos.master || []
                    for (var i = 0; i < ms.length; i++) if (ms[i].f === v.f) return ms[i]
                    return null
                }
                readonly property real h: tabla.alto - (tabla.junto ? 14 : 20)
                readonly property bool toca: ma.ajusta(v.f || "")
                property real entra: 0
                Component.onCompleted: if (ma.vivo) entraA.start(); else entra = 1
                SequentialAnimation { id: entraA; PauseAnimation { duration: 90 * reng.index }
                    NumberAnimation { target: reng; property: "entra"; to: 1; duration: 420; easing.type: Easing.OutCubic } }
                y: 122 + index * tabla.alto + 26 * (1 - entra); width: 1150; height: h; opacity: entra
                Rectangle { y: parent.h + (tabla.junto ? 6 : 9); width: 1150; height: 1; color: "#16FFFFFF"; visible: reng.index < tabla.n - 1 }
                ArmadoMini {
                    id: cuadro
                    readonly property real w: reng.v.vertical ? reng.h * 0.5625 : reng.h * 1.7778
                    x: tabla.junto ? (100 - w) / 2 : (228 - w) / 2; width: w; height: reng.h; radio: 10; pide: 480; url: ma.fotoDe(reng.v); visible: url !== ""
                    colorBorde: "#40FFFFFF"
                }
                Item {
                    x: !tabla.conFotos ? 0 : tabla.junto ? 118 : 256; width: 250; height: parent.h
                    Text { visible: tabla.junto; y: parent.height / 2 - 25; width: 250; elide: Text.ElideRight; text: reng.v.x || ""; color: ma.blanco; font.family: ma.letra; font.pixelSize: 20; font.weight: Font.Bold }
                    Dato { visible: tabla.junto; y: parent.height / 2 + 2; width: 250; elide: Text.ElideRight; font.pixelSize: 15; color: ma.claro
                        text: (reng.v.dur ? ma.mmss(reng.v.dur) : "") + (reng.v.mb ? (reng.v.dur ? "  ·  " : "") + ma.peso(reng.v.mb) : "") }
                    Text { visible: !tabla.junto; y: parent.height / 2 - 34; width: 250; elide: Text.ElideRight; text: reng.v.x || ""; color: ma.blanco; font.family: ma.letra; font.pixelSize: 26; font.weight: Font.Bold }
                    Dato { visible: !tabla.junto; y: parent.height / 2 + 4; width: 250; elide: Text.ElideRight; font.pixelSize: 17; color: ma.claro
                        text: (reng.v.dur ? ma.mmss(reng.v.dur) : "") + (reng.v.mb ? (reng.v.dur ? "  ·  " : "") + ma.peso(reng.v.mb) : "") }
                }
                // su volumen, ya puesto
                Item {
                    id: suyo
                    x: tabla.junto ? 356 : 520; width: 270; height: parent.h      // (con aire: «LUFS» tocaba la tilde de al lado)
                    readonly property var bs: reng.m && reng.m.b.length ? ma.barras(reng.m.b, 45) : []
                    property real crece: 0
                    readonly property bool listo: reng.m !== null && !(ma.curva && ma.curva.f === reng.v.f)
                    onListoChanged: if (listo && crece < 1) { if (ma.vivo) creceA.restart(); else crece = 1 }
                    Component.onCompleted: if (listo) { if (ma.vivo) creceA.restart(); else crece = 1 }
                    NumberAnimation { id: creceA; target: suyo; property: "crece"; from: 0; to: 1; duration: 900 }
                    visible: crece > 0
                    readonly property real hb: tabla.junto ? reng.h * 0.8 : Math.min(62, parent.h * 0.52)
                    Repeater {
                        model: suyo.bs.length
                        Rectangle {
                            required property int index
                            readonly property real k: ma.oc(ma.seg(suyo.crece, 0.6 * index / 45, 0.6 * index / 45 + 0.4))
                            x: index * (tabla.junto ? 3.4 : 6); width: tabla.junto ? 2.2 : 4; radius: 2; height: Math.max(2, suyo.hb * suyo.bs[index] * k)
                            y: (tabla.junto ? reng.h * 0.1 : reng.h / 2 - 34) + suyo.hb - height; color: ma.oro
                        }
                    }
                    // sin su curva (muchos videos): de dónde sonaba (hueco) a donde suena (oro), contra la meta de todos
                    Item {
                        visible: tabla.junto && !suyo.bs.length && reng.m !== null; width: 130; height: reng.h
                        readonly property real de: 130 * ma.enMedidor(reng.m ? reng.m.antes : -14)
                        readonly property real a: 130 * ma.enMedidor(reng.m ? reng.m.ahora : -14)
                        readonly property real va: de + (a - de) * ma.oc(suyo.crece)
                        Rectangle { y: reng.h / 2 - 1; width: 130; height: 2; radius: 1; color: "#1FFFFFFF" }
                        Rectangle { x: Math.min(parent.de, parent.va); y: reng.h / 2 - 1.5; width: Math.abs(parent.va - parent.de); height: 3; radius: 1.5; color: ma.oro; opacity: 0.75 }
                        Rectangle { x: parent.de - 4.5; y: reng.h / 2 - 4.5; width: 9; height: 9; radius: 4.5; color: "#0A1214"; border.width: 1.6; border.color: ma.gris }
                        Rectangle { x: parent.va - 6; y: reng.h / 2 - 6; width: 12; height: 12; radius: 6; color: ma.oro }
                    }
                    Row { x: tabla.junto ? (suyo.bs.length ? 168 : 150) : 0; y: tabla.junto ? reng.h / 2 - 11 : reng.h / 2 + 34; spacing: 8; opacity: ma.seg(suyo.crece, 0.5, 1)
                        Dato { text: reng.m ? ma.dec(reng.m.antes) : "" }
                        Dato { text: "→"; color: ma.oro }
                        Dato { text: reng.m ? ma.dec(reng.m.ahora) + " LUFS" : ""; color: ma.blanco; font.weight: Font.DemiBold } }
                }
                // lo que ya pasó, en una línea (con más de cuatro videos)
                Row {
                    x: 692; visible: tabla.junto; spacing: 15; anchors.verticalCenter: parent.verticalCenter
                    Paso { corto: true; aviso: !!reng.p.mal; cual: reng.p.mal ? String(reng.p.mal).replace(/ [\d.,]+ s en /, " en ") : reng.p.imagen ? "imagen" : "" }
                    Paso { corto: true; cual: reng.p.audio ? "sonido" : "" }
                    Paso { corto: true; cual: reng.p.nota ? "nota " + reng.p.nota : "" }
                    Paso { corto: true; aviso: !!reng.p.porMirar; cual: reng.p.porMirar ? reng.p.porMirar.length + " por mirar" : reng.p.ia ? "IA" : "" }
                    Dato { visible: reng.toca; y: 1; color: ma.oro; font.pixelSize: 17; font.weight: Font.DemiBold; text: "ajusta su volumen" + ma.llevaDe(reng.v.f) }
                }
                // lo que ya pasó
                Column {
                    visible: !tabla.junto
                    x: 836; anchors.verticalCenter: parent.verticalCenter; spacing: Math.min(7, (reng.h - 88) / 3)
                    Paso { aviso: !!reng.p.mal; cual: reng.p.mal ? String(reng.p.mal).replace(/(\d)\.(\d)/g, "$1,$2") : reng.p.imagen ? "sin cuadros negros" : "" }
                    Paso { cual: reng.p.audio ? "sonido sin clics" : "" }
                    Paso { cual: reng.p.nota ? reng.p.nota + " de 100 en " + reng.p.vistos + " cuadros" : "" }
                    Paso { aviso: !!reng.p.porMirar; cual: reng.p.porMirar ? reng.p.porMirar.length + (reng.p.porMirar.length === 1 ? " plano por mirar" : " planos por mirar") : reng.p.ia ? "la IA: " + reng.p.ia : "" }
                    Dato { visible: reng.toca; color: ma.oro; font.pixelSize: 17; font.weight: Font.DemiBold; text: "ajusta su volumen" + ma.llevaDe(reng.v.f) }
                }
            }
        }
    }
    component Paso: Item {
        id: ps
        property string cual: ""
        property bool corto: false             // con su ancho justo, en fila
        property bool aviso: false             // no es un visto bueno: pide mirarse
        property real f: 0
        width: corto ? Math.min(230, texto.implicitWidth + 26) : 314; height: visible ? 22 : 0; visible: cual !== ""
        function _f() { if (cual === "") { pasoA.stop(); f = 0 } else if (f < 1) { if (ma.vivo) pasoA.restart(); else f = 1 } }
        onCualChanged: _f()
        Component.onCompleted: _f()
        NumberAnimation { id: pasoA; target: ps; property: "f"; from: 0; to: 1; duration: 520; easing.type: Easing.OutCubic }
        ArmadoTilde { y: 3; f: ps.f; tono: ma.oro; visible: !ps.aviso }
        Rectangle { x: 3; y: 7; width: 10; height: 10; radius: 5; color: ma.ambar; visible: ps.aviso; scale: ps.f }
        Dato { id: texto; x: (ps.corto ? 24 : 28) + 10 * (1 - ps.f); width: ps.corto ? Math.min(206, implicitWidth) : 286; elide: Text.ElideRight; opacity: ps.f; text: ps.cual; font.pixelSize: 17; color: ma.blanco }
    }

    // ================================================================ LA CURVA DE VOLUMEN
    Item {
        anchors.fill: parent
        opacity: ma.curva ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { enabled: ma.vivo; NumberAnimation { duration: 320; easing.type: Easing.InOutQuad } }
        // lo último que se enseñó sigue ahí mientras se apaga
        property var c: ({})
        id: grande
        Connections { target: ma; function onCurvaChanged() { if (ma.curva) grande.c = ma.curva } }
        EscenaTitulo { y: 34; width: 700; letra: ma.letra; vivo: ma.vivo; tam: 46; texto: grande.c.x || ""; detalle: "el sonido, a su volumen" }
        Dato { y: 104; font.pixelSize: 19; color: ma.claro; opacity: ma.seg(ma.f, 0.7, 1)
            readonly property real d: (grande.c.ahora || 0) - (grande.c.antes || 0)
            text: Math.abs(d) < 0.15 ? "ya sonaba en su punto" : (d > 0 ? "sonaba bajito: subió " : "sonaba muy fuerte: bajó ") + ma.dec(Math.abs(d)) + " dB" }
        Text {
            id: numero
            x: 1150 - width - 92; y: 10; color: ma.f >= 1 ? ma.oro : ma.blanco; font.family: ma.letra; font.pixelSize: 96; font.weight: Font.Bold; font.features: ({ "tnum": 1 })
            text: typeof grande.c.ahora !== "number" ? "" : ma.dec(grande.c.antes + (grande.c.ahora - grande.c.antes) * ma.f)
        }
        Dato { x: 1150 - 80; y: 84; text: "LUFS"; font.pixelSize: 24; font.weight: Font.DemiBold; color: ma.claro }

        Item {
            id: caja
            y: 160; width: 1150; height: 330
            readonly property real ancho: 1150 / ma.nb
            Repeater {
                model: ma.nb
                Rectangle {
                    required property int index
                    readonly property real k: ma.oc(ma.seg(ma.f * 1.08, index / ma.nb, index / ma.nb + 0.08))
                    readonly property real n: ma.oc(ma.seg(ma.nace, 0.5 * index / ma.nb, 0.5 * index / ma.nb + 0.5))
                    readonly property real v: ((ma.ga[index] || 0) * (1 - k) + (ma.gb[index] || 0) * k) * n
                    x: index * caja.ancho + 1.5; width: caja.ancho - 3; radius: 3; height: Math.max(3, 330 * v); y: 330 - height
                    color: k > 0.5 ? ma.oro : ma.plomo; opacity: k > 0.5 ? 1 : 0.7
                }
            }
            // hasta dónde llegaba antes: una rayita en cada una
            Repeater {
                model: ma.nb
                Rectangle {
                    required property int index
                    x: index * caja.ancho + 1.5; width: caja.ancho - 3; height: 3; radius: 1.5; y: 330 - Math.max(3, 330 * (ma.ga[index] || 0)); color: ma.blanco
                    opacity: ma.f > index / ma.nb ? 0.5 : 0
                }
            }
            // a donde tiene que llegar
            Rectangle { y: 330 * (1 - ma.alto(-14)) - 1; width: 1150 * ma.nace; height: 2; color: ma.blanco; opacity: 0.85 }
            Rectangle {
                x: 0; y: 330 * (1 - ma.alto(-14)) - 36; width: metaT.implicitWidth + 22; height: 28; radius: 9; color: "#CC080B0C"; opacity: ma.nace
                Text { id: metaT; anchors.centerIn: parent; text: "la meta: −14 LUFS"; color: ma.blanco; font.family: ma.letra; font.pixelSize: 15; font.weight: Font.DemiBold }
            }
            Rectangle { x: 1150 * ma.f - 1; y: -12; width: 2; height: 354; color: ma.blanco; visible: ma.f > 0 && ma.f < 1 }
        }
        Dato { y: 504; text: "0:00" }
        Dato { x: 1150 - width; y: 504; text: { var v = ma.videos.filter(function (q) { return q.f === grande.c.f })[0]; return v && v.dur ? ma.mmss(v.dur) : "" } }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter; y: 528; spacing: 30
            Row { spacing: 9; Rectangle { y: 6; width: 11; height: 11; radius: 5.5; color: ma.plomo } Dato { text: "como salió" } }
            Row { spacing: 9; Rectangle { y: 6; width: 11; height: 11; radius: 5.5; color: ma.oro } Dato { text: "como quedó"; color: ma.blanco } }
            Dato { visible: grande.c.pb !== undefined && ma.f > 0.7 && grande.c.pb !== null; opacity: ma.seg(ma.f, 0.7, 1); color: ma.blanco
                text: "pico: de " + (grande.c.pa > 0 ? "+" : "") + ma.dec(grande.c.pa || 0) + " a " + ma.dec(grande.c.pb || 0) + " dB" + (grande.c.pa > 0 && grande.c.pb < 0 ? ", ya no satura" : "") }
        }
    }
}
