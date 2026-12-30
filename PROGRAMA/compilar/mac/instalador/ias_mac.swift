// =============================================================================================================================
// Tráiler automático · CINEMA PRODUCTIONS
// compilar/mac/instalador/ias_mac.swift — LAS IA en el instalador de Mac (25-dic, la persona: «el instalador debe traer todas las IAs sin
// excepción… para ya no bajarlas» y «motion graphics en vez de texto»). Se compila junto con instalador_mac.swift.
//
// Quien las pone es SIEMPRE el programa recién copiado, con su tarea «poner_ias» (compilar/CONTRATO_IAS.md): aquí solo se lanza, se lee
// lo que va diciendo y se dibuja: de dónde salen (un disco o la nube) → la que va, con su icono → el programa, que las recibe. Un punto
// por IA, que se enciende al quedar puesta. Palabras, las justas: su nombre, para qué sirve, «12 de 31» y lo que falta.
//   · ANTES de copiar nada se mira si cabe todo (IA/resumen.txt, junto al .dmg).
//   · «DEJAR PARA DESPUÉS» para en 1-2 s y lo puesto se queda; volver a abrir el instalador sigue donde iba.
//   · Un fallo de las IA NUNCA deshace la instalación.
// Para verlo sin instalar nada:  instalar --demo-ia | --demo-ia-internet | --demo-ia-piezas | --demo-ia-sitio | --demo-ia-nocabe |
//                                --demo-ia-fallo
// =============================================================================================================================
import AppKit
import SwiftUI

let AMBAR = Color(242, 184, 75)
let SOBRA_IA: Int64 = 3_000_000_000          // lo que se deja libre además del programa y las IA (CONTRATO_IAS.md)
// sin una línea nueva en este rato y con el proceso vivo = colgado (TRAILER_IA_CALLADO: para probarlo sin esperar 3 min)
let CALLADO_S = Double(ProcessInfo.processInfo.environment["TRAILER_IA_CALLADO"] ?? "") ?? 180
let ESPERA_PARAR_S = 20.0                    // lo que se le da para parar en un punto bueno

// ---------------------------------------------------------------------------------------------------------------- lo que se sabe
/// Lo que hay que preguntar a la persona.
enum PreguntaIA: Equatable {
    case noCabe(falta: Int64, hace: Int64)            // antes de copiar nada
    case sinSitio(falta: Int64)
    case faltanPiezas
    case fallo(String)
}

enum RespuestaIA {
    case reintentar
    case otraCarpeta(String)
    case despues
}

struct EstadoIA {
    var visible = false                      // su escena está puesta
    var dejando = false                      // se pidió dejarlas para después: está parando
    var listas = false
    var va = 0                               // «12 de 31»
    var de = 0
    var id = ""
    var simbolo = "brain.head.profile"
    var nombre = ""
    var paraQue = ""
    var puestos: Int64 = 0
    var total: Int64 = 0
    var porSegundo: Int64 = 0
    var faltan = -1                          // segundos; -1 = no se sabe
    var internet = false
    var pregunta: PreguntaIA?

    var fraccion: Double { return listas ? 1 : (total > 0 ? min(1, max(0, Double(puestos) / Double(total))) : 0) }
    var cuenta: String {
        if de == 0 { return "" }
        let velocidad = internet && !listas && porSegundo > 0 ? "  ·  \(max(1, porSegundo / 1_000_000)) MB/s" : ""
        return "\(min(va, de)) de \(de)" + velocidad
    }
}

func gigas(_ b: Int64) -> String {
    let g = Double(max(0, b)) / 1e9
    if g >= 10 { return "\(Int(g.rounded(.up))) GB" }
    return String(format: "%.1f GB", g).replacingOccurrences(of: ".", with: ",")
}

func rato(_ s: Int) -> String {
    if s < 0 { return "" }
    if s < 60 { return "menos de 1 min" }
    let m = Int((Double(s) / 60).rounded(.up))
    return m < 60 ? "\(m) min" : "\(m / 60) h \(m % 60) min"
}

/// La carpeta donde está el .dmg del que se abrió este instalador (las piezas suelen venir a su lado), o nil. No sirve la ruta de esta app:
/// el disco montado no es esa carpeta, y macOS puede abrirla desde una copia escondida («translocation»). Con dos instaladores abiertos a
/// la vez, el de esta versión.
func carpetaDelDisco(_ version: String) -> String? {
    let (codigo, datos) = ejecutar("/usr/bin/hdiutil", ["info", "-plist"])
    guard codigo == 0,
          let leido = try? PropertyListSerialization.propertyList(from: datos, options: [], format: nil),
          let raiz = leido as? [String: Any],
          let imagenes = raiz["images"] as? [[String: Any]] else { return nil }
    var otra: String?
    for im in imagenes {
        guard let ruta = im["image-path"] as? String, let partes = im["system-entities"] as? [[String: Any]] else { continue }
        for p in partes {
            guard let montado = p["mount-point"] as? String else { continue }
            let app = montado + "/" + INSTALADOR
            if !FileManager.default.fileExists(atPath: app + "/Contents/Resources/" + ZIP_APP) { continue }
            let carpeta = (ruta as NSString).deletingLastPathComponent
            if versionDe(app) == version { return carpeta }
            otra = carpeta
        }
    }
    return otra
}

/// «¿Dónde está la carpeta IA?»: el cuadro de macOS para elegirla, o nil si se cancela.
func elegirCarpetaIA() -> String? {
    let p = NSOpenPanel()
    p.canChooseDirectories = true
    p.canChooseFiles = false
    p.allowsMultipleSelection = false
    p.message = "Elige la carpeta «IA»"
    p.prompt = "Elegir"
    return p.runModal() == .OK ? p.url?.path : nil
}

/// Qué IA puede mover esta Mac: la MISMA regla que nucleo/paquete_ia.nivel(), la buena (por memoria: m8, m16 o m24). TRAILER_IA_NIVEL lo fuerza
/// (las pruebas).
func nivelDeEstaMac() -> String {
    let e = ProcessInfo.processInfo
    if let n = e.environment["TRAILER_IA_NIVEL"], !n.isEmpty { return n }
    let ram = Double(e.physicalMemory) / 1_073_741_824
    return ram < 15.5 ? "m8" : (ram >= 23.5 ? "m24" : "m16")
}

/// Lo que dice IA/resumen.txt: cuántas IA le tocan a esta Mac y cuánto ocupan puestas (mac_m16=…, ias_m16=…; sin su nivel, mac= e ias=).
struct ResumenIA {
    let carpeta: String
    let ias: Int
    let bytes: Int64
}

func resumenIA(_ junto: String?) -> ResumenIA? {
    var donde: [String] = []
    if let j = junto { donde += [j + "/IA", j, (j as NSString).deletingLastPathComponent + "/IA"] }
    donde += [HOME + "/Downloads/IA", HOME + "/Downloads"]
    // (solo discos de esta Mac: uno de red que no contesta dejaría la ventana esperando)
    for v in FileManager.default.mountedVolumeURLs(includingResourceValuesForKeys: [.volumeIsLocalKey], options: [.skipHiddenVolumes]) ?? []
    where (try? v.resourceValues(forKeys: [.volumeIsLocalKey]))?.volumeIsLocal == true && v.path != "/" {
        donde += [v.path + "/IA", v.path, v.path + "/INSTALADORES/IA"]
    }
    for d in donde {
        var claves: [String: String] = [:]
        for l in leerTexto(d + "/resumen.txt").split(whereSeparator: { $0.isNewline }) {
            let p = l.split(separator: "=", maxSplits: 1).map { $0.trimmingCharacters(in: .whitespaces) }
            if p.count == 2 { claves[p[0]] = p[1] }
        }
        let nivel = nivelDeEstaMac()
        if let b = Int64(claves["mac_" + nivel] ?? claves["mac"] ?? "") {
            return ResumenIA(carpeta: d, ias: Int(claves["ias_" + nivel] ?? claves["ias"] ?? "") ?? 0, bytes: max(0, b))
        }
    }
    return nil
}

/// El disco donde queda todo: lo que mide, lo libre al empezar y lo que va a ocupar esta instalación.
struct Disco: Equatable {
    var total: Int64
    var libres: Int64
    var hace: Int64
}

func discoDeCasa(_ hace: Int64) -> Disco { return discoDe(CASA ?? HOME, hace) }

/// (30-dic) El disco donde está esa carpeta, aunque aún no exista.
func discoDe(_ carpeta: String, _ hace: Int64) -> Disco {
    let v = try? URL(fileURLWithPath: existente(carpeta)).resourceValues(forKeys: [.volumeAvailableCapacityForImportantUsageKey, .volumeAvailableCapacityKey,
                                                                    .volumeTotalCapacityKey])
    let a = v?.volumeAvailableCapacityForImportantUsage ?? 0          // (cuenta lo que macOS puede liberar solo; a veces no lo sabe)
    return Disco(total: Int64(v?.volumeTotalCapacity ?? 0), libres: a > 0 ? a : Int64(v?.volumeAvailableCapacity ?? 0), hace: hace)
}

/// Lo que contesta `--tarea cuanto_ias`: cuántas IA faltan y cuánto ocuparán.
struct CuantoIA {
    let ias: Int
    let bytes: Int64
}

/// Lo que le falta al programa ya puesto, o nil si no sabe decirlo (uno viejo) o no contesta.
func cuantoFalta(_ app: String, _ junto: String?) -> CuantoIA? {
    let estado = NSTemporaryDirectory() + "trailer_cuanto_\(getpid()).txt"
    FileManager.default.createFile(atPath: estado, contents: Data())
    defer { try? FileManager.default.removeItem(atPath: estado) }
    let p = Process()
    p.executableURL = URL(fileURLWithPath: app + "/Contents/MacOS/TrailerAutomatico")
    p.arguments = ["--tarea", "cuanto_ias", estado] + (junto.map { [$0] } ?? [])
    p.standardInput = FileHandle.nullDevice
    p.standardOutput = FileHandle.nullDevice
    p.standardError = FileHandle.nullDevice
    guard (try? p.run()) != nil else { return nil }
    let fin = Date().addingTimeInterval(90)                    // (la primera vez que se abre, macOS revisa la app entera)
    while p.isRunning && Date() < fin { Thread.sleep(forTimeInterval: 0.1) }
    if p.isRunning {
        p.terminate()
        return nil
    }
    for l in leerTexto(estado).split(whereSeparator: { $0.isNewline }) where l.hasPrefix("OK|") {
        let c = l.split(separator: "|", omittingEmptySubsequences: false)
        if c.count > 5, let ias = Int(c[5]) { return CuantoIA(ias: ias, bytes: Int64(c[1]) ?? 0) }
    }
    return nil
}

// ---------------------------------------------------------------------------------------------------------------- la tarea
/// Corre «poner_ias» y va contando lo que dice. Se usa desde el hilo de la instalación; dejar() se llama desde la ventana.
final class TareaIA {
    enum Fin {
        case listas
        case noSabe                          // el programa es de antes de esto: se salta el paso
        case despues
        case pregunta(PreguntaIA)
    }

    let anotar: (String) -> Void
    let cambiar: (@escaping (inout EstadoIA) -> Void) -> Void      // aplica el cambio en el hilo de la ventana
    private(set) var cuantas = 0             // las que había que poner (0 = ya estaban todas)
    private let candado = NSLock()
    private var dejada = false

    init(anotar: @escaping (String) -> Void, cambiar: @escaping (@escaping (inout EstadoIA) -> Void) -> Void) {
        self.anotar = anotar
        self.cambiar = cambiar
    }

    func dejar() {
        candado.lock()
        dejada = true
        candado.unlock()
    }

    private var seDeja: Bool {
        candado.lock()
        defer { candado.unlock() }
        return dejada
    }

    /// Una línea de estado.txt (campos separados por «|»). Devuelve los campos de las que terminan: FALLO, OK y ERROR.
    @discardableResult
    func linea(_ l: String) -> [String]? {
        let p = l.split(separator: "|", omittingEmptySubsequences: false).map(String.init)
        func n(_ i: Int) -> Int64 { return i < p.count ? (Int64(p[i]) ?? 0) : 0 }
        func t(_ i: Int) -> String { return i < p.count ? p[i] : "" }
        switch t(0) {
        case "IA":
            let va = Int(n(1)), de = Int(n(2)), id = t(3), nombre = t(4), que = t(5)
            cuantas = de
            cambiar { e in
                e.visible = true
                e.va = va
                e.de = de
                e.id = id
                e.simbolo = simboloIA(id, que)
                e.nombre = nombre
                e.paraQue = que
            }
            anotar("IA \(va) de \(de): \(nombre)")
        case "BYTES":
            let puestos = n(1), total = n(2), vel = n(3), faltan = p.count > 4 ? Int(p[4]) ?? -1 : -1
            cambiar { e in
                e.puestos = puestos
                e.total = total
                e.porSegundo = vel
                e.faltan = faltan
            }
        case "FUENTE":
            let red = t(1) == "internet"
            cambiar { e in e.internet = red }
            anotar(red ? "de internet" : "de \(t(2))")
        case "AVISO":
            anotar("AVISO IA: " + p.dropFirst().joined(separator: "|"))
        case "OK":
            let todas = cuantas
            if todas > 0 {
                cambiar { e in
                    e.listas = true
                    e.va = e.de + 1
                    e.id = "listas"
                    e.simbolo = "checkmark"
                    e.nombre = todas == 1 ? "1 IA lista" : "\(todas) IA listas"
                    e.paraQue = ""
                    e.faltan = -1
                }
            }
            return p
        case "FALLO", "ERROR":
            return p
        default:                             // PROGRESO y las que aún no existen
            break
        }
        return nil
    }

    func correr(_ app: String, _ carpeta: String?) -> Fin {
        let estado = NSTemporaryDirectory() + "trailer_ias_\(getpid()).txt", parar = estado + ".parar"
        let fm = FileManager.default
        fm.createFile(atPath: estado, contents: Data())
        try? fm.removeItem(atPath: parar)
        defer {
            try? fm.removeItem(atPath: estado)
            try? fm.removeItem(atPath: parar)
        }
        let p = Process()
        p.executableURL = URL(fileURLWithPath: app + "/Contents/MacOS/TrailerAutomatico")
        p.arguments = ["--tarea", "poner_ias", estado] + (carpeta.map { [$0] } ?? [])
        p.standardInput = FileHandle.nullDevice
        p.standardOutput = FileHandle.nullDevice
        p.standardError = FileHandle.nullDevice
        anotar("poner_ias, buscando en \(carpeta ?? "los sitios de siempre")")
        do {
            try p.run()
        } catch {
            return .pregunta(.fallo("No se pudo abrir el programa"))
        }
        var leidos: UInt64 = 0
        var resto = Data()
        var vida = Date()
        var fallo: [String] = []
        var ultima: [String] = []
        func leer() {
            guard let h = FileHandle(forReadingAtPath: estado) else { return }
            defer { try? h.close() }
            guard (try? h.seek(toOffset: leidos)) != nil else { return }
            let nuevo = h.readDataToEndOfFile()
            if nuevo.isEmpty { return }
            leidos += UInt64(nuevo.count)
            vida = Date()
            resto.append(nuevo)
            while let i = resto.firstIndex(of: 10) {
                let texto = String(decoding: resto[resto.startIndex..<i], as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
                resto = Data(resto[resto.index(after: i)...])
                if let campos = linea(texto) {
                    if campos[0] == "FALLO" { fallo = campos } else { ultima = campos }
                }
            }
        }
        var pedida: Date?
        while p.isRunning {
            Thread.sleep(forTimeInterval: 0.25)
            leer()
            if seDeja && pedida == nil {
                pedida = Date()
                anotar("se dejan para después: paro en un punto bueno")
                fm.createFile(atPath: parar, contents: Data())
            }
            if let d = pedida, Date().timeIntervalSince(d) > ESPERA_PARAR_S { p.terminate() }
            if pedida == nil && Date().timeIntervalSince(vida) > CALLADO_S {
                anotar("AVISO: sin noticias en \(Int(CALLADO_S)) s: lo termino")
                p.terminate()
                p.waitUntilExit()
                return .pregunta(.fallo("Dejó de avanzar"))
            }
        }
        leer()
        anotar("poner_ias: código \(p.terminationStatus) · \(ultima.joined(separator: "|"))")
        if pedida != nil { return .despues }
        if p.terminationStatus == 0 { return .listas }
        if p.terminationStatus == 2 { return .noSabe }
        let numero: Int64 = fallo.count > 2 ? (Int64(fallo[2]) ?? 0) : 0
        let porSalida: [Int32: String] = [3: "sin_sitio", 4: "faltan_piezas", 5: "cancelado"]
        let codigo = fallo.count > 1 ? fallo[1] : (porSalida[p.terminationStatus] ?? "")
        switch codigo {
        case "sin_sitio": return .pregunta(.sinSitio(falta: numero))
        case "faltan_piezas": return .pregunta(.faltanPiezas)
        case "cancelado": return .despues
        default: return .pregunta(.fallo(ultima.count > 1 ? ultima[1] : "No se pudo terminar"))
        }
    }
}

// ---------------------------------------------------------------------------------------------------------------- el dibujo
/// El dibujo de una IA, por su id y para qué sirve.
func simboloIA(_ id: String, _ que: String) -> String {
    let t = (id + " " + que).lowercased()
    let reglas: [([String], String)] = [
        (["motor", "python"], "cpu"),
        (["música", "musica", "ritmo", "golpe", "beat"], "music.note"),
        (["voz", "habla", "whisper", "oye", "oído", "oido", "sonido", "escucha", "wavlm"], "waveform"),
        (["cara", "sonrisa", "ojos", "gesto"], "face.smiling"),
        (["persona", "quién", "quien", "pose"], "person.2"),
        (["profundidad", "3d"], "cube.transparent"),
        (["texto", "lee ", "letra", "ocr"], "text.viewfinder"),
        (["corte"], "scissors"),
        (["acción", "accion", "movimiento", "hacen"], "figure.walk"),
        (["foto"], "photo"),
        (["lugar", "sitio"], "mappin.and.ellipse"),
        (["describe", "gemma", " ve ", "mira"], "eye"),
        (["momento", "belleza", "bonit"], "sparkles")]
    for (palabras, s) in reglas where palabras.contains(where: { t.contains($0) }) {
        if NSImage(systemSymbolName: s, accessibilityDescription: nil) != nil { return s }
    }
    return "brain.head.profile"
}

/// Por dónde va la corriente: avanza por tiempo, así un cambio de velocidad la acelera o la frena, y nunca la hace saltar.
final class Flujo {
    private var ultimo = 0.0
    private var v = 0.2
    private(set) var fase = 0.0

    func avanza(_ t: Double, _ porSegundo: Int64) {
        let dt = ultimo == 0 ? 0 : min(0.1, max(0, t - ultimo))
        ultimo = t
        let quiere = 0.16 + min(0.62, log10(Double(max(0, porSegundo)) / 1e6 + 1) * 0.2)      // más rápida cuanto más rápido entra
        v += (quiere - v) * min(1, dt * 2)
        fase += v * dt
    }
}

/// De dónde salen → la que va → el programa. Lo quieto queda fuera del reloj: solo la corriente se recalcula en cada cuadro.
struct EscenaIA: View {
    @ObservedObject var m: Modelo
    let r: Recursos
    @State private var flujo = Flujo()
    let ancho: CGFloat = ANCHO - 80
    let alto: CGFloat = 300
    let y: CGFloat = 92                               // la línea por donde viajan
    let lado: CGFloat = 104
    var xs: [CGFloat] { return [118, ancho / 2, ancho - 118] }

    var body: some View {
        ZStack(alignment: .topLeading) {
            if let q = m.ia.pregunta {
                pregunta(q).transition(.opacity)
            } else {
                viaje.transition(.opacity)
            }
        }
        .frame(width: ancho, height: alto, alignment: .topLeading)
    }

    // ---- el viaje
    var viaje: some View {
        let e = m.ia
        return ZStack(alignment: .topLeading) {
            TimelineView(.animation(minimumInterval: 1.0 / 30.0)) { ctx in
                Canvas { g, _ in corriente(&g, ctx.date.timeIntervalSinceReferenceDate) }
            }
            .frame(width: ancho, height: y * 2)
            circulo(Image(systemName: e.internet ? "icloud.and.arrow.down" : "externaldrive"), 36)
                .position(x: xs[0], y: y)
            // la que va: cambia con un golpecito
            RoundedRectangle(cornerRadius: 28, style: .continuous).fill(Color.white)
                .frame(width: lado, height: lado).position(x: xs[1], y: y)
            Image(systemName: e.simbolo).font(.system(size: 42, weight: .light)).foregroundColor(.black)
                .id(e.id)
                .transition(.asymmetric(insertion: .scale(scale: 0.7).combined(with: .opacity), removal: .identity))
                .position(x: xs[1], y: y)
            // el programa, con su anillo
            ZStack {
                Circle().stroke(Color.white.opacity(0.14), lineWidth: 3)
                Circle().trim(from: 0, to: CGFloat(m.mostradoIA))
                    .stroke(Color.white, style: StrokeStyle(lineWidth: 3, lineCap: .round)).rotationEffect(.degrees(-90))
                if let l = r.logo { Image(nsImage: l).resizable().interpolation(.high).frame(width: 58, height: 58) }
            }
            .frame(width: lado, height: lado).position(x: xs[2], y: y)
            // su nombre y para qué
            VStack(spacing: 5) {
                Text(e.nombre).font(.system(size: 21, weight: .semibold)).foregroundColor(.white)
                Text(e.paraQue.isEmpty ? " " : e.paraQue).font(.system(size: 14)).foregroundColor(Color.white.opacity(0.62))
            }
            .lineLimit(1).truncationMode(.tail)
            .frame(width: 520).position(x: ancho / 2, y: 192)
            puntos.position(x: ancho / 2, y: 252)
        }
        .frame(width: ancho, height: alto, alignment: .topLeading)
        .animation(.spring(response: 0.24, dampingFraction: 0.68), value: e.id)          // (corto: las IA chicas pasan en un segundo)
        .animation(.easeOut(duration: 0.3), value: e.va)
    }

    func circulo(_ dibujo: Image, _ tam: CGFloat) -> some View {
        ZStack {
            Circle().stroke(Color.white.opacity(0.14), lineWidth: 3)
            dibujo.font(.system(size: tam, weight: .light)).foregroundColor(.white)
        }
        .frame(width: lado, height: lado)
    }

    // un punto por IA
    var puntos: some View {
        let e = m.ia
        let n = min(60, max(0, e.de))
        return HStack(spacing: 7) {
            ForEach(0..<n, id: \.self) { i in
                Circle().fill(Color.white.opacity(i < e.va - 1 ? 1 : (i == e.va - 1 ? 0.85 : 0.18)))
                    .frame(width: 6, height: 6)
                    .scaleEffect(i == e.va - 1 ? 1.7 : 1)
            }
        }
        .frame(width: ancho, height: 14)
    }

    // la corriente: puntos de luz que van del disco (o la nube) a la que toca, y de ella al programa
    func corriente(_ g: inout GraphicsContext, _ t: Double) {
        flujo.avanza(t, m.ia.porSegundo)
        let medio = Double(lado) / 2 + 14
        let tramos = [(Double(xs[0]) + medio, Double(xs[1]) - medio), (Double(xs[1]) + medio, Double(xs[2]) - medio)]
        for (k, tramo) in tramos.enumerated() {
            var raya = Path()
            raya.move(to: CGPoint(x: tramo.0, y: Double(y)))
            raya.addLine(to: CGPoint(x: tramo.1, y: Double(y)))
            g.stroke(raya, with: .color(Color.white.opacity(0.10)), lineWidth: 1)
            if m.ia.listas { continue }
            for i in 0..<9 {
                let f = (flujo.fase + Double(i) / 9 + Double(k) * 0.37).truncatingRemainder(dividingBy: 1)
                let x = tramo.0 + (tramo.1 - tramo.0) * f
                let brillo = sin(f * Double.pi)
                let rad = 1.4 + 1.5 * brillo
                let yy = Double(y) + sin(f * 2 * Double.pi + Double(i)) * 3.5
                g.fill(Path(ellipseIn: CGRect(x: x - rad, y: yy - rad, width: rad * 2, height: rad * 2)), with: .color(Color.white.opacity(0.92 * brillo)))
            }
        }
    }

    // ---- lo que hay que preguntar, dibujado
    @ViewBuilder
    func pregunta(_ q: PreguntaIA) -> some View {
        switch q {
        case .noCabe(let falta, let hace):
            lleno(falta, "Hacen falta \(gigas(hace)) para instalar todo")
        case .sinSitio(let falta):
            lleno(falta, "Libera espacio y sigue donde iba")
        case .faltanPiezas:
            aviso("questionmark.folder", "¿Dónde está la carpeta «IA»?", "Viene junto al instalador. Sin internet no se pueden bajar")
        case .fallo(let texto):
            aviso("exclamationmark.arrow.triangle.2.circlepath", texto, "Lo que ya se puso se queda")
        }
    }

    // el disco que se desborda: lo que cabe, en blanco; lo que falta, en ámbar y por fuera
    func lleno(_ falta: Int64, _ debajo: String) -> some View {
        VStack(spacing: 18) {
            Image(systemName: "internaldrive").font(.system(size: 46, weight: .light)).foregroundColor(.white)
            TimelineView(.animation(minimumInterval: 1.0 / 30.0)) { ctx in
                let late = 0.5 + 0.5 * sin(ctx.date.timeIntervalSinceReferenceDate * 2.6)
                HStack(spacing: 4) {
                    Capsule().fill(Color.white).frame(width: 300, height: 8)
                    Capsule().fill(AMBAR.opacity(0.45 + 0.55 * late)).frame(width: 74, height: 8)
                }
            }
            .frame(width: 378, height: 8)
            Text("Faltan \(gigas(falta))").font(.system(size: 28, weight: .light)).foregroundColor(.white)
            Text(debajo).font(.system(size: 14)).foregroundColor(Color.white.opacity(0.62))
        }
        .frame(width: ancho, height: alto)
    }

    func aviso(_ simbolo: String, _ titulo: String, _ debajo: String) -> some View {
        VStack(spacing: 16) {
            Image(systemName: simbolo).font(.system(size: 52, weight: .light)).foregroundColor(.white)
            Text(titulo).font(.system(size: 22, weight: .regular)).foregroundColor(.white).multilineTextAlignment(.center).lineLimit(2)
                .frame(width: ancho - 160)
            Text(debajo).font(.system(size: 14)).foregroundColor(Color.white.opacity(0.62))
        }
        .frame(width: ancho, height: alto)
    }
}

/// El disco, dibujado: lo ocupado, lo que va a ocupar todo esto (se llena según avanza) y lo que queda libre. Se ve desde ANTES de copiar.
struct BarraDisco: View {
    let d: Disco
    let hecho: Double                                 // 0-1
    let largo: CGFloat = 168

    var body: some View {
        let total = Double(max(1, d.total))
        let ocupado = largo * CGFloat(min(1, max(0, Double(d.total - d.libres) / total)))
        let nuevo = min(largo - ocupado, max(5, largo * CGFloat(Double(d.hace) / total)))
        return HStack(spacing: 11) {
            Image(systemName: "internaldrive").font(.system(size: 13, weight: .light))
            ZStack(alignment: .leading) {
                Capsule().fill(Color.white.opacity(0.14)).frame(width: largo)
                Capsule().fill(Color.white.opacity(0.55)).frame(width: ocupado)
                Capsule().fill(AMBAR.opacity(0.32)).frame(width: nuevo).offset(x: ocupado)
                Capsule().fill(AMBAR).frame(width: nuevo * CGFloat(min(1, max(0, hecho)))).offset(x: ocupado)
            }
            .frame(width: largo, height: 4, alignment: .leading)
            Text("+\(gigas(d.hace))  ·  \(gigas(d.libres)) libres").font(.system(size: 11.5)).monospacedDigit().lineLimit(1)
        }
        .foregroundColor(Color.white.opacity(0.75))
    }
}

// ---------------------------------------------------------------------------------------------------------------- la simulación
/// Las líneas de una puesta de mentira (--demo-ia…): [(segundo, línea)].
func demoIA(internet: Bool) -> [(Double, String)] {
    let ias = [("motor", "PyTorch", "hace andar a las demás"), ("gemma", "Gemma 4", "ve y describe cada toma"),
               ("whisper", "Whisper", "escucha lo que se dice"), ("clip", "CLIP", "encuentra los momentos"),
               ("caras", "YuNet", "encuentra las caras"), ("beat_this", "Beat This", "oye el ritmo de la música"),
               ("dinov3", "DINOv3", "reconoce el mismo lugar"), ("ocr", "OCR", "lee los textos de las tomas"),
               ("da3", "Depth Anything", "mide la profundidad de las fotos"), ("transnet", "TransNet", "encuentra los cortes"),
               ("xclip", "X-CLIP", "sabe qué hacen: la acción"), ("lr_asd", "LR-ASD", "sabe quién habla")]
    var l: [(Double, String)] = [(0.6, internet ? "FUENTE|internet|" : "FUENTE|disco|/Volumes/USB/IA")]
    let n = 31, total: Int64 = 25_100_000_000, vel: Int64 = internet ? 11_000_000 : 420_000_000
    for i in 0..<n {
        let ia = ias[i % ias.count], t = 1.0 + Double(i) * 0.42
        l.append((t, "IA|\(i + 1)|\(n)|\(ia.0)\(i)|\(ia.1)|\(ia.2)"))
        let puestos = total * Int64(i + 1) / Int64(n)
        l.append((t + 0.3, "BYTES|\(puestos)|\(total)|\(vel)|\((total - puestos) / vel)"))
    }
    return l
}
