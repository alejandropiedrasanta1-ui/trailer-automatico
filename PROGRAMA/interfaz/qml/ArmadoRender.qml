// (22-dic, mejora 2625) RENDERIZAR: el cuadro que sale en ese momento (el segundo del video por el % real de DaVinci), el
// video entero como una película con lo que ya salió encendido y su canción en oro, y cuánto le falta a ESE video por lo que
// lleva tardando. De `datosArmado`: render {e, x, dur, p, seg, hechos}, revisar.videos, lineas, fotos.
// (regla 23) DaVinci usa el equipo entero: aquí nada se anima solo. Cada vez que cambia el % se pinta UNA vez, sin fundidos.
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
    readonly property color gris: "#A4AEB2"
    readonly property color claro: "#C9D2D5"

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
    readonly property string cuadro: toma >= 0 && fotos[toma] ? fotos[toma] : ""
    readonly property int nHechos: r.hechos ? r.hechos.length : 0
    // (23-dic, mejora 2828; VISTO en la boda 62: el de 30 min tardó cinco minutos y la lista enseñaba otros cuatro, ya listos)
    // como van saliendo: los hechos, el que sale ahora y los que esperan; y el que sale, siempre a la vista
    readonly property var enOrden: {
        if (!(datos.con && datos.con.m2828 === true)) return videos
        var h = r.hechos || [], a = [], b = [], c = []
        for (var i = 0; i < videos.length; i++) (h.indexOf(videos[i].e) >= 0 ? a : videos[i].e === etq ? b : c).push(videos[i])
        return a.concat(b, c)
    }
    readonly property int filas: enOrden !== videos ? 5 : 4
    // todavía no se sabe cuál sale primero (DaVinci elige): no se dice que es el primero de la lista
    readonly property bool sabe: !!r.e || videos.length < 2 || !(datos.con && datos.con.m2828 === true)
    readonly property bool empezo: p > 0
    // lo que falta de ESTE video: el mismo número que dicen la barra y su tarjeta (23-dic; VISTO en la boda 62: 12 minutos
    // abajo, 4 en la tarjeta y 6 aquí); sin él, por lo que lleva
    readonly property var esPaso: pagina && pagina.pasoActivo ? pagina.pasoActivo : null
    readonly property real dicho: esPaso && esPaso.clave === "render" && esPaso.sale !== undefined ? esPaso.sale : -1
    readonly property real falta: p > 0 && dicho >= 0 ? dicho : p >= 0.08 && (r.seg || 0) >= 4 ? r.seg * (1 - p) / p : -1
    readonly property real veces: p >= 0.08 && (r.seg || 0) >= 4 ? p * dur / r.seg : 0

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
    function dice(s) {
        if (s < 10) return "faltan unos segundos"
        if (s < 90) return "faltan unos " + Math.round(s / 5) * 5 + " s"
        return "faltan unos " + Math.round(s / 60) + (Math.round(s / 60) === 1 ? " minuto" : " minutos")
    }
    readonly property string capitulo: {
        var c = l && toma >= 0 ? l.clips[toma] : null
        return c && l.caps && l.caps[c.c] ? String(l.caps[c.c].t) : ""
    }

    component Dato: Text { color: rn.gris; font.family: rn.letra; font.pixelSize: 16 }

    // ================================================================ EL CUADRO QUE SALE
    ArmadoCuadro {
        x: rn.parado ? 238 : 0; y: 20; width: rn.parado ? 228 : 712; height: rn.parado ? 405 : 400; radio: 18; entera: rn.parado ? 0 : 1
        vivo: false; url: rn.cuadro; colorBorde: "#40FFFFFF"; visible: rn.sabe && hay && rn.cuadro !== ""     // sin el de ESE segundo, ninguno
    }
    Repeater {                                   // el vertical: lo que acaba de salir y lo que sigue, a los lados
        model: rn.parado ? 2 : 0
        ArmadoCuadro {
            required property int index
            readonly property int cual: rn.vecina(index ? 1 : -1)
            x: index ? 490 : 30; y: 56; width: 184; height: 327; radio: 15; vivo: false; luz: index ? 0.34 : 0.7
            url: cual >= 0 && rn.fotos[cual] ? rn.fotos[cual] : ""
            visible: hay && cual >= 0 && cual < rn.fotos.length
        }
    }
    // los que van a salir, mientras DaVinci se prepara
    Repeater {
        model: rn.sabe ? 0 : Math.min(8, rn.videos.length)
        Item {
            id: sale
            required property int index
            readonly property var v: rn.videos[index] || ({})
            readonly property var lin: (rn.datos.lineas || {})[v.e] || null
            readonly property bool pie: !!lin && !!lin.vertical
            readonly property string foto: { var f = (rn.datos.fotos || {})[v.e] || [], n = f.length, i, u
                for (i = 0; i < n; i++) { u = f[(Math.floor(n * 0.3) + i) % n]; if (u) return u }
                for (i = 0; i < n; i++) { u = rn.fotoDe(lin, f, (Math.floor(n * 0.3) + i) % n); if (u) return u }
                return "" }
            x: (index % 4) * 180; y: 24 + Math.floor(index / 4) * 212; width: 166; height: 196
            ArmadoMini { x: (166 - width) / 2; y: (150 - height) / 2; width: sale.pie ? 84 : 166; height: sale.pie ? 150 : 93; radio: 11; pide: 340; entera: 1; url: sale.foto; visible: url !== ""; colorBorde: "#40FFFFFF" }
            Dato { y: 160; width: 166; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; text: (sale.v.x || "") + (sale.lin ? "  ·  " + rn.mmss(sale.lin.dur) : ""); font.pixelSize: 15; color: rn.claro }
        }
    }
    // otro programa entró a la tarjeta de video a mitad del render
    Rectangle {
        readonly property var g: rn.pagina && rn.pagina.eventos ? rn.pagina.eventos.gpu || null : null
        visible: g !== null && rn.toca
        x: 16; y: 36; height: 32; radius: 11; width: avisoT.implicitWidth + 28; color: "#E61A1408"; border.width: 1.5; border.color: rn.oro
        Text { id: avisoT; anchors.centerIn: parent; color: rn.blanco; font.family: rn.letra; font.pixelSize: 15; font.weight: Font.DemiBold
            text: parent.g ? String(parent.g.quien || "Otro programa") + " usa la tarjeta de video" : "" }
    }

    // ================================================================ CUÁNTO VA
    Item {
        x: 752; y: 20; width: 398; height: 405
        EscenaTitulo { y: 2; width: 398; letra: rn.letra; vivo: false; tam: 38
            texto: !rn.sabe ? rn.videos.length + " videos" : rn.l ? String(rn.l.nombre) : ""
            detalle: !rn.sabe ? "listos para salir" : rn.videos.length > 1 ? Math.min(rn.videos.length, rn.nHechos + 1) + " de " + rn.videos.length : "" }
        Text { id: reloj; y: 58; opacity: rn.sabe ? 1 : 0; text: rn.mmss(rn.p >= 1 ? rn.dur : rn.t); color: rn.blanco; font.family: rn.letra; font.pixelSize: 104; font.weight: Font.Bold; font.features: ({ "tnum": 1 }) }
        Dato { x: reloj.width + 14; y: 142; visible: rn.sabe; text: "de " + rn.mmss(rn.dur); font.pixelSize: 24; font.weight: Font.DemiBold }
        Dato { y: 194; width: 398; elide: Text.ElideRight; font.pixelSize: 20; font.weight: Font.DemiBold; color: rn.oro
            text: rn.p >= 1 ? "listo" : rn.falta >= 0 ? rn.dice(rn.falta) : rn.empezo ? "ya está saliendo" : "DaVinci se prepara" }
        Dato { y: 224; width: 398; elide: Text.ElideRight; color: rn.claro
            text: {
                var q = []
                if (!rn.sabe) return ""
                if (rn.capitulo !== "") q.push(rn.capitulo)
                if (rn.veces > 0) q.push("a " + rn.veces.toFixed(1).replace(".", ",") + " veces su velocidad")
                return q.join("  ·  ")
            }
        }
        // los videos de este armado (antes de empezar no: ya están todos a la izquierda, con su imagen)
        Column {
            y: rn.filas === 5 ? 266 : 274; spacing: rn.filas === 5 ? 7 : 9; visible: rn.videos.length > 1 && rn.sabe
            Repeater {
                model: rn.videos.length > 1 ? Math.min(rn.filas, rn.videos.length) : 0
                Item {
                    required property int index
                    readonly property var v: rn.enOrden[Math.max(0, Math.min(rn.videos.length - rn.filas, rn.nHechos - (rn.filas === 5 ? 2 : 1))) + index] || ({})
                    readonly property bool hecho: (rn.r.hechos || []).indexOf(v.e) >= 0
                    readonly property bool va: rn.sabe && v.e === rn.etq && !hecho
                    width: 398; height: 24
                    Rectangle { y: 6; width: 12; height: 12; radius: 6; color: hecho ? rn.oro : "transparent"; border.width: 2; border.color: hecho || va ? rn.oro : "#5A6A70" }
                    Dato { x: 24; width: 250; elide: Text.ElideRight; text: v.x || ""; font.pixelSize: 17; color: va || hecho ? rn.blanco : rn.gris; font.weight: va ? Font.DemiBold : Font.Normal }
                    Dato { x: 398 - width; font.pixelSize: 16; color: hecho ? rn.claro : rn.gris; text: hecho ? "listo" : va ? Math.round(rn.p * 100) + " %" : "espera" }
                }
            }
        }
    }

    // ================================================================ LA PELÍCULA Y SU CANCIÓN
    Item {
        y: 452; width: 1150; height: 130; visible: rn.sabe
        readonly property real cada: rn.parado ? 1150 / 24 : 1150 / 12
        Repeater {
            model: rn.l ? (rn.parado ? 24 : 12) : 0
            ArmadoMini {
                required property int index
                readonly property int cual: rn._toma((index + 0.5) * rn.dur / (rn.parado ? 24 : 12))
                x: index * parent.cada + 2; width: parent.cada - 4; height: rn.parado ? 78 : 54; y: rn.parado ? 0 : 12; radio: 7
                url: cual >= 0 && rn.fotos[cual] ? rn.fotos[cual] : ""; pide: 220; visible: url !== ""; entera: 1
            }
        }
        // lo que falta por salir, apagado
        Rectangle { x: 1150 * rn.p; width: 1150 - x; height: 80; color: "#B8040A0C"; topRightRadius: 7; bottomRightRadius: 7
            visible: rn.fotos.some(function (u, i) { return !!u && rn.l && rn.l.clips[i] && rn.l.clips[i].b > rn.t }) }
        Image { y: 86; width: 1150; height: 44; source: rn.l && rn.l.onda ? rn.l.onda.gris : ""; opacity: 0.55; sourceSize: Qt.size(1150, 44); asynchronous: true }
        Item { y: 86; width: 1150 * rn.p; height: 44; clip: true
            Image { width: 1150; height: 44; source: rn.l && rn.l.onda ? rn.l.onda.oro : ""; sourceSize: Qt.size(1150, 44); asynchronous: true } }
        Rectangle { x: 1150 * rn.p - 1; y: -4; width: 2; height: 138; color: rn.blanco; visible: rn.empezo }
        Rectangle { x: 1150 * rn.p - 5; y: -9; width: 10; height: 10; radius: 5; color: rn.oro; visible: rn.empezo }
    }
}
