// (23-dic, mejora 2822; la persona: «que sea más sincronizado con datos reales») LO QUE DICEN: mientras Whisper escucha las
// voces, la toma que lleva la última frase que acaba de escribir; si no hay ninguna esperando, la que tiene AHORA en el oído y,
// mientras arranca (más de un minuto), por donde más se habla. Los datos: datos_analisis._Obra (_voz, _pon_voz, _cita).
// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») UNA frase, la más sentida de esa toma, como un subtítulo
// sobre la imagen: cada palabra se enciende a su compás mientras la cabeza cruza ese trozo de la onda y el micrófono late. Alrededor del
// micrófono, cuánto se habla en la toma; al otro lado, lo que va juntando: corazones, brindis, palabras de fe.
import QtQuick
import QtQuick.Effects

Item {
    id: vz
    property var pagina: null
    property var dia: null             // AnalisisDia: cada toma sale de su hora y vuelve a ella
    property var va: null              // {id, i, foto, luz, img, f: cuánto se habla (0-1), pal: [palabras], a, b: qué trozo de la toma, ms, icono, color, pista}
    property var grande: null          // {id, url}: ese cuadro, sacado del video a tamaño de pantalla (llega un segundo después)
    onGrandeChanged: if (grande && va && grande.id === va.id) visor.muestra(grande.url, va.id, va.i)
    property var cuentas: null         // {k, n, de: [[dibujo, color, qué es, tomas]], marcas, pista}
    property bool vivo: false
    property bool quieta: false
    property string familia: "Segoe UI"
    readonly property color oro: "#E2B04F"
    readonly property bool anima: vivo && !quieta
    readonly property int tomaDe: va ? va.i : -1
    readonly property var marcas: cuentas && cuentas.marcas ? cuentas.marcas : []
    readonly property string luz: va ? va.luz : ""      // (por su archivo: la página la pide desde otro hilo)
    readonly property real fw: 811
    readonly property real fh: 456
    readonly property var pal: va && va.pal ? va.pal : []
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function oc(g) { return 1 - Math.pow(1 - g, 3) }
    function ob(g) { var u = g - 1; return 1 + 2.7 * u * u * u + 1.7 * u * u }

    property real f: 1                 // de la primera a la última palabra (o, sin frase, la onda de punta a punta)
    property real toque: 0             // el golpe de cada palabra
    property int van: 0
    onVaChanged: pon()
    Component.onCompleted: pon()
    function pon() {
        if (!va) return
        if (va.foto) visor.muestra(va.foto, va.id, va.i); else visor.sinFoto(va.id, va.i)
        corre.stop(); van = 0
        if (!anima) { f = 1; return }
        f = 0; corre.restart()
    }
    onVivoChanged: if (vivo && va && f === 1 && !corre.running && pal.length) pon()      // (llegó con la escena aún escondida: se dice al salir)
    SequentialAnimation {
        id: corre
        PauseAnimation { duration: vz.pal.length ? 620 : 120 }
        NumberAnimation { target: vz; property: "f"; from: 0; to: 1; duration: vz.va ? vz.va.ms : 1000 }
    }
    onFChanged: {
        var n = pal.length ? Math.min(pal.length, Math.floor(f * pal.length + 0.999)) : 0
        if (n !== van) { van = n; if (anima && n > 0) golpea.restart() }
    }
    SequentialAnimation { id: golpea
        NumberAnimation { target: vz; property: "toque"; to: 1; duration: 70; easing.type: Easing.OutQuad }
        NumberAnimation { target: vz; property: "toque"; to: 0; duration: 420; easing.type: Easing.OutCubic } }

    AnalisisFoto {
        id: visor
        x: (vz.width - vz.fw) / 2; y: 2; z: nace < 1 ? 20 : 0; width: vz.fw; height: vz.fh; radio: 18
        cinta: vz.dia; vivo: vz.anima; velo: vz.pal.length ? 0.5 : 0
        Behavior on velo { enabled: vz.anima; NumberAnimation { duration: 300 } }
        Pista { texto: vz.va ? vz.va.pista || "" : "" }
        // ---- la frase: cada palabra ya tiene su sitio y solo se enciende
        Row {
            z: 5; anchors.horizontalCenter: parent.horizontalCenter; y: parent.height - 84; spacing: 11
            scale: Math.min(1, (visor.width - 80) / Math.max(1, implicitWidth))
            Repeater {
                model: vz.pal.length
                Text {
                    required property int index
                    readonly property real g: vz.quieta ? 1 : vz.oc(vz.seg(vz.f * vz.pal.length, index, index + 0.9))
                    text: vz.pal[index] || ""; color: "#FFFFFF"; opacity: g; transform: Translate { y: 12 * (1 - g) }
                    font.family: vz.familia; font.pixelSize: 37; font.weight: Font.Bold; font.letterSpacing: -0.4
                }
            }
        }
        // qué es: el corazón, la copa, la iglesia…
        Image {
            z: 5; anchors.horizontalCenter: parent.horizontalCenter; y: parent.height - 136; width: 38; height: 38; visible: vz.pal.length > 0
            scale: vz.quieta ? 1 : Math.max(0, vz.ob(vz.seg(vz.f, 0, 0.18))) * (1 + 0.16 * vz.toque)
            source: vz.va && vz.va.icono ? "image://icono/" + vz.va.icono + "/" + String(vz.va.color).slice(1).toUpperCase() + "/23" : ""; sourceSize: Qt.size(76, 76); smooth: true
        }
    }

    // ---- cómo suena: su volumen medido; en oro, donde alguien habla. La cabeza cruza el trozo de la frase
    Item {
        id: onda
        x: 75; y: visor.y + vz.fh + 13; width: 1000; height: 78
        readonly property real pos: !vz.va ? 0 : vz.pal.length ? vz.va.a + (vz.va.b - vz.va.a) * vz.f : vz.f * 1.02
        Image { id: dibujo; visible: false; cache: false; source: vz.va ? vz.va.img : "" }      // (de memoria, image://analisis: nunca «asynchronous»)
        ShaderEffect {
            width: parent.width; height: 78 + 14; blending: true; visible: dibujo.status === Image.Ready
            readonly property var hoja: dibujo
            readonly property real pos: onda.pos
            readonly property real corte: 78 / 92
            readonly property real apagada: vz.pal.length ? 0.5 : 0.16
            readonly property real salta: vz.f >= 1 ? 0 : vz.pal.length ? 0.35 + 1.3 * vz.toque : 1
            fragmentShader: "analisis_onda.frag.qsb"
        }
        Rectangle {                     // el trozo que se dice
            visible: vz.pal.length > 0 && dibujo.status === Image.Ready; x: vz.va ? vz.va.a * onda.width - 4 : 0; width: vz.va ? Math.max(12, (vz.va.b - vz.va.a) * onda.width + 8) : 0
            y: -3; height: 84; radius: 7; color: "#1AFFFFFF"; border.width: 1.4; border.color: vz.va ? vz.va.color : vz.oro; opacity: vz.oc(vz.seg(vz.f, 0, 0.15))
        }
    }

    // ---- cuánto se habla en ella, alrededor del micrófono, que late con cada palabra
    Item {
        width: 104; height: 104; x: (visor.x - width) / 2; y: visor.y + (vz.fh - height) / 2; visible: vz.va !== null
        Rectangle { anchors.centerIn: parent; width: 104 + 26 * vz.toque; height: width; radius: width / 2; color: "transparent"; border.width: 2; border.color: vz.oro; opacity: 0.55 * vz.toque; visible: vz.toque > 0.01 }
        Arco { anchors.fill: parent; grosor: 6; color: "white"; opacity: 0.15; barrido: 360 }
        Arco { anchors.fill: parent; grosor: 6; color: vz.oro; barrido: 360 * lleva
            property real lleva: vz.va ? vz.va.f : 0
            Behavior on lleva { enabled: vz.anima; NumberAnimation { duration: 700; easing.type: Easing.OutCubic } } }
        Image { anchors.centerIn: parent; width: 50; height: 50; scale: 1 + 0.18 * vz.toque; source: "image://icono/microfono/F4F5F5/30"; sourceSize: Qt.size(100, 100); smooth: true }
        Pista { texto: vz.cuentas ? vz.cuentas.pista || "" : "" }
    }
    // ---- lo que va juntando
    Column {
        id: juntas
        readonly property var de: vz.cuentas && vz.cuentas.de ? vz.cuentas.de : []
        x: visor.x + vz.fw + 44; anchors.verticalCenter: visor.verticalCenter; spacing: 30
        Repeater {
            model: juntas.de.length
            Dato {
                required property int index
                readonly property var q: juntas.de[index] || ["", "#FFFFFF", "", 0]
                icono: q[0]; tinte: String(q[1]).slice(1).toUpperCase(); valor: q[3]; pista: q[2]; tam: 40; letra: vz.familia; vivo: vz.anima
            }
        }
    }
}