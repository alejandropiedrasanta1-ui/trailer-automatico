// (22-dic, mejora 2618) LA NOTA que la IA le puso a un cuadro, del 1 al 10: diez trazos en redondo, encendidos los que sacó, y
// la cifra en medio. Con «va» de 0 a 1 se encienden uno tras otro y la cifra sube con ellos. Rojo, 4 o menos (el cuadro queda
// fuera); blanco, del 5 al 7; oro, 8 o más. La usan AnalisisMira y AnalisisMural.
import QtQuick

Item {
    id: anillo
    property int nota: 0
    property real va: 1
    property string familia: "Segoe UI"
    readonly property color tono: nota <= 4 ? "#E0523F" : nota >= 8 ? "#E2B04F" : "#F4F5F5"
    readonly property real lleva: Math.max(0, Math.min(1, va)) * nota
    width: 56; height: width
    Repeater {
        model: 10
        Rectangle {
            required property int index
            readonly property bool sacada: index < anillo.nota && anillo.lleva > index + 0.4
            x: (anillo.width - width) / 2; width: anillo.width * 0.195; height: anillo.width * 0.07; radius: height / 2
            antialiasing: true; color: sacada ? anillo.tono : "#38FFFFFF"
            transform: Rotation { origin.x: anillo.width * 0.0975; origin.y: anillo.width / 2; angle: index * 36 + 18 }
        }
    }
    Text {
        anchors.centerIn: parent; text: Math.max(1, Math.round(anillo.lleva)); color: anillo.tono; opacity: Math.min(1, anillo.va * 8)
        font.family: anillo.familia; font.pixelSize: anillo.width * 0.44; font.weight: Font.Bold; font.features: { "tnum": 1 }
    }
}
