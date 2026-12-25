// vigia_cuadros.swift - (25-dic) Para las pruebas en Mac: mira cada medio segundo qué ventanas hay en la pantalla y apunta los cuadros del
// SISTEMA que salen mientras se abre el programa («quiere controlar System Events», «quiere acceder a tu Escritorio», contraseñas…).
//   swiftc -O vigia_cuadros.swift -o vigia && ./vigia <segundos> <carpeta> &
// Deja <carpeta>/cuadros.txt (vacío = ninguno; «hora|quién|tamaño» por cada uno), una foto del primero, y <carpeta>/ventanas.txt con el
// nombre de todas las demás: si macOS cambia el proceso que enseña los cuadros, ahí se ve cuál es.
// (El registro de permisos de macOS, TCC, no sirve para esto: VISTO en macOS 15, con el cuadro en la pantalla no nombraba al programa.)
import CoreGraphics
import Foundation

let a = CommandLine.arguments
guard a.count > 2, let segundos = Double(a[1]) else { exit(2) }
let carpeta = a[2]
try? FileManager.default.createDirectory(atPath: carpeta, withIntermediateDirectories: true)
let SISTEMA: Set<String> = ["UserNotificationCenter", "universalAccessAuthWarn", "SecurityAgent", "coreautha", "CoreServicesUIAgent", "tccd", "authorizationhost"]

func ventanas() -> [Int: (String, String)] {
    let l = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] ?? []
    var out: [Int: (String, String)] = [:]
    for v in l {
        guard let n = v[kCGWindowNumber as String] as? Int, let b = v[kCGWindowBounds as String] as? NSDictionary,
              let r = CGRect(dictionaryRepresentation: b as CFDictionary), r.width > 120, r.height > 80 else { continue }
        out[n] = (v[kCGWindowOwnerName as String] as? String ?? "?", "\(Int(r.width))x\(Int(r.height))")
    }
    return out
}

func apuntar(_ archivo: String, _ linea: String) {
    let ruta = carpeta + "/" + archivo
    if !FileManager.default.fileExists(atPath: ruta) { FileManager.default.createFile(atPath: ruta, contents: Data()) }
    guard let h = FileHandle(forWritingAtPath: ruta) else { return }
    h.seekToEndOfFile()
    h.write(Data((linea + "\n").utf8))
    h.closeFile()
}

let hora = DateFormatter()
hora.dateFormat = "HH:mm:ss"
apuntar("ventanas.txt", "\(hora.string(from: Date()))|empieza|")
var vistas = Set(ventanas().keys)                       // lo que ya estaba no cuenta
var cuadros = 0
let fin = Date().addingTimeInterval(segundos)
FileManager.default.createFile(atPath: carpeta + "/cuadros.txt", contents: Data())
while Date() < fin {
    for (n, v) in ventanas() where !vistas.contains(n) {
        vistas.insert(n)
        let linea = "\(hora.string(from: Date()))|\(v.0)|\(v.1)"
        apuntar("ventanas.txt", linea)
        if SISTEMA.contains(v.0) {
            cuadros += 1
            apuntar("cuadros.txt", linea)
            if cuadros == 1 {
                Thread.sleep(forTimeInterval: 0.6)
                let p = Process()
                p.executableURL = URL(fileURLWithPath: "/usr/sbin/screencapture")
                p.arguments = ["-x", carpeta + "/cuadro.png"]
                try? p.run()
            }
        }
    }
    Thread.sleep(forTimeInterval: 0.5)
}
