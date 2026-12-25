// (24-dic) LO QUE SIGNIFICA UN DIBUJO, solo para el lector de pantalla y para quien lea el código: NO enseña nada. La persona, 1-dic:
// «no me gusta que al pasar el mouse en cualquier cosa salga información» (piezas.py apaga igual los globos de Qt). Si algo no se
// entiende sin leerlo, el dibujo está mal o le toca UNA palabra a la vista.
//   Pista { texto: "personas distintas" }        dentro de la pieza que explica (letra, tam, abajo y activa ya no hacen nada)
import QtQuick

Item {
    property string texto: ""
    property string letra: ""
    property real tam: 15
    property bool abajo: false
    property bool activa: true
    anchors.fill: parent
    Accessible.role: Accessible.StaticText
    Accessible.name: qsTr(texto)
    Accessible.ignored: texto === ""
}
