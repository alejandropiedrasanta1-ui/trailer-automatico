// (23-dic, mejora 2821; la persona: «por qué no unes analizar con IA y oído en una barra de progreso; mejor, y mejora la barra»)
// LA BARRA DEL TRABAJO, a escala del tiempo: un solo riel de punta a punta, y cada paso ocupa en él lo que de verdad tarda (lo que
// tardó, si ya está hecho; lo que se calcula, si no). (24-dic, la persona: «menos texto es mejor») SE LEE SIN LETRAS: cada paso es una
// estación con su icono —apagada la que espera, de oro la que va, con su palomita la hecha— y delante su tramo de riel. El que corre,
// partido en lo suyo (los videos, la IA, el oído y el juez, con su iconito; o cada video, al armar y al renderizar). La cabeza de luz
// está donde va el trabajo y da UN latido cuando llega un dato: nada da vueltas sin decir nada. El nombre del que corre, con el mismo
// icono, está arriba. Todo sale de progreso.Progreso.estado: `ancho` (s), `pct`, `resta`, `est`, `tiempo` y `tramos`.
import QtQuick
import QtQuick.Effects

Item {
    id: barra
    property var pagina: null            // Trabajo.qml: sus medidas (u), colores y si algo se mueve (vivo, rindiendo)
    property var filas: null             // el ListModel de los pasos (mPasos)
    property bool aEscala: true          // (2821 apagada: todos los pasos miden lo mismo y ninguno se parte)
    readonly property int cuantas: filas ? filas.count : 0
    readonly property bool vivo: pagina ? pagina.vivo : false
    readonly property bool suave: vivo && !pagina.rindiendo      // mientras DaVinci renderiza, cada dato salta (regla 23)
    function u(v) { return pagina ? pagina.u(v) : v }
    readonly property real margen: u(9)
    readonly property real hueco: u(9)           // entre el riel de uno y la estación del siguiente
    readonly property real nodo: u(30)
    readonly property var iconos: ({ "analizar": "ojo", "ia": "oido", "armar": "claqueta", "revisar": "lupa", "render": "pelicula", "master": "capas" })
    readonly property var iconosTramo: ({ "Videos": "video", "IA": "brillo", "Oído": "oido", "Juez": "mazo" })

    // ---- lo que ocupa cada paso: su estación, un mínimo de riel y, lo demás, según sus segundos
    readonly property var reparto: {
        var i, m, t = [], n = [], x = 0, sumaS = 0, sumaN = 0, hay = 0, r = []
        for (i = 0; i < cuantas; i++) {
            m = filas.get(i)
            var va = m.estado !== "saltado", corre = m.estado === "activo" || m.estado === "error"
            t.push(!va ? 0 : aEscala ? Math.max(1, m.ancho) : 1)
            n.push(!va ? 0 : nodo + u(!aEscala ? 40 : corre ? 230 : 44))
            sumaS += t[i]; sumaN += n[i]
            if (va) hay++
        }
        var libre = width - 2 * margen - Math.max(0, hay - 1) * hueco, k = sumaN > libre ? libre / sumaN : 1
        for (i = 0; i < cuantas; i++) {
            var w = n[i] <= 0 ? 0 : n[i] * k + Math.max(0, libre - sumaN) * t[i] / Math.max(1, sumaS)
            r.push({ "x": margen + x, "w": Math.round(w) })
            if (w > 0) x += Math.round(w) + hueco
        }
        return r
    }
    readonly property int activa: { for (var i = 0; i < cuantas; i++) if (filas.get(i).estado === "activo") return i; return -1 }
    readonly property real xActiva: activa >= 0 && reparto[activa] ? reparto[activa].x : margen      // de aquí nace el aviso
    // la primera vez que se ve (y al cambiar el tamaño de la ventana) se pone en su sitio, sin viajar
    property bool asentada: false
    onWidthChanged: { asentada = false; asienta.restart() }
    Timer { id: asienta; interval: 420; running: true; onTriggered: barra.asentada = true }

    function dura(s) {                           // «40 s», «12 min», «1 h 05 min»
        if (s < 55) return Math.max(1, Math.round(s)) + " s"
        var m = Math.max(1, Math.round(s / 60))
        return m < 60 ? m + " min" : Math.floor(m / 60) + " h " + (m % 60 < 10 ? "0" : "") + (m % 60) + " min"
    }


    Repeater {
        model: barra.cuantas
        Item {
            id: paso
            readonly property var m: barra.filas.get(index)
            readonly property string e: m ? m.estado : "pendiente"
            readonly property bool corre: e === "activo" || e === "error"
            readonly property var sitio: barra.reparto[index] || ({ "x": 0, "w": 0 })
            readonly property var tramos: { var j = m ? m.tramos : ""; if (!corre || !j || !barra.aEscala) return []; try { return JSON.parse(j) } catch (x) { return [] } }
            // (29-dic, 3260) el paso que se acaba de hacer estalla en su estación
            property string _antes: ""
            Component.onCompleted: _antes = e
            onEChanged: { if (e === "hecho" && _antes === "activo") chispaP.da(); _antes = e }
            x: sitio.x; width: sitio.w; height: parent.height
            visible: width > 1
            Behavior on x { enabled: barra.suave && barra.asentada; NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
            Behavior on width { enabled: barra.suave && barra.asentada; NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
            property real lleno: e === "hecho" ? 1 : corre && m.pct >= 0 ? m.pct : 0
            Behavior on lleno { enabled: barra.suave; NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }

            Estallido { id: chispaP; x: barra.nodo / 2 - width / 2; anchors.verticalCenter: parent.verticalCenter; width: barra.u(190); height: width; n: 16
                vivo: barra.vivo && !barra.pagina.liviano }
            // ---- la estación: el aro de siempre (Aro.qml) con el icono del paso
            Aro {
                id: nodoA
                width: barra.nodo; height: width; anchors.verticalCenter: parent.verticalCenter
                estado: paso.e === "hecho" ? "listo" : paso.e === "error" ? "mal" : paso.e === "activo" ? "va" : "espera"
                f: 1; vivo: barra.vivo; estalla: false; grosor: Math.max(1.5, width * 0.07); bien: "#E8EBEC"
                icono: barra.iconos[paso.m ? paso.m.clave : ""] || "claqueta"
                Pista { texto: !paso.m ? "" : [paso.m.nombre].concat(paso.e === "hecho" ? [paso.m.tiempo] : paso.e === "pendiente" ? [paso.m.est > 0 ? "~" + barra.dura(paso.m.est) : ""]
                                   : [paso.m.pct >= 0 ? Math.floor(paso.m.pct * 100) + " %" : ""]).filter(function (x) { return x !== "" }).join(", ") }
            }

            // ---- su riel: entero, o partido en lo suyo mientras corre
            Item {
                id: rielP
                readonly property int n: paso.tramos.length
                readonly property bool partido: n > 1
                property real alto: paso.corre ? barra.u(7) : barra.u(3)
                x: barra.nodo + barra.u(8); y: (parent.height - alto) / 2; width: Math.max(1, parent.width - x); height: alto
                Behavior on alto { enabled: barra.vivo; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
                // con sus iconos delante: solo «Analizar», que hace cosas distintas
                readonly property bool rico: partido && n <= 4 && width >= barra.u(300) && !!barra.iconosTramo[paso.tramos[0].n]
                readonly property real chapa: rico ? barra.u(24) : 0
                readonly property var partes: {
                    var t = paso.tramos, r = [], i, suma = 0, h = rico ? barra.u(6) : barra.u(3), x = 0, piso = rico ? chapa + barra.u(26) : barra.u(12)
                    if (!partido) return r
                    for (i = 0; i < n; i++) suma += Math.max(1, t[i].s)
                    var libre = width - (n - 1) * h, k = piso * n > libre ? libre / (piso * n) : 1
                    for (i = 0; i < n; i++) {
                        var w = piso * k + Math.max(0, libre - piso * n) * Math.max(1, t[i].s) / suma
                        r.push({ "x": x, "w": w }); x += w + h
                    }
                    return r
                }
                // dónde va: en el primer tramo que corre (al armar y al renderizar, el video que sale)…
                readonly property int corriendo: { for (var i = 0; i < n; i++) if (paso.tramos[i].e === "activo") return i; return -1 }
                // …y entre uno y otro, al pie del que sigue
                readonly property int va: { if (corriendo >= 0) return corriendo; for (var i = 0; i < n; i++) if (paso.tramos[i].e === "pendiente") return i; return -1 }
                Rectangle {                      // sin partir: el carril y lo que lleva
                    visible: !rielP.partido; anchors.fill: parent; radius: height / 2
                    color: paso.corre ? "#33E2B04F" : "#22FFFFFF"
                    Rectangle { width: Math.max(paso.lleno > 0 ? height : 0, parent.width * paso.lleno); height: parent.height; radius: height / 2
                        color: paso.e === "hecho" ? "#C9D2D5" : paso.e === "error" ? barra.pagina.rojo : barra.pagina.oro }
                }
                Repeater {
                    model: rielP.partido ? rielP.n : 0
                    Item {
                        id: tramo
                        readonly property var d: paso.tramos[index] || ({ "n": "", "e": "pendiente", "f": 0, "d": "", "s": 0 })
                        readonly property var p: rielP.partes[index] || ({ "x": 0, "w": 0 })
                        readonly property bool hecho: d.e === "hecho"
                        x: p.x; width: p.w; height: rielP.height
                        Behavior on x { enabled: barra.suave && barra.asentada; NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
                        Behavior on width { enabled: barra.suave && barra.asentada; NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
                        property real f: d.f
                        Behavior on f { enabled: barra.suave; NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
                        onFChanged: if (index === rielP.va) cabeza.f = f
                        Image {                  // qué es: la cámara, la IA, el oído, el juez
                            visible: rielP.rico
                            width: barra.u(16); height: width; x: barra.u(1); anchors.verticalCenter: parent.verticalCenter
                            readonly property string cual: barra.iconosTramo[tramo.d.n] || ""
                            source: !visible || cual === "" ? "" : "image://icono/" + cual + "/" + (tramo.d.e === "activo" ? "FFF1CF" : tramo.hecho ? "E2B04F" : "6C767A") + "/" + Math.max(8, width)
                            sourceSize: Qt.size(width * 2, height * 2); smooth: true
                            scale: tramo.d.e === "activo" ? 1.12 : 1
                            Behavior on scale { enabled: barra.vivo; NumberAnimation { duration: 320; easing.type: Easing.OutBack } }
                        }
                        Item {
                            x: rielP.chapa; width: Math.max(1, parent.width - x); height: parent.height
                            Rectangle { anchors.fill: parent; radius: height / 2; color: "#2EE2B04F" }
                            Rectangle { width: Math.max(tramo.f > 0 ? height : 0, parent.width * tramo.f); height: parent.height; radius: height / 2
                                color: paso.e === "error" ? barra.pagina.rojo : tramo.hecho ? "#F0D79B" : barra.pagina.oro }
                        }
                    }
                }
                // (29-dic, 3260) una luz recorre lo hecho hasta la cabeza cada tres segundos: el trabajo sigue vivo aunque no llegue un dato
                Item {
                    id: cometa
                    property real q: 1
                    readonly property real de: cabeza.p ? cabeza.p.x + rielP.chapa : 0
                    readonly property bool puede: barra.suave && !barra.pagina.liviano && chispaP.puede && cabeza.visible && cabeza.x - de > barra.u(40)
                    visible: q < 1 && puede; opacity: Math.sin(Math.PI * q); z: 1
                    x: de + (cabeza.x - de) * q; y: rielP.height / 2
                    Rectangle { width: Math.min(barra.u(54), cometa.x - cometa.de); height: rielP.height; x: -width; y: -height / 2; radius: height / 2
                        gradient: Gradient { orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: "#00FFFFFF" } GradientStop { position: 1; color: "#FFFFFFFF" } } }
                    Rectangle { width: barra.u(9); height: width; x: -width / 2; y: -height / 2; radius: width / 2; color: "white" }
                    NumberAnimation { id: correC; target: cometa; property: "q"; from: 0; to: 1; duration: 1000; easing.type: Easing.InOutQuad }
                    Timer { interval: 3000; repeat: true; running: cometa.puede; onTriggered: correC.restart() }
                }
                // la cabeza de luz: donde va el trabajo. Late una vez con cada dato que llega (no gira ni respira sola)
                Item {
                    id: cabeza
                    property real f: 0
                    readonly property var p: rielP.partido ? rielP.partes[rielP.va] || null : null
                    readonly property real donde: p ? p.x + rielP.chapa + (p.w - rielP.chapa) * f : rielP.partido ? -1 : rielP.width * paso.lleno
                    visible: paso.e === "activo" && donde >= 0 && barra.pagina.final === ""
                    x: Math.max(barra.u(2), Math.min(rielP.width - barra.u(2), donde)); y: rielP.height / 2; z: 2
                    onPChanged: if (rielP.va >= 0 && paso.tramos[rielP.va]) f = paso.tramos[rielP.va].f
                    // al cambiar de paso no viaja con la barra que se reparte: se apaga y se enciende en su sitio nuevo
                    property real luz: 0
                    scale: 0.4 + 0.6 * luz; opacity: luz
                    readonly property bool enciende: paso.e === "activo"
                    onEnciendeChanged: { luzA.stop(); luz = 0; if (!enciende) return; if (barra.suave) luzA.restart(); else luz = 1 }
                    Component.onCompleted: if (enciende) luz = 1
                    SequentialAnimation { id: luzA
                        PauseAnimation { duration: 620 }
                        NumberAnimation { target: cabeza; property: "luz"; to: 1; duration: 380; easing.type: Easing.OutBack } }
                    property real late: 0
                    readonly property string dato: rielP.va >= 0 && paso.tramos[rielP.va] ? rielP.va + paso.tramos[rielP.va].d : paso.m ? paso.m.detalle : ""
                    onDatoChanged: if (barra.suave && visible && !lateA.running) lateA.restart()
                    SequentialAnimation { id: lateA
                        NumberAnimation { target: cabeza; property: "late"; to: 1; duration: 160; easing.type: Easing.OutCubic }
                        NumberAnimation { target: cabeza; property: "late"; to: 0; duration: 740; easing.type: Easing.OutCubic } }
                    Rectangle {                  // la estela: el oro se enciende al llegar a ella
                        width: Math.min(barra.u(64), cabeza.x - (cabeza.p ? cabeza.p.x + rielP.chapa : 0)); height: rielP.height; x: -width; y: -height / 2; radius: height / 2
                        visible: width > 1
                        gradient: Gradient { orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: "#00FFF3D6" } GradientStop { position: 1; color: "#FFFFF3D6" } }
                    }
                    RectangularShadow { width: barra.u(14); height: width; x: -width / 2; y: -width / 2; radius: width / 2
                        blur: barra.u(16 + 10 * cabeza.late); spread: barra.u(1 + 2 * cabeza.late); color: Qt.rgba(1, 0.78, 0.36, 0.55 + 0.4 * cabeza.late) }
                    Rectangle { width: barra.u(12); height: width; x: -width / 2; y: -width / 2; radius: width / 2; color: "#FFF8E8"
                        scale: 1 + 0.28 * cabeza.late }
                }
            }
        }
    }
}
