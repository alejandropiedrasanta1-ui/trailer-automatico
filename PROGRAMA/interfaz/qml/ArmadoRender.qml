// (22-dic, mejora 2625) RENDERIZAR. (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») El cuadro que sale en ese
// momento (el segundo del video por el % real de DaVinci) llena la escena y lleva encima solo el minuto por el que va; debajo, el video
// entero como una película y su canción, que se llenan. Cuántos van y cómo se llaman ya lo dicen las tarjetas de la derecha.
// De `datosArmado`: render {e, dur, p, hechos}, revisar.videos, lineas, fotos.
// (regla 23) DaVinci usa el equipo entero: aquí nada se anima solo. Cada vez que cambia el % se pinta UNA vez, sin fundidos.
// Antes de que empiece el primero, los que van a salir, con sus planos (entran una vez).
import QtQuick

Item {
    id: rn
    property var pagina: null
    property bool toca: false
    opacity: toca && ocupa ? 1 : 0
    visible: opacity > 0.01
    Behavior on opacity { enabled: !!rn.pagina && rn.pagina.vivo; NumberAnimation { duration: 380; easing.type: Easing.InOutQuad } }
    readonly property string letra: pagina ? pagina.familia : "Segoe UI"
    readonly property var datos: pagina && pagina.datosArmado ? pagina.datosArmado : ({})
    readonly property var r: datos.render ? datos.render : ({})
    readonly property color oro: "#E2B04F"
    readonly property color blanco: "#F4F5F5"

    readonly property var videos: datos.revisar && datos.revisar.videos ? datos.revisar.videos : []
    readonly property string etq: r.e ? String(r.e) : videos.length ? String(videos[0].e) : ""
    readonly property var l: etq !== "" && datos.lineas ? datos.lineas[etq] || null : null
    readonly property var fotos: etq !== "" && datos.fotos ? datos.fotos[etq] || [] : []
    readonly property bool ocupa: l !== null && l.clips.length > 0
    readonly property bool ocupado: false
    readonly property string luz: cuadro
    readonly property real dur: l ? Math.max(1, l.dur) : 60
    readonly property bool parado: !!l && !!l.vertical
    readonly property real p: r.e ? Math.max(0, Math.min(1, r.p || 0)) : 0
    readonly property real t: Math.min(dur - 0.05, p * dur)
    readonly property int toma: _toma(t)
    readonly property string cuadro: r.u ? String(r.u) : toma >= 0 ? fotoDe(l, fotos, toma) : ""      // (r.u: sin DaVinci, el cuadro que se está haciendo)
    // todavía no se sabe cuál sale primero (DaVinci elige): no se dice que es el primero de la lista
    readonly property bool sabe: !!r.e || videos.length < 2 || !(datos.con && datos.con.m2828 === true)
    readonly property bool empezo: p > 0

    // la imagen de ese plano; si su cuadro aún no se ha sacado, la miniatura de siempre de esa toma (VISTO: el de dron, en
    // blanco entre los siete que iban a salir)
    function fotoDe(L, fs, i) { return !L || i < 0 || i >= L.clips.length ? "" : fs[i] || (pagina ? pagina.fotoDe(L.clips[i].n) : "") }
    // el plano que se ve antes (-1) o después (1): por la vista, no por su lugar en la lista (la intro va al final de ella)
    function vecina(d) {
        var v = l && l.vista ? l.vista : []
        for (var i = 0; i < v.length; i++) if (v[i][2] === toma) return v[i + d] ? v[i + d][2] : -1
        return -1
    }
    function _toma(s) {
        var v = l && l.vista ? l.vista : []
        for (var i = 0; i < v.length; i++) if (s < v[i][1] && s >= v[i][0] - 0.02) return v[i][2]
        return v.length ? v[v.length - 1][2] : -1
    }
    function mmss(s) { s = Math.max(0, Math.floor(s)); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2) }
    readonly property string capitulo: {
        var c = l && toma >= 0 ? l.clips[toma] : null
        return c && l.caps && l.caps[c.c] ? String(l.caps[c.c].t) : ""
    }

    // ================================================================ EL CUADRO QUE SALE, y el minuto por el que va
    ArmadoVisor {
        id: sala
        visible: rn.sabe
        alto: 516; vivo: false; letra: rn.letra; parado: rn.parado; url: rn.cuadro; marco: "#40FFFFFF"
        antes: rn.fotoDe(rn.l, rn.fotos, rn.vecina(-1)); sigue: rn.fotoDe(rn.l, rn.fotos, rn.vecina(1))
        Rectangle { x: 1; y: parent.height - height - 1; width: parent.width - 2; height: 210; radius: 17
            gradient: Gradient { GradientStop { position: 0; color: "#00040A0C" } GradientStop { position: 1; color: "#D9040A0C" } } }
        Text {
            id: minuto
            x: rn.parado ? (parent.width - width) / 2 : 28; y: parent.height - height - 6; text: rn.mmss(rn.p >= 1 ? rn.dur : rn.t); color: rn.blanco
            font.family: rn.letra; font.pixelSize: rn.parado ? 76 : 82; font.weight: Font.Bold; font.features: ({ "tnum": 1 })      // (más grande pisaba el título de la intro)
            Pista { texto: (rn.l ? rn.l.nombre + ", " : "") + "de " + rn.mmss(rn.dur) + (rn.capitulo !== "" ? " · " + rn.capitulo : "") }
        }
    }
    // los que van a salir, mientras DaVinci se prepara (24-dic; VISTO: cuatro miniaturas arriba y lo demás, vacío): cada uno en
    // grande con sus planos debajo. Entran una vez, uno tras otro, y se quedan quietos: DaVinci ya usa la tarjeta
    property real llega: 1
    NumberAnimation { id: llegaA; target: rn; property: "llega"; from: 0; to: 1; duration: 1500 }
    readonly property bool espera: toca && ocupa && !sabe
    onEsperaChanged: if (espera && pagina && pagina.vivo) llegaA.restart(); else { llegaA.stop(); llega = 1 }
    Item {
        id: salen
        anchors.fill: parent; visible: !rn.sabe
        readonly property int n: Math.min(8, rn.videos.length)
        readonly property int porFila: n <= 3 ? Math.max(1, n) : Math.ceil(n / 2)
        readonly property int nFilas: Math.ceil(n / Math.max(1, porFila))
        readonly property real cw: Math.min(nFilas > 1 ? 560 : 640, 1150 / porFila)
        readonly property real hf: Math.min((cw - 30) * 0.5625, nFilas > 1 ? 236 : 400)
        readonly property real paso: hf + 66
        readonly property real y0: (650 - nFilas * paso + 14) / 2
        // cada tarjeta es de SU video: cuando se sabe el orden en que van a salir, se corren a su sitio (24-dic; VISTO: de un salto)
        property var fijos: []
        readonly property var suyos: rn.videos.map(function (v) { return v.e })
        onSuyosChanged: _fija()
        Component.onCompleted: _fija()
        function _fija() { if (suyos.length !== fijos.length || suyos.some(function (e) { return fijos.indexOf(e) < 0 })) fijos = suyos }
        function entra(i) { return 1 - Math.pow(1 - Math.max(0, Math.min(1, (rn.llega - 0.5 * i / Math.max(1, n)) / 0.5)), 3) }
        Repeater {
            model: salen.n                      // (al empezar a salir se esconden y ya: quitarlas a la vez que nace la película era un tirón)
            Item {
                id: sale
                required property int index
                readonly property int va: Math.max(0, salen.suyos.indexOf(salen.fijos[index]))
                readonly property var v: rn.videos[va] || ({})
                readonly property var lin: (rn.datos.lineas || {})[v.e] || null
                readonly property var fs: (rn.datos.fotos || {})[v.e] || []
                readonly property bool pie: !!lin && !!lin.vertical
                readonly property real f: salen.entra(index)
                readonly property int fila: Math.floor(va / salen.porFila)
                readonly property int enFila: Math.min(salen.porFila, salen.n - fila * salen.porFila)
                readonly property real w: salen.cw - 30
                // su plano a esa parte del video; si ese no tiene imagen, el siguiente que sí
                function plano(parte) {
                    var V = lin && lin.vista ? lin.vista : [], k = Math.floor(V.length * parte)
                    for (var i = 0; i < V.length; i++) { var u = rn.fotoDe(lin, fs, V[(k + i) % V.length][2]); if (u) return u }
                    return ""
                }
                // al cambiar de sitio se desliza; el que cruza por encima de otros se apaga a medio camino
                readonly property real sitio: (1150 - enFila * salen.cw) / 2 + (va - fila * salen.porFila) * salen.cw + 15
                property real de: sitio
                property real a: sitio
                property real m: 1
                onSitioChanged: {
                    if (rn.espera && rn.pagina && rn.pagina.vivo && f >= 1) { de = x; a = sitio; m = 0; mueve.restart() }
                    else { mueve.stop(); de = sitio; a = sitio; m = 1 }
                }
                NumberAnimation { id: mueve; target: sale; property: "m"; from: 0; to: 1; duration: 680; easing.type: Easing.InOutCubic }
                x: de + (a - de) * m
                y: salen.y0 + fila * salen.paso + 34 * (1 - f); width: w; height: salen.hf
                opacity: f * (Math.abs(a - de) > 1.5 * salen.cw ? Math.max(0, 1.6 * Math.abs(2 * m - 1) - 0.6) : 1)
                ArmadoMini {
                    width: sale.pie ? sale.height * 0.5625 : Math.min(sale.w, sale.height * 1.7778); height: sale.pie ? sale.height : width * 0.5625; x: (sale.w - width) / 2; y: (sale.height - height) / 2
                    radio: 15; pide: 640; entera: 1; url: sale.plano(0.3); visible: url !== ""; colorBorde: "#40FFFFFF"
                }
                // sus planos, de principio a fin
                Repeater {
                    model: sale.lin ? 8 : 0
                    ArmadoMini {
                        required property int index
                        readonly property real cada: Math.min(sale.w, sale.height * 1.7778) / 8
                        readonly property real g: Math.max(0, Math.min(1, (sale.f - 0.3 - 0.06 * index) / 0.35))
                        x: (sale.w - 8 * cada) / 2 + index * cada + 1.5; y: sale.height + 10 + 10 * (1 - g); width: cada - 3; height: 32; radio: 6; pide: 160; opacity: g
                        url: sale.plano((index + 0.5) / 8); visible: url !== ""
                    }
                }
            }
        }
    }
    // otro programa entró a la tarjeta de video a mitad del render: eso sí se dice
    Rectangle {
        readonly property var g: rn.pagina && rn.pagina.eventos ? rn.pagina.eventos.gpu || null : null
        visible: g !== null && rn.toca
        anchors.horizontalCenter: parent.horizontalCenter; y: 16; height: 36; radius: 18; width: avisoT.implicitWidth + 62; color: "#F01A1408"; border.width: 1.5; border.color: rn.oro
        Image { x: 14; anchors.verticalCenter: parent.verticalCenter; width: 20; height: 20; source: "image://icono/atencion/E2B04F/20"; sourceSize: Qt.size(40, 40); smooth: true }
        Text { id: avisoT; x: 44; anchors.verticalCenter: parent.verticalCenter; color: rn.blanco; font.family: rn.letra; font.pixelSize: 16; font.weight: Font.DemiBold
            text: parent.g ? qsTr("%1 usa la tarjeta de video").arg(parent.g.quien || qsTr("Otro programa")) : "" }
    }

    // ================================================================ LA PELÍCULA Y SU CANCIÓN, que se llenan
    Item {
        id: peli
        y: 532; width: 1150; height: 118; visible: rn.sabe
        readonly property int cuantas: rn.parado ? 24 : 14
        readonly property real cada: 1150 / cuantas
        Repeater {
            model: rn.l ? peli.cuantas : 0
            ArmadoMini {
                required property int index
                readonly property int cual: rn._toma((index + 0.5) * rn.dur / peli.cuantas)
                x: index * peli.cada + 1.5; width: peli.cada - 3; height: 62; radio: 8
                url: rn.fotoDe(rn.l, rn.fotos, cual); pide: 240; visible: url !== ""; entera: rn.parado ? 0 : 1
            }
        }
        // lo que falta por salir, apagado
        Rectangle { x: 1150 * rn.p; width: 1150 - x; height: 62; color: "#B8040A0C"; topRightRadius: 8; bottomRightRadius: 8 }
        Image { y: 70; width: 1150; height: 46; source: rn.l && rn.l.onda ? rn.l.onda.gris : ""; opacity: 0.5; sourceSize: Qt.size(1150, 46); asynchronous: true }
        Item { y: 70; width: 1150 * rn.p; height: 46; clip: true
            Image { width: 1150; height: 46; source: rn.l && rn.l.onda ? rn.l.onda.oro : ""; sourceSize: Qt.size(1150, 46); asynchronous: true } }
        // (sin su canción, una raya que se llena igual)
        Rectangle { y: 90; width: 1150; height: 6; radius: 3; color: "#1FFFFFFF"; visible: !(rn.l && rn.l.onda)
            Rectangle { height: 6; radius: 3; color: rn.oro; width: parent.width * rn.p } }
        // (29-dic, 3260) la estela de lo recién salido: quieta, se corre con cada dato (la tarjeta va llena)
        Rectangle { readonly property real la: Math.min(150, 1150 * rn.p); x: 1150 * rn.p - la; y: 0; width: la; height: 116; visible: rn.empezo && (typeof pulido === "undefined" || pulido.m3260 !== false)
            gradient: Gradient { orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#00E2B04F" } GradientStop { position: 1; color: "#80FFE2A6" } } }
        Rectangle { x: 1150 * rn.p - 1; y: -4; width: 2; height: 122; color: rn.blanco; visible: rn.empezo }
        Rectangle { x: 1150 * rn.p - 6; y: -9; width: 12; height: 12; radius: 6; color: rn.oro; visible: rn.empezo }
    }
}
