// (23-dic, mejora 2821; la persona: «por qué no unes analizar con IA y oído en una barra de progreso; mejor, y mejora la barra»)
// LA BARRA DEL TRABAJO, a escala del tiempo: un solo riel de punta a punta, y cada paso ocupa en él lo que de verdad tarda (lo
// que tardó, si ya está hecho; lo que se calcula, si no). El hecho, blanco, con su tilde y su tiempo. El que corre, de oro,
// partido en sus tramos (videos, IA, oído, juez; o cada video al armar y al renderizar), con su % y lo que le falta. Los que
// vienen, apagados, con su estimación. La cabeza de luz está donde va el trabajo y da UN latido cuando llega un dato: nada da
// vueltas sin decir nada. Todo sale de progreso.Progreso.estado: `ancho` (s), `pct`, `resta`, `est`, `tiempo` y `tramos`.
import QtQuick
import QtQuick.Effects

Item {
    id: barra
    property var pagina: null            // Trabajo.qml: sus medidas (u), colores y si algo se mueve (vivo, rindiendo)
    property var filas: null             // el ListModel de los pasos (mPasos)
    readonly property int cuantas: filas ? filas.count : 0
    readonly property bool vivo: pagina ? pagina.vivo : false
    readonly property bool suave: vivo && !pagina.rindiendo      // mientras DaVinci renderiza, cada dato salta (regla 23)
    function u(v) { return pagina ? pagina.u(v) : v }
    readonly property real margen: u(28)
    readonly property real hueco: u(7)           // entre paso y paso
    readonly property real riel: u(16)           // la altura del centro del riel

    // ---- lo que ocupa cada paso: un mínimo para leerse y, lo demás, según sus segundos
    readonly property var reparto: {
        var i, m, s, t = [], n = [], x = 0, sumaS = 0, sumaN = 0, r = []
        for (i = 0; i < cuantas; i++) {
            m = filas.get(i)
            var va = m.estado !== "saltado"
            s = va ? Math.max(1, m.ancho) : 0
            t.push(s); n.push(!va ? 0 : m.estado === "activo" || m.estado === "error" ? u(290) : u(m.estado === "hecho" ? 150 : 124))
            sumaS += s; sumaN += n[i]
        }
        var hay = 0
        for (i = 0; i < cuantas; i++) if (n[i] > 0) hay++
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
    function falta(s) { return s === -2 ? "más de lo pensado" : s < 0 ? "" : s < 60 ? "menos de 1 min" : (Math.round(s / 60) === 1 || s >= 3570 ? "falta " : "faltan ") + dura(s) }

    Repeater {
        model: barra.cuantas
        Item {
            id: paso
            readonly property var m: barra.filas.get(index)
            readonly property string e: m ? m.estado : "pendiente"
            readonly property bool corre: e === "activo" || e === "error"
            readonly property var sitio: barra.reparto[index] || ({ "x": 0, "w": 0 })
            readonly property var tramos: { var j = m ? m.tramos : ""; if (!corre || !j) return []; try { return JSON.parse(j) } catch (x) { return [] } }
            x: sitio.x; width: sitio.w; height: parent.height
            visible: width > 1
            Behavior on x { enabled: barra.suave && barra.asentada; NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
            Behavior on width { enabled: barra.suave && barra.asentada; NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
            property real lleno: e === "hecho" ? 1 : corre && m.pct >= 0 ? m.pct : 0
            Behavior on lleno { enabled: barra.suave; NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
            property real hechoF: e === "hecho" ? 1 : 0          // la tilde se dibuja al quedar hecho
            Behavior on hechoF { enabled: barra.vivo; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }

            // ---- el riel del paso: entero, o partido en sus tramos mientras corre
            Item {
                id: rielP
                readonly property int n: paso.tramos.length
                readonly property bool partido: n > 1
                readonly property real alto: paso.corre ? barra.u(8) : barra.u(5)
                y: barra.riel - alto / 2; width: parent.width; height: alto
                // tramos con su letra debajo: solo si el paso es ancho y son pocos
                readonly property bool rico: partido && n <= 4 && width >= barra.u(560)
                readonly property var partes: {
                    var t = paso.tramos, r = [], i, suma = 0, piso = [], sp = 0, h = barra.u(3), x = 0
                    if (!partido) return r
                    for (i = 0; i < n; i++) {
                        piso.push(!rico ? barra.u(10) : barra.u(116))
                        suma += Math.max(1, t[i].s); sp += piso[i]
                    }
                    var libre = width - (n - 1) * h, k = sp > libre ? libre / sp : 1
                    for (i = 0; i < n; i++) {
                        var w = piso[i] * k + Math.max(0, libre - sp) * Math.max(1, t[i].s) / suma
                        r.push({ "x": x, "w": w }); x += w + h
                    }
                    return r
                }
                // dónde va: en el primer tramo que corre (al armar y al renderizar, el video que sale)
                readonly property int corriendo: { for (var i = 0; i < n; i++) if (paso.tramos[i].e === "activo") return i; return -1 }
                // …y entre uno y otro, al pie del que sigue
                readonly property int va: { if (corriendo >= 0) return corriendo; for (var i = 0; i < n; i++) if (paso.tramos[i].e === "pendiente") return i; return -1 }
                Rectangle {                      // sin partir: el carril y lo que lleva
                    visible: !rielP.partido; anchors.fill: parent; radius: height / 2
                    color: paso.corre ? "#33E2B04F" : "#1CFFFFFF"
                    Rectangle { width: Math.max(paso.lleno > 0 ? height : 0, parent.width * paso.lleno); height: parent.height; radius: height / 2
                        color: paso.e === "hecho" ? "#E8EBEC" : paso.e === "error" ? barra.pagina.rojo : barra.pagina.oro }
                }
                Repeater {
                    model: rielP.partido ? rielP.n : 0
                    Item {
                        id: tramo
                        readonly property var d: paso.tramos[index] || ({ "n": "", "e": "pendiente", "f": 0, "d": "", "s": 0 })
                        readonly property var p: rielP.partes[index] || ({ "x": 0, "w": 0 })
                        x: p.x; width: p.w; height: rielP.height
                        Behavior on x { enabled: barra.suave && barra.asentada; NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
                        Behavior on width { enabled: barra.suave && barra.asentada; NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
                        property real f: d.f
                        Behavior on f { enabled: barra.suave; NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
                        onFChanged: if (index === rielP.va) cabeza.f = f
                        Rectangle { anchors.fill: parent; radius: height / 2; color: "#2EE2B04F" }
                        Rectangle { width: Math.max(tramo.f > 0 ? height : 0, parent.width * tramo.f); height: parent.height; radius: height / 2
                            color: paso.e === "error" ? barra.pagina.rojo : tramo.d.e === "hecho" ? "#F0D79B" : barra.pagina.oro }
                        // su nombre y su cuenta, justo debajo
                        Text {
                            visible: rielP.rico; y: barra.u(51) - rielP.y; width: parent.width; elide: Text.ElideRight
                            textFormat: Text.StyledText; font.family: barra.pagina.familia; font.pixelSize: barra.u(13)
                            readonly property string cola: tramo.d.d !== "" ? tramo.d.d : tramo.d.e === "pendiente" ? "~" + barra.dura(tramo.d.s)
                                                         : tramo.d.e === "espera" ? "después" : ""
                            text: (tramo.d.e === "activo" ? "<b>" + tramo.d.n + "</b>" : tramo.d.n) + (cola !== "" ? "&nbsp; " + cola : "")
                            color: tramo.d.e === "activo" ? "#F3D58C" : tramo.d.e === "hecho" ? "#BFC7CA" : "#7F8A8F"
                            Behavior on color { enabled: barra.vivo; ColorAnimation { duration: 260 } }
                        }
                    }
                }
                // la cabeza de luz: donde va el trabajo. Late una vez con cada dato que llega (no gira ni respira sola)
                Item {
                    id: cabeza
                    property real f: 0
                    readonly property var p: rielP.partido ? rielP.partes[rielP.va] || null : null
                    readonly property real donde: p ? p.x + p.w * f : rielP.partido ? -1 : rielP.width * paso.lleno
                    visible: paso.e === "activo" && donde >= 0 && barra.pagina.final === ""
                    x: Math.max(barra.u(2), Math.min(rielP.width - barra.u(2), donde)); y: rielP.height / 2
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
                        width: Math.min(barra.u(64), cabeza.x); height: rielP.height; x: -width; y: -height / 2; radius: height / 2
                        gradient: Gradient { orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: "#00FFF3D6" } GradientStop { position: 1; color: "#FFFFF3D6" } }
                    }
                    RectangularShadow { width: barra.u(14); height: width; x: -width / 2; y: -width / 2; radius: width / 2
                        blur: barra.u(16 + 10 * cabeza.late); spread: barra.u(1 + 2 * cabeza.late); color: Qt.rgba(1, 0.78, 0.36, 0.55 + 0.4 * cabeza.late) }
                    Rectangle { width: barra.u(12); height: width; x: -width / 2; y: -width / 2; radius: width / 2; color: "#FFF8E8"
                        scale: 1 + 0.28 * cabeza.late }
                }
            }

            // ---- su nombre y, al lado, lo que dice de él
            readonly property bool angosto: width < barra.u(300)
            ArmadoTilde { id: tilde; x: 0; y: barra.u(31); width: 18; height: 18; scale: barra.u(100) / 100 * 0.78; transformOrigin: Item.TopLeft
                tono: "#F4F5F5"; f: paso.hechoF; visible: paso.hechoF > 0.01 }
            Text {
                id: nombreT
                x: paso.hechoF > 0.01 ? barra.u(20) * paso.hechoF : 0; y: barra.u(28)
                width: Math.min(implicitWidth, paso.width - x); elide: Text.ElideRight
                text: paso.m ? paso.m.nombre : ""
                color: paso.e === "hecho" ? barra.pagina.blanco : paso.e === "activo" ? barra.pagina.oro : paso.e === "error" ? "#FF8A80" : "#8B969B"
                Behavior on color { enabled: barra.vivo; ColorAnimation { duration: 260 } }
                font.family: barra.pagina.familia; font.pixelSize: barra.u(16); font.weight: paso.corre ? Font.DemiBold : Font.Normal
            }
            Text {
                visible: paso.e === "activo"
                x: nombreT.width + barra.u(12); y: nombreT.y; width: Math.max(0, paso.width - x); elide: Text.ElideRight
                textFormat: Text.StyledText
                text: (paso.m && paso.m.pct >= 0 ? "<font color='#F4F5F5'><b>" + Math.floor(paso.m.pct * 100) + " %</b></font>" : "")
                      + (paso.m && barra.falta(paso.m.resta) !== "" && barra.pagina.final === "" ? "&nbsp;&nbsp; " + barra.falta(paso.m.resta) : "")
                color: barra.pagina.claro; font.family: barra.pagina.familia; font.pixelSize: barra.u(15)
            }
            Text {
                visible: !(paso.corre && rielP.rico)
                x: paso.e === "hecho" ? barra.u(20) : 0; y: barra.u(51); width: paso.width - x; elide: Text.ElideRight
                readonly property var t: rielP.corriendo >= 0 ? paso.tramos[rielP.corriendo] || null : null
                text: !paso.m ? "" : paso.e === "hecho" ? (paso.m.tiempo !== "" ? paso.m.tiempo : paso.m.detalle)
                      : paso.e === "pendiente" ? (paso.m.est > 0 ? "~" + barra.dura(paso.m.est) : "")
                      : t ? t.n + (t.d !== "" ? "  ·  " + t.d : "") + (rielP.n > 4 && paso.m.detalle ? "  ·  " + paso.m.detalle : "")
                      : paso.m.detalle !== "" ? paso.m.detalle : paso.m.tiempo
                color: paso.corre ? "#E9D3A2" : paso.e === "hecho" ? barra.pagina.gris : "#7F8A8F"
                font.family: barra.pagina.familia; font.pixelSize: barra.u(13)
            }
        }
    }
}
