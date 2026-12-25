// (25-dic, estilo «Isla») LAS CARAS. Mientras busca, cada una que encuentra llega con su aro. Cuando ya sabe quién es quién, los novios (o quien celebra)
// se juntan en el centro y de ellos salen los hilos hasta quienes más aparecen con ellos: cada hilo, al llegar, trae su cara. Después, de una en una,
// cada cara cambia por otra de la misma persona y su hilo se enciende. Lo de verdad: datosAnalisis.personas y .caras.
import QtQuick

IslaEscena {
    id: c
    readonly property var personas: p && p.gente ? p.gente.personas : null       // {id, protas, p: [[en cuántas tomas, [cuáles]]]}
    readonly property var caras: p && p.gente ? p.gente.caras : null             // {n, c: [[imagen, en qué toma]]}
    readonly property real dura: 8600
    readonly property var gente: personas && personas.p && personas.p.length ? personas.p : null
    readonly property int protas: gente ? Math.max(1, Math.min(2, personas.protas || 1)) : 0
    readonly property int n: 8
    readonly property int hay: gente ? Math.min(protas + 6, gente.length) : Math.min(n, ((caras || {}).c || []).length)
    property int _turno: 0
    property real t: 0                           // 0-1: se juntan
    readonly property string serie: gente ? "p" + (personas.id || 0) + "_" + hay : ""
    onSerieChanged: if (serie !== "") { if (quieta) t = 1; else llega.restart() }
    Component.onCompleted: { if (quieta || !gente) t = gente ? 1 : 0; else llega.restart() }
    NumberAnimation { id: llega; target: c; property: "t"; from: 0; to: 1; duration: 2900; paused: running && !c.vivo }
    Timer { interval: 1900; repeat: true; running: c.vivo && !!c.gente && c.t >= 1; onTriggered: c._turno++ }
    // ---- dónde queda cada una y lo que mide
    readonly property var cielo: [[-246, -128], [246, -128], [-312, 38], [312, 38], [-186, 166], [186, 166]]
    function sitio(j) {
        if (!gente) return [-279 + 186 * (j % 4), j < 4 ? -84 : 92, 130]
        if (protas === 2 && j < 2) return [j ? 74 : -74, -6, 172]
        if (protas === 1 && j === 0) return [0, -6, 200]
        var q = cielo[(j - protas) % 6], mas = Math.max(1, gente[protas] ? gente[protas][0] : 1); return [q[0], q[1], 70 + 38 * Math.sqrt(Math.min(1, (gente[j] ? gente[j][0] : 0) / mas))]
    }
    function cual(j) {                           // la imagen de esa persona ahora: solo cambia la que le toca
        var cs = (caras || {}).c || [], q
        if (!gente) { q = cs[cs.length - 1 - (cs.length - 1 - j) % n]; return j < hay && q ? String(q[0] || "") : "" }      // (cada una que llega cambia un solo sitio)
        q = (gente[j] || [])[1] || []; if (!q.length) return ""
        var v = Math.floor((_turno + n - 1 - j) / n), x = cs[q[v % q.length]] || cs[q[0]]; return x ? String(x[0] || "") : ""
    }
    // ---- los hilos
    Rectangle {                                  // entre los novios
        readonly property real l: c.mez(210, 74, c.sale(c.t, 0.04, 0.36)) * c.k
        visible: c.protas === 2; x: c.width / 2 - l; y: c.height / 2 - 6 * c.k - height / 2; width: 2 * l; height: Math.max(1.5, 2.4 * c.k); color: "white"; opacity: 0.8 * c.sale(c.t, 0, 0.12); antialiasing: true }
    Repeater {
        model: c.gente ? Math.max(0, c.hay - c.protas) : 0
        Rectangle {
            required property int index
            readonly property var s: c.sitio(index + c.protas)
            readonly property real x0: c.protas === 2 ? (s[0] < 0 ? -74 : 74) : 0
            readonly property real f: c.suave(c.t, 0.32 + index * 0.075, 0.52 + index * 0.075)
            readonly property bool le: (c._turno + c.n - 1) % c.n === index + c.protas && c._turno > 0
            property real luz: le ? 1 : 0; Behavior on luz { NumberAnimation { duration: luz > 0.5 ? 900 : 260 } }
            transformOrigin: Item.Left; x: c.width / 2 + x0 * c.k; y: c.height / 2 - (6 + 1) * c.k; height: Math.max(1.4, 2.2 * c.k); antialiasing: true; color: "white"; opacity: (0.42 + 0.58 * luz) * Math.min(1, f * 4)
            width: Math.hypot(s[0] - x0, s[1] + 6) * c.k * f; rotation: Math.atan2(s[1] + 6, s[0] - x0) * 180 / Math.PI
        }
    }
    // ---- las caras
    Repeater {
        model: c.n
        Item {
            id: u
            required property int index
            readonly property bool esta: index < c.hay
            readonly property bool suyo: c.gente !== null && index < c.protas
            readonly property var s: c.sitio(index)
            readonly property real f: !c.gente ? 1 : suyo ? c.sale(c.t, 0, 0.2) : c.sale(c.t, 0.47 + (index - c.protas) * 0.075, 0.66 + (index - c.protas) * 0.075)
            readonly property real aparta: suyo && c.protas === 2 ? 136 * (1 - c.sale(c.t, 0.04, 0.36)) : 0
            property real nace: esta ? 1 : 0; Behavior on nace { enabled: !c.quieta; NumberAnimation { duration: 520; easing.type: Easing.OutQuint } }
            property real aro: 0                 // la recién encontrada: su aro se cierra sobre ella
            NumberAnimation { id: busca; target: u; property: "aro"; from: 1; to: 0; duration: 760; easing.type: Easing.OutQuint }
            readonly property string cara: esta ? c.cual(index) : ""
            onCaraChanged: if (!c.gente && cara !== "" && !c.quieta && c.vivo) busca.restart()
            width: s[2] * c.k; height: width; z: suyo ? 30 - index : 10; opacity: Math.min(1, f * 2) * nace; visible: opacity > 0.004; scale: (0.72 + 0.28 * f) * (0.84 + 0.16 * nace)
            x: c.width / 2 + (s[0] + (index ? aparta : -aparta)) * c.k - width / 2; y: c.height / 2 + s[1] * c.k - height / 2
            Rectangle { anchors { fill: parent; margins: -(u.suyo ? 5 : 3.5) * c.k - u.aro * 26 * c.k } radius: width / 2; color: u.aro > 0.01 ? "transparent" : "white"; border { width: (u.suyo ? 5 : 3.5) * c.k; color: "white" } antialiasing: true; opacity: 1 - 0.5 * u.aro }
            IslaFoto { anchors.fill: parent; radio: width / 2; foco: Qt.point(0.5, 0.5); lado: 220; viva: false; funde: 460; fuente: u.index < c.carga ? u.cara : "" }
        }
    }
}
