// (25-dic, estilo «Isla») Una pieza de la página: llega en su turno (n), subiendo un poco.
import QtQuick

Item {
    id: l
    property var pg: null
    property int n: 0
    readonly property real f: pg ? pg.g(n) : 1
    opacity: f
    transform: Translate { y: (1 - l.f) * 26 * (l.pg && l.pg.i ? l.pg.i.k : 1) }
}
