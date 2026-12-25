// (25-dic, la persona: «agrega más motions grafic») LO QUE DURA CADA VIDEO, a su medida: una raya con un trozo por duración, en el orden de los
// botones. Al elegir una, su trozo se llena desde la izquierda y tarda según lo que mide: 1 minuto junto a 30 se VE.
import QtQuick

Item {
    id: l
    property var salidas: []                     // [{txt: «1», «2:55», «30»; si}]
    property real k: 1
    property bool vivo: true
    readonly property real aire: 6
    function minutos(s) { var q = String(s).split(":"); return (Number(q[0]) || 0) + (Number(q[1]) || 0) / 60 }
    readonly property var trozos: {              // [dónde empieza, cuánto mide] en px de 1600×900
        var n = salidas.length, w = [], s = 0, r = [], x = 0, j, libre = width / Math.max(0.01, k) - aire * (n - 1), corto = 9
        for (j = 0; j < n; j++) { w.push(minutos(salidas[j].txt)); s += w[j] }
        for (j = 0; j < n; j++) w[j] = Math.max(corto, libre * w[j] / Math.max(0.01, s))
        s = w.reduce(function (a, b) { return a + b }, 0)
        for (j = 0; j < n; j++) { r.push([x, w[j] * libre / Math.max(1, s)]); x += r[j][1] + aire }
        return r }
    height: 7 * k
    Repeater { model: l.salidas.length
        Rectangle {
            id: u; required property int index
            readonly property var q: l.trozos[index] || [0, 9]
            readonly property bool si: !!(l.salidas[index] || {}).si
            property real lleno: si ? 1 : 0
            Behavior on lleno { enabled: l.vivo; NumberAnimation { duration: u.si ? 320 + 1.9 * u.q[1] : 260; easing.type: Easing.OutQuart } }
            x: q[0] * l.k; width: q[1] * l.k; height: l.height; radius: height / 2; color: "#2C2C31"; antialiasing: true
            Rectangle { height: parent.height; width: Math.max(height, parent.width * u.lleno); radius: height / 2; color: "white"; antialiasing: true; opacity: Math.min(1, u.lleno * 6) } } }
}
