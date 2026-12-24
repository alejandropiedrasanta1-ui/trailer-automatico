// (22-dic, mejora 2622) DAVINCI SE PREPARA: las tomas entran a las carpetas del proyecto (con cuántas hay de verdad en cada
// una) y después se ESCUCHAN: la toma que se oye en ese momento, con el sonido que midió el análisis (en oro, donde el oído
// oyó hablar) y, cuando alguien dice algo que vale, sus palabras. De `datosArmado`: prepara, oyendo, frases.
import QtQuick
import QtQuick.Effects

Item {
    id: pr
    property var pagina: null
    property bool toca: false
    readonly property bool vivo: !!pagina && pagina.vivo && toca
    readonly property string letra: pagina ? pagina.familia : "Segoe UI"
    readonly property var datos: pagina && pagina.datosArmado ? pagina.datosArmado : ({})
    readonly property var p: datos.prepara ? datos.prepara : ({})
    readonly property color oro: "#E2B04F"
    readonly property color blanco: "#F4F5F5"
    readonly property color gris: "#A4AEB2"
    readonly property color claro: "#C9D2D5"

    // (23-dic, mejora 2826; VISTO en la boda 62: las carpetas, quietas, los cinco minutos que DaVinci encuadró a quien habla)
    // mientras la línea no está puesta: cómo se cuenta ESE video, con las tomas de cada capítulo, y lo que hace ahora mismo
    readonly property var guion: datos.con && datos.con.m2826 === true && datos.guion && datos.guion.caps ? datos.guion : null
    readonly property var caps: guion ? guion.caps : []
    readonly property var tonos: ["#E2B04F", "#9FB7FF", "#E58FB5", "#8FD3B6", "#C9B6F2", "#F2A97E"]
    readonly property var hace: datos.haciendo && datos.haciendo.x ? datos.haciendo : null
    property int lleva: 0
    property double _hd: 0                     // cuándo empezó: con la ventana minimizada también cuenta
    onHaceChanged: { lleva = hace ? hace.s || 0 : 0; _hd = Date.now() - 1000 * lleva; reloj.restart() }
    Timer { id: reloj; interval: 1000; repeat: true; running: pr.vivo && pr.modo === "guion" && pr.hace !== null; onTriggered: pr.lleva = Math.max(pr.lleva, Math.round((Date.now() - pr._hd) / 1000)) }
    property real gf: 1
    NumberAnimation { id: gfA; target: pr; property: "gf"; from: 0; to: 1; duration: 1500 }
    property string modo: ""                 // "" · carpetas · oye · guion
    readonly property bool ocupa: modo !== ""
    readonly property bool ocupado: carpetasT.running || frase !== null
    property string luz: ""
    readonly property var carpetas: (p.carpetas || []).filter(function (c) { return c.k > 0 }).slice(0, 4)

    property var toma: null                  // la que se escucha ({id, a, x, m, n, de, d, u, onda, voz})
    property var ondaA: []                   // sus barras: de las de antes a las suyas
    property var ondaB: []
    property var vozB: []
    property real f: 1
    property var frase: null
    property int _fraseId: 0
    property string _pool: ""
    property int _tomaId: 0

    function mmss(s) { s = Math.max(0, Math.floor(s)); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2) }
    function seg(v, a, b) { return Math.max(0, Math.min(1, (v - a) / (b - a))) }
    function oc(v) { return 1 - Math.pow(1 - v, 3) }
    function mayus(s) { return s ? s.charAt(0).toUpperCase() + s.slice(1) : "" }

    onDatosChanged: _mira()
    onTocaChanged: if (toca) Qt.callLater(_mira); else carpetasT.stop()      // («vivo» se entera después que «toca»)
    function _mira() {
        if (!datos.prepara) { if (modo !== "") { modo = ""; toma = null; frase = null; _frases = []; fraseT.stop(); _fraseId = 0; _pool = ""; _tomaId = 0; ondaB = []; foto.hay = false } return }
        var i, fs = datos.frases || []
        if (guion) {
            if (toca && modo !== "guion") {
                modo = "guion"; carpetasT.stop(); fraseT.stop(); frase = null; _frases = []
                if (vivo) gfA.restart(); else gf = 1
            }
            for (i = 0; i < caps.length; i++) if (caps[i].u.length) { luz = caps[i].u[0]; break }
            for (i = 0; i < fs.length; i++) _fraseId = Math.max(_fraseId, fs[i].id)
            return
        }
        // las carpetas, una vez por proyecto (y otra si vuelve a ordenarlas para otro video)
        // (23-dic: ya salieron mientras DaVinci abría; con las mismas cuentas no vuelven a caer)
        var clave = JSON.stringify(carpetas.map(function (c) { return c.n + c.k })) + (datos.lineas ? Object.keys(datos.lineas).length : 0)
        if (toca && carpetas.length && clave !== _pool) {
            _pool = clave
            modo = "carpetas"; carpetasT.restart()
            if (vivo) { entranA.restart() } else entran = 1
        }
        var o = datos.oyendo
        if (o && o.id && (o.id !== _tomaId || (toma && o !== toma && o.id === toma.id))) {
            if (o.id !== _tomaId || (!ondaB.length && o.onda.length)) {
                if (o.onda.length) { ondaA = ondaB; ondaB = o.onda; vozB = o.voz || []; if (vivo) { f = 0; fA.restart() } else f = 1 }
                else if (o.id !== _tomaId && ondaB.length) { ondaA = ondaB; ondaB = []; vozB = []; if (vivo) { f = 0; fA.restart() } else f = 1 }
            }
            _tomaId = o.id
            toma = o
            if (o.u && !frase) luz = o.u
        }
        for (i = 0; i < fs.length; i++)
            if (fs[i].id > _fraseId) { _fraseId = fs[i].id; if (toca) _frases = _frases.concat([fs[i]]).slice(-4) }
            else if (frase && fs[i].id === frase.id && fs[i].u && !frase.u) frase = fs[i]
        if (_frases.length && !fraseT.running) _sigueFrase()
        if (toca && modo !== "oye" && !carpetasT.running) _aOir()
    }
    // sin saber qué toma suena (ni qué se dijo) no hay nada que enseñar: siguen las carpetas, con la cuenta
    function _aOir() { if ((p.oye || 0) > 0 && (toma !== null || frase !== null)) modo = "oye" }
    Timer { id: carpetasT; interval: 5200; onTriggered: pr._aOir() }
    property var _frases: []
    Timer { id: fraseT; interval: 5600; onTriggered: pr._sigueFrase() }
    function _sigueFrase() {
        if (!_frases.length) { frase = null; return }
        frase = _frases[0]; _frases = _frases.slice(1); fraseT.restart()
    }
    property real entran: 1
    NumberAnimation { id: entranA; target: pr; property: "entran"; from: 0; to: 1; duration: 2600 }
    NumberAnimation { id: fA; target: pr; property: "f"; from: 0; to: 1; duration: 900 }

    // lo que se va, primero; lo que entra, después: a la vez se leían encimados (23-dic; como en
    // ArmadoJuez.qml). A dónde va lo dice targetValue: con el modo, al arrancar aún mandaban los tiempos del de antes
    component Relevo: SequentialAnimation {
        id: relevo
        property bool entra: true
        PauseAnimation { duration: relevo.entra ? 200 : 0 }
        NumberAnimation { duration: relevo.entra ? 320 : 190; easing.type: Easing.InOutQuad }
    }
    component Dato: Text { color: pr.gris; font.family: pr.letra; font.pixelSize: 16 }

    // ================================================================ LAS CARPETAS
    Item {
        id: cajas
        anchors.fill: parent
        opacity: pr.modo === "carpetas" ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { id: bCarpetas; enabled: pr.vivo; Relevo { entra: bCarpetas.targetValue > 0.5 } }
        readonly property real cada: pr.carpetas.length > 3 ? 288 : 390
        EscenaTitulo { width: 1150; y: 46; z: 1; centro: true; letra: pr.letra; vivo: pr.vivo; tam: 44; texto: "Cada toma a su carpeta"
            detalle: pr.p.abre === 1 ? "DaVinci se abre" : "en DaVinci" }
        Repeater {
            model: pr.carpetas.length          // (la cuenta: con la lista entera se rehacían en plena caída con cada dato)
            Item {
                id: caja
                required property int index
                readonly property var d: pr.carpetas[index] || ({})
                readonly property var fotos: d.u || []
                x: 575 + (index - (pr.carpetas.length - 1) / 2) * cajas.cada - 135; y: 168
                width: 270; height: 360
                Repeater {
                    model: 4
                    ArmadoMini {
                        required property int index
                        readonly property real v: pr.oc(pr.seg(pr.entran, 0.05 + 0.10 * caja.index + 0.11 * index, 0.40 + 0.10 * caja.index + 0.11 * index))
                        readonly property real giro: [-11, 8, -4, 3][index]
                        x: 15 + [-46, 44, -14, 12][index]; y: [-6, 2, 16, 30][index] - 260 * (1 - v); width: 240; height: 135; radio: 12
                        rotation: giro * (2.6 - 1.6 * v); opacity: Math.min(1, v * 2)
                        visible: v > 0.01 && url !== ""
                        url: caja.fotos.length > index ? caja.fotos[index] : ""; pide: 480; entera: 1
                        luz: 0.82 + 0.06 * index; colorBorde: "#40FFFFFF"
                    }
                }
                Text { y: 206; width: 270; horizontalAlignment: Text.AlignHCenter; color: pr.blanco; font.family: pr.letra; font.pixelSize: 78; font.weight: Font.Bold; font.features: ({ "tnum": 1 })
                    text: Math.round((caja.d.k || 0) * pr.oc(pr.seg(pr.entran, 0.1 + 0.1 * caja.index, 0.85))) }
                Dato { y: 298; width: 270; horizontalAlignment: Text.AlignHCenter; text: pr.mayus(String(caja.d.n || "").toLowerCase()); font.pixelSize: 20; font.weight: Font.DemiBold; color: pr.claro }
            }
        }
        Dato {
            width: 1150; y: 536; horizontalAlignment: Text.AlignHCenter; font.pixelSize: 18; color: pr.claro
            opacity: pr.seg(pr.entran, 0.7, 1)
            readonly property string cuenta: (pr.p.oye || 0) > 0 && (pr.p.van || 0) > 0 ? "Escuchados " + pr.p.van + " de " + pr.p.oye + (pr.p.oye === 1 ? " video" : " videos") : ""
            text: cuenta !== "" ? cuenta : (pr.p.enVideos || 0) > 0 ? "La persona festejada sale en " + pr.p.enVideos + (pr.p.enVideos === 1 ? " video" : " videos") + ((pr.p.enFotos || 0) > 0 ? " y " + pr.p.enFotos + (pr.p.enFotos === 1 ? " foto" : " fotos") : "") : ""
        }
    }

    // ================================================================ CÓMO SE CUENTA (2826)
    // (23-dic) mientras DaVinci lo pone (minutos), la página pasea por la historia: el capítulo que toca se acerca, enseña otra de
    // sus tomas y se enciende en la raya de abajo; los demás esperan a media luz
    property int paseo: -1
    property int vuelta: 0
    Timer { interval: 2800; repeat: true; running: pr.vivo && pr.modo === "guion" && pr.gf >= 1 && cuento.n > 1 && !(pr.pagina && pr.pagina.liviano)
        onTriggered: {
            for (var i = 1, k = pr.paseo; i <= cuento.n; i++) {      // el que sigue y ya tiene su imagen
                k = (k + 1) % cuento.n
                if (k === 0) pr.vuelta++
                if (pr.caps[k] && pr.caps[k].u.length) { pr.paseo = k; return }
            }
        }
        onRunningChanged: if (!running) pr.paseo = -1 }
    Item {
        id: cuento
        anchors.fill: parent
        opacity: pr.modo === "guion" ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { id: bCuento; enabled: pr.vivo; Relevo { entra: bCuento.targetValue > 0.5 } }
        readonly property int n: Math.min(16, pr.caps.length)
        readonly property int cols: n <= 4 ? Math.max(1, n) : Math.ceil(n / 2)
        readonly property int filas: Math.ceil(n / cols)
        readonly property real an: Math.min(filas > 1 ? 280 : 360, (1150 - 18 * (cols - 1)) / cols)
        readonly property real al: Math.min(an * 0.5625, filas > 1 ? 142 : 202)
        readonly property real dur: pr.guion ? Math.max(1, pr.guion.dur) : 1
        EscenaTitulo { y: 20; width: pr.hace && pr.lleva >= 5 ? 1030 : 1150; letra: pr.letra; vivo: pr.vivo
            texto: pr.hace ? pr.hace.x : "DaVinci arma tu video"; detalle: pr.guion ? String(pr.guion.x) : "" }
        Text { x: 1150 - width; y: 28; visible: pr.hace !== null && pr.lleva >= 5; text: pr.mmss(pr.lleva); color: pr.oro
            font.family: pr.letra; font.pixelSize: 28; font.weight: Font.Bold; font.features: ({ "tnum": 1 }) }
        Repeater {
            model: cuento.n
            Item {
                id: cp
                required property int index
                readonly property var c: pr.caps[index] || ({ "u": [] })
                readonly property int f: Math.floor(index / cuento.cols)
                readonly property int enEsta: Math.min(cuento.cols, cuento.n - f * cuento.cols)
                readonly property real v: pr.oc(pr.seg(pr.gf, 0.06 * index, 0.06 * index + 0.34))
                x: (1150 - enEsta * cuento.an - 18 * (enEsta - 1)) / 2 + (index - f * cuento.cols) * (cuento.an + 18)
                y: (cuento.filas > 1 ? 100 + Math.max(0, (142 - cuento.al) * 0.7) : 150) + f * (cuento.al + 78) + 34 * (1 - v); width: cuento.an; height: cuento.al + 56
                readonly property bool toca: pr.paseo === index
                property real cerca: toca ? 1 : 0
                Behavior on cerca { enabled: pr.vivo; NumberAnimation { duration: 460; easing.type: Easing.InOutCubic } }
                property real apaga: pr.paseo >= 0 && !toca ? 1 : 0
                Behavior on apaga { enabled: pr.vivo; NumberAnimation { duration: 460; easing.type: Easing.InOutCubic } }
                opacity: v * (1 - 0.42 * apaga); z: toca ? 5 : cerca > 0.01 ? 4 : 0
                // (hacia dentro: la escena está recortada y la de la orilla se cortaba al crecer)
                readonly property int col: index - f * cuento.cols
                readonly property bool orilla: enEsta * cuento.an + 18 * (enEsta - 1) > 1110
                scale: 1 + (cuento.filas > 1 ? 0.11 : 0.06) * cerca
                transformOrigin: orilla && col === 0 ? (f === 0 ? Item.Left : Item.BottomLeft) : orilla && col === enEsta - 1 ? (f === 0 ? Item.Right : Item.BottomRight) : f === 0 ? Item.Center : Item.Bottom
                RectangularShadow { width: parent.width; height: cuento.al; y: 10; radius: 13; blur: 40; spread: 0; color: "#E0000000"; opacity: cp.cerca; visible: opacity > 0.01 }
                ArmadoCuadro { width: parent.width; height: cuento.al; radio: 13; entera: 1; vivo: pr.vivo; funde: 420; acerca: 2800; cuanto: 1.06; visible: hay
                    url: cp.c.u.length ? cp.c.u[(pr.vuelta + (pr.paseo > cp.index || cp.toca ? 1 : 0)) % cp.c.u.length] : ""
                    borde: 1 + cp.cerca; colorBorde: Qt.rgba(0.95 - 0.06 * cp.cerca, 0.96 - 0.27 * cp.cerca, 0.96 - 0.65 * cp.cerca, 0.25 + 0.7 * cp.cerca) }
                Rectangle { visible: !cp.c.u.length; width: parent.width; height: cuento.al; radius: 13; color: "#10FFFFFF"; border.width: 1; border.color: "#1CFFFFFF" }
                Repeater {                           // las que siguen en ese capítulo
                    model: cuento.an > 210 ? Math.max(0, cp.c.u.length - 1) : 0
                    ArmadoMini { required property int index
                        visible: index < 2 && url !== ""; opacity: 1 - cp.cerca
                        x: cp.width - 66 * (index + 1) - 8; y: cuento.al - 44; width: 60; height: 34; radio: 6; pide: 160; entera: 1; url: cp.c.u[index + 1] || ""; colorBorde: "#A6FFFFFF" }
                }
                Rectangle { y: cuento.al + 12; width: 5; height: 38; radius: 2.5; color: pr.tonos[cp.index % 6] }
                Text { x: 14; y: cuento.al + 7; width: parent.width - 14; elide: Text.ElideRight; text: cp.c.t || ""; color: pr.blanco; font.family: pr.letra; font.pixelSize: cuento.an > 200 ? 19 : 16; font.weight: Font.DemiBold }
                Dato { x: 14; y: cuento.al + 32; width: parent.width - 14; elide: Text.ElideRight; font.pixelSize: 14; color: pr.claro
                    text: pr.mmss(cp.c.seg || 0) + "  ·  " + (cp.c.n || 0) + (cp.c.n === 1 ? " plano" : " planos") + (cp.c.v && cuento.an > 200 ? "  ·  en vivo" : "") }
            }
        }
        // el video entero, cada capítulo con lo que dura
        Item {
            y: 560; width: 1150; height: 40
            Repeater {
                model: pr.caps.length
                Rectangle {
                    required property int index
                    readonly property real desde: { var s = 0; for (var i = 0; i < index; i++) s += pr.caps[i].seg; return s }
                    readonly property bool toca: pr.paseo === index
                    x: desde / cuento.dur * 1150; width: Math.max(3, (pr.caps[index] ? pr.caps[index].seg : 0) / cuento.dur * 1150 - 3) * pr.oc(pr.seg(pr.gf, 0.05 * index, 0.05 * index + 0.4))
                    height: toca ? 16 : 10; radius: height / 2; y: (10 - height) / 2; opacity: pr.paseo < 0 || toca ? 1 : 0.4
                    Behavior on height { enabled: pr.vivo; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
                    Behavior on opacity { enabled: pr.vivo; NumberAnimation { duration: 420 } }
                    color: pr.tonos[index % 6]
                }
            }
            Dato { y: 18; text: "0:00"; font.pixelSize: 14 }
            Dato { x: 1150 - width; y: 18; text: pr.mmss(cuento.dur); font.pixelSize: 14 }
        }
    }

    // ================================================================ SE ESCUCHAN
    Item {
        id: oye
        anchors.fill: parent
        opacity: pr.modo === "oye" ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { id: bOye; enabled: pr.vivo; Relevo { entra: bOye.targetValue > 0.5 } }
        readonly property bool dice: pr.frase !== null
        // el cuadro es el de quien habla mientras se leen sus palabras
        readonly property string cuadro: dice && pr.pagina && pr.frase.u ? pr.frase.u : pr.toma ? pr.toma.u : ""

        ArmadoCuadro { id: foto; x: 0; y: 34; width: 640; height: 360; radio: 18; entera: 1; vivo: pr.vivo; funde: 420; acerca: 14000; cuanto: 1.10
            url: oye.cuadro
            property bool hay: false               // hasta que llega el primero, ni el marco
            onUrlChanged: if (url !== "") hay = true
            opacity: hay ? 1 : 0; Behavior on opacity { enabled: pr.vivo; NumberAnimation { duration: 300 } } }

        Item {
            x: foto.hay || pr.toma ? 684 : 342; y: 34; width: 466; height: 360
            Dato { y: -6; text: "Escuchando tus videos"; color: pr.blanco; font.pixelSize: 22; font.weight: Font.DemiBold }
            ArmadoNumero { id: van; y: 14; valor: pr.toma ? pr.toma.n : (pr.p.van || 0); vivo: pr.vivo; dura: 300
                font.family: pr.letra; font.pixelSize: 84; font.weight: Font.Bold }
            Text { x: van.width + 14; y: 62; text: "de " + (pr.p.oye || 0); color: pr.gris; font.family: pr.letra; font.pixelSize: 28; font.weight: Font.DemiBold }
            Rectangle { y: 122; width: 466; height: 4; radius: 2; color: "#1CFFFFFF" }
            Rectangle { y: 122; height: 4; radius: 2; color: pr.oro; width: 466 * Math.min(1, (pr.toma ? pr.toma.n : (pr.p.van || 0)) / Math.max(1, pr.p.oye || 1))
                Behavior on width { enabled: pr.vivo; NumberAnimation { duration: 500; easing.type: Easing.OutCubic } } }

            // la toma que se oye…
            Item {
                y: 150; width: 466; opacity: oye.dice ? 0 : 1; visible: opacity > 0.01
                Behavior on opacity { enabled: pr.vivo; NumberAnimation { duration: 260 } }
                Text { width: 466; wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight; color: pr.blanco
                    font.family: pr.letra; font.pixelSize: 24; font.weight: Font.DemiBold; lineHeight: 1.08
                    text: pr.toma ? pr.mayus(pr.toma.x) || "Una toma de " + String(pr.toma.m || "tu evento").toLowerCase() : "" }
                Dato { y: 104; text: pr.toma ? (pr.toma.m ? pr.mayus(String(pr.toma.m).toLowerCase()) : "") + (pr.toma.d ? (pr.toma.m ? "  ·  " : "") + pr.mmss(pr.toma.d) : "") : "" }
            }
            // …o lo que se dijo en ella
            Item {
                y: 150; width: 466; opacity: oye.dice ? 1 : 0; visible: opacity > 0.01
                Behavior on opacity { enabled: pr.vivo; NumberAnimation { duration: 260 } }
                Dato { y: -4; text: pr.frase ? pr.mayus(String(pr.frase.tipo).toLowerCase()) + "  ·  " + pr.frase.seg + " s" : ""; color: pr.oro; font.pixelSize: 18; font.weight: Font.DemiBold }
                ArmadoFrase { y: 24; width: 466; letra: pr.letra; tam: 32; peso: Font.DemiBold; vivo: pr.vivo; renglones: 4
                    texto: pr.frase ? "«" + pr.frase.x + "»" : "" }
            }
        }

        // ---- cómo suena esa toma de principio a fin
        Item {
            y: 424; width: 1150; height: 132
            visible: pr.ondaB.length > 0 || pr.ondaA.length > 0
            Repeater {
                model: 96
                Rectangle {
                    required property int index
                    readonly property real e: pr.oc(pr.seg(pr.f, 0.55 * index / 96, 0.55 * index / 96 + 0.45))
                    readonly property real h: (pr.ondaA.length ? pr.ondaA[index] : 0.03) * (1 - e) + (pr.ondaB.length ? pr.ondaB[index] : 0.03) * e
                    readonly property bool habla: e > 0.5 && pr.vozB.length > 0 && pr.vozB[index] === 1
                    x: index * 12; width: 7; height: 5 + 122 * h; y: 66 - height / 2; radius: 3.5
                    color: habla ? pr.oro : "#7D9198"; opacity: habla ? 1 : 0.62
                }
            }
        }
        Row {
            y: 572; spacing: 26; visible: pr.ondaB.length > 0
            opacity: pr.f
            Row { spacing: 8; visible: pr.vozB.indexOf(1) >= 0
                Rectangle { y: 7; width: 10; height: 10; radius: 5; color: pr.oro } Dato { text: "alguien habla" } }
            Row { spacing: 8
                Rectangle { y: 7; width: 10; height: 10; radius: 5; color: "#7D9198" } Dato { text: "música y ambiente" } }
        }
        Dato { x: 1150 - width; y: 572; visible: (pr.p.claves || 0) > 0; color: pr.blanco
            text: pr.p.claves + (pr.p.claves === 1 ? " frase importante marcada" : " frases importantes marcadas") }
    }
}
