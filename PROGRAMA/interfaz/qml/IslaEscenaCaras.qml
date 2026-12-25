// (25-dic, estilo «Isla») LAS CARAS que reconoce: llegan de toda la foto y se juntan en una fila, como en un retrato de familia: en medio, en
// grande, los novios (o quien celebra) y, a los lados, quienes más salen. Mientras aún no sabe quién es quién, las últimas que encontró, iguales.
// Después, de una en una, cada cara cambia por otra de la misma persona. Se mueve solo al llegar algo.
import QtQuick

Item {
    id: c
    property real k: 1
    property string familia: ""
    property var personas: null          // datos_analisis: {id, protas, p: [[en cuántas tomas, [cuáles]]]}
    property var caras: null             // {n, c: [[imagen, en qué toma]]}
    property bool vivo: true
    property bool quieta: false
    readonly property int n: 8
    readonly property var gente: personas && personas.p && personas.p.length ? personas.p : null
    readonly property int protas: gente ? Math.max(1, Math.min(2, personas.protas || 1)) : 0
    readonly property int hay: gente ? Math.min(n, gente.length) : Math.min(n, ((caras || {}).c || []).length)
    property int _turno: 0
    // ---- cuánto mide cada una y dónde queda, del centro hacia afuera: [x del centro, lado]
    readonly property var sitios: {
        var L = [], j, v, junto = 12, iz = junto / 2, de = -junto / 2
        var lados = protas === 2 ? [164, 164, 104, 104, 82, 82, 66, 66] : protas === 1 ? [188, 112, 112, 88, 88, 70, 70, 70] : [96, 96, 96, 96, 96, 96, 96, 96]
        for (j = 0; j < hay; j++) {
            v = lados[j]
            if (j === 0 && protas === 1) { L.push([0, v]); iz = junto - v / 2; de = v / 2 - junto }
            else if ((j + (protas === 1 ? 1 : 0)) % 2 === 0) { L.push([iz - v / 2, v]); iz += junto - v }
            else { L.push([de + v / 2, v]); de += v - junto }
        }
        var c0 = (iz + de) / 2; return L.map(function (q) { return [q[0] - c0, q[1]] })
    }
    readonly property string serie: gente ? "p" + (personas.id || 0) + "_" + hay : ""
    property real junta: 0
    onSerieChanged: if (serie !== "") { if (quieta) junta = 1; else llega.restart() }
    Component.onCompleted: { if (quieta || !gente) junta = 1; else llega.restart() }
    NumberAnimation { id: llega; target: c; property: "junta"; from: 0; to: 1; duration: 1500; easing.type: Easing.OutQuart }
    Timer { interval: 2400; repeat: true; running: c.vivo && !!c.gente && c.junta >= 1; onTriggered: c._turno++ }
    function cual(j) {                   // la imagen de esa persona ahora: solo cambia la que le toca
        var cs = (caras || {}).c || [], q
        if (!gente) { q = cs[cs.length - 1 - (cs.length - 1 - j) % n]; return j < hay && q ? String(q[0] || "") : "" }      // (cada una que llega cambia un solo sitio)
        q = (gente[j] || [])[1] || []; if (!q.length) return ""
        var v = Math.floor((_turno + n - 1 - j) / n), x = cs[q[v % q.length]] || cs[q[0]]; return x ? String(x[0] || "") : ""
    }
    Repeater {
        model: c.n
        Item {
            id: u
            required property int index
            readonly property bool esta: index < c.hay
            readonly property var s: c.sitios[index] || [0, 60]
            readonly property real f: Math.max(0, Math.min(1, c.junta * 1.35 - index * 0.05))
            readonly property real dx: Math.sin(index * 2.4 + 0.7) * 330
            readonly property real dy: Math.cos(index * 3.1 + 0.4) * 170
            property real nace: esta ? 1 : 0
            Behavior on nace { enabled: !c.quieta; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
            width: s[1] * c.k; height: width; z: 20 - index
            x: c.width / 2 + (s[0] + dx * (1 - f)) * c.k - width / 2; y: c.height / 2 + dy * (1 - f) * c.k - height / 2
            opacity: Math.min(1, f * 2.5) * nace; visible: opacity > 0.004; scale: (0.7 + 0.3 * f) * (0.8 + 0.2 * nace)
            Behavior on x { enabled: c.junta >= 1 && !c.gente && !c.quieta; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
            Rectangle { anchors { fill: parent; margins: -(u.index < c.protas ? 5 : 3.5) * c.k } radius: width / 2; color: "white"; antialiasing: true }
            IslaFoto { anchors.fill: parent; radio: width / 2; foco: Qt.point(0.5, 0.5); lado: 200; viva: false; funde: 500; fuente: u.esta ? c.cual(u.index) : "" }
        }
    }
}
