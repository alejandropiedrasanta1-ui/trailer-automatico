// (22-dic, mejora 2624) REVISAR: la hoja de contactos de cada video. Cada plano es un cuadro; cuando DaVinci lo enseña (o da
// por buena la línea entera) se enciende, los huecos que se taparon se dicen con su número y, si todo quedó en orden, cae el
// sello. De `datosArmado`: revisar {videos, seg, bien}, vistos {etiqueta: {plano: [bien, imagen]}}, lineas y fotos.
// Fluidez: las hojas se crean de fila en fila (una por cuadro de pantalla); al encenderse solo cambia su opacidad.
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
    readonly property color gris: "#A4AEB2"
    readonly property color claro: "#C9D2D5"
    readonly property color rojo: "#E0523F"
    readonly property color ambar: "#F2A541"
    // (23-dic, mejora 2827; VISTO en la boda 62: 10 planos malos y encima un sello dorado, «11 AVISOS», sin decir cuáles) lo que
    // queda por mirar, plano a plano, con su imagen, su minuto y su porqué
    readonly property bool m27: !!datos.con && datos.con.m2827 === true
    readonly property var porMirar: {
        var out = [], vs = m27 && r.videos ? r.videos : []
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
    property int _filasMax: 0
    property string _clave: ""
    property int listos: 0                     // planos con su imagen comprobada
    property int total: 0
    readonly property string bien: r.bien ? String(r.bien) : ""
    property bool _sellado: false

    function seg(v, a, b) { return Math.max(0, Math.min(1, (v - a) / (b - a))) }
    function oc(v) { return 1 - Math.pow(1 - v, 3) }
    function mmss(s) { s = Math.max(0, Math.floor(s)); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2) }

    onDatosChanged: _mira()
    onTocaChanged: if (toca) Qt.callLater(_mira); else nace.stop()           // («vivo» se entera después que «toca»)
    function _mira() {
        var R = datos.revisar || {}, vs = R.videos || [], L = datos.lineas || {}, i, n = 0, tot = 0, bien = R.bien ? String(R.bien) : ""
        if (!vs.length) { if (videos.length) { videos = []; _clave = ""; filas = 0; listos = 0; _sellado = false; sello.quitar() } return }
        if (!toca) return
        var con = []
        for (i = 0; i < vs.length; i++) if (L[vs[i].e] && L[vs[i].e].clips && L[vs[i].e].clips.length) con.push(vs[i])
        // cuál se mira ahora: con más de cuatro videos, la ventana lo sigue
        var va = 0
        for (i = 0; i < con.length; i++) if (con[i].s === "mira") va = i; else if (con[i].s === "bien" && i === con.length - 1) va = i
        var desde = Math.max(0, Math.min(con.length - 4, va - 1)), aLaVista = con.slice(desde, desde + 4)
        for (i = 0; i < con.length; i++) {
            var l = L[con[i].e]
            tot += l.clips.length
            n += con[i].s === "bien" ? l.clips.length : Object.keys((datos.vistos || {})[con[i].e] || {}).length
        }
        total = tot; listos = n
        var clave = aLaVista.map(function (v) { return v.e }).join("|")
        if (clave !== _clave) { _clave = clave; filas = 0; _filasMax = 0; videos = aLaVista; if (vivo) nace.restart(); else filas = 99 }
        else videos = aLaVista
        if (aLaVista.length && datos.fotos) {
            var m = con[va], f = datos.fotos[m.e] || []
            for (i = 0; i < f.length; i++) if (f[Math.floor(f.length / 2 + i) % f.length]) { luz = f[Math.floor(f.length / 2 + i) % f.length]; break }
        }
        if (m27 && vs.some(function (v) { return (v.avisos || []).length > 0 || v.malos > 0 || v.s === "sin" })) { if (_sellado) { _sellado = false; pausaSello.stop(); sello.quitar() } return }
        if (bien !== "" && !_sellado) { _sellado = true; if (vivo) pausaSello.restart(); else sello.poner() }
        else if (bien === "" && _sellado) { _sellado = false; pausaSello.stop(); sello.quitar() }
    }
    Timer { id: nace; interval: 24; repeat: true; triggeredOnStart: true; onTriggered: { rv.filas++; if (rv.filas > 40) stop() } }
    Timer { id: pausaSello; interval: 900; onTriggered: sello.poner() }

    component Dato: Text { color: rv.gris; font.family: rv.letra; font.pixelSize: 16 }

    // ================================================================ LA CABECERA
    // (23-dic) «todo en su sitio», solo cuando ya se sabe: lo decía con diez planos en ámbar debajo
    EscenaTitulo { y: 32; width: 860; letra: rv.letra; vivo: rv.vivo
        texto: rv.conAvisos ? "Todo revisado: esto queda por mirar" : rv.m27 && rv.bien !== "todo bien" ? "Antes de renderizar, plano a plano" : "Antes de renderizar, todo en su sitio" }
    Row {
        x: 1150 - width; y: 34; spacing: 10
        ArmadoNumero { id: cuantos; valor: rv.listos; vivo: rv.vivo; dura: 700; font.family: rv.letra; font.pixelSize: 58; font.weight: Font.Bold; color: rv.listos >= rv.total && rv.total > 0 ? rv.oro : rv.blanco }
        Dato { y: 38; text: "de " + rv.total + " planos"; font.pixelSize: 18; color: rv.claro }
    }

    // ================================================================ LAS HOJAS
    Item {
        id: hojas
        y: 124; width: 1150; height: 452
        opacity: Math.max(0, 1 - (rv.bien !== "" && rv.bien !== "todo bien" ? 0.12 : 0.62) * sello.f - 0.80 * rv.oc(rv.seg(rv.cartaF, 0, 0.35)))
        readonly property int n: Math.max(1, rv.videos.length)
        readonly property real cada: (1150 - 34 * (n - 1)) / n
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
                readonly property int cuadros: Math.min(planos, 60)             // un video largo: sesenta, repartidos
                readonly property real alAncho: l && l.vertical ? 0.5625 : 1.7778
                readonly property var visto: (rv.datos.vistos || {})[v.e] || ({})      // los planos que DaVinci ya enseñó
                // las columnas que hacen los cuadros más grandes en su hueco
                readonly property int cols: {
                    var mejor = 1, w = 0
                    for (var c = 1; c <= 20; c++) {
                        var a = Math.min((width - 6 * (c - 1)) / c, ((altoG + 6) / Math.ceil(Math.max(1, cuadros) / c) - 6) * alAncho)
                        if (a > w) { w = a; mejor = c }
                    }
                    return mejor
                }
                readonly property real altoG: rv.m27 ? 340 : 356
                // el lugar de cada plano por mirar: aunque la hoja no los enseñe todos (un video largo), esos sí van
                readonly property var malos: { var o = {}, a = v.avisos || []; if (rv.m27) for (var i = 0; i < a.length; i++) if (a[i].k >= 0) o[a[i].k] = true; return o }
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
                readonly property real aw: Math.min((width - 6 * (cols - 1)) / cols, ((altoG + 6) / Math.max(1, Math.ceil(cuadros / cols)) - 6) * alAncho)
                readonly property real ah: aw / alAncho
                readonly property bool esBien: v.s === "bien"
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
                readonly property bool naciendo: nace.running
                onNaciendoChanged: _mueve()
                function _mueve() { quieta = false; if (rv.vivo) aquieta.restart(); else aquieta.stop() }
                Timer { id: aquieta; interval: 450; running: rv.vivo; onTriggered: if (fA.running || nace.running) restart(); else { capa.cuadra(); hoja.quieta = true } }
                readonly property real nitH: rv.nit
                onNitHChanged: _mueve()                  // (cambió el tamaño de la ventana)
                x: index * (hojas.cada + 34); width: hojas.cada; height: parent.height

                Text { id: nombre; text: hoja.v.x || ""; width: rv.m27 ? hoja.width : Math.min(implicitWidth, hoja.width - estado.width - 14); elide: Text.ElideRight
                    color: rv.blanco; font.family: rv.letra; font.pixelSize: 22; font.weight: Font.DemiBold
                    opacity: hoja.v.s === "espera" ? 0.55 : 1 }
                Row {
                    id: estado
                    x: rv.m27 ? 0 : hoja.width - width; y: rv.m27 ? 27 : 4; spacing: 8
                    readonly property int malos: hoja.v.malos || 0       // (los que DaVinci no enseñó bien: marcados en la línea)
                    ArmadoTilde { y: 1; f: hoja.f; visible: hoja.f > 0 && estado.malos === 0; tono: rv.oro }
                    Rectangle { y: 7; width: 9; height: 9; radius: 4.5; color: rv.m27 ? rv.ambar : rv.rojo; visible: hoja.v.s === "sin" || hoja.esBien && estado.malos > 0 }
                    Dato { text: hoja.v.s === "sin" ? "no se pudo revisar" : hoja.esBien ? (estado.malos ? estado.malos + (estado.malos === 1 ? " plano por mirar" : " planos por mirar")
                                                             : hoja.planos + " planos bien") : hoja.v.s === "mira" ? "DaVinci lo enseña" : "espera"
                        color: hoja.v.s === "sin" || rv.m27 && hoja.esBien && estado.malos ? rv.ambar : hoja.esBien ? rv.blanco : hoja.v.s === "mira" ? rv.oro : rv.gris }
                }
                Item {
                    id: sitio
                    y: rv.m27 ? 58 : 40; width: hoja.cols * (hoja.aw + 6) - 6; x: (hoja.width - width) / 2; height: hoja.altoG
                }
                // la hoja como imagen única, IDÉNTICA a sus miniaturas: un envoltorio en la esquina de un píxel y sin escala (Qt
                // redondea una capa según su sitio en su padre y, con escala, la estira hasta 1 px) y dentro la escala de vuelta
                Item {
                    id: capa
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
                        width: capa.nx / capa.escala; height: capa.ny / capa.escala
                        layer.enabled: hoja.quieta; layer.smooth: true; layer.textureSize: Qt.size(capa.nx, capa.ny)
                        Item {
                            x: capa.dx * capa.ke; y: capa.dy * capa.ke; scale: capa.ke; transformOrigin: Item.TopLeft
                            Repeater {
                                model: hoja.cols > 0 ? Math.ceil(hoja.cuadros / hoja.cols) : 0
                                Loader {                          // una fila
                                    id: fila
                                    required property int index
                                    y: index * (hoja.ah + 6)
                                    active: index * hojas.n + hoja.index < rv.filas
                                    sourceComponent: Component {
                                        Item {
                                            Repeater {
                                                model: Math.min(hoja.cols, hoja.cuadros - fila.index * hoja.cols)
                                                ArmadoMini {
                                                    id: cu
                                                    required property int index
                                                    readonly property int cual: fila.index * hoja.cols + index
                                                    readonly property int plano: hoja.enHoja[cual]
                                                    readonly property bool mira: hoja.malos[plano] === true
                                                    readonly property var vio: hoja.visto[plano]
                                                    readonly property real k: hoja.f >= 1 ? 1 : rv.oc(rv.seg(hoja.f, 0.62 * cual / Math.max(1, hoja.cuadros), 0.62 * cual / Math.max(1, hoja.cuadros) + 0.38))
                                                    readonly property bool mal: vio !== undefined && !vio[0]
                                                    x: index * (hoja.aw + 6); width: hoja.aw; height: hoja.ah; radio: Math.min(7, hoja.ah * 0.13)
                                                    pide: hoja.aw > 150 ? 320 : 220; entera: 1
                                                    url: vio !== undefined && vio[1] ? vio[1] : hoja.fotos[plano] || ""
                                                    opacity: 0
                                                    Component.onCompleted: { if (rv.vivo) asoma.start(); else asomaV = 1 }
                                                    property real asomaV: 0
                                                    NumberAnimation { id: asoma; target: cu; property: "asomaV"; to: 1; duration: 320; easing.type: Easing.OutCubic }
                                                    readonly property real enciende: Math.max(k, vio !== undefined ? 1 : hoja.v.s === "mira" ? 0.3 : 0)
                                                    Binding on opacity { value: cu.asomaV * (0.34 + 0.66 * cu.enciende) }
                                                    scale: 1 + 0.10 * Math.sin(Math.PI * k)
                                                    borde: mira ? 3 : mal ? 2.5 : 1 + 1.2 * Math.sin(Math.PI * k)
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
                Column {                                 // (mejora 2819) lo que se nota al verlo de corrido, con su minuto
                    y: 412 + ((hoja.v.huecos || 0) > 0 ? 26 : 0); width: hoja.width; spacing: 5
                    opacity: hoja.f; visible: hoja.esBien && !rv.conAvisos && opacity > 0.01
                    Repeater {
                        model: hoja.v.dice || []
                        Row {
                            required property string modelData
                            x: (hoja.width - width) / 2; spacing: 9
                            Rectangle { y: 7; width: 9; height: 9; radius: 4.5; color: rv.rojo }
                            Dato { width: Math.min(implicitWidth, hoja.width - 18); elide: Text.ElideRight; color: rv.blanco; text: modelData }
                        }
                    }
                }
                Row {
                    y: 412; spacing: 9; visible: (hoja.v.huecos || 0) > 0
                    x: (hoja.width - width) / 2
                    Rectangle { y: 7; width: 9; height: 9; radius: 4.5; color: rv.oro }
                    Dato { color: rv.blanco; text: hoja.v.huecos + (hoja.v.huecos === 1 ? " hueco sin imagen, tapado" : " huecos sin imagen, tapados") }
                }
            }
        }
    }

    // ================================================================ LO QUE QUEDA POR MIRAR (2827)
    Item {
        id: carta
        readonly property int n: Math.min(5, rv.porMirar.length)
        readonly property real f: rv.oc(rv.seg(rv.cartaF, 0.1, 0.55))
        // del que más tiene, los primeros; y al menos uno de cada video que tenga alguno
        readonly property var suyos: {
            var q = rv.porMirar, o = [], visto = {}, i
            for (i = 0; i < q.length && o.length < 5; i++) if (!visto[q[i].e]) { visto[q[i].e] = true; o.push(i) }
            for (i = 0; i < q.length && o.length < 5; i++) if (o.indexOf(i) < 0) o.push(i)
            return o.sort(function (a, b) { return a - b }).map(function (k) { return q[k] })
        }
        x: 0; y: 128 + 40 * (1 - f); width: 1150; height: 404; opacity: f; visible: f > 0.01
        Rectangle { anchors.fill: parent; radius: 24; color: "#F2140F08"; border.width: 1.5; border.color: "#99F2A541" }
        Text { id: cuantosM; x: 34; y: 12; text: rv.porMirar.length; color: rv.ambar; font.family: rv.letra; font.pixelSize: 92; font.weight: Font.Bold; font.features: ({ "tnum": 1 }) }
        Text { x: 52 + cuantosM.width; y: 34; color: rv.blanco; font.family: rv.letra; font.pixelSize: 32; font.weight: Font.Bold; text: rv.porMirar.length === 1 ? "plano por mirar" : "planos por mirar" }
        Dato { x: 54 + cuantosM.width; y: 78; font.pixelSize: 18; color: rv.claro
            text: "de " + rv.total + ". No había otra toma mejor: quedan con un marcador morado en DaVinci" }
        Repeater {
            model: carta.n
            Item {
                id: uno
                required property int index
                readonly property var q: carta.suyos[index] || ({ "a": { "s": 0, "x": "", "k": -1 }, "v": "", "e": "" })
                readonly property real v: rv.oc(rv.seg(rv.cartaF, 0.30 + 0.09 * index, 0.62 + 0.09 * index))
                readonly property real an: (1150 - 68 - 16 * 4) / 5
                x: 34 + index * (an + 16) + (5 - carta.n) * 0; y: 142 + 26 * (1 - v); width: an; opacity: v
                ArmadoMini { width: uno.an; height: uno.an * 0.5625; radio: 11; pide: 480; entera: 1; url: rv.fotoDe(uno.q); borde: 2.5; colorBorde: rv.ambar }
                Rectangle { x: 8; y: uno.an * 0.5625 - 34; width: hora.implicitWidth + 18; height: 26; radius: 8; color: "#CC080B0C"
                    Text { id: hora; anchors.centerIn: parent; text: rv.mmss(uno.q.a.s); color: rv.blanco; font.family: rv.letra; font.pixelSize: 15; font.weight: Font.DemiBold; font.features: ({ "tnum": 1 }) } }
                Text { y: uno.an * 0.5625 + 12; width: uno.an; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; color: rv.blanco; font.family: rv.letra; font.pixelSize: 18; font.weight: Font.DemiBold
                    text: { var s = String(uno.q.a.x || ""); return s.charAt(0).toUpperCase() + s.slice(1) } }
                Dato { y: uno.an * 0.5625 + 62; width: uno.an; elide: Text.ElideRight; text: uno.q.v; font.pixelSize: 15 }
            }
        }
        Dato { x: 34; y: 362; width: 1080; elide: Text.ElideRight; visible: rv.porMirar.length > carta.n; opacity: rv.seg(rv.cartaF, 0.8, 1)
            text: "y " + (rv.porMirar.length - carta.n) + " más, marcado" + (rv.porMirar.length - carta.n === 1 ? "" : "s") + " en su minuto" }
    }

    // ================================================================ EL SELLO
    ArmadoSello {
        id: sello
        x: 575 - width / 2; y: 270 - height / 2
        texto: rv.bien === "todo bien" ? "TODO BIEN" : rv.bien.toUpperCase()
        tono: rv.oro; letra: rv.letra; tam: 74; vivo: rv.vivo
    }
    Text {
        width: 1150; y: 352; horizontalAlignment: Text.AlignHCenter; opacity: sello.f; visible: opacity > 0.01
        color: rv.blanco; font.family: rv.letra; font.pixelSize: 22; font.weight: Font.DemiBold
        text: {
            var t = [rv.total + " planos comprobados en " + (rv.r.seg || 1) + " s"]
            if (rv.r.titulos) t.push(rv.r.titulos + (rv.r.titulos === 1 ? " título con su animación" : " títulos con su animación"))
            return t.join("  ·  ")
        }
    }
}
