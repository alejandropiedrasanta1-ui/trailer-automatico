// (22-dic, mejora 2624) REVISAR: cada video, en su tira de planos. Cada plano es un cuadro; cuando DaVinci lo enseña (o da por buena la
// línea entera) se enciende. (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») Sin títulos ni sellos: la luz
// corre por cada tira y al acabar se traza su palomita; con todas, una grande. Lo que queda por mirar sí se dice, corto: cuántos y dónde, con
// la foto de cada uno, el dibujo de su motivo y su minuto.
// De `datosArmado`: revisar {videos, bien}, vistos {etiqueta: {plano: [bien, imagen]}}, lineas y fotos.
// Fluidez: las tiras se crean de fila en fila (una por cuadro de pantalla); al encenderse solo cambia su opacidad.
import QtQuick

Item {
    id: rv
    property var pagina: null
    property bool toca: false
    opacity: toca && ocupa ? 1 : 0
    visible: opacity > 0.01
    Behavior on opacity { enabled: !!rv.pagina && rv.pagina.vivo; NumberAnimation { duration: 380; easing.type: Easing.InOutQuad } }
    readonly property bool vivo: !!pagina && pagina.vivo && toca
    readonly property string letra: pagina ? pagina.familia : "Segoe UI"
    readonly property real nit: pagina && pagina.nitidoL ? pagina.nitidoL : 1
    readonly property var datos: pagina && pagina.datosArmado ? pagina.datosArmado : ({})
    readonly property var r: datos.revisar ? datos.revisar : ({})
    readonly property color oro: "#E2B04F"
    readonly property color blanco: "#F4F5F5"
    readonly property color rojo: "#E5534B"
    readonly property color ambar: "#F2A541"
    // (23-dic, mejoras 2819 y 2827; VISTO en la boda 62: 10 planos malos y encima un sello dorado, sin decir cuáles) lo que queda por mirar,
    // plano a plano, con su imagen, su minuto y su porqué
    readonly property var porMirar: {
        var out = [], vs = r.videos ? r.videos : []
        for (var i = 0; i < vs.length; i++) for (var k = 0; k < (vs[i].avisos || []).length; k++) out.push({ "e": vs[i].e, "v": vs[i].x, "a": vs[i].avisos[k] })
        return out
    }
    readonly property bool conAvisos: porMirar.length > 0 && bien !== "" && bien !== "todo bien"
    property real cartaF: 0
    onConAvisosChanged: { if (conAvisos) { if (vivo) cartaA.restart(); else cartaF = 1 } else { cartaA.stop(); cartaF = 0 } }
    NumberAnimation { id: cartaA; target: rv; property: "cartaF"; from: 0; to: 1; duration: 1100 }
    function fotoDe(q) {
        var v = ((datos.vistos || {})[q.e] || {})[q.a.k]
        return v && v[1] ? v[1] : ((datos.fotos || {})[q.e] || [])[q.a.k] || ""
    }

    property var videos: []                    // los de esta revisión (cuatro como mucho a la vista) con su línea leída
    readonly property bool ocupa: videos.length > 0
    readonly property bool ocupado: false
    property string luz: ""
    property int filas: 0                      // cuántas filas de cuadros ya existen
    property string _clave: ""
    readonly property string bien: r.bien ? String(r.bien) : ""
    // con todo en su sitio, la palomita grande (un momento después de la última tira)
    property bool cierra: false
    readonly property bool todoBien: ocupa && bien === "todo bien" && porMirar.length === 0 && !(r.videos || []).some(function (v) { return v.malos > 0 || v.s === "sin" })
    onTodoBienChanged: { if (!todoBien) { pausaC.stop(); cierra = false } else if (vivo) pausaC.restart(); else cierra = true }
    Timer { id: pausaC; interval: 1000; onTriggered: rv.cierra = true }
    property real cierraF: cierra ? 1 : 0
    Behavior on cierraF { enabled: rv.vivo; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }

    function seg(v, a, b) { return Math.max(0, Math.min(1, (v - a) / (b - a))) }
    function oc(v) { return 1 - Math.pow(1 - v, 3) }
    function mmss(s) { s = Math.max(0, Math.floor(s)); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2) }

    onDatosChanged: _mira()
    onTocaChanged: if (toca) Qt.callLater(_mira); else nace.stop()           // («vivo» se entera después que «toca»)
    function _mira() {
        var R = datos.revisar || {}, vs = R.videos || [], L = datos.lineas || {}, i
        if (!vs.length) { if (videos.length) { videos = []; _clave = ""; filas = 0 } return }
        if (!toca) return
        var con = []
        for (i = 0; i < vs.length; i++) if (L[vs[i].e] && L[vs[i].e].clips && L[vs[i].e].clips.length) con.push(vs[i])
        // cuál se mira ahora: con más de cuatro videos, la ventana lo sigue
        var va = 0
        for (i = 0; i < con.length; i++) if (con[i].s === "mira") va = i; else if (con[i].s === "bien" && i === con.length - 1) va = i
        var desde = Math.max(0, Math.min(con.length - 4, va - 1)), aLaVista = con.slice(desde, desde + 4)
        var clave = aLaVista.map(function (v) { return v.e }).join("|")
        if (clave !== _clave) { _clave = clave; filas = 0; videos = aLaVista; if (vivo) nace.restart(); else filas = 99 }
        else videos = aLaVista
        if (aLaVista.length && datos.fotos) {
            var m = con[va], f = datos.fotos[m.e] || []
            for (i = 0; i < f.length; i++) if (f[Math.floor(f.length / 2 + i) % f.length]) { luz = f[Math.floor(f.length / 2 + i) % f.length]; break }
        }
    }
    Timer { id: nace; interval: 24; repeat: true; triggeredOnStart: true; onTriggered: { rv.filas++; if (rv.filas > 40) stop() } }

    // ================================================================ LAS TIRAS
    Item {
        id: hojas
        y: 14; width: 1150; height: 622
        opacity: Math.max(0, 1 - 0.72 * rv.cierraF - rv.seg(rv.cartaF, 0, 0.24))      // (se van y luego entra lo que queda por mirar)
        readonly property int n: Math.max(1, rv.videos.length)
        readonly property real cada: Math.min(250, (height - 26 * (n - 1)) / n)
        readonly property real y0: (height - n * cada - 26 * (n - 1)) / 2
        Repeater {
            model: rv.videos.length
            Item {
                id: hoja
                required property int index
                readonly property var v: rv.videos[index] || ({})
                readonly property var l: (rv.datos.lineas || {})[v.e] || null
                readonly property var fotos: (rv.datos.fotos || {})[v.e] || []
                readonly property int planos: l ? l.clips.length : 0
                readonly property var orden: {                 // en el orden del video (la intro va en otra pista)
                    var o = []
                    for (var i = 0; i < planos; i++) o.push(i)
                    return o.sort(function (a, b) { return l.clips[a].a - l.clips[b].a || a - b })
                }
                readonly property real alAncho: l && l.vertical ? 0.5625 : 1.7778
                readonly property var visto: (rv.datos.vistos || {})[v.e] || ({})      // los planos que DaVinci ya enseñó
                readonly property real anG: 1030
                // cuántas filas y columnas: la tira va llena de lado a lado y con unos veinte cuadros, que se vean (de un video largo, los
                // repartidos; los que hay que mirar entran siempre). Con menos planos que eso, todos los suyos, más anchos
                readonly property var forma: {
                    var mejor = [1, Math.max(1, planos)], d = 1e9
                    for (var f_ = 1; f_ <= 5; f_++) {
                        var h_ = (hojas.cada - 6 * (f_ - 1)) / f_, c_ = Math.max(1, Math.round((anG + 6) / (h_ * alAncho + 6)))
                        if (f_ * c_ > planos) { if (f_ === 1) return [1, Math.max(1, planos)]; break }
                        if (Math.abs(f_ * c_ - 22) < d) { d = Math.abs(f_ * c_ - 22); mejor = [f_, c_] }
                    }
                    return mejor
                }
                readonly property int filasG: forma[0]
                readonly property int cols: forma[1]
                readonly property int cuadros: Math.min(planos, filasG * cols)
                // el lugar de cada plano por mirar: aunque la tira no los enseñe todos (un video largo), esos sí van
                readonly property var malos: { var o = {}, a = v.avisos || []; for (var i = 0; i < a.length; i++) if (a[i].k >= 0) o[a[i].k] = String(a[i].x || "por mirar"); return o }
                readonly property var enHoja: {
                    var o = [], i, c, usado = {}
                    for (i = 0; i < cuadros; i++) o.push(orden[cuadros < planos ? Math.floor((i + 0.5) * planos / cuadros) : i])
                    if (cuadros < planos) for (i = 0; i < planos; i++) if (malos[orden[i]] && o.indexOf(orden[i]) < 0) {
                        c = Math.min(cuadros - 1, Math.floor(i * cuadros / planos))
                        while (c < cuadros - 1 && (malos[o[c]] || usado[c])) c++
                        o[c] = orden[i]; usado[c] = true
                    }
                    return o
                }
                readonly property real aw: (anG - 6 * (cols - 1)) / cols
                readonly property real ah: Math.min(aw / alAncho * 1.15, (hojas.cada - 6 * (filasG - 1)) / filasG)
                readonly property bool esBien: v.s === "bien"
                readonly property int nMalos: v.malos || 0       // (los que DaVinci no enseñó bien: marcados en la línea)
                property real f: 0                       // se da por buena: sus planos se encienden en cascada
                onEsBienChanged: _f()
                Component.onCompleted: _f()
                function _f() { _mueve(); if (esBien && rv.vivo) { if (f < 1) fA.restart() } else { fA.stop(); f = esBien ? 1 : 0 } }
                NumberAnimation { id: fA; target: hoja; property: "f"; to: 1; duration: 850 }
                // quieta: nada cambia en ella y se dibuja como UNA imagen (sus miniaturas, una a una en cada cuadro, eran
                // 6 puntos de procesador entre las tres hojas); al moverse o al llegar un cuadro comprobado, vuelven ellas
                property bool quieta: false
                readonly property int nVistos: Object.keys(visto).length
                onNVistosChanged: _mueve()
                onFotosChanged: _mueve()
                readonly property bool naciendo: nace.running
                onNaciendoChanged: _mueve()
                function _mueve() { quieta = false; if (rv.vivo) aquieta.restart(); else aquieta.stop() }
                Timer { id: aquieta; interval: 450; running: rv.vivo; onTriggered: if (fA.running || nace.running) restart(); else { lamina.cuadra(); hoja.quieta = true } }
                readonly property real nitH: rv.nit
                onNitHChanged: _mueve()                  // (cambió el tamaño de la ventana)
                y: hojas.y0 + index * (hojas.cada + 26); width: 1150; height: hojas.cada

                Item {
                    id: sitio
                    width: hoja.cols * (hoja.aw + 6) - 6; height: hoja.filasG * (hoja.ah + 6) - 6; y: (hoja.height - height) / 2
                }
                // la tira como imagen única, IDÉNTICA a sus miniaturas: un envoltorio en la esquina de un píxel y sin escala (Qt
                // redondea una capa según su sitio en su padre y, con escala, la estira hasta 1 px) y dentro la escala de vuelta
                Item {
                    id: lamina
                    readonly property real escala: Screen.devicePixelRatio
                    readonly property real ke: rv.nit / escala
                    property real dx: 0                  // el trozo de píxel que hay hasta su sitio
                    property real dy: 0
                    property int nx: 1                   // su tamaño, en píxeles de la pantalla
                    property int ny: 1
                    function cuadra() {
                        var p = sitio.mapToItem(null, 0, 0), px = p.x * escala, py = p.y * escala
                        dx = (px - Math.floor(px)) / rv.nit; dy = (py - Math.floor(py)) / rv.nit
                        nx = Math.ceil((sitio.width + dx) * rv.nit); ny = Math.ceil((sitio.height + dy) * rv.nit)
                    }
                    x: sitio.x - dx; y: sitio.y - dy; scale: 1 / ke; transformOrigin: Item.TopLeft
                    Item {
                        width: lamina.nx / lamina.escala; height: lamina.ny / lamina.escala
                        layer.enabled: hoja.quieta; layer.smooth: true; layer.textureSize: Qt.size(lamina.nx, lamina.ny)
                        Item {
                            x: lamina.dx * lamina.ke; y: lamina.dy * lamina.ke; scale: lamina.ke; transformOrigin: Item.TopLeft
                            Repeater {
                                model: hoja.filasG
                                Loader {                          // una fila
                                    id: fila
                                    required property int index
                                    y: index * (hoja.ah + 6)
                                    active: index * hojas.n + hoja.index < rv.filas
                                    sourceComponent: Component {
                                        Item {
                                            Repeater {
                                                model: Math.max(0, Math.min(hoja.cols, hoja.cuadros - fila.index * hoja.cols))
                                                ArmadoMini {
                                                    id: cu
                                                    required property int index
                                                    readonly property int cual: fila.index * hoja.cols + index
                                                    readonly property int plano: hoja.enHoja[cual]
                                                    readonly property bool mira: hoja.malos[plano] !== undefined
                                                    readonly property var vio: hoja.visto[plano]
                                                    readonly property real k: hoja.f >= 1 ? 1 : rv.oc(rv.seg(hoja.f, 0.62 * cual / Math.max(1, hoja.cuadros), 0.62 * cual / Math.max(1, hoja.cuadros) + 0.38))
                                                    // (en rojo mientras tanto; si su video acabó bien, ya se arregló: 24-dic, VISTO un cuadro rojo al lado de su palomita)
                                                    readonly property bool mal: vio !== undefined && !vio[0] && !(hoja.esBien && hoja.nMalos === 0 && k >= 1)
                                                    x: index * (hoja.aw + 6); width: hoja.aw; height: hoja.ah; radio: Math.min(9, hoja.ah * 0.13)
                                                    pide: hoja.aw > 150 ? 420 : 240; entera: hoja.aw > 2 * hoja.ah ? 0 : 1
                                                    url: vio !== undefined && vio[1] ? vio[1] : hoja.fotos[plano] || ""
                                                    opacity: asomaV * (0.30 + 0.70 * enciende)
                                                    Component.onCompleted: { if (rv.vivo) asoma.start(); else asomaV = 1 }
                                                    property real asomaV: 0
                                                    NumberAnimation { id: asoma; target: cu; property: "asomaV"; to: 1; duration: 320; easing.type: Easing.OutCubic }
                                                    readonly property real enciende: Math.max(k, vio !== undefined ? 1 : hoja.v.s === "mira" ? 0.24 : 0)
                                                    scale: 1 + 0.12 * Math.sin(Math.PI * k)
                                                    borde: mira ? 3 : mal ? 2.5 : 1 + 1.6 * Math.sin(Math.PI * k)
                                                    colorBorde: mira ? rv.ambar : mal ? rv.rojo : k > 0 && k < 1 ? rv.oro : "#26FFFFFF"
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
                // el que no se pudo mirar no pasa por bueno: eso sí se dice
                Rectangle { visible: hoja.v.s === "sin"; x: sitio.x + (sitio.width - width) / 2; y: (hoja.height - height) / 2; width: noSe.implicitWidth + 44; height: 48; radius: 24; color: "#F0140F08"; border.width: 1.5; border.color: rv.ambar
                    Text { id: noSe; anchors.centerIn: parent; text: qsTr("No se pudo revisar"); color: rv.blanco; font.family: rv.letra; font.pixelSize: 22; font.weight: Font.DemiBold } }
                // cómo va: la palomita se traza cuando la luz llega al final. Lo que no quedó bien, en ámbar
                Item {
                    x: 1066; y: (parent.height - height) / 2; width: Math.min(76, hojas.cada); height: width
                    readonly property bool ambar_: hoja.esBien && hoja.nMalos > 0 || hoja.v.s === "sin"
                    Aro { anchors.fill: parent; vivo: rv.vivo; visible: !parent.ambar_
                        estado: hoja.esBien && hoja.f > 0.85 ? "listo" : hoja.v.s === "mira" || hoja.esBien ? "va" : "espera"
                        f: !hoja.esBien && hoja.nVistos > 0 && hoja.planos > 0 ? Math.min(1, hoja.nVistos / hoja.planos) : -1 }
                    Rectangle { anchors.fill: parent; radius: width / 2; color: "#33F2A541"; border.width: width * 0.095; border.color: rv.ambar; visible: parent.ambar_
                        Image { anchors.centerIn: parent; width: Math.round(parent.width * 0.5); height: width; source: parent.visible ? "image://icono/" + (hoja.v.s === "sin" ? "atencion" : "bandera") + "/F2A541/" + width : ""; sourceSize: Qt.size(width * 2, height * 2); smooth: true } }
                    Pista { texto: (hoja.v.x || "") + ": " + (hoja.v.s === "sin" ? "no se pudo revisar" : !hoja.esBien ? (hoja.v.s === "mira" ? "DaVinci lo enseña plano a plano" : "espera su turno")
                        : hoja.nMalos ? hoja.nMalos + (hoja.nMalos === 1 ? " plano por mirar" : " planos por mirar") : hoja.planos + " planos bien") + ((hoja.v.huecos || 0) > 0 ? " · " + hoja.v.huecos + (hoja.v.huecos === 1 ? " hueco sin imagen, tapado" : " huecos sin imagen, tapados") : "") }
                }
            }
        }
    }

    // ================================================================ LO QUE QUEDA POR MIRAR (2827)
    Item {
        id: carta
        readonly property int n: Math.min(4, rv.porMirar.length)
        readonly property real f: rv.oc(rv.seg(rv.cartaF, 0.2, 0.62))
        // del que más tiene, los primeros; y al menos uno de cada video que tenga alguno
        readonly property var suyos: {
            var q = rv.porMirar, o = [], visto = {}, i
            for (i = 0; i < q.length && o.length < 4; i++) if (!visto[q[i].e]) { visto[q[i].e] = true; o.push(i) }
            for (i = 0; i < q.length && o.length < 4; i++) if (o.indexOf(i) < 0) o.push(i)
            return o.sort(function (a, b) { return a - b }).map(function (k) { return q[k] })
        }
        readonly property int cols: n <= 3 ? Math.max(1, n) : 2
        readonly property real an: n === 1 ? 700 : n === 3 ? 368 : 430
        anchors.fill: parent; opacity: f; visible: f > 0.01
        // cuántos, y qué se hace con ellos: lo único que se dice con palabras
        Row {
            anchors.horizontalCenter: parent.horizontalCenter; y: 8 + 24 * (1 - carta.f); spacing: 18
            Image { width: 52; height: 52; anchors.verticalCenter: parent.verticalCenter; source: "image://icono/bandera/B98CFF/52"; sourceSize: Qt.size(104, 104); smooth: true }
            Text { text: rv.porMirar.length; color: rv.ambar; font.family: rv.letra; font.pixelSize: 76; font.weight: Font.Bold; font.features: ({ "tnum": 1 }) }
            Text { anchors.verticalCenter: parent.verticalCenter; color: rv.blanco; font.family: rv.letra; font.pixelSize: 32; font.weight: Font.DemiBold; text: qsTr("por mirar en DaVinci") }
        }
        Repeater {
            model: carta.n
            Item {
                id: uno
                required property int index
                readonly property var q: carta.suyos[index] || ({ "a": { "s": 0, "x": "", "k": -1 }, "v": "", "e": "" })
                readonly property real v: rv.oc(rv.seg(rv.cartaF, 0.30 + 0.09 * index, 0.62 + 0.09 * index))
                readonly property int fila_: Math.floor(index / carta.cols)
                readonly property int enFila: Math.min(carta.cols, carta.n - fila_ * carta.cols)
                x: 575 - (enFila * carta.an + (enFila - 1) * 26) / 2 + (index % carta.cols) * (carta.an + 26)
                y: (carta.n > 3 ? 126 + fila_ * (carta.an * 0.5625 + 26) : 140 + (carta.n === 3 ? 90 : 0)) + 30 * (1 - v); width: carta.an; height: carta.an * 0.5625; opacity: v
                ArmadoMini { anchors.fill: parent; radio: 15; pide: 640; entera: 1; url: rv.fotoDe(uno.q); borde: 3; colorBorde: rv.ambar }
                ArmadoSello { x: parent.width - width - 12; y: 12; tam: 42; chapa: true; tono: rv.ambar; f: rv.seg(rv.cartaF, 0.55 + 0.09 * uno.index, 0.7 + 0.09 * uno.index); motivo: String(uno.q.a.x || ""); letra: rv.letra }
                Rectangle { x: 12; y: parent.height - 46; width: hora.implicitWidth + 24; height: 34; radius: 10; color: "#D9080B0C"
                    Text { id: hora; anchors.centerIn: parent; text: rv.mmss(uno.q.a.s); color: rv.blanco; font.family: rv.letra; font.pixelSize: 21; font.weight: Font.Bold; font.features: ({ "tnum": 1 }) }
                    Pista { texto: uno.q.v } }
            }
        }
    }

    // ================================================================ TODO EN SU SITIO
    Aro {
        x: 575 - width / 2; y: 325 - height / 2; width: 230; height: 230; grosor: 15; vivo: rv.vivo
        estado: rv.cierra ? "listo" : "espera"; opacity: rv.cierraF; visible: opacity > 0.01
        Pista { texto: "Todo en su sitio" }
    }
}
