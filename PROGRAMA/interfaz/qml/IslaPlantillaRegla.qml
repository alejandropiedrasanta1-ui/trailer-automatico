// (25-dic, estilo «Isla») CÓMO CORTA UNA PLANTILLA: cada raya, un corte; el punto las recorre AL PASO DE VERDAD (tarda lo que dura) y `n` dice
// cuántas lleva: quien enseña fotos cambia justo ahí. Las que no traen cortes (los sacan de cada evento) llevan una raya por minuto (o cada
// 5 s) y 2,6 s de una a otra. Al cambiar de plantilla, las rayas viajan a su sitio nuevo: ni se borran ni aparecen.
import QtQuick

Item {
    id: regla
    property var plantilla: ({})                 // {nombre, dur, cortes: de 0 a 1}
    property bool vivo: true
    property real k: 1
    property real baja: 15                       // alto de la raya: por pasar y ya pasada
    property real alta: 26
    property real bola: 15
    property int n: 0                            // por qué corte va
    property real f: 0                           // por dónde va, de 0 a 1
    property real p: 1                           // de las rayas de antes a las de ahora
    property var _marcas: []
    property var _de: []
    property var _a: []
    property real _vuelta: 15000
    property string _es: ""
    property bool _harta: false                  // a los 2 min de verla, quieta: no toda la noche
    readonly property int _cuantas: Math.max(_de.length, _a.length)
    function _pos(j) {
        if (!_de.length || !_a.length || j >= _cuantas) return 0
        var d = _de[Math.floor(j * _de.length / _cuantas)]
        return d + (_a[Math.floor(j * _a.length / _cuantas)] - d) * p
    }
    function _pon() {
        var q = plantilla || ({}), c = q.cortes || [], s = Number(q.dur) || 0, es = (q.nombre || "") + "|" + c.length + "|" + s, m = [], j
        if (es === _es) return                   // (los datos llegan otra vez con cada cosa que se pulsa)
        var primera = _es === ""
        if (c.length) for (j = 0; j < c.length; j++) m.push(Number(c[j]))
        else if (s > 0) { var t = s >= 300 ? Math.round(s / 60) : Math.max(4, Math.round(s / 5)); for (j = 1; j < t; j++) m.push(j / t) }
        var cada = Math.ceil(m.length / 120), rayas = m.filter(function (x, y) { return y % cada === 0 }), antes = []
        for (j = 0; j < _cuantas; j++) antes.push(_pos(j))
        recompone.stop(); vuelve.stop()
        _es = es; _harta = false; n = 0; _marcas = m; _vuelta = Math.max(1000, c.length ? s * 1000 : (m.length + 1) * 2600)
        _a = rayas; _de = antes.length ? antes : rayas
        if (vivo && !primera) { p = 0; vuelve.start(); recompone.start() } else { p = 1; f = 0; _de = rayas }
    }
    onPlantillaChanged: _pon()
    Component.onCompleted: _pon()
    onFChanged: {
        if (vuelve.running) return
        var j = n; if (j > 0 && f < _marcas[j - 1]) j = 0
        while (j < _marcas.length && f >= _marcas[j]) j++
        if (j !== n) { n = j; if (j > 0 && vivo) { _ultimo = _marcas[j - 1]; pega.restart() } }
    }
    // en cada corte, un golpe que se abre por las rayas de al lado y se apaga
    property real late: 0
    property real _ultimo: -1
    NumberAnimation { id: pega; target: regla; property: "late"; from: 1; to: 0; duration: 460; easing.type: Easing.OutCubic }
    onVivoChanged: if (vivo) _harta = false; else { vuelve.stop(); recompone.stop(); p = 1; _de = _a; f = 0; n = 0; pega.stop(); late = 0 }
    NumberAnimation { id: recompone; target: regla; property: "p"; from: 0; to: 1; duration: 760; easing.type: Easing.OutQuint; onFinished: regla._de = regla._a }
    NumberAnimation { id: vuelve; target: regla; property: "f"; to: 0; duration: 620; easing.type: Easing.OutQuint }
    // por el reloj y no por los cuadros pintados (MEDIDO: con el equipo a tope, una animación de siempre iba un 15 % más lenta que el video)
    FrameAnimation { id: avanza; running: regla.vivo && !regla._harta && !vuelve.running && regla._marcas.length > 0
        property real salio: 0
        onRunningChanged: salio = Date.now()
        onTriggered: { var va = Math.max(0, Date.now() - salio); regla.f = (va % regla._vuelta) / regla._vuelta; if (va > 120000) regla._harta = true } }

    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: Math.max(1, 2 * regla.k); radius: height / 2; color: "white"; opacity: 0.24 }
    Repeater { model: regla._cuantas
        Rectangle {
            required property int index
            readonly property real en: regla._pos(index)
            readonly property bool pasada: regla.f > en
            property real alza: pasada ? 1 : 0; Behavior on alza { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
            readonly property real lejos: (en - regla._ultimo) * regla.width / Math.max(0.01, regla.k) / 15
            readonly property real golpe: regla.late > 0 && Math.abs(lejos) < 3 ? regla.late * Math.exp(-lejos * lejos) : 0
            x: en * regla.width - width / 2; anchors.verticalCenter: parent.verticalCenter; width: Math.max(1.5, 2.6 * regla.k); height: (regla.baja + (regla.alta - regla.baja) * alza + regla.alta * 0.62 * golpe) * regla.k
            radius: width / 2; antialiasing: true; color: "white"; opacity: Math.min(1, 0.4 + 0.6 * alza + golpe * 0.6) } }
    Rectangle { width: regla.bola * (1 + 0.28 * regla.late) * regla.k; height: width; radius: width / 2; antialiasing: true; color: "white"; x: regla.f * regla.width - width / 2; anchors.verticalCenter: parent.verticalCenter }
}
