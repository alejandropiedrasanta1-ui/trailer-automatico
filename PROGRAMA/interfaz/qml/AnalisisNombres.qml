// (22-dic, mejora 2615) LOS NOMBRES: al terminar de verlo todo, cada archivo cambia su nombre de cámara por el que se ganó: su
// momento, si es toma principal o de apoyo, y si no sirve. Los de verdad (la línea «@dia» del análisis, ya renombrado):
// datos_analisis._Obra._manda_nombres.
// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») Antes era una lista de nombres que se escribían. Ahora
// cada toma pasa por delante, recibe el sello de su momento (y la estrella, si es de las principales) y vuela a su hora del día; la que
// no sirve se queda sin color y cae. A la izquierda, cuántas van.
import QtQuick
import QtQuick.Effects

Item {
    id: no
    property var pagina: null
    property var dia: null             // AnalisisDia: ahí aterriza cada una
    property var nombres: null         // {id, n, f: [[cuadro, momento (M I F), principal, no sirve, toma, «antes → ahora», de pie, su archivo]]}
    property bool vivo: false
    property bool quieta: false
    property string familia: "Segoe UI"
    readonly property bool anima: vivo && !quieta
    readonly property var f: nombres && nombres.f ? nombres.f : []
    property real pos: 0               // cuántos van
    readonly property int van: Math.max(0, Math.min(f.length - 1, Math.floor(pos)))
    readonly property int tomaDe: f.length ? f[van][4] : -1
    readonly property string luz: f.length ? f[van][7] : ""      // (por su archivo: la página la pide desde otro hilo)
    readonly property var colores: ({ M: "9B7BF2", I: "2FBF71", F: "E46FA8" })
    readonly property var dibujos: ({ M: "pincel", I: "iglesia", F: "fiesta" })      // datos_analisis.ICONO_MOMENTO
    readonly property real cx: 540
    readonly property real cy: 278
    property int idVisto: -1
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function mix(a, b, g) { return a + (b - a) * g }
    function io(g) { return g < 0.5 ? 4 * g * g * g : 1 - Math.pow(-2 * g + 2, 3) / 2 }
    function ob(g) { var u = g - 1; return 1 + 2.7 * u * u * u + 1.7 * u * u }
    // cada una: primero llega al centro (y la siguiente se arrima), después recibe su sello y se va
    readonly property real lugar: Math.floor(pos) + io(seg(pos - Math.floor(pos), 0, 0.34))
    onNombresChanged: empieza()
    Component.onCompleted: empieza()
    onVivoChanged: if (vivo && f.length && pos === 0) empieza()
    function empieza() {
        var n = nombres && nombres.f ? nombres.f.length : 0      // (de «nombres»: al cambiar, «f» es aún la lista de antes)
        if (!n) return
        if (idVisto >= 0 && pos > 0) return
        idVisto = nombres.id
        if (quieta || !vivo) { pos = quieta ? n - 0.4 : 0; return }
        corre.to = n; corre.duration = 1080 * n
        corre.restart()
    }
    NumberAnimation { id: corre; target: no; property: "pos"; from: 0 }

    // ---- cuántos llevan ya su nombre
    Dato {
        x: 34; y: no.cy - height / 2; icono: "etiqueta"; tam: 58; letra: no.familia; vivo: no.anima; pista: "Archivos con su nombre nuevo"
        valor: no.nombres ? Math.min(no.nombres.n, Math.round(no.nombres.n * Math.min(1, no.lugar / Math.max(1, no.f.length)))) : 0
    }
    Repeater {
        model: no.f.length
        Item {
            id: ca
            required property int index
            readonly property var q: no.f[index] || ["", "", 0, 0, -1, "", 0, ""]
            readonly property real d: no.pos - index                       // 0 = le toca · 1 = le toca a la siguiente
            readonly property real espera: index + 1 - no.lugar            // en la fila: 0 al centro · 1 la siguiente · 2 la que sigue
            readonly property real sella: no.quieta ? 1 : no.seg(d, 0.36, 0.60)
            readonly property bool mala: q[3] === 1
            readonly property real v: no.quieta ? 0 : no.seg(d, 0.92, 1.34)      // se va cuando la siguiente ya viene: vuela a su hora o, si no sirve, cae
            readonly property real s: espera > 0 ? no.mix(1, alta ? 0.4 : 0.44, Math.min(1, espera)) : 1
            readonly property point meta: v > 0 && !mala && no.dia && q[4] >= 0 ? no.dia.mapToItem(no, no.dia.centro(q[4]).x, no.dia.centro(q[4]).y) : Qt.point(no.cx, 640)
            readonly property real k: no.io(v)
            visible: espera < 2.6 && v < 1 && (!no.quieta || index === no.van)
            readonly property bool alta: q[6] === 1                        // una toma de pie, en una tarjeta de pie
            width: alta ? 250 : 560; height: alta ? 444 : 315; z: 100 - index
            x: no.mix(no.cx + (espera <= 0 ? 0 : espera <= 1 ? 432 * espera : 432 + 262 * (espera - 1)), meta.x, mala ? 0 : k) - width / 2
            y: no.mix(no.cy, meta.y, mala ? 0 : k) - height / 2 - (mala ? 0 : 60 * Math.sin(Math.PI * k)) + (mala ? 420 * v * v : 0)
            scale: s * (mala ? 1 : no.mix(1, 0.035, k)); rotation: mala ? 13 * v : 0
            opacity: (mala ? 1 - no.seg(v, 0.35, 0.8) : 1 - no.seg(v, 0.86, 1)) * (espera <= 1 ? 1 : 1 - no.seg(espera, 1, 2.1)) * no.mix(1, 0.55, Math.min(1, Math.max(0, espera)))
            onVChanged: if (v >= 1 && !mala && no.anima && no.dia && q[4] >= 0) no.dia.destella(q[4])
            RectangularShadow { y: 12; width: parent.width; height: parent.height; radius: 18; blur: 46; spread: 0; color: "#C8000000"; opacity: 1 - ca.k }
            AnalisisMini { anchors.fill: parent; radio: 18; url: ca.visible || ca.espera > 0 && ca.espera < 3.6 ? ca.q[0] : ""; gris: ca.mala ? 0.9 * ca.sella : 0
                borde: 2; colorBorde: ca.sella > 0.5 ? (ca.mala ? "#E5534B" : "#" + (no.colores[ca.q[1]] || "F4F5F5")) : "#50FFFFFF" }
            // el sello de su momento: cae sobre ella
            Rectangle {
                width: 104; height: 104; radius: 52; x: 22; y: parent.height - 126; visible: ca.sella > 0; color: "#F00A1012"; border.width: 4
                border.color: ca.mala ? "#E5534B" : "#" + (no.colores[ca.q[1]] || "E2B04F")
                scale: no.quieta ? 1 : 1 + 1.5 * (1 - no.ob(ca.sella)); opacity: Math.min(1, 2.5 * ca.sella); rotation: -9
                Image { anchors.centerIn: parent; width: 56; height: 56; sourceSize: Qt.size(112, 112); smooth: true
                    source: ca.visible ? "image://icono/" + (ca.mala ? "x" : no.dibujos[ca.q[1]] || "etiqueta") + "/" + (ca.mala ? "E5534B" : no.colores[ca.q[1]] || "E2B04F") + "/34" : "" }
            }
            Rectangle {                 // de las principales
                readonly property real g: no.quieta ? 1 : no.seg(ca.d, 0.50, 0.70)
                width: 62; height: 62; radius: 31; x: 108; y: parent.height - 72; visible: ca.q[2] === 1 && !ca.mala && g > 0; color: "#F00A1012"; border.width: 2.4; border.color: "#E2B04F"
                scale: Math.max(0, no.ob(g))
                Image { anchors.centerIn: parent; width: 34; height: 34; source: "image://icono/estrella/E2B04F/20"; sourceSize: Qt.size(68, 68); smooth: true }
            }
            Pista { texto: ca.q[5] }
        }
    }
}