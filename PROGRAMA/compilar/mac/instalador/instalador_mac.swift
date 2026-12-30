// =============================================================================================================================
// Tráiler automático · CINEMA PRODUCTIONS
// compilar/mac/instalador/instalador_mac.swift — Contents/MacOS/instalar de «Instalar Trailer automatico.app», la app del disco
// de Mac («Doble clic para instalar», como el de CineSlide 9.62). La ventana es NATIVA (AppKit + SwiftUI): sale al instante.
// Es la misma ventana que el instalador de Windows (compilar/windows/Instalador.cs): banner con el astrolabio que gira, PASOS,
// % y barra. Empieza sola (sin botón INSTALAR) y no pide contraseña:
//   1. Cerrar la versión anterior
//   2. Copiar el programa: Resources/TrailerAutomatico.zip -> /Applications/TrailerAutomatico.app (si no se puede escribir
//      ahí, ~/Applications), con «ditto -x -k» a «.nuevo» y cambio de nombre (nunca queda a medias); sin cuarentena y
//      registrada en Launch Services
//   3. Aplicaciones y Dock: la fija en el Dock (y quita las de otras rutas)
//   4. Las IA (25-dic): TrailerAutomatico --tarea poner_ias; su escena y lo que se pregunta, en ias_mac.swift
//   5. Fuentes, color y carpetas: TrailerAutomatico --tarea instalar (lo de tareas.instalar: música aparte, fuentes, color de
//      DaVinci, servicio de actualizaciones del usuario); si falla es solo un aviso: el programa lo repite al abrirse
// Al terminar abre el programa, se cierra y expulsa el disco. Si ya está instalada esa versión (o una más nueva), pone las IA que
// falten (las que se dejaron para después) y lo abre.
// Solo pide la contraseña si la app de Aplicaciones es del sistema (Mac instaladas con el .pkg, hasta la 1.5.1).
// Registro: ~/Library/Application Support/TrailerAutomatico/registro/instalador_mac.log
//   instalar --demo | --demo-error     simula una instalación (para ver el diseño)
// Lo compila construir_mac.sh con swiftc (en una Mac: Windows no puede).
// =============================================================================================================================
import AppKit
import Metal
import SwiftUI

extension Color {
    init(_ r: Double, _ g: Double, _ b: Double, _ a: Double = 1) {
        self.init(.sRGB, red: r / 255, green: g / 255, blue: b / 255, opacity: a)
    }
}

// el Tema del instalador de Windows
let FONDO = Color(8, 12, 20)
let LINEA = Color(30, 42, 66)
let SUAVE = Color(150, 165, 192)
let PENDIENTE = Color(118, 132, 158)
let ACENTO = Color(22, 163, 106)
let CIAN = Color(70, 228, 170)
let EN_CURSO = Color(96, 236, 178)
let OK_C = Color(98, 209, 150)
let AVISO_C = Color(255, 184, 107)
let ERROR_C = Color(255, 107, 107)
let VERDE_T = Color(58, 230, 140)
let FIRMA = Color(78, 96, 126)

let NOMBRE = "Tráiler automático"
let ID_APP = "com.cinemaproductions.trailerautomatico"
let NOMBRE_APP = "TrailerAutomatico.app"
// el programa va en un .zip DENTRO del instalador: el disco es HFS+, que guarda los nombres con tildes («Extrañaré») de otra
// forma (NFD); con el programa suelto en el disco, la firma no verificaba («file missing») y macOS diría «está dañado»
let ZIP_APP = "TrailerAutomatico.zip"
let INSTALADOR = "Instalar Trailer automatico.app"
let HOME = NSHomeDirectory()
// (30-dic, la persona: «que de verdad tenga todo en esa carpeta donde lo instale, todo») LA CASA, como en Windows: una carpeta con Programa, Datos,
// las IA y los videos terminados, y la marca que la distingue. nil = donde siempre (Aplicaciones y Application Support): así siguen las Mac que ya
// lo tenían. El programa que abre este instalador la sabe por TRAILER_CASA; después, por la marca (nucleo/rutas._casa).
let ANTIGUOS = HOME + "/Library/Application Support/TrailerAutomatico"
let MARCA = "TrailerAutomatico.casa"
var CASA: String? = nil {
    didSet { if let c = CASA { setenv("TRAILER_CASA", c, 1) } else { unsetenv("TRAILER_CASA") } }
}
var DATOS: String { return CASA.map { $0 + "/Datos" } ?? ANTIGUOS }
var REGISTRO: String { return DATOS + "/registro/instalador_mac.log" }
let LSREGISTER = "/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
let ANCHO: CGFloat = 880
let ALTO: CGFloat = 580
let ALTO_BANNER: CGFloat = 236

// ---------------------------------------------------------------------------------------------------------------- utilidades
func numeroVersion(_ v: String) -> Int {
    let p = v.split(separator: ".").map { Int($0) ?? 0 }
    return (p.count > 0 ? p[0] : 0) * 1_000_000 + (p.count > 1 ? p[1] : 0) * 1_000 + (p.count > 2 ? p[2] : 0)
}

func versionDe(_ app: String) -> String? {
    guard let d = NSDictionary(contentsOfFile: app + "/Contents/Info.plist") else { return nil }
    return d["CFBundleShortVersionString"] as? String
}

func sePuedeAbrir(_ app: String) -> Bool {
    return FileManager.default.isExecutableFile(atPath: app + "/Contents/MacOS/TrailerAutomatico")
}

/// La casa de esa app (<casa>/Programa/TrailerAutomatico.app con la marca arriba), o nil.
func casaDe(_ app: String) -> String? {
    let c = ((app as NSString).deletingLastPathComponent as NSString).deletingLastPathComponent
    return FileManager.default.fileExists(atPath: c + "/" + MARCA) ? c : nil
}

func appInstalada() -> String? {
    if let c = CASA {
        let a = c + "/Programa/" + NOMBRE_APP
        return sePuedeAbrir(a) ? a : nil
    }
    for r in ["/Applications/" + NOMBRE_APP, HOME + "/Applications/" + NOMBRE_APP]
    where FileManager.default.isExecutableFile(atPath: r + "/Contents/MacOS/TrailerAutomatico") {
        return r
    }
    // la que vive en su propia carpeta: macOS sabe dónde está
    if let a = NSWorkspace.shared.urlForApplication(withBundleIdentifier: ID_APP)?.path, !a.contains("/.Trash/"), sePuedeAbrir(a), casaDe(a) != nil {
        return a
    }
    return nil
}

// ---------------------------------------------------------------------------------------------------------------- dónde
let CARPETA_CASA = "TrailerAutomatico"

/// Dónde va: lo que diga la orden (--casa <carpeta>, --donde-siempre), donde ya está, o lo que elija la persona (false = hay que preguntar).
func sabeDonde(_ args: [String]) -> Bool {
    if args.contains("--donde-siempre") { return true }
    if let i = args.firstIndex(of: "--casa"), i + 1 < args.count {
        CASA = (args[i + 1] as NSString).standardizingPath
        return true
    }
    if let a = appInstalada() {
        CASA = casaDe(a)
        return true
    }
    // sin el programa pero con sus datos de antes: vuelve con ellos (elegir otra carpeta los dejaría olvidados)
    return ["/instalado.txt", "/analisis"].contains { FileManager.default.fileExists(atPath: ANTIGUOS + $0) }
}

/// La carpeta que existe más cerca de esa (la casa todavía no está hecha).
func existente(_ ruta: String) -> String {
    var r = ruta
    while r.count > 1 && !FileManager.default.fileExists(atPath: r) { r = (r as NSString).deletingLastPathComponent }
    return r
}

func aLaVista(_ ruta: String) -> String { return ruta.replacingOccurrences(of: HOME, with: "~") }

/// «apfs», «hfs», «exfat», «msdos»…: con qué formato está ese disco, según macOS.
func formatoDe(_ ruta: String) -> String {
    var s = statfs()
    guard statfs(ruta, &s) == 0 else { return "" }
    return withUnsafePointer(to: &s.f_fstypename) {
        $0.withMemoryRebound(to: CChar.self, capacity: Int(MFSTYPENAMELEN)) { String(cString: $0) }
    }.lowercased()
}

/// Por qué no se puede instalar ahí, en una línea, o nil si se puede.
func problema(_ casa: String, _ hace: Int64) -> String? {
    let fm = FileManager.default
    for (d, n) in [("Desktop", "el Escritorio"), ("Documents", "Documentos"), ("Downloads", "Descargas"), ("Library/Mobile Documents", "iCloud")]
    where (casa + "/").hasPrefix(HOME + "/" + d + "/") {
        return "En \(n) no: iCloud se la llevaría y macOS pediría permiso cada vez"
    }
    let cerca = existente(casa)
    let v = try? URL(fileURLWithPath: cerca).resourceValues(forKeys: [.volumeSupportsSymbolicLinksKey, .volumeIsReadOnlyKey])
    if v?.volumeIsReadOnly == true { return "Ese disco no deja escribir" }
    // (30-dic, VISTO en una Mac de GitHub: con una memoria exFAT, macOS dice que sí admite enlaces) manda el formato
    if v?.volumeSupportsSymbolicLinks == false || ["exfat", "msdos", "ntfs"].contains(where: { formatoDe(cerca).contains($0) }) { return "Ese disco es exFAT o FAT: ahí no funciona un programa de Mac" }
    if !fm.isWritableFile(atPath: cerca) { return "Ahí no se puede escribir sin contraseña" }
    if cerca == casa, !fm.fileExists(atPath: casa + "/" + MARCA), !fm.fileExists(atPath: casa + "/Programa"),
       let dentro = try? fm.contentsOfDirectory(atPath: casa), dentro.contains(where: { !$0.hasPrefix(".") }) {
        return "Ya hay otra cosa en esa carpeta"
    }
    let libres = discoDe(casa, hace).libres
    return libres > 0 && libres < hace ? "Faltan \(gigas(hace - libres)) en ese disco" : nil
}

/// El cuadro de macOS para elegir; la casa es siempre una carpeta suya dentro de la elegida.
func elegirCarpetaCasa() -> String? {
    let p = NSOpenPanel()
    p.canChooseDirectories = true
    p.canChooseFiles = false
    p.canCreateDirectories = true
    p.allowsMultipleSelection = false
    p.message = "¿En qué carpeta o disco? Todo queda ahí dentro, en «\(CARPETA_CASA)»"
    p.prompt = "Elegir"
    guard p.runModal() == .OK, let r = p.url?.path else { return nil }
    let ya = (r as NSString).lastPathComponent == CARPETA_CASA || FileManager.default.fileExists(atPath: r + "/" + MARCA)
    return ya ? r : (r == "/" ? "" : r) + "/" + CARPETA_CASA
}

func leerTexto(_ ruta: String) -> String {
    return (try? String(contentsOfFile: ruta, encoding: .utf8)) ?? ""
}

/// Corre un programa y espera: (código, salida + errores).
@discardableResult
func ejecutar(_ exe: String, _ args: [String], entrada: Data? = nil) -> (Int32, Data) {
    let p = Process()
    p.executableURL = URL(fileURLWithPath: exe)
    p.arguments = args
    let salida = Pipe()
    p.standardOutput = salida
    p.standardError = salida
    let tubo = Pipe()
    if entrada != nil {
        p.standardInput = tubo
    } else {
        p.standardInput = FileHandle.nullDevice
    }
    do {
        try p.run()
    } catch {
        return (-1, Data(error.localizedDescription.utf8))
    }
    if let e = entrada {
        tubo.fileHandleForWriting.write(e)
        try? tubo.fileHandleForWriting.close()
    }
    let datos = salida.fileHandleForReading.readDataToEndOfFile()
    p.waitUntilExit()
    return (p.terminationStatus, datos)
}

/// Bytes de los archivos de una carpeta (para el avance de la copia).
func tamano(_ ruta: String) -> Int64 {
    let claves: [URLResourceKey] = [.fileSizeKey, .isRegularFileKey]
    guard let en = FileManager.default.enumerator(at: URL(fileURLWithPath: ruta), includingPropertiesForKeys: claves,
                                                  options: [], errorHandler: { _, _ in true }) else { return 0 }
    var total: Int64 = 0
    for case let u as URL in en {
        if let v = try? u.resourceValues(forKeys: Set(claves)), v.isRegularFile == true {
            total += Int64(v.fileSize ?? 0)
        }
    }
    return total
}

// ---------------------------------------------------------------------------------------------------------------- modelo
enum EstadoPaso { case pendiente, enCurso, hecho, aviso, error }

/// Cómo quedaron las IA.
enum FinIA { case nada, listas(Int), despues }

// el lugar de cada paso en la lista
let P_CERRAR = 0, P_COPIAR = 1, P_DOCK = 2, P_IA = 3, P_FUENTES = 4

struct Paso: Identifiable {
    let id: Int
    let titulo: String
    let accion: String
    let peso: Double
    var estado: EstadoPaso = .pendiente
    var progreso: Int = -1
    var cambio = Date.distantPast
}

final class Modelo: ObservableObject {
    @Published var pasos: [Paso] = [
        Paso(id: 0, titulo: "Cerrar la versión anterior", accion: "Preparando la instalación…", peso: 0.3),
        Paso(id: 1, titulo: "Copiar el programa", accion: "Copiando el programa a Aplicaciones…", peso: 6.0),
        Paso(id: 2, titulo: "Aplicaciones y Dock", accion: "Fijándolo en el Dock…", peso: 0.4),
        Paso(id: 3, titulo: "Las IA", accion: "Buscando las IA…", peso: 2.0),
        Paso(id: 4, titulo: "Fuentes, color y carpetas", accion: "Instalando fuentes, color y carpetas…", peso: 1.2)]
    @Published var titulo = "Preparando la instalación…"
    @Published var info = ""
    @Published var fase = 1                  // 0 eligiendo dónde · 1 instalando · 2 listo · 3 error (como el banner de Windows)
    @Published var mostrado = 0.0            // la barra (0-1), suavizada
    @Published var conIA = false             // ¿vienen las IA junto al instalador? Si no, ese paso ni se nombra
    var vistos: [Paso] { return conIA ? pasos : pasos.filter { $0.id != P_IA } }
    @Published var ia = EstadoIA()           // las IA (ias_mac.swift): su escena, la que va y lo que haya que preguntar
    @Published var mostradoIA = 0.0
    @Published var disco: Disco?             // lo que va a ocupar todo (se dice ANTES de copiar)
    @Published var cierre = "Ya está en Aplicaciones y en el Dock"
    @Published var donde = ""                // (fase 0) la carpeta elegida, a la vista
    @Published var libres = ""               // «412 GB libres»
    @Published var dondeMal = ""             // por qué ahí no se puede
    var elegir: ((Bool) -> Void)?            // true = instalar ahí; false = cambiar de carpeta
    var pausa = 1.2                          // lo que se queda a la vista el «¡Listo!» antes de abrir el programa
    var dejarIA: (() -> Void)?               // «dejar para después», mientras se ponen
    var responderIA: ((RespuestaIA) -> Void)?
    var tFase = Date()

    var objetivo: Double {
        if fase == 2 { return 1 }
        var total = 0.0
        var hecho = 0.0
        for p in vistos {
            total += p.peso
            if p.estado == .hecho || p.estado == .aviso {
                hecho += p.peso
            } else if p.estado == .enCurso && p.progreso > 0 {
                hecho += p.peso * Double(min(p.progreso, 100)) / 100
            }
        }
        return total > 0 ? hecho / total : 0
    }

    func paso(_ i: Int, _ e: EstadoPaso, _ progreso: Int = -1) {
        guard i >= 0 && i < pasos.count else { return }
        if pasos[i].estado != e { pasos[i].cambio = Date() }
        pasos[i].estado = e
        pasos[i].progreso = progreso
        if e == .enCurso { titulo = pasos[i].accion }
    }

    func avanzar(_ dt: Double) {
        if fase == 3 { return }
        func hacia(_ v: Double, _ obj: Double, _ k: Double) -> Double {
            let n = v + (obj - v) * min(1, dt * k)
            return abs(obj - n) < 0.0005 ? obj : n
        }
        // (solo si cambia: publicar lo mismo repinta la ventana entera 30 veces por segundo)
        let n = hacia(mostrado, objetivo, fase == 2 ? 6 : 3), a = hacia(mostradoIA, ia.fraccion, 3)
        if n != mostrado { mostrado = n }
        if a != mostradoIA { mostradoIA = a }
    }

    func terminar(avisos: Bool, ias: FinIA = .nada) {
        ia.visible = false
        switch ias {
        case .nada: break
        case .listas(let cuantas): cierre = cuantas == 1 ? "1 IA puesta" : "\(cuantas) IA puestas"
        case .despues:
            cierre = "Para las IA que faltan, vuelve a abrir este instalador"
            pausa = 4.5                      // (que dé tiempo a leerlo)
        }
        fase = 2
        tFase = Date()
        titulo = avisos ? "¡Listo, con avisos!" : "¡Listo!"
        if CASA != nil {
            if case .nada = ias { cierre = "Todo quedó en una sola carpeta" }
            info = "El programa, tus datos, las IA y tus videos terminados están en \(aLaVista(CASA ?? "")). También en el Dock."
            return
        }
        info = avisos
            ? "Se instaló, pero algo quedó con aviso (el programa lo vuelve a intentar al abrirse). Ya está en Aplicaciones y en el Dock."
            : "Ya está en Aplicaciones, en el Dock y en Launchpad. Abre el programa, sube tu material y pulsa el botón del centro."
    }

    func fallar(_ i: Int, _ texto: String) {
        paso(i, .error)
        fase = 3
        tFase = Date()
        titulo = "No se pudo terminar"
        info = texto + "  ·  Pulsa «Ver registro» y envíanoslo si se repite."
    }
}

// ---------------------------------------------------------------------------------------------------------------- banner
struct Recursos {
    let banner, runas, engr, fili, nucleo, logo, marca: NSImage?
    // (1.9.29) la pelicula: la foto de fondo y los 7 fotogramas (banner/peli_*.jpg, los mismos de Windows)
    let fondo: NSImage?
    let cuadros: [NSImage]
    init(_ dir: String) {
        func img(_ n: String) -> NSImage? { return NSImage(contentsOfFile: dir + "/" + n) }
        fondo = img("peli_fondo.jpg")
        cuadros = (1...7).compactMap { img("peli_\($0).jpg") }
        banner = img("banner.jpg")
        runas = img("astro_runas.png")
        engr = img("astro_engr.png")
        fili = img("astro_fili.png")
        nucleo = img("astro_nucleo.png")
        logo = img("logo.png")
        marca = img("marca.png")
    }
}

struct Mota {
    var x, y, vy, vx, r, f: Double
}

/// Lo que se mueve en el banner (igual que la clase Banner de Windows): capas del astrolabio que giran, halo que respira,
/// motas de luz, un destello que cruza cada ~7 s y ondas al terminar. Se dibuja en un Canvas a 30 cuadros por segundo.
final class Escena {
    var ultimo = 0.0
    var giroA = 0.0
    var giroB = 0.0
    var giroC = 0.0
    var vel = 1.0
    var motas: [Mota] = []
    // la escena de la imagen: el astrolabio vive en estas coordenadas de banner.jpg (1760 x 472)
    let astroX = 1385.0, astroY = 236.0, astroLado = 400.0, imgAncho = 1760.0, imgAlto = 472.0

    init() {
        for _ in 0..<70 {
            motas.append(Mota(x: Double.random(in: 0...1), y: Double.random(in: 0...1), vy: 0.012 + Double.random(in: 0...0.03),
                              vx: (Double.random(in: 0...1) - 0.5) * 0.01, r: 0.8 + Double.random(in: 0...2.2),
                              f: Double.random(in: 0...6.28)))
        }
    }

    func avanzar(_ dt: Double, _ fase: Int, _ finT: Double) {
        let obj: Double = fase == 1 ? 3.4 : (fase == 2 ? (finT < 2.5 ? 0.25 : 1) : 0.12)
        vel += (obj - vel) * min(1, dt * 3)
        giroA += 2.4 * vel * dt
        giroB -= 3.6 * vel * dt
        giroC += 5.6 * vel * dt
        for i in motas.indices {
            motas[i].y -= motas[i].vy * dt * (0.6 + 0.4 * vel)
            motas[i].x += motas[i].vx * dt
            if motas[i].y < -0.02 { motas[i].y = 1.02 }
            if motas[i].x < 0 { motas[i].x += 1 } else if motas[i].x > 1 { motas[i].x -= 1 }
        }
    }

    func capa(_ g: inout GraphicsContext, _ img: NSImage?, _ cx: Double, _ cy: Double, _ lado: Double, _ giro: Double) {
        guard let img = img else { return }
        var c = g
        c.translateBy(x: cx, y: cy)
        c.rotate(by: .degrees(giro))
        c.draw(Image(nsImage: img), in: CGRect(x: -lado / 2, y: -lado / 2, width: lado, height: lado))
    }

    func dibujar(_ g: inout GraphicsContext, _ size: CGSize, _ t: Double, _ fase: Int, _ tFase: Date, _ r: Recursos) {
        let dt = ultimo == 0 ? 0 : min(0.1, max(0, t - ultimo))
        ultimo = t
        let finT = Date().timeIntervalSince(tFase)
        avanzar(dt, fase, finT)
        let W = Double(size.width), H = Double(size.height)
        let todo = Path(CGRect(x: 0, y: 0, width: W, height: H))
        g.fill(todo, with: .color(FONDO))
        // la escena (cubre el banner, como en Windows) y la posición del astrolabio en ella
        let esc = max(W / imgAncho, H / imgAlto)
        let ox = (W - imgAncho * esc) / 2, oy = (H - imgAlto * esc) * 0.45
        if let b = r.banner {
            g.draw(Image(nsImage: b), in: CGRect(x: ox, y: oy, width: imgAncho * esc, height: imgAlto * esc))
        }
        // solo se oscurece la zona del título (izquierda) y una franja corta abajo para fundirse con la ventana
        let oscuro = Gradient(stops: [
            Gradient.Stop(color: Color(5, 10, 14, 246.0 / 255), location: 0),
            Gradient.Stop(color: Color(5, 10, 14, 205.0 / 255), location: 0.42),
            Gradient.Stop(color: Color(5, 10, 14, 0), location: 0.6),
            Gradient.Stop(color: Color(5, 10, 14, 0), location: 1)])
        g.fill(todo, with: .linearGradient(oscuro, startPoint: CGPoint(x: 0, y: 0), endPoint: CGPoint(x: W, y: 0)))
        let pie = Gradient(stops: [
            Gradient.Stop(color: Color(8, 12, 20, 0), location: 0),
            Gradient.Stop(color: Color(8, 12, 20, 0), location: 0.8),
            Gradient.Stop(color: Color(8, 12, 20, 235.0 / 255), location: 1)])
        g.fill(todo, with: .linearGradient(pie, startPoint: CGPoint(x: 0, y: 0), endPoint: CGPoint(x: 0, y: H)))

        let cx = ox + astroX * esc, cy = oy + astroY * esc, lado = astroLado * esc
        let col: Color = fase == 3 ? Color(255, 90, 90) : Color(58, 230, 140)
        // el halo que respira
        let pulso = 0.5 + 0.5 * sin(t * 1.6)
        let radio = lado * 0.95
        let alfa = ((fase == 1 ? 80.0 : 46.0) + 26 * pulso) / 255
        let halo = Path(ellipseIn: CGRect(x: cx - radio, y: cy - radio, width: radio * 2, height: radio * 2))
        g.fill(halo, with: .radialGradient(Gradient(colors: [col.opacity(alfa), col.opacity(0)]),
                                           center: CGPoint(x: cx, y: cy), startRadius: 0, endRadius: radio))
        // las capas giratorias y el núcleo fijo
        capa(&g, r.runas, cx, cy, lado, giroA)
        capa(&g, r.engr, cx, cy, lado, giroB)
        capa(&g, r.fili, cx, cy, lado, giroC)
        capa(&g, r.nucleo, cx, cy, lado, 0)
        // ondas al terminar
        if fase >= 2 && finT < 2.4 {
            for i in 0..<3 {
                let u = (finT - Double(i) * 0.22) / 1.6
                if u <= 0 || u >= 1 { continue }
                let rr = (60 + 700 * (1 - pow(1 - u, 2.4))) * esc
                let a = 190 * (1 - u) * (1 - u) / 255
                let co: Color = fase == 3 ? Color(255, 110, 110, a) : Color(120, 255, 190, a)
                let elipse = Path(ellipseIn: CGRect(x: cx - rr, y: cy - rr * 0.92, width: rr * 2, height: rr * 1.84))
                g.stroke(elipse, with: .color(co), lineWidth: 2.4 * esc + 6 * u)
            }
        }
        // motas de luz (a la derecha, donde vive la escena)
        let x0 = W * 0.40, ancho = W - x0
        for (i, mo) in motas.enumerated() {
            let tw = 0.5 + 0.5 * sin(t * 2.2 + mo.f)
            let a = (40 + 150 * tw) / 255
            let x = x0 + mo.x * ancho, y = mo.y * H, rad = mo.r * max(0.8, esc * 0.9)
            let c: Color
            switch i % 3 {
            case 0: c = Color(150, 255, 200, a)
            case 1: c = Color(255, 255, 255, a)
            default: c = Color(90, 220, 255, a)
            }
            g.fill(Path(ellipseIn: CGRect(x: x - rad, y: y - rad, width: rad * 2, height: rad * 2)), with: .color(c))
        }
        // un destello diagonal que cruza cada ~7 s
        let fd = t.truncatingRemainder(dividingBy: 7) / 7 * 1.6 - 0.3
        if fd > -0.2 && fd < 1.2 {
            let bx = W * fd
            var banda = Path()
            banda.move(to: CGPoint(x: bx, y: 0))
            banda.addLine(to: CGPoint(x: bx + W * 0.10, y: 0))
            banda.addLine(to: CGPoint(x: bx - W * 0.06, y: H))
            banda.addLine(to: CGPoint(x: bx - W * 0.16, y: H))
            banda.closeSubpath()
            let brillo = Gradient(stops: [
                Gradient.Stop(color: Color(255, 255, 255, 0), location: 0),
                Gradient.Stop(color: Color(190, 255, 225, 34.0 / 255), location: 0.5),
                Gradient.Stop(color: Color(255, 255, 255, 0), location: 1)])
            g.fill(banda, with: .linearGradient(brillo, startPoint: CGPoint(x: bx - W * 0.16, y: 0),
                                                endPoint: CGPoint(x: bx + W * 0.10, y: 0)))
        }
    }
}

/// Los textos del banner entran deslizándose, como en Windows.
struct Entrada: ViewModifier {
    let entra: Bool
    let retraso: Double
    func body(content: Content) -> some View {
        content
            .opacity(entra ? 1 : 0)
            .offset(x: entra ? 0 : -26)
            .animation(.easeOut(duration: 0.9).delay(retraso), value: entra)
    }
}

struct Banner: View {
    @ObservedObject var m: Modelo
    let r: Recursos
    let escena: Escena
    let titulo: String
    let ficha: String
    @State private var entra = false

    var body: some View {
        ZStack(alignment: .topLeading) {
            TimelineView(.animation(minimumInterval: 1.0 / 30.0)) { ctx in
                Canvas { g, size in
                    escena.dibujar(&g, size, ctx.date.timeIntervalSinceReferenceDate, m.fase, m.tFase, r)
                }
            }
            HStack(spacing: 12) {
                if let l = r.logo {
                    Image(nsImage: l).resizable().interpolation(.high).frame(width: 40, height: 40)
                }
                HStack(spacing: 9) {
                    Text("TRÁILER").foregroundColor(.white)
                    Text("AUTOMÁTICO").foregroundColor(VERDE_T)
                }
                .font(.system(size: 20, weight: .bold))
            }
            .offset(x: 38, y: 32)
            .modifier(Entrada(entra: entra, retraso: 0))
            Text(titulo)
                .font(.system(size: 35, weight: .bold)).foregroundColor(.white)
                .offset(x: 33, y: 82)
                .modifier(Entrada(entra: entra, retraso: 0.15))
            Text("Tu evento hecho tráiler en DaVinci Resolve")
                .font(.system(size: 16)).foregroundColor(Color(205, 218, 238))
                .offset(x: 38, y: 136)
                .modifier(Entrada(entra: entra, retraso: 0.3))
            Text(ficha)
                .font(.system(size: 12.5, weight: .bold)).foregroundColor(Color(120, 255, 200))
                .padding(.horizontal, 12).padding(.vertical, 6)
                .background(Color(10, 36, 30, 225.0 / 255))
                .overlay(Rectangle().stroke(Color(58, 230, 140, 120.0 / 255), lineWidth: 1))
                .offset(x: 38, y: 176)
                .modifier(Entrada(entra: entra, retraso: 0.45))
        }
        .frame(width: ANCHO, height: ALTO_BANNER, alignment: .topLeading)
        .clipped()
        .onAppear { entra = true }
    }
}

// ---------------------------------------------------------------------------------------------------------------- cuerpo
struct Cuerpo: View {
    @ObservedObject var m: Modelo
    let r: Recursos
    let verRegistro: () -> Void
    let cerrar: () -> Void

    var pct: String { m.fase == 3 ? "" : "\(Int((m.mostrado * 100).rounded())) %" }

    var body: some View {
        TimelineView(.animation(minimumInterval: 1.0 / 30.0)) { ctx in
            let t = ctx.date.timeIntervalSinceReferenceDate
            ZStack(alignment: .topLeading) {
                FONDO
                lista(t).offset(x: 36, y: 16)
                Rectangle().fill(LINEA).frame(width: 1, height: 290).offset(x: 424, y: 18)
                Text(m.titulo)
                    .font(.system(size: 18.5, weight: .bold)).foregroundColor(.white)
                    .lineLimit(1).truncationMode(.tail)
                    .frame(width: 300, height: 46, alignment: .leading)
                    .offset(x: 450, y: 20)
                Text(pct)
                    .font(.system(size: 26.5, weight: .bold)).monospacedDigit().foregroundColor(CIAN)
                    .frame(width: 100, height: 46, alignment: .trailing)
                    .offset(x: 752, y: 20)
                barra(t).frame(width: 396, height: 14).offset(x: 452, y: 76)
                Text(m.info)
                    .font(.system(size: 12.5)).foregroundColor(SUAVE).lineSpacing(3)
                    .frame(width: 400, height: 96, alignment: .topLeading)
                    .offset(x: 450, y: 102)
                boton(t).frame(width: 398, height: 56).offset(x: 452, y: 211)
                if m.fase == 3 {
                    Button(action: verRegistro) {
                        Text("Ver registro").font(.system(size: 12.5)).foregroundColor(Color(110, 150, 200)).underline()
                    }
                    .buttonStyle(.plain)
                    .offset(x: 454, y: 284)
                }
                firma.offset(x: 40, y: 312)
            }
            .frame(width: ANCHO, height: ALTO - ALTO_BANNER, alignment: .topLeading)
        }
    }

    func colorDe(_ e: EstadoPaso) -> Color {
        switch e {
        case .enCurso: return EN_CURSO
        case .hecho: return OK_C
        case .aviso: return AVISO_C
        case .error: return ERROR_C
        case .pendiente: return PENDIENTE
        }
    }

    // ---- la lista de PASOS: · pendiente, arco que gira = en curso, ✓ hecho con un saltito, ! aviso, ✗ error
    func lista(_ t: Double) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            Text("PASOS").font(.system(size: 12, weight: .bold)).foregroundColor(SUAVE)
                .padding(.leading, 4).frame(height: 26, alignment: .topLeading)
            ForEach(m.vistos) { p in fila(p, t) }
        }
        .frame(width: 372, alignment: .leading)
    }

    func fila(_ p: Paso, _ t: Double) -> some View {
        let c = colorDe(p.estado)
        var texto = p.titulo
        if p.estado == .enCurso && p.progreso >= 0 && p.progreso < 100 { texto += "   \(p.progreso) %" }
        let k = Date().timeIntervalSince(p.cambio)
        let pop: Double = (p.estado == .hecho && k < 0.55) ? sin(k / 0.55 * Double.pi) * 0.35 : 0
        return HStack(spacing: 0) {
            icono(p.estado, c, t, 8.5 * (1 + pop)).frame(width: 26, height: 32)
            Text(texto)
                .font(.system(size: 14, weight: p.estado == .enCurso ? .bold : .regular))
                .foregroundColor(p.estado == .enCurso ? .white : c)
                .lineLimit(1).truncationMode(.tail)
                .padding(.leading, 8)
        }
        .frame(height: 32)
    }

    @ViewBuilder
    func icono(_ e: EstadoPaso, _ c: Color, _ t: Double, _ rad: Double) -> some View {
        switch e {
        case .enCurso:
            ZStack {
                Circle().fill(c.opacity((30 + 40 * (0.5 + 0.5 * sin(t * 3.0))) / 255)).frame(width: rad * 3.4, height: rad * 3.4)
                Circle().stroke(c.opacity(70.0 / 255), lineWidth: 2).frame(width: rad * 2, height: rad * 2)
                Circle().trim(from: 0, to: 110.0 / 360)
                    .stroke(c, style: StrokeStyle(lineWidth: 2.6, lineCap: .round))
                    .frame(width: rad * 2, height: rad * 2)
                    .rotationEffect(.degrees((t * 409).truncatingRemainder(dividingBy: 360)))
            }
        case .hecho:
            ZStack {
                Circle().fill(c).frame(width: rad * 2, height: rad * 2)
                Path { pa in
                    pa.move(to: CGPoint(x: rad - rad * 0.45, y: rad + rad * 0.02))
                    pa.addLine(to: CGPoint(x: rad - rad * 0.1, y: rad + rad * 0.38))
                    pa.addLine(to: CGPoint(x: rad + rad * 0.5, y: rad - rad * 0.34))
                }
                .stroke(Color(6, 22, 14), style: StrokeStyle(lineWidth: 2.2, lineCap: .round, lineJoin: .round))
                .frame(width: rad * 2, height: rad * 2)
            }
        case .aviso, .error:
            ZStack {
                Circle().fill(c).frame(width: rad * 2, height: rad * 2)
                Text(e == .aviso ? "!" : "✗").font(.system(size: 12, weight: .heavy)).foregroundColor(Color(10, 14, 20))
            }
        case .pendiente:
            Circle().stroke(c.opacity(120.0 / 255), lineWidth: 1.6).frame(width: rad * 2, height: rad * 2)
        }
    }

    // ---- la barra: degradado esmeralda -> cian sobre todo el ancho, con un brillo que la recorre mientras trabaja
    func barra(_ t: Double) -> some View {
        GeometryReader { geo in
            let w = Double(geo.size.width), h = Double(geo.size.height)
            let v = max(0, min(1, m.mostrado))
            let wf = v <= 0 ? 0 : max(h, w * v)
            let colores: [Color] = m.fase == 3 ? [Color(194, 68, 74), ERROR_C] : [ACENTO, CIAN]
            let fb = (t * 0.3).truncatingRemainder(dividingBy: 1.8) - 0.4
            let bw = min(120, wf)
            ZStack(alignment: .leading) {
                Capsule().fill(Color(28, 38, 60))
                ZStack(alignment: .leading) {
                    Capsule().fill(LinearGradient(colors: colores, startPoint: .leading, endPoint: .trailing))
                    if m.fase == 1 && v < 1 && wf > 0 {
                        Rectangle()
                            .fill(LinearGradient(colors: [Color.white.opacity(0), Color.white.opacity(150.0 / 255 * 0.55), Color.white.opacity(0)],
                                                 startPoint: .leading, endPoint: .trailing))
                            .frame(width: bw, height: h)
                            .offset(x: wf * fb - bw / 2)
                    }
                }
                .frame(width: w, height: h)
                .mask(alignment: .leading) { Capsule().frame(width: wf, height: h) }
            }
        }
    }

    // ---- donde Windows tiene el botón INSTALAR: aquí empieza sola; el botón dice lo que pasa (y en un error, CERRAR)
    func boton(_ t: Double) -> some View {
        let activo = m.fase == 3
        let texto = m.fase == 1 ? "INSTALANDO…" : (m.fase == 2 ? "ABRIENDO…" : "CERRAR")
        let k: Double = activo || m.fase == 2 ? 1 : 0.6
        let a = Color(22 * k, 163 * k, 106 * k), b = Color(70 * k, 228 * k, 170 * k)
        let fb = (t * 0.45).truncatingRemainder(dividingBy: 2.2) - 0.6
        return Button(action: { if activo { cerrar() } }) {
            ZStack {
                Capsule().fill(LinearGradient(colors: [a, b], startPoint: .leading, endPoint: .trailing))
                Capsule().fill(LinearGradient(stops: [
                    Gradient.Stop(color: Color.white.opacity(62.0 / 255), location: 0),
                    Gradient.Stop(color: Color.white.opacity(8.0 / 255), location: 0.5),
                    Gradient.Stop(color: Color.black.opacity(28.0 / 255), location: 1)], startPoint: .top, endPoint: .bottom))
                if m.fase == 1 {
                    GeometryReader { geo in
                        Rectangle()
                            .fill(LinearGradient(colors: [Color.white.opacity(0), Color.white.opacity(110.0 / 255 * 0.5), Color.white.opacity(0)],
                                                 startPoint: .leading, endPoint: .trailing))
                            .frame(width: 140, height: geo.size.height)
                            .offset(x: Double(geo.size.width) * fb - 70)
                    }
                    .clipShape(Capsule())
                }
                Capsule().stroke(Color(190, 225, 255, 150.0 / 255), lineWidth: 1.2)
                Text(texto).font(.system(size: 18.5, weight: .bold)).foregroundColor(.white)
                    .shadow(color: Color.black.opacity(0.35), radius: 0, x: 0, y: 1.5)
            }
        }
        .buttonStyle(.plain)
        .allowsHitTesting(activo)                     // (con .disabled SwiftUI lo apaga también en «ABRIENDO…»)
    }

    var firma: some View {
        HStack(spacing: 6) {
            Text(NOMBRE).font(.system(size: 12)).foregroundColor(FIRMA)
            if let mk = r.marca {
                Image(nsImage: mk).resizable().interpolation(.high).aspectRatio(contentMode: .fit).frame(height: 15).opacity(0.62)
            }
        }
    }
}

struct VistaInstalador: View {
    @ObservedObject var m: Modelo
    let r: Recursos
    let escena: Escena
    let titulo: String
    let ficha: String
    let verRegistro: () -> Void
    let cerrar: () -> Void

    var borde: Color { m.fase == 2 ? OK_C.opacity(0.5) : (m.fase == 3 ? ERROR_C.opacity(0.55) : LINEA) }

    var body: some View {
        // (1.9.29, la persona eligio para el instalador la propuesta 10 de 10, «como el inicio de una pelicula», y pidio
        // «hazlo igual para mac»: la misma de Windows. El banner y el cuerpo de antes quedan abajo, sin usarse.)
        Pelicula(m: m, r: r, verRegistro: verRegistro, cerrar: cerrar)
        .frame(width: ANCHO, height: ALTO)
        .background(FONDO)
        .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous).stroke(borde, lineWidth: 1))
    }
}


// ---------------------------------------------------------------------------------------------------------------- pelicula
/// (1.9.29) «Como el inicio de una pelicula», igual que en Windows (Instalador.cs, clase Pelicula): franjas negras arriba y
/// abajo, la foto de fondo que se acerca muy despacio, «CINEMA PRODUCTIONS PRESENTA», el titulo espaciado y la version, la
/// tira de 7 fotogramas que se llenan de color con el avance (el que sigue late en verde), el paso que corre con su
/// porcentaje, una linea fina de avance y, en la franja de abajo, «Ver registro», la nota y el boton.
struct Pelicula: View {
    @ObservedObject var m: Modelo
    let r: Recursos
    let verRegistro: () -> Void
    let cerrar: () -> Void
    @State private var entra = false
    let version = (Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String) ?? ""
    let franja: CGFloat = 70

    var pct: String { m.fase == 0 ? m.libres : m.fase == 3 ? "" : "\(Int((m.mostrado * 100).rounded())) %" }

    var lineaTexto: String {
        if m.fase == 0 { return "¿Dónde lo instalo?" }
        if m.fase == 3 { return "No se pudo terminar: pulsa «Ver registro» y envíanoslo si se repite" }
        if m.fase == 2 { return m.titulo + " " + m.cierre }
        let ps = m.vistos
        let i = ps.firstIndex { $0.estado == .enCurso } ?? ps.filter { $0.estado == .hecho || $0.estado == .aviso }.count
        if i >= ps.count { return "Preparando…" }
        var a = ps[i].accion
        while a.hasSuffix("…") || a.hasSuffix(".") { a.removeLast() }
        return a + "  ·  escena \(i + 1) de \(ps.count)"
    }

    var body: some View {
        // (la persona: «se ve trabada») lo quieto queda fuera del reloj: solo la tira y el avance se recalculan cada cuadro
        ZStack(alignment: .topLeading) {
                Color.black
                escena().frame(width: ANCHO, height: ALTO - 2 * franja).offset(y: franja)
                Color.black.opacity(m.ia.visible ? 0.62 : 0).frame(width: ANCHO, height: ALTO - 2 * franja).offset(y: franja)
                // la franja de arriba: el logo y el nombre del instalador
                HStack(spacing: 10) {
                    if let l = r.logo { Image(nsImage: l).resizable().interpolation(.high).frame(width: 30, height: 30) }
                    Text("Instalar " + NOMBRE).font(.system(size: 13, weight: .bold)).foregroundColor(Color(200, 210, 215))
                }
                .offset(x: 26, y: 20)
                // los titulos y la tira de fotogramas; mientras se ponen las IA, su escena
                if m.ia.visible {
                    EscenaIA(m: m, r: r).offset(x: 40, y: 92).transition(.opacity)
                } else {
                    pelicula.transition(.opacity)
                }
                if m.ia.pregunta == nil { avance }
                if m.fase == 0 { elegida }
                // la franja de abajo: «Ver registro», la nota y el boton
                Button(action: { if m.fase == 0 { cerrar() } else { verRegistro() } }) {
                    Text(m.fase == 0 ? "Cancelar" : "Ver registro").font(.system(size: 13)).foregroundColor(Color.white.opacity(0.85)).underline()
                }
                .buttonStyle(.plain)
                .offset(x: 40, y: ALTO - franja + 25)
                if m.fase == 0 {
                    pastilla("CAMBIAR…", false) { m.elegir?(false) }
                        .frame(width: 150, height: 42).offset(x: ANCHO - 40 - 220 - 12 - 150, y: ALTO - franja + 14)
                } else if m.ia.pregunta == nil {
                    nota.frame(width: ANCHO - 170 - 280, height: 20).offset(x: 170, y: ALTO - franja + 25)
                } else {
                    pastilla("DESPUÉS", false) { m.responderIA?(.despues) }
                        .frame(width: 150, height: 42).offset(x: ANCHO - 40 - 220 - 12 - 150, y: ALTO - franja + 14)
                }
                boton(0).frame(width: 220, height: 42).offset(x: ANCHO - 40 - 220, y: ALTO - franja + 14)
        }
        .frame(width: ANCHO, height: ALTO, alignment: .topLeading)
        .animation(.easeInOut(duration: 0.6), value: m.ia.visible)
        .animation(.easeInOut(duration: 0.35), value: m.ia.pregunta)
        .animation(.easeInOut(duration: 0.6), value: m.disco)
        .animation(.easeInOut(duration: 0.35), value: m.fase)
        .animation(.easeInOut(duration: 0.25), value: m.donde + m.dondeMal)
        .onAppear { entra = true }
    }

    // (fase 0) la carpeta donde quedará TODO, o por qué ahí no
    var elegida: some View {
        HStack(spacing: 10) {
            Image(systemName: m.dondeMal.isEmpty ? "folder" : "exclamationmark.triangle").font(.system(size: 14, weight: .light))
            Text(m.dondeMal.isEmpty ? m.donde : m.dondeMal).font(.system(size: 14)).lineLimit(1).truncationMode(.middle)
        }
        .foregroundColor(m.dondeMal.isEmpty ? Color(200, 210, 215) : AVISO_C)
        .frame(width: ANCHO - 80, alignment: .leading).offset(x: 40, y: 458)
        .id(m.donde + m.dondeMal).transition(.opacity)
    }

    // lo que va a ocupar en el disco; si no se sabe, que no toca nada de la persona
    @ViewBuilder
    var nota: some View {
        if let d = m.disco {
            BarraDisco(d: d, hecho: m.ia.visible ? m.mostradoIA : (m.fase == 2 ? 1 : 0)).transition(.opacity)
        } else {
            Text("Solo para tu usuario · tu material no se toca").font(.system(size: 11.5)).foregroundColor(Color(140, 155, 160))
        }
    }

    // los titulos y la tira
    var pelicula: some View {
        ZStack(alignment: .topLeading) {
                Text("CINEMA PRODUCTIONS PRESENTA").font(.system(size: 11.5, weight: .bold)).tracking(6)
                    .foregroundColor(Color(226, 176, 79))
                    .frame(width: ANCHO).offset(y: 114)
                    .modifier(Entrada(entra: entra, retraso: 0))
                Text("TRÁILER AUTOMÁTICO").font(.system(size: 40, weight: .light)).tracking(8).foregroundColor(.white)
                    .frame(width: ANCHO).offset(y: 136)
                    .modifier(Entrada(entra: entra, retraso: 0.15))
                Text("VERSIÓN " + version).font(.system(size: 12)).tracking(3).foregroundColor(Color(175, 190, 195))
                    .frame(width: ANCHO).offset(y: 204)
                    .modifier(Entrada(entra: entra, retraso: 0.3))
                TimelineView(.animation(minimumInterval: 1.0 / 30.0)) { ctx in
                    tira(ctx.date.timeIntervalSinceReferenceDate)
                }
                .frame(width: ANCHO - 80, height: 124).offset(x: 40, y: 262)
        }
        .frame(width: ANCHO, height: ALTO, alignment: .topLeading)
    }

    // el paso que corre y el porcentaje, con la linea fina de avance; con las IA, «12 de 31» y lo que falta
    var avance: some View {
        let conIA = m.ia.visible
        let lleno = CGFloat(max(0, min(1, conIA ? m.mostradoIA : m.mostrado)))
        return ZStack(alignment: .topLeading) {
                HStack(alignment: .firstTextBaseline) {
                    Text(conIA ? m.ia.cuenta : lineaTexto)
                        .font(.system(size: 15.5, weight: m.fase == 2 ? .bold : .regular))
                        .foregroundColor(m.fase == 3 ? ERROR_C : .white)
                        .lineLimit(1).truncationMode(.tail)
                    Spacer()
                    Text(conIA ? rato(m.ia.faltan) : pct).font(.system(size: 19, weight: .light)).monospacedDigit().foregroundColor(.white)
                }
                .frame(width: ANCHO - 80).offset(x: 40, y: 408)
                ZStack(alignment: .leading) {
                    Rectangle().fill(Color.white.opacity(40.0 / 255))
                    Rectangle().fill(m.fase == 3 ? ERROR_C : Color.white.opacity(0.92)).frame(width: (ANCHO - 80) * lleno)
                }
                .frame(width: ANCHO - 80, height: 3).offset(x: 40, y: 446)
        }
        .frame(width: ANCHO, height: ALTO, alignment: .topLeading)
        .allowsHitTesting(false)
    }

    // la escena: la foto que se acerca muy despacio, oscurecida y con el pie en negro
    func escena() -> some View {
        ZStack {
            if let f = r.fondo {
                Image(nsImage: f).resizable().interpolation(.high).aspectRatio(contentMode: .fill)
                    .frame(width: ANCHO, height: ALTO - 2 * franja).clipped()
            }
            Color.black.opacity(120.0 / 255)
            LinearGradient(stops: [Gradient.Stop(color: Color.black.opacity(0), location: 0.35),
                                   Gradient.Stop(color: Color.black.opacity(235.0 / 255), location: 1)],
                           startPoint: .top, endPoint: .bottom)
        }
        .clipped()
    }

    // la tira de pelicula: 7 fotogramas que se llenan de color con el avance; el que sigue late en verde
    func tira(_ t: Double) -> some View {
        let n = max(1, r.cuadros.count)
        let llenos = m.fase == 2 ? n : Int(floor(m.mostrado * Double(n) + 1e-6))
        let hoyos = HStack(spacing: 11) {
            ForEach(0..<36, id: \.self) { _ in RoundedRectangle(cornerRadius: 2).fill(Color(4, 4, 4)).frame(width: 10, height: 7) }
        }
        return ZStack {
            RoundedRectangle(cornerRadius: 8).fill(Color(20, 20, 20))
            VStack(spacing: 0) { hoyos; Spacer(); hoyos }.padding(.vertical, 7)
            HStack(spacing: 8) {
                ForEach(0..<r.cuadros.count, id: \.self) { i in
                    Color.clear.frame(height: 78)
                        .overlay(Image(nsImage: r.cuadros[i]).resizable().interpolation(.high).scaledToFill()
                                    .saturation(i < llenos ? 1 : 0).brightness(i < llenos ? 0 : -0.45)
                                    .animation(.easeInOut(duration: 0.5), value: i < llenos))
                        .clipShape(RoundedRectangle(cornerRadius: 5))
                        .overlay(RoundedRectangle(cornerRadius: 5)
                                    .stroke(Color.white.opacity(i == llenos && m.fase == 1 ? 0.5 + 0.45 * sin(t * 3.2) : 0), lineWidth: 1.6))
                }
            }
            .padding(.horizontal, 18)
        }
    }

    // el boton: aqui la instalacion empieza sola; dice lo que pasa (y en un error, CERRAR)
    // Con las IA, lo que se puede hacer: dejarlas para despues o, si hay que preguntar algo, seguir.
    @ViewBuilder
    func boton(_ t: Double) -> some View {
        if m.fase == 0 {
            pastilla("INSTALAR", m.dondeMal.isEmpty) { m.elegir?(true) }.allowsHitTesting(m.dondeMal.isEmpty)
        } else if let q = m.ia.pregunta {
            pastilla(q == .faltanPiezas ? "BUSCAR CARPETA" : "REINTENTAR", true) {
                if q != .faltanPiezas {
                    m.responderIA?(.reintentar)
                } else if let c = elegirCarpetaIA() {
                    m.responderIA?(.otraCarpeta(c))
                }
            }
        } else if m.ia.visible && !m.ia.listas {
            pastilla(m.ia.dejando ? "PARANDO…" : "DEJAR PARA DESPUÉS", false) {
                m.ia.dejando = true
                m.dejarIA?()
            }
            .allowsHitTesting(!m.ia.dejando)
        } else {
            pastilla(m.fase == 1 ? "INSTALANDO…" : (m.fase == 2 ? "ABRIENDO…" : "CERRAR"), m.fase == 2) { cerrar() }
                .allowsHitTesting(m.fase == 3)
        }
    }

    // (la persona: «en vez de verde, blanco; todo mas elegante») pastilla de contorno blanco fino; lista, blanca llena
    func pastilla(_ texto: String, _ lleno: Bool, _ hacer: @escaping () -> Void) -> some View {
        Button(action: hacer) {
            ZStack {
                Capsule().fill(Color.white.opacity(lleno ? 0.95 : 0.04))
                Capsule().stroke(Color.white.opacity(lleno ? 0 : 0.75), lineWidth: 1)
                Text(texto).font(.system(size: texto.count > 15 ? 11.5 : 13, weight: .semibold)).tracking(texto.count > 15 ? 1.4 : 2)
                    .foregroundColor(lleno ? Color.black : Color.white.opacity(m.fase == 1 ? 0.85 : 1)).lineLimit(1)
            }
            .contentShape(Capsule())
        }
        .buttonStyle(.plain)
    }
}

// ---------------------------------------------------------------------------------------------------------------- instalación
struct Fallo: Error {
    let texto: String
}

/// La instalación de verdad (en un hilo aparte; la ventana se entera por el Modelo, en el hilo principal).
final class Instalacion {
    let m: Modelo
    let origen: String                       // Resources/TrailerAutomatico.zip
    let version: String
    var destino = ""
    var registro: FileHandle?

    init(m: Modelo, origen: String, version: String) {
        self.m = m
        self.origen = origen
        self.version = version
        let fm = FileManager.default
        try? fm.createDirectory(atPath: (REGISTRO as NSString).deletingLastPathComponent, withIntermediateDirectories: true)
        if !fm.fileExists(atPath: REGISTRO) { fm.createFile(atPath: REGISTRO, contents: Data()) }
        registro = FileHandle(forWritingAtPath: REGISTRO)
        _ = registro?.seekToEndOfFile()
    }

    func anotar(_ s: String) {
        let f = DateFormatter()
        f.dateFormat = "yyyy-MM-dd HH:mm:ss"
        registro?.write(Data("\(f.string(from: Date()))  \(s)\n".utf8))
    }

    func ui(_ f: @escaping () -> Void) { DispatchQueue.main.async(execute: f) }
    func paso(_ i: Int, _ e: EstadoPaso, _ progreso: Int = -1) { ui { self.m.paso(i, e, progreso) } }
    func info(_ s: String) { ui { self.m.info = s } }

    func correr() {
        #if arch(arm64)
        let arq = "Apple Silicon"
        #else
        let arq = "Intel"
        #endif
        anotar("== Instalar \(NOMBRE) \(version) (\(arq)) · macOS \(ProcessInfo.processInfo.operatingSystemVersionString)")
        anotar("desde \(Bundle.main.bundlePath)")
        paso(P_CERRAR, .enCurso)
        let junto = carpetaDelDisco(version)
        anotar("el instalador está en \(junto ?? "(no se sabe)")")
        let vienen = resumenIA(junto) != nil                     // sin su carpeta al lado, ni se ofrecen ni se bajan
        ui { self.m.conIA = vienen }
        let conIA = vienen && cabeTodo(junto)
        cerrarAnterior()
        paso(P_CERRAR, .hecho)

        paso(P_COPIAR, .enCurso, 0)
        do {
            try copiar()
        } catch let f as Fallo {
            anotar("ERROR copiar: " + f.texto)
            ui { self.m.fallar(P_COPIAR, f.texto) }
            return
        } catch {
            anotar("ERROR copiar: \(error.localizedDescription)")
            ui { self.m.fallar(P_COPIAR, error.localizedDescription) }
            return
        }
        paso(P_COPIAR, .hecho)

        paso(P_DOCK, .enCurso)
        let dock = fijarEnDock(destino)
        anotar(dock ? "Dock: fijado" : "AVISO Dock: no se pudo fijar")
        paso(P_DOCK, dock ? .hecho : .aviso)

        var ias = FinIA.nada
        if vienen {
            ias = conIA ? ponerIAs(junto) : .despues
        } else {
            anotar("sin carpeta IA al lado: se instala solo el programa")
            paso(P_IA, .hecho)
        }

        paso(P_FUENTES, .enCurso, 0)
        let (ok, texto) = tareaInstalar()
        anotar((ok ? "tarea instalar: " : "AVISO tarea instalar: ") + texto)
        if let c = CASA {                                        // la marca, al final: hasta aquí, un corte no deja media casa que parezca entera
            let dice = "Aquí vive Tráiler automático: el programa, sus datos, la inteligencia artificial, tu trabajo y los videos terminados.\n" +
                "No borres este archivo: así sabe el programa que todo va en esta carpeta.\n"
            do {
                try dice.write(toFile: c + "/" + MARCA, atomically: true, encoding: .utf8)
                anotar("la casa: \(c)")
            } catch {
                anotar("ERROR marca: \(error.localizedDescription)")
                ui { self.m.fallar(P_FUENTES, "No se pudo escribir en \(aLaVista(c)).") }
                return
            }
        }
        paso(P_FUENTES, ok ? .hecho : .aviso)
        anotar("listo: \(destino)")
        ui { self.m.terminar(avisos: !dock || !ok, ias: ias) }
    }

    /// Ya estaba instalada: solo se ponen las IA que falten. El programa puede estar abierto (y armando): no se cierra.
    func completar(_ app: String) {
        destino = app
        let junto = carpetaDelDisco(version)
        let vienen = resumenIA(junto) != nil
        ui { self.m.conIA = vienen }
        let faltan = vienen ? cuantoFalta(app, junto) : nil
        anotar("== ya instalada (\(versionDe(app) ?? "?")) · " + (vienen
            ? "IA que faltan: \(faltan.map { String($0.ias) } ?? "no lo sabe decir")" : "sin carpeta IA al lado"))
        ui { for i in [P_CERRAR, P_COPIAR, P_DOCK] { self.m.paso(i, .hecho) } }
        var ias = FinIA.nada
        if let f = faltan, f.ias > 0 { ias = ponerIAs(junto, f) }
        let quedan = ias
        ui {
            self.m.paso(P_FUENTES, .hecho)
            self.m.terminar(avisos: false, ias: quedan)
        }
    }

    /// Lo que mide el programa (el .zip va sin comprimir).
    var bytesPrograma: Int64 {
        return ((try? FileManager.default.attributesOfItem(atPath: origen)[.size] as? NSNumber)?.int64Value) ?? 0
    }

    // ---- las IA: las pone el programa recién copiado (ias_mac.swift). Nada de lo que pase aquí deshace la instalación
    /// ANTES de copiar nada: si las IA vienen con el instalador, ¿cabe todo? false = sigue sin ellas. Con IA ya puestas no se sabe
    /// cuánto falta: eso lo mira el programa.
    func cabeTodo(_ junto: String?) -> Bool {
        if FileManager.default.fileExists(atPath: DATOS + "/ia/paquete.json") { return true }
        while let r = resumenIA(junto) {
            let d = discoDeCasa(bytesPrograma + r.bytes), hace = d.hace + SOBRA_IA
            anotar("las IA vienen en \(r.carpeta): \(r.ias) para esta Mac (\(nivelDeEstaMac())); hacen falta \(gigas(hace)) y hay \(gigas(d.libres))")
            if d.libres == 0 || d.libres >= hace {
                ui { self.m.disco = d }
                return true
            }
            if case .despues = preguntar(.noCabe(falta: hace - d.libres, hace: hace)) {
                anotar("sigue sin las IA")
                return false
            }
        }
        return true
    }

    func ponerIAs(_ junto: String?, _ sabido: CuantoIA? = nil) -> FinIA {
        // de un disco lento o de internet pueden ser horas: que la Mac no se duerma a la mitad
        let vigilia = ProcessInfo.processInfo.beginActivity(options: [.userInitiated, .idleSystemSleepDisabled], reason: "Poniendo las IA")
        defer { ProcessInfo.processInfo.endActivity(vigilia) }
        paso(P_IA, .enCurso)
        if let q = sabido ?? cuantoFalta(destino, junto), q.ias > 0 {
            let d = discoDeCasa(q.bytes)
            anotar("faltan \(q.ias) IA: \(gigas(q.bytes)); hay \(gigas(d.libres))")
            ui { self.m.disco = d }
        }
        var carpeta = junto
        while true {
            let tarea = TareaIA(anotar: { self.anotar($0) }, cambiar: { f in self.ui { f(&self.m.ia) } })
            ui {
                self.m.ia.dejando = false
                self.m.dejarIA = { tarea.dejar() }
            }
            let fin = tarea.correr(destino, carpeta)
            ui { self.m.dejarIA = nil }
            switch fin {
            case .listas:
                if tarea.cuantas > 0 { Thread.sleep(forTimeInterval: 1.6) }          // que se vea la última puesta
                ui { self.m.ia.visible = false }
                paso(P_IA, .hecho)
                return tarea.cuantas > 0 ? .listas(tarea.cuantas) : .nada
            case .noSabe:
                ui { self.m.ia.visible = false }
                paso(P_IA, .hecho)
                return .nada
            case .despues:
                ui { self.m.ia.visible = false }
                paso(P_IA, .aviso)
                return .despues
            case .pregunta(let q):
                switch preguntar(q) {
                case .reintentar: anotar("reintenta las IA")
                case .otraCarpeta(let c): carpeta = c
                case .despues:
                    anotar("las IA, para después")
                    paso(P_IA, .aviso)
                    return .despues
                }
            }
        }
    }

    /// Enseña la pregunta y espera, en el hilo de la instalación, a que la persona conteste.
    func preguntar(_ q: PreguntaIA) -> RespuestaIA {
        anotar("pregunta: \(q)")
        let listo = DispatchSemaphore(value: 0)
        var contesta = RespuestaIA.despues
        ui {
            self.m.responderIA = { r in
                contesta = r
                self.m.responderIA = nil
                self.m.ia.pregunta = nil
                self.m.ia.visible = false
                listo.signal()
            }
            self.m.ia.visible = true
            self.m.ia.pregunta = q
        }
        listo.wait()
        return contesta
    }

    // ---- 1. cerrar la versión anterior (si está abierta) y lo que quede corriendo del programa
    func cerrarAnterior() {
        let abiertas = NSRunningApplication.runningApplications(withBundleIdentifier: ID_APP)
        if abiertas.isEmpty { return }
        anotar("cerrando \(abiertas.count) ventana(s) del programa")
        for a in abiertas { a.terminate() }
        let fin = Date().addingTimeInterval(10)
        while Date() < fin && abiertas.contains(where: { !$0.isTerminated }) { Thread.sleep(forTimeInterval: 0.3) }
        for a in abiertas where !a.isTerminated { a.forceTerminate() }
        Thread.sleep(forTimeInterval: 0.5)
    }

    // ---- 2. copiar el programa a Aplicaciones
    func copiar() throws {
        let fm = FileManager.default
        guard fm.fileExists(atPath: origen) else {
            throw Fallo(texto: "Al instalador le falta el programa (\(ZIP_APP)). Vuelve a bajar el instalador.")
        }
        let enApps = "/Applications/" + NOMBRE_APP
        let enUsuario = HOME + "/Applications/" + NOMBRE_APP
        var admin = false
        if let c = CASA {
            destino = c + "/Programa/" + NOMBRE_APP
            do {
                try fm.createDirectory(atPath: c + "/Programa", withIntermediateDirectories: true)
            } catch {
                throw Fallo(texto: "No se pudo hacer la carpeta \(aLaVista(c)): \(error.localizedDescription)")
            }
        } else if fm.fileExists(atPath: enApps) {
            destino = enApps
            // la de las Mac instaladas con el .pkg (hasta la 1.5.1) es del sistema: reemplazarla pide la contraseña
            let dueno = (try? fm.attributesOfItem(atPath: enApps)[.ownerAccountID] as? NSNumber)?.intValue ?? -1
            admin = dueno != Int(getuid()) || !fm.isWritableFile(atPath: "/Applications")
        } else if fm.isWritableFile(atPath: "/Applications") {
            destino = enApps
        } else {
            destino = enUsuario
            try? fm.createDirectory(atPath: HOME + "/Applications", withIntermediateDirectories: true)
        }
        anotar("destino: \(destino)\(admin ? " (con contraseña: la instalada es del sistema)" : "")")
        info("Se instala en \(destino.replacingOccurrences(of: HOME, with: "~")) sin contraseña. Trae ffmpeg, las plantillas, " +
             "la música, los SFX y las fuentes. Tus carpetas y tus videos no se tocan." +
             (versionDe(destino).map { " Reemplaza la versión \($0)." } ?? ""))
        // el .zip va sin comprimir (el .dmg ya comprime): mide lo mismo que el programa descomprimido, sirve para el avance
        let total = max(1, ((try? fm.attributesOfItem(atPath: origen)[.size] as? NSNumber)?.int64Value) ?? 1)
        let nuevo = destino + ".nuevo", viejo = destino + ".viejo"
        let p = Process()
        if admin {
            // un guion temporal (ruta sin espacios ni comillas) que corre con la contraseña de un administrador
            let guion = NSTemporaryDirectory() + "trailer_instalar_\(getpid()).sh"
            func q(_ s: String) -> String { return "'" + s.replacingOccurrences(of: "'", with: "'\\''") + "'" }
            let texto = "#!/bin/bash\nset -e\nrm -rf \(q(nuevo)) \(q(viejo))\n/usr/bin/ditto -x -k \(q(origen)) \(q(nuevo))\n" +
                "[ -d \(q(destino)) ] && mv \(q(destino)) \(q(viejo))\nmv \(q(nuevo)) \(q(destino))\nrm -rf \(q(viejo))\n" +
                "/usr/bin/xattr -dr com.apple.quarantine \(q(destino)) 2>/dev/null || true\n"
            try texto.write(toFile: guion, atomically: true, encoding: .utf8)
            p.executableURL = URL(fileURLWithPath: "/usr/bin/osascript")
            p.arguments = ["-e", "do shell script \"/bin/bash \(guion)\" with administrator privileges"]
        } else {
            try? fm.removeItem(atPath: nuevo)
            try? fm.removeItem(atPath: viejo)
            p.executableURL = URL(fileURLWithPath: "/usr/bin/ditto")
            p.arguments = ["-x", "-k", origen, nuevo]
        }
        let errores = Pipe()
        p.standardError = errores
        p.standardOutput = FileHandle.nullDevice
        p.standardInput = FileHandle.nullDevice
        try p.run()
        let inicio = Date()
        while p.isRunning {
            Thread.sleep(forTimeInterval: 0.4)
            if fm.fileExists(atPath: nuevo) { paso(1, .enCurso, min(99, Int(Double(tamano(nuevo)) * 100 / Double(total)))) }
        }
        let err = String(decoding: errores.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self)
            .trimmingCharacters(in: .whitespacesAndNewlines)
        anotar("copia: código \(p.terminationStatus) en \(Int(Date().timeIntervalSince(inicio))) s\(err.isEmpty ? "" : " · " + err)")
        if p.terminationStatus != 0 {
            try? fm.removeItem(atPath: nuevo)
            if admin && err.contains("-128") { throw Fallo(texto: "Se canceló la contraseña: el programa no se reemplazó.") }
            throw Fallo(texto: "No se pudo copiar el programa a \(destino) (\(err.isEmpty ? "código \(p.terminationStatus)" : err)).")
        }
        if !admin {
            guard fm.isExecutableFile(atPath: nuevo + "/Contents/MacOS/TrailerAutomatico") else {
                try? fm.removeItem(atPath: nuevo)
                throw Fallo(texto: "La copia del programa quedó incompleta (¿falta espacio en el disco?).")
            }
            if fm.fileExists(atPath: destino) { try fm.moveItem(atPath: destino, toPath: viejo) }
            do {
                try fm.moveItem(atPath: nuevo, toPath: destino)
            } catch {
                if fm.fileExists(atPath: viejo) { try? fm.moveItem(atPath: viejo, toPath: destino) }
                throw Fallo(texto: "No se pudo poner el programa en su lugar: \(error.localizedDescription)")
            }
            try? fm.removeItem(atPath: viejo)
            ejecutar("/usr/bin/xattr", ["-dr", "com.apple.quarantine", destino])
        }
        guard fm.isExecutableFile(atPath: destino + "/Contents/MacOS/TrailerAutomatico") else {
            throw Fallo(texto: "El programa no quedó en \(destino).")
        }
        // la de la otra carpeta (de una instalación anterior) se quita: que quede una sola
        let otra = destino == enApps ? enUsuario : enApps
        if CASA == nil && fm.fileExists(atPath: otra) && (try? fm.removeItem(atPath: otra)) != nil { anotar("quitada la de \(otra)") }
        // que Finder, Launchpad y el Dock la vean ya con su icono
        ejecutar(LSREGISTER, ["-f", destino])
        anotar("copiado: \(destino) (\(versionDe(destino) ?? "?"))")
    }

    // ---- 3. fijarla en el Dock (una vez; se quitan las de otras rutas). Si el Dock no tiene sus ajustes, no se toca.
    func fijarEnDock(_ app: String) -> Bool {
        let (c1, datos) = ejecutar("/usr/bin/defaults", ["export", "com.apple.dock", "-"])
        guard c1 == 0, !datos.isEmpty,
              let leido = try? PropertyListSerialization.propertyList(from: datos, options: [.mutableContainersAndLeaves], format: nil),
              var d = leido as? [String: Any],
              var apps = d["persistent-apps"] as? [[String: Any]] else { return false }
        func ruta(_ t: [String: Any]) -> String {
            guard let td = t["tile-data"] as? [String: Any], let fd = td["file-data"] as? [String: Any],
                  let s = fd["_CFURLString"] as? String else { return "" }
            var r = s
            if let u = URL(string: s), u.isFileURL { r = u.path }
            while r.count > 1 && r.hasSuffix("/") { r.removeLast() }
            return r
        }
        let antes = apps.count
        apps.removeAll { t in
            let r = ruta(t)
            return r.hasSuffix("/" + NOMBRE_APP) && r != app
        }
        if !apps.contains(where: { ruta($0) == app }) {
            let archivo: [String: Any] = ["_CFURLString": URL(fileURLWithPath: app, isDirectory: true).absoluteString,
                                          "_CFURLStringType": 15]
            let datosTile: [String: Any] = ["file-label": NOMBRE, "bundle-identifier": ID_APP, "file-data": archivo]
            apps.append(["tile-type": "file-tile", "tile-data": datosTile])
        } else if apps.count == antes {
            return true                                          // ya estaba fijada: no se reinicia el Dock
        }
        d["persistent-apps"] = apps
        guard let nuevo = try? PropertyListSerialization.data(fromPropertyList: d, format: .binary, options: 0) else { return false }
        let (c2, _) = ejecutar("/usr/bin/defaults", ["import", "com.apple.dock", "-"], entrada: nuevo)
        if c2 != 0 { return false }
        ejecutar("/usr/bin/killall", ["Dock"])
        return true
    }

    // ---- 5. lo que hacía el .pkg: el programa recién instalado lo hace con «--tarea instalar» (líneas PROGRESO|n|texto)
    func tareaInstalar() -> (Bool, String) {
        let estado = NSTemporaryDirectory() + "trailer_instalar_\(getpid()).txt"
        FileManager.default.createFile(atPath: estado, contents: Data())
        let p = Process()
        p.executableURL = URL(fileURLWithPath: destino + "/Contents/MacOS/TrailerAutomatico")
        p.arguments = ["--tarea", "instalar", estado]
        p.standardInput = FileHandle.nullDevice
        p.standardOutput = FileHandle.nullDevice
        p.standardError = FileHandle.nullDevice
        do {
            try p.run()
        } catch {
            return (false, "no se pudo abrir el programa: \(error.localizedDescription)")
        }
        let inicio = Date()
        var ultima = ""
        func leer() {
            for l in leerTexto(estado).split(separator: "\n") {
                let partes = l.split(separator: "|", maxSplits: 2, omittingEmptySubsequences: false).map(String.init)
                if partes.first == "PROGRESO" && partes.count >= 3 {
                    paso(P_FUENTES, .enCurso, Int(partes[1]) ?? 0)
                } else if partes.first == "OK" || partes.first == "ERROR" {
                    ultima = String(l)
                }
            }
        }
        while p.isRunning {
            Thread.sleep(forTimeInterval: 0.3)
            leer()
            if Date().timeIntervalSince(inicio) > 300 {
                p.terminate()
                return (false, "tardó demasiado (más de 5 minutos)")
            }
        }
        leer()
        try? FileManager.default.removeItem(atPath: estado)
        if ultima.hasPrefix("OK|") { return (true, String(ultima.dropFirst(3))) }
        if ultima.hasPrefix("ERROR|") { return (false, String(ultima.dropFirst(6))) }
        return (false, "el programa terminó sin decir cómo le fue (código \(p.terminationStatus))")
    }
}

// ---------------------------------------------------------------------------------------------------------------- respaldo
/// Ventana sencilla de AppKit (título, estado y barra) para una Mac sin gráfica Metal o con la virtual de una Mac Intel (como
/// la de GitHub): ahí la ventana animada de SwiftUI se cae al dibujarse. Instala igual. También con «instalar --sencilla».
final class VistaSencilla {
    let ventana: NSWindow
    let estado = NSTextField(labelWithString: "Preparando la instalación…")
    let barra = NSProgressIndicator()
    let despues = NSButton(title: "Dejar para después", target: nil, action: nil)

    init(titulo: String) {
        ventana = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 520, height: 150), styleMask: [.titled, .miniaturizable],
                           backing: .buffered, defer: false)
        ventana.title = titulo
        let t = NSTextField(labelWithString: titulo)
        t.font = NSFont.boldSystemFont(ofSize: 18)
        t.frame = NSRect(x: 24, y: 98, width: 472, height: 26)
        estado.frame = NSRect(x: 24, y: 66, width: 472, height: 20)
        estado.textColor = .secondaryLabelColor
        estado.lineBreakMode = .byTruncatingTail
        barra.isIndeterminate = false
        barra.minValue = 0
        barra.maxValue = 100
        barra.style = .bar
        barra.frame = NSRect(x: 24, y: 40, width: 472, height: 20)
        despues.bezelStyle = .rounded
        despues.controlSize = .small
        despues.frame = NSRect(x: 346, y: 8, width: 156, height: 24)
        despues.isHidden = true
        ventana.contentView?.addSubview(despues)
        ventana.contentView?.addSubview(t)
        ventana.contentView?.addSubview(estado)
        ventana.contentView?.addSubview(barra)
        ventana.center()
        ventana.makeKeyAndOrderFront(nil)
    }

    func actualizar(_ m: Modelo) {
        let conIA = m.ia.visible
        despues.isHidden = !conIA || m.ia.dejando
        barra.doubleValue = (conIA ? m.mostradoIA : m.mostrado) * 100
        if conIA {
            estado.stringValue = [m.ia.cuenta, m.ia.nombre, rato(m.ia.faltan)].filter { !$0.isEmpty }.joined(separator: "  ·  ")
        } else {
            estado.stringValue = m.fase == 3 ? m.titulo : (m.fase == 2 ? m.titulo + " " + m.cierre
                                                                       : "\(m.titulo)  ·  \(Int((m.mostrado * 100).rounded())) %")
        }
    }

    /// Lo mismo que pregunta la otra ventana, en un aviso de macOS.
    func preguntar(_ q: PreguntaIA) -> RespuestaIA {
        let a = NSAlert()
        switch q {
        case .noCabe(let falta, let hace):
            a.messageText = "Faltan \(gigas(falta))"
            a.informativeText = "Hacen falta \(gigas(hace)) para instalar todo."
        case .sinSitio(let falta):
            a.messageText = "Faltan \(gigas(falta))"
            a.informativeText = "Libera espacio y sigue donde iba."
        case .faltanPiezas:
            a.messageText = "¿Dónde está la carpeta «IA»?"
            a.informativeText = "Viene junto al instalador. Sin internet no se pueden bajar."
        case .fallo(let texto):
            a.messageText = texto
            a.informativeText = "Lo que ya se puso se queda."
        }
        a.addButton(withTitle: q == .faltanPiezas ? "Buscar carpeta…" : "Reintentar")
        a.addButton(withTitle: "Después")
        if a.runModal() != .alertFirstButtonReturn { return .despues }
        if q != .faltanPiezas { return .reintentar }
        return elegirCarpetaIA().map { RespuestaIA.otraCarpeta($0) } ?? .reintentar
    }
}

// ---------------------------------------------------------------------------------------------------------------- app
final class VentanaSinMarco: NSWindow {
    override var canBecomeKey: Bool { true }
    override var canBecomeMain: Bool { true }
}

final class Instalador: NSObject, NSApplicationDelegate {
    let m = Modelo()
    let escena = Escena()
    var ventana: NSWindow?
    var reloj: Timer?
    var antes = Date()
    var abierto = false
    var instalando = false
    var sencilla: VistaSencilla?
    var avisoError = false
    var demo: [(Double, () -> Void)] = []
    var tDemo = Date()
    let args = CommandLine.arguments
    var esDemo: Bool { args.contains { $0.hasPrefix("--demo") } }
    var preguntando = false
    lazy var recursos = Bundle.main.resourcePath ?? "."
    lazy var origen = recursos + "/" + ZIP_APP
    lazy var version = (Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String) ?? "?"

    /// (30-dic) Fase 0: la carpeta, lo que hay libre y si ahí se puede. Al aceptar, `sigue`.
    func preguntarDonde(_ sigue: @escaping () -> Void) {
        let hace = (((try? FileManager.default.attributesOfItem(atPath: origen)[.size] as? NSNumber)?.int64Value) ?? 2_000_000_000) + 3_000_000_000
        var casa = HOME + "/" + CARPETA_CASA
        func mira() {
            m.donde = aLaVista(casa)
            m.libres = discoDe(casa, hace).libres > 0 ? gigas(discoDe(casa, hace).libres) + " libres" : ""
            m.dondeMal = problema(casa, hace) ?? ""
        }
        m.fase = 0
        m.titulo = "¿Dónde lo instalo?"
        mira()
        m.elegir = { [weak self] si in
            guard let self = self else { return }
            if !si {
                if let c = elegirCarpetaCasa() { casa = c }
                mira()
                return
            }
            mira()
            if !self.m.dondeMal.isEmpty || self.esDemo { return }
            CASA = casa
            self.m.fase = 1
            self.m.titulo = "Preparando la instalación…"
            self.m.elegir = nil
            sigue()
        }
        if sencilla != nil && !esDemo {
            DispatchQueue.main.async {                           // sin la ventana animada: lo mismo, en un aviso de macOS
                while self.m.fase == 0 {
                    let a = NSAlert()
                    a.messageText = "¿Dónde lo instalo?"
                    a.informativeText = self.m.dondeMal.isEmpty ? "Todo queda en \(self.m.donde)" : "\(self.m.donde)\n\(self.m.dondeMal)"
                    a.addButton(withTitle: "Instalar")
                    a.addButton(withTitle: "Cambiar…")
                    a.addButton(withTitle: "Cancelar")
                    switch a.runModal() {
                    case .alertFirstButtonReturn: self.m.elegir?(true)
                    case .alertSecondButtonReturn: self.m.elegir?(false)
                    default:
                        NSApp.terminate(nil)
                        return
                    }
                }
            }
        }
    }

    func applicationDidFinishLaunching(_ n: Notification) {
        let sabe = esDemo || sabeDonde(args)
        // ya instalada esa versión (o una más nueva) y su primer arranque hecho: las IA que falten y se abre el programa
        let yaEsta: String? = esDemo ? nil : appInstalada().flatMap { app -> String? in
            guard let inst = versionDe(app), numeroVersion(inst) >= numeroVersion(self.version),
                  leerTexto(DATOS + "/instalado.txt").trimmingCharacters(in: .whitespacesAndNewlines) == inst else { return nil }
            return app
        }
        let titulo = "Instalar " + NOMBRE
        let ficha = "v\(version)  ·  todo incluido  ·  no pide contraseña"
        // Sin Metal, o con la gráfica virtual de una Mac Intel («Apple Paravirtual device», p. ej. la de GitHub): ahí SwiftUI
        // se cae al dibujar («MTLLoader … failed assertion `Target device architecture is nil'», prueba del 2026-11-16).
        let grafica = MTLCreateSystemDefaultDevice()?.name ?? ""
        #if arch(x86_64)
        let sinMetal = grafica.isEmpty || grafica.contains("Paravirtual")
        #else
        let sinMetal = grafica.isEmpty
        #endif
        if sinMetal || args.contains("--sencilla") {
            sencilla = VistaSencilla(titulo: titulo + " " + version)
            sencilla?.despues.target = self
            sencilla?.despues.action = #selector(dejarIAs)
        } else {
            let vista = VistaInstalador(m: m, r: Recursos(recursos), escena: escena, titulo: titulo, ficha: ficha,
                                        verRegistro: { [weak self] in self?.verRegistro() },
                                        cerrar: { NSApp.terminate(nil) })
            let w = VentanaSinMarco(contentRect: NSRect(x: 0, y: 0, width: ANCHO, height: ALTO), styleMask: [.borderless],
                                    backing: .buffered, defer: false)
            w.isOpaque = false
            w.backgroundColor = .clear
            w.hasShadow = true
            w.isMovableByWindowBackground = true
            w.title = titulo
            w.contentView = NSHostingView(rootView: vista)
            w.center()
            w.makeKeyAndOrderFront(nil)
            ventana = w
        }
        NSApp.activate(ignoringOtherApps: true)
        m.info = "Se instala sin contraseña. Trae ffmpeg, las plantillas, la música, los SFX y las fuentes. " +
                 "Tus carpetas y tus videos no se tocan."
        // (el registro va dentro de la casa: se abre cuando ya se sabe cuál es)
        let empezar: () -> Void = { [weak self] in
            guard let self = self else { return }
            if CASA != nil {
                self.m.pasos[P_COPIAR] = Paso(id: P_COPIAR, titulo: "Copiar el programa", accion: "Copiando el programa a su carpeta…", peso: 6.0)
            }
            let inst = Instalacion(m: self.m, origen: self.origen, version: self.version)
            inst.anotar("casa: \(CASA ?? "no (donde siempre)")")
            if self.sencilla != nil {
                inst.anotar("ventana sencilla (\(sinMetal ? "gráfica: " + (grafica.isEmpty ? "sin Metal" : grafica) : "--sencilla"))")
            }
            self.instalando = true
            DispatchQueue.global(qos: .userInitiated).async {
                if let app = yaEsta { inst.completar(app) } else { inst.correr() }
            }
        }
        if args.contains("--demo-donde") {
            preguntarDonde {}
        } else if esDemo {
            empezarDemo()
        } else if sabe {
            empezar()
        } else {
            preguntarDonde(empezar)
        }
        antes = Date()
        reloj = Timer.scheduledTimer(withTimeInterval: 1.0 / 30.0, repeats: true) { [weak self] _ in self?.tic() }
    }

    func applicationShouldTerminate(_ s: NSApplication) -> NSApplication.TerminateReply {
        // no se cierra a media instalación. Salir mientras se ponen las IA = dejarlas para después: para, termina lo demás y se cierra
        if instalando && m.fase == 1 && !esDemo {
            dejarIAs()
            return .terminateCancel
        }
        return .terminateNow
    }

    @objc func dejarIAs() {
        if let r = m.responderIA {
            r(.despues)
        } else if let d = m.dejarIA {
            m.ia.dejando = true
            d()
        }
    }

    func tic() {
        let ahora = Date()
        let dt = min(0.1, max(0, ahora.timeIntervalSince(antes)))
        antes = ahora
        if esDemo && m.fase != 0 { alimentarDemo() }
        m.avanzar(dt)
        if let s = sencilla {
            s.actualizar(m)
            if let q = m.ia.pregunta, !preguntando {
                preguntando = true
                DispatchQueue.main.async {
                    let r = s.preguntar(q)
                    self.preguntando = false
                    self.m.responderIA?(r)
                }
            }
            if m.fase == 3 && !avisoError && !esDemo {          // en la ventana sencilla, el error va en un aviso
                avisoError = true
                let a = NSAlert()
                a.messageText = m.titulo
                a.informativeText = m.info
                a.addButton(withTitle: "Cerrar")
                a.addButton(withTitle: "Ver registro")
                if a.runModal() == .alertSecondButtonReturn { verRegistro() }
                NSApp.terminate(nil)
            }
        }
        // al terminar: la barra llega al 100 %, se ven las ondas un momento y se abre el programa
        if m.fase == 2 && !abierto && !esDemo && ahora.timeIntervalSince(m.tFase) > m.pausa {
            abierto = true
            abrirYSalir()
        }
    }

    /// Abre el programa YA, se cierra el instalador y el disco se expulsa solo (desde un proceso aparte, cuando este ya salió).
    func abrirYSalir() {
        unsetenv("TRAILER_CASA")                 // (el programa ya la sabe por su marca; heredada, macOS se la pasa con las tildes estropeadas)
        if let app = appInstalada() {
            NSWorkspace.shared.openApplication(at: URL(fileURLWithPath: app), configuration: NSWorkspace.OpenConfiguration()) { _, _ in }
        }
        let expulsar = Process()
        expulsar.executableURL = URL(fileURLWithPath: "/bin/sh")
        expulsar.arguments = ["-c", "sleep 3; for v in /Volumes/*; do [ -f \"$v/\(INSTALADOR)/Contents/Resources/\(ZIP_APP)\" ] || continue; " +
                              "/usr/bin/hdiutil detach \"$v\" -quiet || /usr/bin/hdiutil detach \"$v\" -force -quiet; done; exit 0"]
        expulsar.standardInput = FileHandle.nullDevice
        expulsar.standardOutput = FileHandle.nullDevice
        expulsar.standardError = FileHandle.nullDevice
        try? expulsar.run()
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) { NSApp.terminate(nil) }
    }

    func verRegistro() {
        _ = NSWorkspace.shared.open(URL(fileURLWithPath: REGISTRO))
    }

    // ---- simulación (--demo / --demo-error / --demo-ia…): para ver el diseño sin instalar nada
    func empezarDemo() {
        tDemo = Date()
        let m = self.m
        func en(_ t: Double, _ f: @escaping () -> Void) { demo.append((t, f)) }
        if let modo = args.first(where: { $0.hasPrefix("--demo-ia") }) {
            m.conIA = true
            for i in [P_CERRAR, P_COPIAR, P_DOCK] { m.paso(i, .hecho) }
            m.paso(P_IA, .enCurso)
            m.disco = Disco(total: 494_000_000_000, libres: 182_000_000_000, hace: 27_100_000_000)
            m.responderIA = { r in
                print("respuesta: \(r)")
                m.ia.pregunta = nil
                m.terminar(avisos: false, ias: .despues)
            }
            m.dejarIA = { [weak self] in
                print("dejadas para después")
                self?.demo = []
                m.terminar(avisos: false, ias: .despues)
            }
            let tarea = TareaIA(anotar: { _ in }, cambiar: { f in f(&m.ia) })
            let lineas = modo == "--demo-ia-nocabe" ? [] : demoIA(internet: modo == "--demo-ia-internet")
            for (t, l) in lineas { en(t) { tarea.linea(l) } }
            func pregunta(_ q: PreguntaIA) {
                demo.removeAll { $0.0 > 4.5 }
                en(4.6) {
                    m.ia.visible = true
                    m.ia.pregunta = q
                }
            }
            switch modo {
            case "--demo-ia-nocabe": pregunta(.noCabe(falta: 12_400_000_000, hace: 31_000_000_000))
            case "--demo-ia-sitio": pregunta(.sinSitio(falta: 12_400_000_000))
            case "--demo-ia-piezas": pregunta(.faltanPiezas)
            case "--demo-ia-fallo": pregunta(.fallo("El disco dejó de contestar"))
            default:
                let fin = lineas.last?.0 ?? 1
                en(fin + 0.4) { tarea.linea("OK|") }
                en(fin + 2.2) {
                    m.paso(P_IA, .hecho)
                    m.ia.visible = false
                    m.paso(P_FUENTES, .enCurso, 40)
                }
                en(fin + 4.0) { m.terminar(avisos: false, ias: .listas(31)) }
            }
            return
        }
        en(0.4) { m.paso(0, .enCurso) }
        en(1.2) { m.paso(0, .hecho); m.paso(1, .enCurso, 0) }
        for k in 1...20 { en(1.2 + Double(k) * 0.3) { m.paso(1, .enCurso, k * 5) } }
        if args.contains("--demo-error") {
            en(7.6) { m.fallar(1, "No se pudo copiar el programa a /Applications (no hay espacio en el disco).") }
            return
        }
        en(7.6) { m.paso(1, .hecho); m.paso(2, .enCurso) }
        en(8.4) { m.paso(2, .hecho); m.paso(P_IA, .hecho); m.paso(P_FUENTES, .enCurso, 10) }
        en(9.0) { m.paso(P_FUENTES, .enCurso, 35) }
        en(9.8) { m.paso(P_FUENTES, .enCurso, 60) }
        en(10.6) { m.paso(P_FUENTES, .enCurso, 92) }
        en(11.2) { m.paso(P_FUENTES, .hecho); m.terminar(avisos: false) }
    }

    func alimentarDemo() {
        let k = Date().timeIntervalSince(tDemo)
        while let e = demo.first, e.0 <= k {
            demo.removeFirst()
            e.1()
        }
    }
}

@main
struct Principal {
    static func main() {
        // (para la prueba) instalar --probar-sitio <carpeta>: por qué ahí no se puede, o «bien»
        let a = CommandLine.arguments
        if let i = a.firstIndex(of: "--probar-sitio"), i + 1 < a.count {
            print(problema(a[i + 1], 5_000_000_000) ?? "bien")
            return
        }
        let app = NSApplication.shared
        let delegado = Instalador()
        app.delegate = delegado
        app.setActivationPolicy(.regular)
        app.run()
    }
}
