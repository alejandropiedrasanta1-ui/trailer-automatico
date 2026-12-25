// Tráiler automático · CINEMA PRODUCTIONS
// compilar/Instalador.cs — el instalador y desinstalador (C#, .NET Framework 4), con el mismo diseño que el de CineCaptions:
// ventana sin marco, banner animado con el astrolabio que gira, lista de PASOS, % grande, barra moderna y botón píldora.
// ---------------------------------------------------------------------------
// El programa compilado (PyInstaller) va PEGADO al final de este .exe como un .zip, seguido de 16 bytes: posicion del zip
// (Int64) + "TRAILER1". El mismo .exe SIN el zip es el desinstalador (<instalacion>\Desinstalar.exe /desinstalar).
// Se instala SOLO para el usuario (sin UAC). (24-dic, la persona: «necesito que el instalador seleccione dónde se va a instalar
// todo, sin excepción, que no salga nada de esa carpeta que escoja o disco diferente») Doble clic = pregunta DÓNDE; todo queda
// en esa carpeta, LA CASA: Programa (el .exe), Datos (ajustes, análisis, IA, trabajo, licencia, temporales), Proxies, Material
// copiado y EVENTOS TERMINADOS. nucleo/rutas.py la reconoce por la marca TrailerAutomatico.casa. Lo de una instalación anterior
// pasa solo (nucleo/mudanza.py). Una ACTUALIZACIÓN no pregunta: va donde ya está.
// Lo que sabe hacer el programa (fuentes, color en DaVinci, carpetas, la mudanza) se lo pide al .exe recien instalado con
// "--tarea <nombre> <estado.txt>". Al terminar abre el programa y se cierra (como CineCaptions). Opciones: /silencioso
// /desinstalar  /casa=<carpeta>  /dir=<carpeta del programa>  /actualizar  /sinescritorio  /noabrir  ·  para mirarlo sin
// instalar: /vista [/elegir] [/captura=<png> /en=<segundos>] [/pantalla=1366x768@125] [/raton=x,y] [/detalles]
// Lo compila construir.ps1 con el csc.exe de .NET Framework 4 (C# 5: nada de $"" ni ?.).
// ---------------------------------------------------------------------------
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("Instalar Tráiler automático")]
[assembly: AssemblyCompany("CINEMA PRODUCTIONS")]
[assembly: AssemblyProduct("Tráiler automático")]
[assembly: AssemblyVersion("__VERSION__.0")]

interface IVista
{
    void PasoCambiado(int i, EstadoPaso estado, int progreso);
    void Decir(int i, string texto);                // lo que va haciendo ese paso, en grande
    void Log(string texto);
}

// (24-dic) El cuadro de Windows para elegir una carpeta (el de siempre del Explorador, no el arbolito viejo)
[ComImport, Guid("DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7")]
class DialogoAbrirCom { }

[ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("43826D1E-E718-42EE-BC55-A1E261C37BFE")]
interface IShellItem
{
    void BindToHandler(IntPtr pbc, ref Guid bhid, ref Guid riid, out IntPtr ppv);
    void GetParent(out IShellItem ppsi);
    void GetDisplayName(uint sigdnName, [MarshalAs(UnmanagedType.LPWStr)] out string ppszName);
    void GetAttributes(uint sfgaoMask, out uint psfgaoAttribs);
    void Compare(IShellItem psi, uint hint, out int piOrder);
}

[ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("42F85136-DB7E-439C-85F1-E4075D135FC8")]
interface IFileDialog
{
    [PreserveSig] int Show(IntPtr hwndOwner);
    void SetFileTypes(uint cFileTypes, IntPtr rgFilterSpec);
    void SetFileTypeIndex(uint iFileType);
    void GetFileTypeIndex(out uint piFileType);
    void Advise(IntPtr pfde, out uint pdwCookie);
    void Unadvise(uint dwCookie);
    void SetOptions(uint fos);
    void GetOptions(out uint pfos);
    void SetDefaultFolder(IShellItem psi);
    void SetFolder(IShellItem psi);
    void GetFolder(out IShellItem ppsi);
    void GetCurrentSelection(out IShellItem ppsi);
    void SetFileName([MarshalAs(UnmanagedType.LPWStr)] string pszName);
    void GetFileName([MarshalAs(UnmanagedType.LPWStr)] out string pszName);
    void SetTitle([MarshalAs(UnmanagedType.LPWStr)] string pszTitle);
    void SetOkButtonLabel([MarshalAs(UnmanagedType.LPWStr)] string pszText);
    void SetFileNameLabel([MarshalAs(UnmanagedType.LPWStr)] string pszLabel);
    void GetResult(out IShellItem ppsi);
}

static class ElegirCarpeta
{
    [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
    static extern void SHCreateItemFromParsingName(string pszPath, IntPtr pbc, ref Guid riid, [MarshalAs(UnmanagedType.Interface)] out IShellItem ppv);

    /// <summary>La carpeta elegida, o null si la persona cerró el cuadro.</summary>
    public static string Preguntar(IntPtr ventana, string empieza)
    {
        const string titulo = "¿Dónde instalo Tráiler automático? Todo queda en esa carpeta";
        IFileDialog d = null;
        try { d = (IFileDialog)new DialogoAbrirCom(); } catch { }
        if (d == null)
            using (FolderBrowserDialog f = new FolderBrowserDialog())
            {
                f.Description = titulo;
                f.SelectedPath = empieza ?? "";
                return f.ShowDialog() == DialogResult.OK ? f.SelectedPath : null;
            }
        uint op;
        d.GetOptions(out op);
        d.SetOptions(op | 0x20 | 0x40);                      // elegir carpetas · solo carpetas de verdad
        d.SetTitle(titulo);
        d.SetOkButtonLabel("Instalar aquí");
        string hay = empieza;
        while (hay != null && !Directory.Exists(hay)) hay = Path.GetDirectoryName(hay);
        if (hay != null)
            try
            {
                Guid g = new Guid("43826D1E-E718-42EE-BC55-A1E261C37BFE");
                IShellItem ini;
                SHCreateItemFromParsingName(hay, IntPtr.Zero, ref g, out ini);
                d.SetFolder(ini);
            }
            catch { }
        if (d.Show(ventana) != 0) return null;
        IShellItem r;
        d.GetResult(out r);
        string ruta;
        r.GetDisplayName(0x80058000, out ruta);
        return ruta;
    }
}

// (1.6.0) COM del acceso directo con propiedades (para el AppUserModelID)
[ComImport, Guid("00021401-0000-0000-C000-000000000046")]
class ShellLinkCom { }

[ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("000214F9-0000-0000-C000-000000000046")]
interface IShellLinkW
{
    void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszFile, int cch, IntPtr pfd, int fFlags);
    void GetIDList(out IntPtr ppidl);
    void SetIDList(IntPtr pidl);
    void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszName, int cch);
    void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string pszName);
    void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszDir, int cch);
    void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string pszDir);
    void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszArgs, int cch);
    void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string pszArgs);
    void GetHotkey(out short pwHotkey);
    void SetHotkey(short wHotkey);
    void GetShowCmd(out int piShowCmd);
    void SetShowCmd(int iShowCmd);
    void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszIconPath, int cch, out int piIcon);
    void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string pszIconPath, int iIcon);
    void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string pszPathRel, int dwReserved);
    void Resolve(IntPtr hwnd, int fFlags);
    void SetPath([MarshalAs(UnmanagedType.LPWStr)] string pszFile);
}

[StructLayout(LayoutKind.Sequential, Pack = 4)]
struct ClaveProp { public Guid fmtid; public uint pid; }

[StructLayout(LayoutKind.Explicit, Size = 16)]
struct ValorProp
{
    [FieldOffset(0)] public ushort vt;
    [FieldOffset(8)] public IntPtr p;
}

[ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")]
interface IPropertyStore
{
    void GetCount(out uint cProps);
    void GetAt(uint iProp, out ClaveProp pkey);
    void GetValue(ref ClaveProp key, out ValorProp pv);
    void SetValue(ref ClaveProp key, ref ValorProp pv);
    void Commit();
}

static class Instalador
{
    public const string APP = "TrailerAutomatico";
    public const string NOMBRE = "Tráiler automático";
    public const string VERSION = "__VERSION__";
    public const string EXE = "TrailerAutomatico.exe";
    const string MARCA = "TRAILER1";
    public const string MARCA_CASA = "TrailerAutomatico.casa";
    const long GB = 1000000000L, PROGRAMA_BYTES = 3 * GB;
    public static string Destino = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", APP);
    public static bool Escritorio = true, NoAbrir = false;
    // Casa: la carpeta elegida (Destino = <casa>\Programa); null = una instalación de antes, repartida en la carpeta del usuario,
    // que se actualiza donde está. Antes / CasaAntes: el programa que ya había y su casa. DatosAntes: lo que ocupa lo suyo.
    public static string Casa = null, Antes = null, CasaAntes = null;
    public static long DatosAntes = -1;
    public static string SinDisco = null;                        // «E:»: el disco donde está su trabajo, si ahora no está conectado
    public static bool Actualizando = false, Elegir = false, EnSuSitio = false;     // EnSuSitio: /dir= (la versión nueva sobre la que hay): nunca se muda nada
    static Process enMarcha = null;                                                   // la tarea del programa que corre ahora (cerrar la ventana la para)
    static string estadoMarcha = null;
    static volatile int porDonde = 0;                                                 // el % de «mudar»: desde 93 ya está moviendo
    // (1.9.29) /vista: la ventana con un avance simulado, SIN instalar nada (para probar el diseño);
    // /captura=<png> /en=<segundos>: guarda la ventana en esa imagen a los N segundos y se cierra
    public static bool Vista = false;
    public static string Captura = null;
    public static double CapturaEn = 3;
    public static string Pantalla = null;                        // /pantalla=1366x768@125, con /vista: como se vería en esa (tamaño y escala de Windows)
    public static string Raton = null;                           // /raton=x,y, con /vista: como si el ratón estuviera ahí (otra pantalla)
    public static bool Detalles = false;                         // /detalles, con /vista: con «Ver detalles» ya abierto
    /// <summary>Una captura de las pruebas (probar_instalador.py): la ventana se hace entera, pero ni se ve ni quita el teclado a nadie.</summary>
    public static bool Callado { get { return PRUEBA && Vista && Captura != null; } }

    [STAThread]
    static int Main(string[] args)
    {
        bool silencioso = false, desinstalar = false;
        string yo = Assembly.GetExecutingAssembly().Location;
        Antes = YaInstalado();
        if (Antes != null) { Destino = Antes; Casa = CasaAntes = CasaDe(Antes); }
        // la versión nueva la baja el programa a Datos\actualizacion y la abre desde ahí (los de antes, sin decir nada más)
        Actualizando = yo.IndexOf("\\actualizacion\\", StringComparison.OrdinalIgnoreCase) >= 0;
        foreach (string a in args)
        {
            string x = a.ToLowerInvariant();
            if (x == "/silencioso") silencioso = true;
            else if (x == "/desinstalar") desinstalar = true;
            else if (x == "/sinescritorio") Escritorio = false;
            else if (x == "/noabrir") NoAbrir = true;
            else if (x == "/vista") { Vista = true; NoAbrir = true; }
            else if (x.StartsWith("/captura=")) Captura = a.Substring(9).Trim('"');
            else if (x.StartsWith("/en=")) { double d; if (double.TryParse(a.Substring(4), System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out d)) CapturaEn = d; }
            else if (x.StartsWith("/pantalla=")) Pantalla = x.Substring(10);
            else if (x.StartsWith("/raton=")) Raton = x.Substring(7);
            else if (x == "/detalles") Detalles = true;
            else if (x.StartsWith("/dir=")) { Destino = a.Substring(5).Trim('"').TrimEnd('\\'); Casa = CasaDe(Destino); EnSuSitio = true; }
            else if (x.StartsWith("/casa=")) PonerCasa(CarpetaPara(a.Substring(6).Trim('"')));
            else if (x == "/actualizar") Actualizando = true;
            else if (x == "/elegir") Elegir = true;
        }
        if (desinstalar && Path.GetFileName(yo).ToLowerInvariant() == "desinstalar.exe")
        {
            Destino = Path.GetDirectoryName(yo);
            Casa = CasaDe(Destino);
        }
        // (24-dic) con ventana y sin ser una actualización: se pregunta dónde
        if (!silencioso && !desinstalar && !Vista && !Actualizando) Elegir = true;
        if (Elegir && Antes == null && Casa == null) PonerCasa(Sugerida());
        if (!Vista)
            Anotar("=== " + (desinstalar ? "Desinstalar" : "Instalar") + " " + VERSION + (silencioso ? " en silencio" : " con ventana") + " en " + Destino);
        // (24-dic) uno a la vez: dos instaladores abiertos se pisaban los archivos y la carpeta se quedaba sin programa
        bool solo = true;
        Mutex turno = Vista ? null : new Mutex(true, "Local\\TrailerAutomatico.Instalador", out solo);
        if (!solo)
        {
            Anotar("Ya hay otro instalador abierto: este se cierra.");
            if (!silencioso) MessageBox.Show("El instalador ya está abierto.", NOMBRE, MessageBoxButtons.OK, MessageBoxIcon.Information);
            return 1;
        }
        if (silencioso)
        {
            string r = desinstalar ? Desinstalar(null) : Instalar(null);
            Anotar(r == null ? "Terminado bien." : "NO SE PUDO: " + r);
            GC.KeepAlive(turno);
            return r == null ? 0 : 1;
        }
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new Ventana(desinstalar));
        GC.KeepAlive(turno);
        return 0;
    }

    /// <summary>La persona cierra la ventana a mitad: a la tarea que corre se le pide parar, y para en un punto bueno (lo ya copiado
    /// queda y la próxima vez sigue). false = no había ninguna.</summary>
    public static bool PararTarea()
    {
        Process p = enMarcha;
        try
        {
            if (p == null || p.HasExited) return false;
            File.WriteAllText(estadoMarcha + ".parar", "");
            // copiando, para enseguida. Si ya está MOVIENDO se la deja acabar: matarla ahí dejaba al programa de antes sin datos ni licencia
            for (int k = 0; !p.WaitForExit(1000); k++) if (k >= (porDonde >= 93 ? 900 : 20)) { p.Kill(); break; }
        }
        catch { }
        return true;
    }

    public static List<Paso> PasosInstalar()
    {
        List<Paso> l = new List<Paso> {
            new Paso("Cerrar la versión anterior", "Preparando la instalación...", 0.3),
            new Paso("Copiar el programa", "Copiando el programa...", 6.0) };
        if (Casa != null) l.Add(new Paso("Pasar lo que ya tenías", "Pasando lo que ya tenías...", HayQuePasar() ? Math.Max(2.0, Math.Min(40.0, DatosAntes / (double)GB * 0.4)) : 0.3));
        l.Add(new Paso("Accesos directos", "Creando los accesos directos...", 0.4));
        l.Add(new Paso("Fuentes, color y carpetas", "Instalando fuentes, color y carpetas...", 1.2));
        return l;
    }

    // ------------------------------------------------------------------ dónde se instala (24-dic)
    static bool MismaRuta(string a, string b)
    {
        if (a == null || b == null) return false;
        try { return string.Equals(Path.GetFullPath(a).TrimEnd('\\'), Path.GetFullPath(b).TrimEnd('\\'), StringComparison.OrdinalIgnoreCase); }
        catch { return false; }
    }

    static bool Dentro(string ruta, string de)
    {
        try { return (Path.GetFullPath(ruta).TrimEnd('\\') + "\\").StartsWith(Path.GetFullPath(de).TrimEnd('\\') + "\\", StringComparison.OrdinalIgnoreCase); }
        catch { return false; }
    }

    /// <summary>La casa de un programa instalado (<casa>\Programa con la marca arriba) o null si es de los de antes.</summary>
    static string CasaDe(string destino)
    {
        try { string p = Path.GetDirectoryName(destino.TrimEnd('\\')); return p != null && File.Exists(Path.Combine(p, MARCA_CASA)) ? p : null; }
        catch { return null; }
    }

    /// <summary>Dónde está el programa que ya hay (lo dice el registro; si no, el sitio de siempre), o null.</summary>
    static string YaInstalado()
    {
        if (PRUEBA) { SinDisco = Environment.GetEnvironmentVariable("TRAILER_INSTALADOR_SINDISCO"); return Environment.GetEnvironmentVariable("TRAILER_INSTALADOR_ANTES"); }
        try
        {
            using (RegistryKey k = Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\" + APP))
            {
                string d = k == null ? null : k.GetValue("InstallLocation") as string;
                if (!string.IsNullOrEmpty(d) && File.Exists(Path.Combine(d, EXE))) return d.TrimEnd('\\');
                string raiz = string.IsNullOrEmpty(d) ? null : Path.GetPathRoot(d);
                if (!string.IsNullOrEmpty(raiz) && !Directory.Exists(raiz)) SinDisco = raiz.TrimEnd('\\');
            }
        }
        catch { }
        string siempre = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", APP);
        return File.Exists(Path.Combine(siempre, EXE)) ? siempre : null;
    }

    public static void PonerCasa(string casa) { Casa = casa.TrimEnd('\\'); Destino = Path.Combine(Casa, "Programa"); }

    /// <summary>La casa para lo que eligió la persona: D:\ -> D:\TrailerAutomatico; si ya es una casa (o se llama así), esa.</summary>
    public static string CarpetaPara(string elegida)
    {
        string e = Path.GetFullPath(elegida);
        string corta = e.Length > 3 ? e.TrimEnd('\\') : e, nombre = Path.GetFileName(corta);
        if (File.Exists(Path.Combine(e, MARCA_CASA)) || string.Equals(nombre, APP, StringComparison.OrdinalIgnoreCase)) return corta;
        string arriba = CasaDe(corta);
        return arriba ?? Path.Combine(e, APP);
    }

    /// <summary>La primera vez: el disco de Windows si le sobra sitio; si no, el disco fijo con más espacio.</summary>
    public static string Sugerida()
    {
        string raiz = Path.GetPathRoot(Environment.SystemDirectory);
        try                                              // (Windows recién formateado: su trabajo sigue en otro disco)
        {
            foreach (DriveInfo d in DriveInfo.GetDrives())
                if (d.DriveType == DriveType.Fixed && d.IsReady && File.Exists(Path.Combine(d.RootDirectory.FullName, APP, MARCA_CASA)))
                    return Path.Combine(d.RootDirectory.FullName, APP);
        }
        catch { }
        try
        {
            long mejor = new DriveInfo(raiz).AvailableFreeSpace;
            if (mejor < 100 * GB)
                foreach (DriveInfo d in DriveInfo.GetDrives())
                    try
                    {
                        if (d.DriveType == DriveType.Fixed && d.IsReady && !d.DriveFormat.StartsWith("FAT") && d.AvailableFreeSpace > mejor)
                        { mejor = d.AvailableFreeSpace; raiz = d.RootDirectory.FullName; }
                    }
                    catch { }
        }
        catch { }
        return Path.Combine(raiz, APP);
    }

    static bool HayQuePasar() { return Casa != null && !MismaRuta(Casa, CasaAntes) && DatosAntes > 0; }
    public static bool SeQueda() { return Antes != null && MismaRuta(Antes, Destino); }

    /// <summary>Los datos de una instalación de las de antes, en la carpeta del usuario.</summary>
    static string DatosViejos()
    {
        return PRUEBA ? Environment.GetEnvironmentVariable("TRAILER_INSTALADOR_DATOS")
                      : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), APP);
    }

    /// <summary>Lo que ocupa lo que pasaría a la casa nueva (en un hilo: pueden ser cientos de miles de archivos).</summary>
    public static void MedirAntes()
    {
        List<string> d = new List<string>();
        if (PRUEBA) { if (DatosViejos() != null) d.Add(DatosViejos()); }
        else if (CasaAntes != null)
            foreach (string s in new string[] { "Datos", "Proxies", "Material copiado", "EVENTOS TERMINADOS" }) d.Add(Path.Combine(CasaAntes, s));
        else
        {
            d.Add(DatosViejos());
            string v = Environment.GetFolderPath(Environment.SpecialFolder.MyVideos);
            if (!string.IsNullOrEmpty(v)) { d.Add(Path.Combine(v, "PROXIES TRAILER AUTOMATICO")); d.Add(Path.Combine(v, "MATERIAL TRAILER AUTOMATICO")); }
            try { d.AddRange(Directory.GetDirectories(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), "EVENTO TERMINADO - *")); } catch { }
        }
        long b = 0;
        foreach (string r in d) b += Ocupa(r, true);
        DatosAntes = b;
    }

    static long Ocupa(string raiz, bool primero)
    {
        try { DirectoryInfo r = new DirectoryInfo(raiz); return r.Exists ? Ocupa(r, primero) : 0; } catch { return 0; }
    }

    // (de una sola pasada por carpeta: el tamaño y si es un enlace ya vienen con la lista, sin preguntar archivo por archivo)
    static long Ocupa(DirectoryInfo di, bool primero)
    {
        long b = 0;
        try
        {
            if ((di.Attributes & FileAttributes.ReparsePoint) != 0) return 0;                    // un enlace: no es suyo
            foreach (FileSystemInfo x in di.EnumerateFileSystemInfos())
            {
                FileInfo f = x as FileInfo;
                if (f != null) b += f.Length;
                else if (!primero || (x.Name != "actualizacion" && x.Name != "temporal" && x.Name != "cache")) b += Ocupa((DirectoryInfo)x, false);
            }
        }
        catch { }
        return b;
    }

    static string Gigas(long b) { return (b / (double)GB).ToString(b < 10 * GB ? "0.#" : "0", new System.Globalization.CultureInfo("es-ES")); }

    /// <summary>Lo que hace falta libre en ese disco para instalar ahí y pasar lo de antes (en el mismo disco no se copia).</summary>
    static long Hace(string casa)
    {
        long n = PROGRAMA_BYTES;
        string de = CasaAntes ?? Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        if (DatosAntes > 0 && !MismaRuta(casa, CasaAntes) && !MismaRuta(Path.GetPathRoot(de), Path.GetPathRoot(casa)))
            n += Math.Max(0, DatosAntes - YaLlego(casa)) + 2 * GB;
        return n;
    }

    /// <summary>Lo que ya copió ahí una vez anterior que no terminó (mudanza.LLEVO): no hace falta otra vez ese sitio.</summary>
    static long YaLlego(string casa)
    {
        string f = Path.Combine(casa, ".mudanza", "llevo.txt");
        long n = 0;
        try { if (File.Exists(f)) long.TryParse(File.ReadAllText(f).Trim(), out n); } catch { }
        return n;
    }

    /// <summary>Por qué no se puede instalar en esa carpeta, dicho para la persona; null = sí se puede.</summary>
    public static string Problema(string casa)
    {
        try
        {
            string raiz = Path.GetPathRoot(Path.GetFullPath(casa));
            if (raiz.StartsWith("\\\\")) return "Tiene que ser un disco de esta computadora, no una carpeta de red.";
            DriveInfo d = new DriveInfo(raiz);
            if (!d.IsReady) return "El disco " + raiz.TrimEnd('\\') + " no está listo.";
            if (d.DriveType == DriveType.Network) return "Tiene que ser un disco de esta computadora, no uno de red.";
            if (d.DriveType == DriveType.CDRom) return "Ahí no se puede guardar nada: elige un disco.";
            if (d.DriveFormat.StartsWith("FAT", StringComparison.OrdinalIgnoreCase))
                return "Ese disco (" + d.DriveFormat + ") no admite archivos de más de 4 GB: elige otro.";
            foreach (string v in new string[] { "OneDrive", "OneDriveConsumer", "OneDriveCommercial" })
            {
                string nube = Environment.GetEnvironmentVariable(v);
                if (!string.IsNullOrEmpty(nube) && Dentro(casa, nube)) return "Esa carpeta se sube a OneDrive: elige una que no.";
            }
            if (Dentro(casa, Environment.GetFolderPath(Environment.SpecialFolder.Windows))) return "En la carpeta de Windows no: elige otra.";
            // dentro de lo que hay que pasar no: se estaría moviendo a sí misma
            if (!MismaRuta(casa, CasaAntes) && (Antes != null && Dentro(casa, Antes) || CasaAntes != null && Dentro(casa, CasaAntes) ||
                DatosViejos() != null && Directory.Exists(DatosViejos()) && Dentro(casa, DatosViejos())))
                return "Ahí ya está lo que tienes ahora: elige otra carpeta (por ejemplo, otro disco).";
            // ni pasando por un enlace: donde estaba lo de antes quedan los nuestros, que llevan a la casa de ahora
            for (string q = casa; !string.IsNullOrEmpty(Path.GetDirectoryName(q)); q = Path.GetDirectoryName(q))
                if (Directory.Exists(q) && (File.GetAttributes(q) & FileAttributes.ReparsePoint) != 0)
                    return "Esa carpeta es un enlace o se sube a la nube: elige otra.";
            if (casa.Length > 90) return "Esa ruta es demasiado larga: elige una carpeta más cerca del disco.";
            string arriba = casa;
            while (arriba != null && !Directory.Exists(arriba)) arriba = Path.GetDirectoryName(arriba);
            bool nueva = !Directory.Exists(casa);
            try
            {
                Directory.CreateDirectory(casa);
                string p = Path.Combine(casa, "prueba_" + Guid.NewGuid().ToString("N") + ".tmp");
                File.WriteAllText(p, "x");
                File.Delete(p);
            }
            catch { return "Ahí no puedo guardar (pide permiso de administrador): elige otra carpeta."; }
            finally
            {
                // no se deja nada hasta pulsar INSTALAR: las carpetas vacías que se acaban de hacer se quitan
                string q = casa;
                while (nueva && q != null && !MismaRuta(q, arriba)) { try { Directory.Delete(q, false); } catch { break; } q = Path.GetDirectoryName(q); }
            }
            long hace = Hace(casa);
            if (d.AvailableFreeSpace < hace)
                return "No cabe: hacen falta " + Gigas(hace) + " GB y en " + raiz.TrimEnd('\\') + " hay " + Gigas(d.AvailableFreeSpace) + " GB libres.";
            return null;
        }
        catch (Exception ex) { return "Esa carpeta no sirve: " + ex.Message; }
    }

    /// <summary>Qué va a pasar con la carpeta que se ve, en una frase corta (lo del sitio lo cuenta la barra del disco).</summary>
    public static string Explicar(string casa)
    {
        bool yaEsCasa = casa != null && File.Exists(Path.Combine(casa, MARCA_CASA));       // (25-dic) el disco está, con otra letra: su trabajo es este
        if (SinDisco != null && !yaEsCasa) return "Tu trabajo está en " + SinDisco + ", que no está conectado. Conéctalo y vuelve a abrirme.";
        if (casa == null) return DatosAntes < 0 ? "Midiendo lo que ya tienes…" : "Se actualiza donde está. Con CAMBIAR, todo junto en otra carpeta o disco.";
        if (MismaRuta(casa, CasaAntes)) return "Se actualiza aquí mismo.";
        if (DatosAntes < 0 && Antes != null) return "Midiendo lo que ya tienes…";
        if (DatosAntes <= 0 && yaEsCasa) return "Tu trabajo ya está aquí: sigues donde lo dejaste.";
        return DatosAntes > 0 ? "Lo que ya tienes pasa aquí, sin perder nada." : "Todo queda en esta carpeta.";
    }

    /// <summary>El disco de esa carpeta: {nombre, total, ocupado, lo que se le suma, libre} (bytes), o null.</summary>
    public static double[] Disco(string ruta, out string nombre)
    {
        nombre = "";
        try
        {
            DriveInfo d = new DriveInfo(Path.GetPathRoot(Path.GetFullPath(ruta)));
            nombre = d.Name.TrimEnd('\\');
            double suma = Casa == null || MismaRuta(Casa, CasaAntes) ? 0 : Hace(Casa);
            return new double[] { d.TotalSize, d.TotalSize - d.AvailableFreeSpace, suma, d.AvailableFreeSpace };
        }
        catch { return null; }
    }

    public static string EnGigas(double b) { return Gigas((long)b); }

    public static List<Paso> PasosDesinstalar()
    {
        return new List<Paso> {
            new Paso("Cerrar el programa", "Cerrando el programa...", 0.5),
            new Paso("Quitar accesos y registro", "Quitando los accesos directos...", 0.5),
            new Paso("Borrar el programa", "Borrando el programa...", 2.0) };
    }

    static void P(IVista v, int i, EstadoPaso e, int pr) { if (v != null) v.PasoCambiado(i, e, pr); }
    static void L(IVista v, string t) { Anotar(t); if (v != null) v.Log(t); }

    /// <summary>(20-dic, VISTO: en silencio el instalador salía con 1 sin decir por qué, y con ventana el motivo solo
    /// estaba en «Ver detalles») cada instalación deja su recorrido y su motivo en %TEMP%\trailer_instalador.log
    /// (se empieza de nuevo al pasar de 200 KB). Nunca hace fallar la instalación.</summary>
    // (24-dic) con casa queda en <casa>\Datos\registro\instalador.log; mientras la persona elige, en memoria: si cierra sin
    // instalar no se escribe nada en ningún lado
    static readonly List<string> porAnotar = new List<string>();
    static bool seSabeDonde = false, casaMala = false;       // (hasta ver que la carpeta sirve no se escribe nada en ella)
    static string RutaLog()
    {
        if (Casa == null || casaMala) return Path.Combine(Path.GetTempPath(), "trailer_instalador.log");
        string d = Path.Combine(Path.Combine(Casa, "Datos"), "registro");
        Directory.CreateDirectory(d);
        return Path.Combine(d, "instalador.log");
    }
    public static void Anotar(string t)
    {
        if (Vista) return;
        string linea = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + "  " + t + "\r\n";
        if (!seSabeDonde) { porAnotar.Add(linea); return; }
        try
        {
            string log = RutaLog();
            if (File.Exists(log) && new FileInfo(log).Length > 200 * 1024) File.Delete(log);
            File.AppendAllText(log, string.Join("", porAnotar.ToArray()) + linea, System.Text.Encoding.UTF8);
            porAnotar.Clear();
        }
        catch { }
    }

    /// <summary>Donde el instalador deja sus papelitos: en la casa, o en los temporales de Windows si no la hay.</summary>
    static string Temporal()
    {
        if (Casa == null) return Path.GetTempPath();
        string d = Path.Combine(Path.Combine(Casa, "Datos"), "temporal");
        Directory.CreateDirectory(d);
        return d;
    }

    // ------------------------------------------------------------------ el zip pegado al final
    static long[] Carga(string exe)
    {
        using (FileStream f = File.OpenRead(exe))
        {
            if (f.Length < 16) return null;
            f.Seek(-16, SeekOrigin.End);
            byte[] pie = new byte[16];
            f.Read(pie, 0, 16);
            if (Encoding.ASCII.GetString(pie, 8, 8) != MARCA) return null;
            long ini = BitConverter.ToInt64(pie, 0);
            return new long[] { ini, f.Length - 16 - ini };
        }
    }

    // Donde viene el programa:
    //  (1) pegado al final de este .exe: las actualizaciones, que se instalan solas en segundo plano;
    //  (2) en el archivo de al lado, con el mismo nombre y extension .dat: el instalador. Asi el .exe pesa 1 MB y
    //      Windows lo abre al instante. Con los 560 MB dentro, el antivirus lo revisaba entero ANTES de dejarlo
    //      arrancar: 8 s (o mas) sin que se viera nada despues del doble clic.
    static string ArchivoCarga;
    static long[] RangoCarga;

    static bool BuscarCarga(string yo)
    {
        long[] c = Carga(yo);
        if (c != null) { ArchivoCarga = yo; RangoCarga = c; return true; }
        string dat = Path.ChangeExtension(yo, ".dat");
        if (!File.Exists(dat))
        {
            dat = null;                 // el .exe renombrado ("Instalar (1).exe"): el .dat mas nuevo de la carpeta
            try
            {
                foreach (string f in Directory.GetFiles(Path.GetDirectoryName(yo), "*.dat"))
                    if (Path.GetFileName(f).StartsWith("Instalar Trailer automatico", StringComparison.OrdinalIgnoreCase)
                        && (dat == null || File.GetLastWriteTimeUtc(f) > File.GetLastWriteTimeUtc(dat))) dat = f;
            }
            catch { }
        }
        if (dat == null) return false;
        ArchivoCarga = dat;
        RangoCarga = new long[] { 0, new FileInfo(dat).Length };
        return true;
    }

    class Trozo : Stream    // vista de solo lectura de una parte del archivo (el zip), sin copiarlo
    {
        Stream b; long ini, largo, pos;
        public Trozo(Stream b, long ini, long largo) { this.b = b; this.ini = ini; this.largo = largo; }
        public override bool CanRead { get { return true; } }
        public override bool CanSeek { get { return true; } }
        public override bool CanWrite { get { return false; } }
        public override long Length { get { return largo; } }
        public override long Position { get { return pos; } set { pos = value; } }
        public override void Flush() { }
        public override int Read(byte[] buf, int off, int n)
        {
            if (pos >= largo) return 0;
            if (n > largo - pos) n = (int)(largo - pos);
            b.Seek(ini + pos, SeekOrigin.Begin);
            int r = b.Read(buf, off, n);
            pos += r;
            return r;
        }
        public override long Seek(long o, SeekOrigin d)
        {
            if (d == SeekOrigin.Begin) pos = o; else if (d == SeekOrigin.Current) pos += o; else pos = largo + o;
            return pos;
        }
        public override void SetLength(long v) { throw new NotSupportedException(); }
        public override void Write(byte[] buf, int off, int n) { throw new NotSupportedException(); }
    }

    // ------------------------------------------------------------------ instalar
    // (1.9.44) TRAILER_INSTALADOR_PRUEBA=1: instala solo en la carpeta /dir= (sin cerrar el programa de verdad, sin
    // accesos, sin registro de Windows ni la tarea del programa): para probar la copia y el cambio de version
    static readonly bool PRUEBA = Environment.GetEnvironmentVariable("TRAILER_INSTALADOR_PRUEBA") == "1";

    static int CerrarPrograma()
    {
        if (PRUEBA) return 0;
        int n = 0;
        foreach (Process p in Process.GetProcessesByName(APP))
        {
            try { p.CloseMainWindow(); if (!p.WaitForExit(4000)) p.Kill(); n++; } catch { }
        }
        return n;
    }

    public static string VersionInstalada()
    {
        try
        {
            using (RegistryKey k = Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\" + APP))
                return k == null ? null : k.GetValue("DisplayVersion") as string;
        }
        catch { return null; }
    }

    /// <summary>(1.9.44) Mueve un archivo o carpeta (en el mismo disco: al instante). Si algo lo tiene tomado (el
    /// llama-server de Ollama que abrio una version anterior, o el programa recien abierto), lo cierra y reintenta.</summary>
    static void Mover(string desde, string hacia)
    {
        for (int k = 0; ; k++)
        {
            try
            {
                if (Directory.Exists(desde)) Directory.Move(desde, hacia); else File.Move(desde, hacia);
                return;
            }
            catch (Exception)
            {
                if (k >= 3) throw;
                CerrarPrograma();
                if (!PRUEBA)
                    foreach (Process q in Process.GetProcessesByName("llama-server"))
                        try { q.Kill(); q.WaitForExit(4000); } catch { }
                System.Threading.Thread.Sleep(900 * (k + 1));
            }
        }
    }

    /// <summary>(1.9.44) Borra una carpeta de trabajo del instalador si esta; si no se puede, se queda (la proxima
    /// instalacion lo intenta otra vez).</summary>
    // (2-dic) ¿Hay un armado en marcha? (el proceso del armado es el mismo .exe con «--trabajo»)
    static bool ArmadoCorriendo()
    {
        try
        {
            using (System.Management.ManagementObjectSearcher s = new System.Management.ManagementObjectSearcher(
                "SELECT CommandLine FROM Win32_Process WHERE Name='" + EXE + "'"))
            {
                foreach (System.Management.ManagementObject o in s.Get())
                {
                    string linea = o["CommandLine"] as string;
                    // (20-dic) «--preparacion» (trabajo_aparte.PREPARACIONES: AUTOMATICO 1-3 al abrir, el plan
                    // adelantado...) no es un armado: se corta con el programa y se rehace la próxima vez
                    if (linea != null && linea.IndexOf("--trabajo", StringComparison.OrdinalIgnoreCase) >= 0
                        && linea.IndexOf("--preparacion", StringComparison.OrdinalIgnoreCase) < 0)
                        return true;
                }
            }
        }
        catch { }
        return false;
    }

    // (2-dic) La version nueva (carpeta «desde», ya entera) encima de la instalada, archivo por archivo, cuando la carpeta
    // no se puede cambiar entera (DaVinci tiene abiertos sonidos del programa). Primero se mira TODO: un archivo ocupado
    // que no cambio (mismo tamaño) se deja; si uno ocupado cambio, no se copia nada y devuelve el motivo. null = hecho.
    static string CopiarEncima(string desde, string hacia, IVista v)
    {
        List<string[]> pares = new List<string[]>();
        List<string> mal = new List<string>();
        int dejados = 0;
        foreach (string x in Directory.GetFiles(desde, "*", SearchOption.AllDirectories))
        {
            string rel = x.Substring(desde.Length).TrimStart('\\', '/');
            int corte = rel.IndexOfAny(new char[] { '\\', '/' });
            string primero = corte < 0 ? rel : rel.Substring(0, corte);
            if (primero.EndsWith(".x"))                // lo que la vuelta atras aparto con «.x»
                rel = primero.Substring(0, primero.Length - 2) + rel.Substring(primero.Length);
            string d = Path.Combine(hacia, rel);
            if (File.Exists(d))
            {
                bool ocupado = false;
                try { using (FileStream s = File.Open(d, FileMode.Open, FileAccess.ReadWrite, FileShare.None)) { } }
                catch { ocupado = true; }
                if (ocupado)
                {
                    if (new FileInfo(d).Length == new FileInfo(x).Length) { dejados++; continue; }
                    if (mal.Count < 3) mal.Add(rel);
                    else if (mal.Count == 3) mal.Add("…");
                    continue;
                }
            }
            pares.Add(new string[] { x, d });
        }
        if (mal.Count > 0)
            return "archivos ocupados que cambiaron: " + string.Join(", ", mal.ToArray());
        foreach (string[] p in pares)
        {
            Directory.CreateDirectory(Path.GetDirectoryName(p[1]));
            File.Copy(p[0], p[1], true);
        }
        L(v, string.Format("Copiados encima {0} archivos; {1} abiertos en DaVinci, sin cambios, se dejaron.", pares.Count, dejados));
        return null;
    }

    static void Borrar(string carpeta)
    {
        try { if (Directory.Exists(carpeta)) Directory.Delete(carpeta, true); } catch { }
    }

    /// <summary>(30-nov) Mueve de «desde» a «hacia» cada archivo que la version nueva NO trae (misma ruta relativa).</summary>
    static int DevolverRecursos(string desde, string hacia)
    {
        int n = 0;
        foreach (string f in Directory.GetFiles(desde, "*", SearchOption.AllDirectories))
        {
            string rel = f.Substring(desde.Length).TrimStart('\\', '/');
            string d = Path.Combine(hacia, rel);
            if (File.Exists(d)) continue;
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(d));
                File.Move(f, d);
                n++;
            }
            catch (Exception) { }
        }
        return n;
    }

    public static string Instalar(IVista v)
    {
        int paso = 0;
        // (24-dic) con casa hay un paso más, «Pasar lo que ya tenías» (solo la primera vez que se instala en ella)
        bool conCasa = Casa != null, estrena = conCasa && !EnSuSitio && !Actualizando && !MismaRuta(Casa, CasaAntes),
             otroSitio = !EnSuSitio && !Actualizando && Antes != null && !MismaRuta(Antes, Destino);
        bool habiaPrograma = false, habiaMarca = conCasa && File.Exists(Path.Combine(Casa, MARCA_CASA));
        int iPasar = 2, iAccesos = conCasa ? 3 : 2, iFin = conCasa ? 4 : 3;
        bool copiado = false;
        try
        {
            string yo = Assembly.GetExecutingAssembly().Location;
            string mal = conCasa ? Problema(Casa) : null;
            casaMala = mal != null;
            seSabeDonde = true;
            if (mal != null) return mal;
            if (!BuscarCarga(yo))
                return "Falta el archivo «" + Path.GetFileNameWithoutExtension(yo) + ".dat»: va en la misma carpeta que este instalador.";
            long[] c = RangoCarga;
            // (2-dic, VISTO: una instalación cerró el programa con un armado en marcha y el armado se cortó «de golpe»)
            // con un armado corriendo (un TrailerAutomatico.exe --trabajo) no se instala: se instala al terminar
            if (ArmadoCorriendo())
                return "Hay un armado corriendo en Tráiler automático: la instalación lo cortaría. Instala cuando " +
                       "termine (o cancélalo antes).";
            P(v, 0, EstadoPaso.EnCurso, -1);
            int cerrados = CerrarPrograma();
            if (cerrados > 0) L(v, "Se cerró el programa abierto (" + cerrados + ").");
            // (24-dic) volver a una carpeta de antes: ahí quedaron enlaces a la de ahora; se quitan (el enlace, no a dónde lleva) para
            // que lo de verdad vuelva. Con ellos, el programa abría la otra carpeta creyendo que era esta
            if (estrena)
                foreach (string s in new string[] { "Programa", "Datos", "Proxies", "Material copiado", "EVENTOS TERMINADOS" })
                {
                    if (s != "Programa" && CasaAntes == null) continue;       // sin casa de antes, un enlace ahí es de la PERSONA (llevó su material a otro disco)
                    string q = Path.Combine(Casa, s);
                    try { if ((File.GetAttributes(q) & FileAttributes.ReparsePoint) != 0) Directory.Delete(q, false); }
                    catch (FileNotFoundException) { } catch (DirectoryNotFoundException) { }
                }
            habiaPrograma = File.Exists(Path.Combine(Destino, EXE));
            string interno = Path.Combine(Destino, "_internal");
            // (1.9.44, VISTO el 2-dic: una instalacion fallo a media copia —el programa se abrio mientras tanto— y dejo
            // _internal con 2 archivos: «Failed to import encodings module») la version nueva se copia ENTERA a una
            // carpeta aparte (_nueva) y solo al final se cambia por la anterior, que mientras tanto sigue intacta; si el
            // cambio falla, vuelve la anterior. Los recursos que la nueva no trae (musica, SFX, fuentes y plantillas con
            // dueño: la actualizacion publica no los lleva) pasan de la anterior a la nueva despues del cambio.
            string nueva = Path.Combine(Destino, "_nueva");
            string vieja = Path.Combine(Destino, "_anterior");
            Directory.CreateDirectory(Destino);
            if (Directory.Exists(vieja) && !Directory.Exists(interno) && Directory.Exists(Path.Combine(vieja, "_internal")))
            {
                // una instalacion anterior se corto en pleno cambio: la version de antes vuelve a su sitio
                foreach (string x in Directory.GetFileSystemEntries(vieja))
                {
                    string a = Path.Combine(Destino, Path.GetFileName(x));
                    if (!File.Exists(a) && !Directory.Exists(a)) try { Mover(x, a); } catch { }
                }
            }
            Borrar(nueva);
            Borrar(vieja);
            P(v, 0, EstadoPaso.Hecho, -1);

            paso = 1;
            P(v, 1, EstadoPaso.EnCurso, 0);
            Directory.CreateDirectory(nueva);
            using (FileStream f = File.OpenRead(ArchivoCarga))
            using (ZipArchive z = new ZipArchive(new Trozo(f, c[0], c[1]), ZipArchiveMode.Read))
            {
                long total = 0, hecho = 0;
                foreach (ZipArchiveEntry e in z.Entries) total += e.Length;
                L(v, string.Format("Copiando {0} archivos ({1:N0} MB) a {2}", z.Entries.Count, total / 1048576.0, Destino));
                byte[] buf = new byte[1 << 20];
                int ultimo = -1;
                foreach (ZipArchiveEntry e in z.Entries)
                {
                    string destino = Path.GetFullPath(Path.Combine(nueva, e.FullName));
                    if (!destino.StartsWith(Path.GetFullPath(nueva), StringComparison.OrdinalIgnoreCase)) continue;
                    if (e.FullName.EndsWith("/")) { Directory.CreateDirectory(destino); continue; }
                    Directory.CreateDirectory(Path.GetDirectoryName(destino));
                    using (Stream o = e.Open())
                    using (FileStream w = File.Create(destino))
                    {
                        int n;
                        while ((n = o.Read(buf, 0, buf.Length)) > 0) { w.Write(buf, 0, n); hecho += n; }
                    }
                    int pct = (int)(100 * hecho / Math.Max(1, total));
                    if (pct != ultimo) { ultimo = Math.Min(pct, 99); P(v, 1, EstadoPaso.EnCurso, ultimo); }
                }
            }
            // el cambio: lo de antes a _anterior y lo nuevo a su sitio, pieza por pieza; si algo falla, vuelta atras
            int cerrados2 = CerrarPrograma();
            if (cerrados2 > 0) L(v, "Se cerró el programa abierto (" + cerrados2 + ").");
            Directory.CreateDirectory(vieja);
            List<string> cambiados = new List<string>();
            bool encima = false;
            try
            {
                foreach (string x in Directory.GetFileSystemEntries(nueva))
                {
                    string nombre = Path.GetFileName(x);
                    string actual = Path.Combine(Destino, nombre);
                    cambiados.Add(nombre);
                    if (File.Exists(actual) || Directory.Exists(actual)) Mover(actual, Path.Combine(vieja, nombre));
                    Mover(x, actual);
                }
            }
            catch (Exception ex)
            {
                for (int k = cambiados.Count - 1; k >= 0; k--)
                {
                    string actual = Path.Combine(Destino, cambiados[k]), antes = Path.Combine(vieja, cambiados[k]);
                    if (File.Exists(antes) || Directory.Exists(antes))
                    {
                        try { if (File.Exists(actual) || Directory.Exists(actual)) Mover(actual, Path.Combine(nueva, cambiados[k] + ".x")); } catch { }
                        try { Mover(antes, actual); } catch { }
                    }
                }
                // (2-dic, VISTO: con DaVinci abierto en el proyecto de un evento, sus sonidos del programa
                // —_internal\recursos\audio, 22 archivos— quedan abiertos y la carpeta no se puede mover: la instalación
                // fallaba siempre) se copia ENCIMA, archivo por archivo. Antes se comprueba todo: lo que DaVinci tiene
                // abierto y no cambió se deja; si algo ocupado SÍ cambió, no se toca nada (sigue la anterior entera).
                string falla = CopiarEncima(nueva, Destino, v);
                if (falla != null)
                {
                    Borrar(nueva);
                    try { if (Directory.GetFileSystemEntries(vieja).Length == 0) Directory.Delete(vieja); } catch { }
                    throw new Exception("No se pudo cambiar a la versión nueva (" + ex.Message + "; " + falla + "). La " +
                                        "versión anterior sigue instalada: cierra Tráiler automático y DaVinci Resolve y vuelve a instalar.");
                }
                encima = true;
            }
            if (encima)
            {
                L(v, "Versión nueva copiada encima de la anterior (DaVinci tenía abiertos archivos del programa).");
                Borrar(nueva);
                try { if (Directory.GetFileSystemEntries(vieja).Length == 0) Directory.Delete(vieja); } catch { }
            }
            else
                L(v, "Versión anterior cambiada por la nueva.");
            string previos = Path.Combine(Destino, "_recursos_previos");      // (de un instalador anterior cortado)
            int devueltos = 0;
            if (Directory.Exists(previos)) devueltos += DevolverRecursos(previos, Path.Combine(interno, "recursos"));
            string recursosViejos = Path.Combine(vieja, "_internal", "recursos");
            if (Directory.Exists(recursosViejos)) devueltos += DevolverRecursos(recursosViejos, Path.Combine(interno, "recursos"));
            if (devueltos > 0) L(v, "Música, efectos, fuentes y plantillas que ya tenías: " + devueltos + " archivos conservados.");
            Borrar(previos);
            Borrar(vieja);
            Borrar(nueva);
            P(v, 1, EstadoPaso.Hecho, -1);
            copiado = true;

            string exe = Path.Combine(Destino, EXE);
            if (conCasa)
            {
                paso = iPasar;
                P(v, iPasar, EstadoPaso.EnCurso, 0);
                File.WriteAllText(Path.Combine(Casa, MARCA_CASA),
                    "Aquí vive Tráiler automático: el programa, sus datos, la inteligencia artificial, tu trabajo y los videos terminados.\r\n" +
                    "No borres este archivo: así sabe el programa que todo va en esta carpeta.\r\n", Encoding.UTF8);
                if (estrena)
                {
                    string pasa = Tarea(exe, "mudar", 48 * 3600, v, iPasar);
                    if (pasa == null || !pasa.StartsWith("OK|"))
                    {
                        string por = pasa == null ? "No se pudo pasar lo que ya tenías; sigue en su sitio, sin tocar." : pasa.Substring(pasa.IndexOf('|') + 1);
                        int corte = por.IndexOf(" | ");
                        throw new Exception(corte > 0 ? por.Substring(0, corte) : por);
                    }
                    L(v, pasa.Substring(3));
                }
                P(v, iPasar, EstadoPaso.Hecho, -1);
            }

            paso = iAccesos;
            P(v, iAccesos, EstadoPaso.EnCurso, -1);
            using (FileStream f = File.OpenRead(yo))
            using (FileStream w = File.Create(Path.Combine(Destino, "Desinstalar.exe")))
            {
                byte[] buf = new byte[1 << 16];
                long falta = ArchivoCarga == yo ? c[0] : f.Length;      // este .exe sin el programa pegado
                while (falta > 0)
                {
                    int n = f.Read(buf, 0, (int)Math.Min(buf.Length, falta));
                    if (n <= 0) break;
                    w.Write(buf, 0, n);
                    falta -= n;
                }
            }
            if (PRUEBA)
            {
                L(v, "PRUEBA: sin accesos, registro ni tarea.");
                if (conCasa && otroSitio) { string q = Tarea(exe, "quitar_viejo", 1800, v, iFin); if (q != null) L(v, q.Substring(q.IndexOf('|') + 1)); }
                return null;
            }
            Acceso(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), NOMBRE + ".lnk"), exe);
            if (Escritorio)
                Acceso(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), NOMBRE + ".lnk"), exe);
            Registrar(exe);
            try { SHChangeNotify(0x08000000, 0, IntPtr.Zero, IntPtr.Zero); } catch { }   // (1.6.0) Windows relee los iconos
            L(v, "Accesos en el menú Inicio" + (Escritorio ? " y en el Escritorio" : "") + "; aparece en Configuración > Aplicaciones.");
            P(v, iAccesos, EstadoPaso.Hecho, -1);

            paso = iFin;
            P(v, iFin, EstadoPaso.EnCurso, 0);
            string res = Tarea(exe, "instalar", 180, v, iFin);
            if (conCasa && otroSitio)                       // todo está ya en la casa: el programa de antes se va
            {
                CerrarPrograma();                           // (Claude pudo abrir su conexión, con el de antes, durante la mudanza)
                string q = Tarea(exe, "quitar_viejo", 1800, v, iFin);
                if (q != null) L(v, q.Substring(q.IndexOf('|') + 1));      // (con él se va la marca de su carpeta: mudanza.quitar_programa)
            }
            if (res != null && res.StartsWith("ERROR")) { P(v, iFin, EstadoPaso.Aviso, -1); L(v, res); }
            else { P(v, iFin, EstadoPaso.Hecho, -1); if (res != null) L(v, res.Substring(3)); }
            // sin autoprueba aqui: el paso anterior ya arranco el programa instalado, y al abrirse hace su chequeo
            // de arranque y lo muestra. Eran varios segundos de espera antes de poder usarlo.
            return null;
        }
        catch (Exception ex)
        {
            P(v, paso, EstadoPaso.Error, -1);
            L(v, "ERROR: " + ex.Message);
            // la mudanza no terminó: lo de antes sigue entero y con sus accesos; el programa a medio estrenar se quita (lo que
            // ya se copió queda en <casa>\.mudanza y la próxima vez sigue desde ahí)
            if (copiado && paso == iPasar && estrena && !habiaPrograma && (Antes == null || otroSitio))
            {
                Borrar(Destino);
                if (!habiaMarca) try { File.Delete(Path.Combine(Casa, MARCA_CASA)); } catch { }
            }
            return ex.Message;
        }
    }

    static string Tarea(string exe, string tarea, int segundos, IVista v, int paso)
    {
        string estado = Path.Combine(Temporal(), "trailer_" + tarea + ".txt");
        try { File.Delete(estado); File.Delete(estado + ".parar"); } catch { }
        estadoMarcha = estado;
        porDonde = 0;
        ProcessStartInfo si = new ProcessStartInfo(exe, "--tarea " + tarea + " \"" + estado + "\"");
        si.WorkingDirectory = Path.GetDirectoryName(exe);
        si.UseShellExecute = false;
        si.CreateNoWindow = true;
        si.EnvironmentVariables.Remove("TRAILER_CASA_VIEJA");
        si.EnvironmentVariables.Remove("TRAILER_PROGRAMA_VIEJO");
        if (Casa != null && CasaAntes != null && !MismaRuta(Casa, CasaAntes)) si.EnvironmentVariables["TRAILER_CASA_VIEJA"] = CasaAntes;
        if (Casa != null && Antes != null && !MismaRuta(Antes, Destino)) si.EnvironmentVariables["TRAILER_PROGRAMA_VIEJO"] = Antes;
        Process p = enMarcha = Process.Start(si);
        DateTime fin = DateTime.Now.AddSeconds(segundos);
        string ultima = null;
        int leidas = 0;
        while (DateTime.Now < fin)
        {
            Thread.Sleep(250);
            bool acabo = p.HasExited;                 // (se mira ANTES de leer: lo último que escribió no se pierde)
            try
            {
                if (File.Exists(estado))
                {
                    // (1.6.0) leerlo DEJANDO escribir: con File.ReadAllLines el programa no podia anotar mientras se
                    // leia («Permission denied: trailer_instalar.txt», 13-nov) y la tarea se caia
                    List<string> l0 = new List<string>();
                    using (FileStream fs = new FileStream(estado, FileMode.Open, FileAccess.Read,
                                                          FileShare.ReadWrite | FileShare.Delete))
                    using (StreamReader sr = new StreamReader(fs, Encoding.UTF8))
                    {
                        string s;
                        while ((s = sr.ReadLine()) != null) l0.Add(s);
                    }
                    string[] lineas = l0.ToArray();
                    for (int i = leidas; i < lineas.Length; i++)
                    {
                        string l = lineas[i];
                        if (l.StartsWith("PROGRESO|"))
                        {
                            string[] x = l.Split(new char[] { '|' }, 3);
                            int n;
                            if (x.Length == 3 && int.TryParse(x[1], out n))
                            {
                                P(v, paso, EstadoPaso.EnCurso, n);
                                if (tarea == "mudar") porDonde = n;
                                if (tarea == "mudar") { if (v != null) v.Decir(paso, x[2]); }      // cambia cada segundo: en grande, no en el registro
                                else L(v, x[2]);
                            }
                        }
                        else if (l.StartsWith("OK|") || l.StartsWith("ERROR|")) ultima = l;
                    }
                    leidas = lineas.Length;
                }
            }
            catch { }
            if (ultima != null || acabo) break;
        }
        // (24-dic) ya contestó: solo falta que el proceso salga (15-30 ms). Antes se daba por «tardó demasiado» 1 de cada 10 veces y,
        // con la mudanza BIEN hecha, se deshacía la instalación
        if (ultima != null)
        {
            if (!p.WaitForExit(20000)) try { p.Kill(); } catch { }
            return ultima;
        }
        if (!p.HasExited) { try { p.Kill(); } catch { } return "ERROR|tardó demasiado"; }
        return null;
    }

    // (1.6.0) El acceso lleva el mismo AppUserModelID que la ventana (trailer_xv.py: SetCurrentProcessExplicit...).
    // Sin eso Windows conoce el programa por la ruta del .exe y, al abrirlo por su ID (icono anclado en la barra,
    // «Recomendado» del Inicio, una notificacion), sale «Windows no puede encontrar el archivo cinemaproductions.trailer».
    public const string AUMID = "CinemaProductions.Trailer";

    [DllImport("shell32.dll")] static extern void SHChangeNotify(int wEventId, int uFlags, IntPtr dwItem1, IntPtr dwItem2);

    static void Acceso(string lnk, string exe)
    {
        try
        {
            IShellLinkW l = (IShellLinkW)new ShellLinkCom();
            l.SetPath(exe);
            l.SetWorkingDirectory(Path.GetDirectoryName(exe));
            l.SetIconLocation(exe, 0);
            l.SetDescription("Un clic y listo · CINEMA PRODUCTIONS");
            IPropertyStore ps = (IPropertyStore)l;
            ClaveProp clave = new ClaveProp();
            clave.fmtid = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3");      // PKEY_AppUserModel_ID
            clave.pid = 5;
            ValorProp valor = new ValorProp();
            valor.vt = 31;                                                     // VT_LPWSTR
            valor.p = Marshal.StringToCoTaskMemUni(AUMID);
            try { ps.SetValue(ref clave, ref valor); ps.Commit(); }
            finally { Marshal.FreeCoTaskMem(valor.p); }
            ((System.Runtime.InteropServices.ComTypes.IPersistFile)l).Save(lnk, true);
            Marshal.ReleaseComObject(l);
            return;
        }
        catch { }
        AccesoSimple(lnk, exe);                       // sin el ID (si fallara la via COM): al menos el acceso
    }

    static void AccesoSimple(string lnk, string exe)
    {
        try
        {
            Type t = Type.GetTypeFromProgID("WScript.Shell");
            object sh = Activator.CreateInstance(t);
            object a = t.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, sh, new object[] { lnk });
            Type at = a.GetType();
            at.InvokeMember("TargetPath", BindingFlags.SetProperty, null, a, new object[] { exe });
            at.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, a, new object[] { Path.GetDirectoryName(exe) });
            at.InvokeMember("IconLocation", BindingFlags.SetProperty, null, a, new object[] { exe + ",0" });
            at.InvokeMember("Description", BindingFlags.SetProperty, null, a, new object[] { "Un clic y listo · CINEMA PRODUCTIONS" });
            at.InvokeMember("Save", BindingFlags.InvokeMethod, null, a, null);
        }
        catch { }
    }

    static void Registrar(string exe)
    {
        using (RegistryKey k = Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\" + APP))
        {
            string des = Path.Combine(Destino, "Desinstalar.exe");
            k.SetValue("DisplayName", NOMBRE);
            k.SetValue("DisplayVersion", VERSION);
            k.SetValue("Publisher", "CINEMA PRODUCTIONS");
            k.SetValue("DisplayIcon", exe + ",0");
            k.SetValue("InstallLocation", Destino);
            k.SetValue("UninstallString", "\"" + des + "\" /desinstalar");
            k.SetValue("QuietUninstallString", "\"" + des + "\" /desinstalar /silencioso");
            k.SetValue("NoModify", 1, RegistryValueKind.DWord);
            k.SetValue("NoRepair", 1, RegistryValueKind.DWord);
            long kb = 0;
            foreach (string f in Directory.GetFiles(Destino, "*", SearchOption.AllDirectories)) kb += new FileInfo(f).Length / 1024;
            k.SetValue("EstimatedSize", (int)Math.Min(int.MaxValue, kb), RegistryValueKind.DWord);
        }
    }

    // ------------------------------------------------------------------ desinstalar
    public static string Desinstalar(IVista v)
    {
        seSabeDonde = true;
        try
        {
            P(v, 0, EstadoPaso.EnCurso, -1);
            CerrarPrograma();
            P(v, 0, EstadoPaso.Hecho, -1);
            P(v, 1, EstadoPaso.EnCurso, -1);
            try { File.Delete(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), NOMBRE + ".lnk")); } catch { }
            try { File.Delete(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), NOMBRE + ".lnk")); } catch { }
            try { Registry.CurrentUser.DeleteSubKeyTree(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\" + APP, false); } catch { }
            try   // la tarea programada de las actualizaciones (la crea el programa: actualizar_fondo.asegurar_programada)
            {
                ProcessStartInfo st = new ProcessStartInfo("schtasks", "/Delete /TN \"Trailer automatico Actualizaciones\" /F");
                st.CreateNoWindow = true; st.UseShellExecute = false;
                using (Process q = Process.Start(st)) { q.WaitForExit(15000); }
            }
            catch { }
            if (Casa != null) QuitarRastros();
            L(v, "Accesos directos y entrada de Aplicaciones quitados.");
            P(v, 1, EstadoPaso.Hecho, -1);
            P(v, 2, EstadoPaso.EnCurso, -1);
            try { Directory.Delete(Path.Combine(Destino, "_internal"), true); } catch { }
            Borrar(Path.Combine(Destino, "_nueva"));            // (1.9.44) restos de una instalacion cortada
            Borrar(Path.Combine(Destino, "_anterior"));
            try { File.Delete(Path.Combine(Destino, EXE)); } catch { }
            // la carpeta (y este mismo Desinstalar.exe) se borran al cerrar
            ProcessStartInfo si = new ProcessStartInfo("cmd.exe", "/c ping 127.0.0.1 -n 3 > nul & rmdir /s /q \"" + Destino + "\"");
            si.CreateNoWindow = true;
            si.UseShellExecute = false;
            si.WorkingDirectory = Path.GetTempPath();
            Process.Start(si);
            L(v, Casa != null ? "Programa borrado. Tu trabajo, la inteligencia artificial y tus videos siguen en " + Casa + ": si ya no los quieres, borra esa carpeta."
                              : "Programa borrado. Tus carpetas de trabajo y tus videos siguen intactos.");
            P(v, 2, EstadoPaso.Hecho, -1);
            return null;
        }
        catch (Exception ex)
        {
            L(v, "ERROR: " + ex.Message);
            return ex.Message;
        }
    }

    /// <summary>(24-dic) Con casa, lo poco que queda fuera: las fuentes apuntadas en el registro y los enlaces (0 bytes) de donde
    /// estaba una instalación anterior. Borrar un enlace no toca lo que hay al otro lado.</summary>
    static void QuitarRastros()
    {
        try
        {
            using (RegistryKey k = Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows NT\CurrentVersion\Fonts", true))
                if (k != null)
                    foreach (string n in k.GetValueNames())
                    {
                        string r = k.GetValue(n) as string;
                        if (r != null && r.IndexOf(':') == 1 && Dentro(r, Casa)) k.DeleteValue(n, false);
                    }
        }
        catch { }
        string local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), videos = Environment.GetFolderPath(Environment.SpecialFolder.MyVideos);
        foreach (string e in new string[] { Path.Combine(local, APP), Path.Combine(Path.Combine(local, "Programs"), APP),
                                            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".trailer_automatico"),
                                            Path.Combine(videos, "PROXIES TRAILER AUTOMATICO"), Path.Combine(videos, "MATERIAL TRAILER AUTOMATICO") })
            try { if (Directory.Exists(e) && (File.GetAttributes(e) & FileAttributes.ReparsePoint) != 0) Directory.Delete(e, false); } catch { }
    }

    public static Process Abrir()
    {
        ProcessStartInfo si = new ProcessStartInfo(Path.Combine(Destino, EXE));
        si.WorkingDirectory = Destino;          // leccion de CineCaptions: nunca heredar la carpeta del instalador
        si.UseShellExecute = true;
        return Process.Start(si);
    }
}

// ---------------------------------------------------------------------- la ventana (como la de CineCaptions)
class Ventana : Form, IVista
{
    readonly bool desinstalar;
    List<Paso> pasos;
    bool eligiendo;
    BotonFino bCambiar;       // (24-dic) «CAMBIAR…», dentro de la caja con la carpeta
    float esc = 1f;
    Thread hilo;              // el que instala
    const int AnchoBase = 880, AltoBase = 580, ExtraDetalles = 230, Franja = 70;       // Franja: las negras de arriba y de abajo (la de los botones)
    bool encima;              // «Ver detalles» sobre la película: debajo no cabe en esta pantalla
    bool trabajando, terminado, error, detalles;
    Pelicula banner;          // (1.9.29) «como el inicio de una película» (propuesta 10 de 10)
    BotonCirculo bMin, bCer;
    Panel cuerpo, sep;
    ListaPasos lista;
    Label lblEstado, lblPct, lblInfo, lblFirma;
    BarraModerna barra;
    BotonFino boton;          // (1.9.29) pastilla de contorno blanco (la persona: «en vez de verde, blanco; más elegante»)
    LinkLabel lnkDetalles;
    RichTextBox log;

    public Ventana(bool desinstalar)
    {
        this.desinstalar = desinstalar;
        pasos = desinstalar ? Instalador.PasosDesinstalar() : Instalador.PasosInstalar();
        string[] otro = (Instalador.Vista && Instalador.Raton != null ? Instalador.Raton : "").Split(',');
        Point raton = otro.Length == 2 ? new Point(int.Parse(otro[0]), int.Parse(otro[1])) : Cursor.Position;      // sale en la pantalla del ratón
        Rectangle libre = Libre(raton);
        Medir(raton);
        Text = (desinstalar ? "Desinstalar " : "Instalar ") + Instalador.NOMBRE;
        try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        BackColor = Tema.Fondo;
        ForeColor = Color.White;
        AutoScaleMode = AutoScaleMode.None;
        ClientSize = new Size(E(AnchoBase), E(AltoBase));
        DoubleBuffered = true;
        Opacity = 0;
        Armar();
        Location = new Point(libre.X + (libre.Width - Width) / 2, libre.Y + (libre.Height - Height) / 2);
        Resize += delegate { Centrar(); };
        Shown += delegate
        {
            Centrar();
            Dibujo.Oscuro(log);
            if (!Instalador.Callado) { Activate(); Entrar(); }
            if (Instalador.Vista && Instalador.Detalles) AlternarDetalles();
            if (!desinstalar) { if (Instalador.Elegir) Eleccion(null); else Empezar(); }      // una actualización va sola
            if (Instalador.Captura != null)
            {
                string donde = Donde();                         // (al nacer: hay programas —un dock, por ejemplo— que recolocan las ventanas nuevas)
                System.Windows.Forms.Timer tc = new System.Windows.Forms.Timer();
                tc.Interval = (int)(Instalador.CapturaEn * 1000);
                tc.Tick += delegate
                {
                    tc.Stop();
                    try { using (Bitmap bm = new Bitmap(Width, Height)) { DrawToBitmap(bm, new Rectangle(0, 0, Width, Height)); bm.Save(Instalador.Captura); } } catch { }
                    try { File.WriteAllText(Instalador.Captura + ".txt", donde); } catch { }
                    trabajando = false; Close();
                };
                tc.Start();
            }
        };
    }

    protected override bool ShowWithoutActivation { get { return Instalador.Callado; } }

    int E(float v) { return (int)Math.Round(v * esc); }

    [DllImport("user32.dll")] static extern IntPtr MonitorFromPoint(Point p, uint siNo);
    [DllImport("shcore.dll")] static extern int GetDpiForMonitor(IntPtr monitor, int cual, out uint x, out uint y);

    /// <summary>Lo de /pantalla=1366x768@125: {ancho, alto, escala}, o null.</summary>
    static int[] DeMentira()
    {
        string[] m = (Instalador.Vista && Instalador.Pantalla != null ? Instalador.Pantalla : "").Split('x', '@');
        return m.Length == 3 ? Array.ConvertAll(m, new Converter<string, int>(int.Parse)) : null;
    }

    /// <summary>El sitio libre de la pantalla donde está ese punto: sin la barra de tareas.</summary>
    static Rectangle Libre(Point punto)
    {
        Rectangle r = Screen.FromPoint(punto).WorkingArea;
        int[] m = DeMentira();
        return m == null ? r : new Rectangle(r.X, r.Y, m[0], m[1] - 48 * m[2] / 100);      // (48: la barra de Windows 11)
    }

    /// <summary>(25-dic, VISTO en GitHub: salía donde Windows quisiera —preguntarle su escala a la ventana la creaba antes de decirle que se
    /// centrara— y en una laptop INSTALAR quedaba debajo de la barra de tareas) La medida de todo (esc): la escala de la pantalla donde va
    /// a salir o, si así no cabe entera, la que quepa. Las letras, a juego: Windows las mide con la del sistema, sea cual sea la pantalla.</summary>
    void Medir(Point punto)
    {
        Rectangle libre = Libre(punto);
        float sistema, suya;
        using (Graphics g = Graphics.FromHwnd(IntPtr.Zero)) suya = sistema = g.DpiX / 96f;
        try { uint x, y; if (GetDpiForMonitor(MonitorFromPoint(punto, 2), 0, out x, out y) == 0 && x > 0) suya = x / 96f; } catch { }
        int[] m = DeMentira();
        if (m != null) suya = m[2] / 100f;
        esc = Math.Min(suya, Math.Min(libre.Width / (AnchoBase + 16f), libre.Height / (AltoBase + 16f)));
        Tema.Letra = esc / sistema;
    }

    /// <summary>Para las pruebas: la ventana, el sitio libre y cada botón que se ve, en puntos de la pantalla.</summary>
    string Donde()
    {
        Rectangle libre = Libre(new Point(Left + Width / 2, Top + Height / 2));
        StringBuilder s = new StringBuilder();
        s.AppendLine("sitio " + Medida(libre)).AppendLine("ventana " + Medida(Bounds));
        foreach (Control c in banner.Controls) if (c.Visible) s.AppendLine((c.Text == "" ? c.GetType().Name : c.Text) + " " + Medida(c.RectangleToScreen(c.ClientRectangle)));
        if (detalles) s.AppendLine("detalles " + Medida(log.RectangleToScreen(log.ClientRectangle)));
        return s.ToString();
    }

    static string Medida(Rectangle r) { return r.X + "," + r.Y + "," + r.Right + "," + r.Bottom; }

    static Image Recurso(string nombre)
    {
        try { return Image.FromStream(Assembly.GetExecutingAssembly().GetManifestResourceStream(nombre)); } catch { return null; }
    }

    void Armar()
    {
        // (1.9.29, la persona eligio la propuesta 10 de 10 para el instalador: «como el inicio de una pelicula») Toda la
        // ventana es la PELICULA: franjas negras arriba y abajo, una foto de boda de fondo, «CINEMA PRODUCTIONS
        // PRESENTA · TRÁILER AUTOMÁTICO · VERSIÓN x», una tira de 7 fotogramas que se van llenando de color con el
        // avance, el paso que corre y el porcentaje; abajo «Ver detalles», la nota y el boton. Los detalles (el registro)
        // salen debajo, como antes.
        banner = new Pelicula();
        banner.Esc = esc;
        banner.Dock = DockStyle.Top;
        banner.Height = E(AltoBase);
        banner.Fondo = Recurso("peli_fondo.jpg");
        banner.Logo = Recurso("logo.png");
        banner.Marca = Recurso("marca.png");
        List<Image> cuadros = new List<Image>();
        for (int k = 1; k <= 7; k++) { Image im = Recurso("peli_" + k + ".jpg"); if (im != null) cuadros.Add(im); }
        banner.Cuadros = cuadros.ToArray();
        banner.Desinstalar = desinstalar;
        banner.Version = Instalador.VERSION;
        banner.Nota = desinstalar ? "Tus eventos terminados y tu material no se tocan"
                                  : "Tu material no se toca";
        banner.Pasos = pasos;
        banner.MouseDown += delegate(object s, MouseEventArgs e) { if (e.Button == MouseButtons.Left) Dibujo.Arrastrar(this); };
        Controls.Add(banner);

        bMin = Circulo("\uE921", Color.FromArgb(205, 212, 216));       // (1.9.29) sin rojo ni verde: gris claro
        bMin.Click += delegate { WindowState = FormWindowState.Minimized; };
        bCer = Circulo("\uE8BB", Color.FromArgb(205, 212, 216));
        bCer.Click += delegate { Close(); };

        // debajo de la pelicula: el registro (solo con «Ver detalles»)
        cuerpo = new Panel();
        cuerpo.BackColor = Tema.FondoLog;
        cuerpo.Size = new Size(E(AnchoBase), E(ExtraDetalles));
        cuerpo.Visible = false;
        Controls.Add(cuerpo);
        cuerpo.BringToFront();

        // lo de antes que el resto del codigo aun nombra (no se ve: lo dice la pelicula)
        lista = new ListaPasos(); lista.Pasos = pasos; lista.Visible = false; cuerpo.Controls.Add(lista);
        sep = new Panel(); sep.Visible = false; cuerpo.Controls.Add(sep);
        lblEstado = Etiqueta("", 9f, false, Color.White); lblEstado.Visible = false;
        lblPct = Etiqueta("", 9f, false, Color.White); lblPct.Visible = false;
        lblInfo = Etiqueta(TextoInfo(), 9f, false, Color.White); lblInfo.Visible = false;
        lblFirma = Etiqueta("", 9f, false, Color.White); lblFirma.Visible = false;
        barra = new BarraModerna(); barra.Visible = false; cuerpo.Controls.Add(barra);

        boton = new BotonFino();
        boton.Esc = esc;
        boton.Text = desinstalar ? "DESINSTALAR" : "INSTALAR";
        boton.SetBounds(E(AnchoBase - 40 - 220), E(AltoBase - Franja + 14), E(220), E(42));
        boton.Click += delegate
        {
            if (!boton.Enabled) return;
            if (eligiendo)
            {
                string mal = Instalador.Casa == null ? null : Instalador.Problema(Instalador.Casa);
                if (mal != null) { Eleccion(mal); return; }
                eligiendo = banner.Eligiendo = bCambiar.Visible = false;
                pasos = Instalador.PasosInstalar();              // (con lo que haya que pasar)
                lista.Pasos = banner.Pasos = pasos;
                Empezar();
                return;
            }
            if (terminado && !error) { if (!desinstalar && !Instalador.Vista) Instalador.Abrir(); Close(); }
            else if (terminado && error) { Empezar(); }
            else Empezar();
        };
        banner.Controls.Add(boton);

        bCambiar = new BotonFino();
        bCambiar.Esc = esc;
        bCambiar.Text = "CAMBIAR…";
        bCambiar.BackColor = Pelicula.FondoCaja;
        bCambiar.SetBounds(E(AnchoBase - 40 - 136 - 6), E(421 + 6), E(136), E(32));
        bCambiar.Visible = false;
        bCambiar.Click += delegate
        {
            string d = null;
            try { d = ElegirCarpeta.Preguntar(Handle, Instalador.Casa ?? Path.GetPathRoot(Environment.SystemDirectory)); } catch { }
            if (d == null) return;
            Instalador.PonerCasa(Instalador.CarpetaPara(d));
            Eleccion(Instalador.Problema(Instalador.Casa));
        };
        banner.Controls.Add(bCambiar);

        lnkDetalles = new LinkLabel();
        lnkDetalles.Text = "Ver detalles";
        lnkDetalles.LinkColor = Color.FromArgb(222, 230, 232);
        lnkDetalles.ActiveLinkColor = Color.White;
        lnkDetalles.LinkBehavior = LinkBehavior.AlwaysUnderline;
        lnkDetalles.Font = Tema.F("Segoe UI", 10f);
        lnkDetalles.BackColor = Color.Black;
        lnkDetalles.AutoSize = true;
        lnkDetalles.Location = new Point(E(40), E(AltoBase - Franja + 24));
        lnkDetalles.LinkClicked += delegate { AlternarDetalles(); };
        banner.Controls.Add(lnkDetalles);

        log = new RichTextBox();
        log.SetBounds(E(24), E(10), E(AnchoBase - 48), E(ExtraDetalles - 22));
        log.ReadOnly = true;
        log.BackColor = Tema.FondoLog;
        log.ForeColor = Color.FromArgb(170, 190, 210);
        log.Font = Tema.F("Consolas", 8.5f);
        log.BorderStyle = BorderStyle.None;
        log.Visible = false;
        cuerpo.Controls.Add(log);
    }

    string TextoInfo()
    {
        string carpeta = Instalador.Destino.Replace(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), "%USERPROFILE%");
        if (desinstalar)
            return "Se quita el programa, sus accesos directos y su entrada en Aplicaciones. Tus eventos terminados " +
                   "(EVENTO TERMINADO en el Escritorio) y el material guardado no se tocan.";
        string t = "Se instala solo para tu usuario (sin permisos de administrador) en " + carpeta +
                   ". Trae ffmpeg, las plantillas, la música, los SFX y las fuentes. Tus carpetas y tus videos no se tocan.";
        string v = Instalador.VersionInstalada();
        if (v != null) t += " Reemplaza la versión " + v + ".";
        return t;
    }

    BotonCirculo Circulo(string glifo, Color tono)
    {
        BotonCirculo b = new BotonCirculo();
        b.Glifo = glifo;
        b.Tono = tono;
        b.Size = new Size(E(30), E(30));
        banner.Controls.Add(b);
        return b;
    }

    Label Etiqueta(string texto, float tam, bool negrita, Color color)
    {
        Label l = new Label();
        l.Text = texto;
        l.Font = Tema.F("Segoe UI", tam, negrita ? FontStyle.Bold : FontStyle.Regular);
        l.ForeColor = color;
        l.BackColor = Tema.Fondo;
        cuerpo.Controls.Add(l);
        return l;
    }

    LinkLabel Enlace(string texto, int x, int y)
    {
        LinkLabel d = new LinkLabel();
        d.Text = texto;
        d.LinkColor = Color.FromArgb(110, 150, 200);
        d.ActiveLinkColor = Color.White;
        d.LinkBehavior = LinkBehavior.HoverUnderline;
        d.Font = Tema.F("Segoe UI", 9.5f);
        d.BackColor = Tema.Fondo;
        d.Location = new Point(x, y);
        d.AutoSize = true;
        cuerpo.Controls.Add(d);
        return d;
    }

    void Centrar()
    {
        int x = ClientSize.Width - E(2 * 38 + 16);
        foreach (BotonCirculo b in new BotonCirculo[] { bMin, bCer }) { b.Location = new Point(x, E(20)); x += E(38); }
        cuerpo.Location = new Point(0, encima ? E(Franja) : banner.Height);
        using (GraphicsPath p = Dibujo.Redondeado(new RectangleF(0, 0, Width, Height), E(18))) Region = new Region(p);
        Invalidate();
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        using (Pen pen = new Pen(Color.FromArgb(46, 60, 58), 2))
        using (GraphicsPath p = Dibujo.Redondeado(new RectangleF(1, 1, Width - 2, Height - 2), E(18)))
            e.Graphics.DrawPath(pen, p);
    }

    void AlternarDetalles()
    {
        detalles = !detalles;
        // debajo de la película, hasta donde llegue la pantalla; si ahí ya no queda sitio, encima de ella (los botones, siempre a la vista)
        Rectangle libre = Libre(new Point(Left + Width / 2, Top + Height / 2));
        int alto = Math.Min(E(ExtraDetalles), libre.Height - E(AltoBase));
        encima = alto < E(120);
        cuerpo.Height = encima ? E(AltoBase - 2 * Franja) : alto;
        log.Height = cuerpo.Height - E(22);
        cuerpo.Visible = log.Visible = detalles;
        ClientSize = new Size(ClientSize.Width, E(AltoBase) + (detalles && !encima ? alto : 0));
        lnkDetalles.Text = detalles ? "Ocultar detalles" : "Ver detalles";
        if (Bottom > libre.Bottom) Top = Math.Max(libre.Top, libre.Bottom - Height);
        Centrar();
    }

    void Entrar()
    {
        System.Windows.Forms.Timer t = new System.Windows.Forms.Timer();
        t.Interval = 16;
        t.Tick += delegate { Opacity = Math.Min(1.0, Opacity + 0.08); if (Opacity >= 1.0) { t.Stop(); t.Dispose(); } };
        t.Start();
    }

    /// <summary>(24-dic) La pantalla de «¿Dónde lo instalo?»: la carpeta, CAMBIAR y lo que va a pasar. problema: por qué esa no
    /// sirve (en naranja, y no deja seguir).</summary>
    void Eleccion(string problema)
    {
        bool primera = !eligiendo;
        eligiendo = true;
        terminado = error = false;
        bool aqui = Instalador.Casa == null || Instalador.SeQueda();
        banner.Ruta = Instalador.Casa ?? Instalador.Destino;
        banner.Linea1 = problema ?? Instalador.Explicar(Instalador.Casa);
        string disco;
        double[] d = Instalador.Disco(banner.Ruta, out disco);
        banner.PonerDisco(disco, d);
        banner.HayProblema = problema != null;
        banner.TextoError = banner.TextoFinal = null;
        banner.Eligiendo = true;
        bCambiar.Visible = true;
        boton.Text = Instalador.Antes == null ? "INSTALAR" : aqui ? "ACTUALIZAR" : "PASAR TODO AQUÍ";
        boton.Enabled = problema == null;
        boton.Lleno = problema == null;
        banner.Invalidate();
        if (!primera || Instalador.DatosAntes >= 0) return;
        Thread mide = new Thread(delegate ()                      // cuánto ocupa lo que ya tiene: puede tardar unos segundos
        {
            Instalador.MedirAntes();
            try { BeginInvoke((MethodInvoker)delegate { if (eligiendo && !banner.HayProblema) Eleccion(Instalador.Casa == null ? null : Instalador.Problema(Instalador.Casa)); }); } catch { }
        });
        mide.IsBackground = true;
        mide.Start();
    }

    void Empezar()
    {
        if (trabajando) return;
        trabajando = true;
        terminado = error = false;
        foreach (Paso p in pasos) { p.Estado = EstadoPaso.Pendiente; p.Progreso = -1; }
        boton.Enabled = false;
        boton.Lleno = false;
        boton.Text = desinstalar ? "DESINSTALANDO…" : "INSTALANDO…";
        banner.Estado = 1;
        lblPct.Text = "0 %";
        hilo = new Thread(delegate ()
        {
            string res = Instalador.Vista ? Simular() : desinstalar ? Instalador.Desinstalar(this) : Instalador.Instalar(this);
            try { BeginInvoke((MethodInvoker)delegate { Terminar(res); }); } catch (InvalidOperationException) { }      // (ya se cerró la ventana)
        });
        hilo.IsBackground = true;
        hilo.Start();
    }

    // (1.9.29) /vista: el mismo recorrido de pasos con pausas, sin tocar nada del equipo
    string Simular()
    {
        Log("Vista del instalador: no se instala nada.");
        for (int i = 0; i < pasos.Count; i++)
        {
            PasoCambiado(i, EstadoPaso.EnCurso, 0);
            int n = (int)Math.Max(4, pasos[i].Peso * 6);
            for (int k = 1; k <= n; k++) { Thread.Sleep(250); PasoCambiado(i, EstadoPaso.EnCurso, k * 100 / n); }
            PasoCambiado(i, EstadoPaso.Hecho, 100);
            Log(pasos[i].Titulo + ": listo.");
        }
        return null;
    }

    void Terminar(string res)
    {
        trabajando = false;
        terminado = true;
        error = res != null;
        Instalador.Anotar(error ? "NO SE PUDO: " + res : "Terminado bien.");
        bool avisos = false;
        foreach (Paso p in pasos) if (p.Estado == EstadoPaso.Aviso) avisos = true;
        banner.Estado = error ? 3 : 2;
        barra.Valor = error ? barra.Valor : 1.0;
        lblPct.Text = error ? "" : "100 %";
        boton.Enabled = true;
        boton.Lleno = !error;
        banner.Fraccion = error ? banner.Fraccion : 1.0;
        banner.TextoError = error ? res : null;
        if (error && Instalador.Elegir && Instalador.Casa != null && !detalles && res.Length < 220)
        {
            Eleccion(res);                       // la misma pantalla de elegir, con el motivo: otra carpeta o reintentar
            boton.Enabled = true;
            boton.Text = "REINTENTAR";
            return;
        }
        if (error)
        {
            lblEstado.Text = "No se pudo terminar";
            lblInfo.Text = res + "  ·  Mira «Ver detalles» y pulsa REINTENTAR.";
            boton.Text = "REINTENTAR";
            if (!detalles) AlternarDetalles();
        }
        else if (desinstalar)
        {
            banner.TextoFinal = Instalador.Casa != null ? "Desinstalado. Tu trabajo y tus videos siguen en " + Instalador.Casa
                                                        : "Desinstalado. Tus carpetas de trabajo y tus videos siguen intactos";
            lblEstado.Text = "Desinstalado";
            lblInfo.Text = Instalador.NOMBRE + " se quitó. Tus carpetas de trabajo y tus videos siguen intactos.";
            boton.Text = "CERRAR";
        }
        else
        {
            lblEstado.Text = avisos ? "¡Listo, con avisos!" : "¡Listo!";
            lblInfo.Text = avisos ? "Se instaló, pero algo quedó con aviso: mira «Ver detalles»."
                                  : "Ya está en el Escritorio y en el menú Inicio. Abre el programa, sube tu material y pulsa el botón del centro.";
            boton.Text = "ABRIR";
            banner.TextoFinal = avisos ? "¡Listo, con avisos! Mira «Ver detalles»" : "¡Listo! Ya está en el Escritorio y en el menú Inicio";
            if (Instalador.NoAbrir) boton.Text = "CERRAR";
            else
            {   // la persona: "cuando se termine de instalar se abre automaticamente y se cierra el instalador"
                lblInfo.Text = (avisos ? "Se instaló con avisos (el programa te los muestra). " : "") +
                               "Abriendo " + Instalador.NOMBRE + "...";
                banner.TextoFinal = "¡Listo! Abriendo " + Instalador.NOMBRE + "…";
                // sin esperas: el programa se abre YA y esta ventana se queda hasta que la suya se ve (asi no hay un
                // momento con la pantalla vacia); con avisos, un instante mas para poder leerlos
                bool conAvisos = avisos;
                Thread abre = new Thread(delegate ()
                {
                    Process p = null;
                    try { p = Instalador.Abrir(); } catch { }
                    DateTime fin = DateTime.Now.AddSeconds(25);
                    while (p != null && DateTime.Now < fin)
                    {
                        try { p.Refresh(); if (p.HasExited || p.MainWindowHandle != IntPtr.Zero) break; } catch { break; }
                        Thread.Sleep(100);
                    }
                    if (conAvisos) Thread.Sleep(2500);
                    try { BeginInvoke((MethodInvoker)delegate { Close(); }); } catch { }
                });
                abre.IsBackground = true;
                abre.Start();
            }
        }
    }

    public void PasoCambiado(int i, EstadoPaso estado, int progreso)
    {
        if (InvokeRequired) { BeginInvoke((MethodInvoker)delegate { PasoCambiado(i, estado, progreso); }); return; }
        if (i < 0 || i >= pasos.Count) return;
        pasos[i].Estado = estado;
        pasos[i].Progreso = progreso;
        if (estado == EstadoPaso.EnCurso) lblEstado.Text = pasos[i].Accion;
        double total = 0, hecho = 0;
        foreach (Paso p in pasos)
        {
            total += p.Peso;
            if (p.Estado == EstadoPaso.Hecho || p.Estado == EstadoPaso.Aviso || p.Estado == EstadoPaso.Omitido) hecho += p.Peso;
            else if (p.Estado == EstadoPaso.EnCurso && p.Progreso > 0) hecho += p.Peso * p.Progreso / 100.0;
        }
        double f = total > 0 ? hecho / total : 0;
        barra.Valor = f;
        lblPct.Text = ((int)Math.Round(f * 100)) + " %";
        banner.Fraccion = f;                       // la pelicula lo sigue sola, pareja (su reloj repinta solo lo que cambia)
        if (estado == EstadoPaso.EnCurso) banner.PasoActual = i;
    }

    public void Decir(int i, string texto)
    {
        if (InvokeRequired) { BeginInvoke((MethodInvoker)delegate { Decir(i, texto); }); return; }
        if (i < 0 || i >= pasos.Count) return;
        pasos[i].Accion = texto;                    // la película lo lee sola (repinta el avance dos veces por segundo)
    }

    public void Log(string texto)
    {
        if (InvokeRequired) { BeginInvoke((MethodInvoker)delegate { Log(texto); }); return; }
        log.AppendText(DateTime.Now.ToString("HH:mm:ss") + "  " + texto + "\n");
    }

    protected override void OnFormClosing(FormClosingEventArgs e)
    {
        if (trabajando && MessageBox.Show(desinstalar ? "Todavía está trabajando. ¿Cerrar de todos modos?" : "¿Cerrar? La próxima vez sigue donde iba.",
                Instalador.NOMBRE, MessageBoxButtons.YesNo, MessageBoxIcon.Warning) != DialogResult.Yes)
        {
            e.Cancel = true;
            return;
        }
        if (trabajando)
        {
            Hide();
            if (Instalador.PararTarea()) hilo.Join(25000);      // que deje todo como estaba antes de irse
        }
        base.OnFormClosing(e);
    }
}

// ---------------------------------------------------------------------- piezas de interfaz de CineCaptions

enum EstadoPaso { Pendiente, EnCurso, Hecho, Aviso, Error, Omitido }

class Paso
{
    public string Titulo;              // en la lista de PASOS (corto)
    public string Accion;              // titulo grande de la derecha mientras corre ("Copiando el programa...")
    public string Detalle = "";
    public EstadoPaso Estado = EstadoPaso.Pendiente;
    public int Progreso = -1;          // 0-100 dentro del paso, -1 = sin dato
    public double Peso = 1;            // cuanto pesa en la barra general
    public Paso(string t, string accion, double peso) { Titulo = t; Accion = accion; Peso = peso; }
}

static class Tema
{
    public static readonly Color Fondo = Color.FromArgb(8, 12, 20);          // BG_COLOR del programa
    public static readonly Color FondoLog = Color.FromArgb(4, 7, 13);
    public static readonly Color Suave = Color.FromArgb(150, 165, 192);
    public static readonly Color Pendiente = Color.FromArgb(118, 132, 158);
    public static readonly Color Linea = Color.FromArgb(30, 42, 66);          // BORDER_COLOR
    public static readonly Color Acento = Color.FromArgb(22, 163, 106);       // esmeralda (como el programa nuevo)
    public static readonly Color Cian = Color.FromArgb(70, 228, 170);
    public static readonly Color EnCurso = Color.FromArgb(96, 236, 178);
    public static readonly Color Ok = Color.FromArgb(98, 209, 150);
    public static readonly Color Aviso = Color.FromArgb(255, 184, 107);
    public static readonly Color Error = Color.FromArgb(255, 107, 107);
    /// <summary>Lo que se achica (o se agranda) la letra respecto a la que pondría Windows: 1, salvo que la ventana entera no quepa.</summary>
    public static float Letra = 1f;
    public static Font F(string nombre, float tam, FontStyle estilo = FontStyle.Regular) { return new Font(nombre, tam * Letra, estilo); }
}

static class Dibujo
{
    [DllImport("user32.dll")] static extern bool ReleaseCapture();
    [DllImport("user32.dll")] static extern IntPtr SendMessage(IntPtr h, int msg, int wp, int lp);
    [DllImport("uxtheme.dll", CharSet = CharSet.Unicode)] static extern int SetWindowTheme(IntPtr h, string app, string id);

    public static void Arrastrar(Form f)
    {
        if (f.WindowState == FormWindowState.Maximized) return;
        ReleaseCapture();
        SendMessage(f.Handle, 0xA1, 2, 0);
    }
    public static GraphicsPath Redondeado(RectangleF r, float radio)
    {
        GraphicsPath g = new GraphicsPath();
        float d = Math.Max(1f, Math.Min(radio * 2, Math.Min(r.Width, r.Height)));
        g.AddArc(r.X, r.Y, d, d, 180, 90);
        g.AddArc(r.Right - d, r.Y, d, d, 270, 90);
        g.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
        g.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
        g.CloseFigure();
        return g;
    }
    public static void Oscuro(Control c) { try { SetWindowTheme(c.Handle, "DarkMode_Explorer", null); } catch { } }
    public static void Brillo(Graphics g, GraphicsPath forma, RectangleF r, float fase, int alfa, float ancho)
    {
        float x = r.X + fase * r.Width;
        RectangleF rb = new RectangleF(x - ancho / 2, r.Y, ancho, r.Height);
        using (LinearGradientBrush lb = new LinearGradientBrush(rb, Color.Transparent, Color.Transparent, 0f))
        {
            ColorBlend cb = new ColorBlend();
            cb.Colors = new Color[] { Color.FromArgb(0, 255, 255, 255), Color.FromArgb(alfa, 255, 255, 255), Color.FromArgb(0, 255, 255, 255) };
            cb.Positions = new float[] { 0f, 0.5f, 1f };
            lb.InterpolationColors = cb;
            Region antes = g.Clip;
            g.SetClip(forma, CombineMode.Intersect);
            g.FillRectangle(lb, rb);
            g.Clip = antes;
        }
    }
}

/// Boton principal en forma de pildora con degradado. Deshabilitado = "trabajando": mismo diseno con un brillo que lo
/// recorre y el texto SIEMPRE blanco.
class BotonPildora : Control
{
    bool hover;
    float fase = -0.6f;
    readonly System.Windows.Forms.Timer reloj;
    public Color ColorA = Tema.Acento;
    public Color ColorB = Tema.Cian;
    public BotonPildora()
    {
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint |
                 ControlStyles.SupportsTransparentBackColor | ControlStyles.ResizeRedraw, true);
        BackColor = Color.Transparent;
        ForeColor = Color.White;
        Cursor = Cursors.Hand;
        Font = Tema.F("Segoe UI", 14f, FontStyle.Bold);
        reloj = new System.Windows.Forms.Timer();
        reloj.Interval = 40;
        reloj.Tick += delegate { fase += 0.018f; if (fase > 1.6f) fase = -0.6f; Invalidate(); };
    }
    public void Colores(Color a, Color b) { ColorA = a; ColorB = b; Invalidate(); }
    static Color Oscurecer(Color c, float k) { return Color.FromArgb((int)(c.R * k), (int)(c.G * k), (int)(c.B * k)); }
    protected override void OnEnabledChanged(EventArgs e)
    {
        if (Enabled) reloj.Stop(); else { fase = -0.6f; reloj.Start(); }
        Cursor = Enabled ? Cursors.Hand : Cursors.Default;
        Invalidate();
        base.OnEnabledChanged(e);
    }
    protected override void OnTextChanged(EventArgs e) { Invalidate(); base.OnTextChanged(e); }
    protected override void OnMouseEnter(EventArgs e) { hover = true; Invalidate(); base.OnMouseEnter(e); }
    protected override void OnMouseLeave(EventArgs e) { hover = false; Invalidate(); base.OnMouseLeave(e); }
    protected override void OnPaint(PaintEventArgs e)
    {
        Graphics g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
        RectangleF r = new RectangleF(1.5f, 1.5f, Width - 3f, Height - 3f);
        using (GraphicsPath p = Dibujo.Redondeado(r, r.Height / 2f))
        {
            Color a = Enabled ? ColorA : Oscurecer(ColorA, 0.6f), b = Enabled ? ColorB : Oscurecer(ColorB, 0.6f);
            using (LinearGradientBrush lg = new LinearGradientBrush(r, a, b, LinearGradientMode.Horizontal)) g.FillPath(lg, p);
            using (LinearGradientBrush ls = new LinearGradientBrush(r, Color.Transparent, Color.Transparent, LinearGradientMode.Vertical))
            {
                ColorBlend cb = new ColorBlend();
                cb.Colors = new Color[] { Color.FromArgb(hover && Enabled ? 95 : 62, 255, 255, 255), Color.FromArgb(8, 255, 255, 255), Color.FromArgb(28, 0, 0, 0) };
                cb.Positions = new float[] { 0f, 0.5f, 1f };
                ls.InterpolationColors = cb;
                g.FillPath(ls, p);
            }
            if (!Enabled) Dibujo.Brillo(g, p, r, fase, 110, r.Height * 2.5f);
            using (Pen pen = new Pen(Color.FromArgb(hover && Enabled ? 230 : 150, 190, 225, 255), 1.2f)) g.DrawPath(pen, p);
        }
        StringFormat sf = new StringFormat();
        sf.Alignment = StringAlignment.Center;
        sf.LineAlignment = StringAlignment.Center;
        using (SolidBrush sombra = new SolidBrush(Color.FromArgb(90, 0, 0, 0))) g.DrawString(Text, Font, sombra, new RectangleF(r.X, r.Y + 1.5f, r.Width, r.Height), sf);
        using (SolidBrush b = new SolidBrush(Color.White)) g.DrawString(Text, Font, b, r, sf);
    }
    protected override void Dispose(bool d) { if (d && reloj != null) { reloj.Stop(); reloj.Dispose(); } base.Dispose(d); }
}

/// Barra de progreso: pista redondeada y relleno en degradado azul -> cian con un brillo que la recorre.
class BarraModerna : Control
{
    double valor;
    float brillo = -0.4f;
    readonly System.Windows.Forms.Timer reloj;
    public BarraModerna()
    {
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint |
                 ControlStyles.SupportsTransparentBackColor | ControlStyles.ResizeRedraw, true);
        BackColor = Color.Transparent;
        reloj = new System.Windows.Forms.Timer();
        reloj.Interval = 40;
        reloj.Tick += delegate { brillo += 0.012f; if (brillo > 1.4f) brillo = -0.4f; if (valor > 0 && valor < 1) Invalidate(); };
        reloj.Start();
    }
    public double Valor { get { return valor; } set { double v = Math.Max(0, Math.Min(1, value)); if (Math.Abs(v - valor) > 0.0005) { valor = v; Invalidate(); } } }
    protected override void OnPaint(PaintEventArgs e)
    {
        Graphics g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        RectangleF r = new RectangleF(0.5f, 0.5f, Width - 1, Height - 1);
        using (GraphicsPath p = Dibujo.Redondeado(r, r.Height / 2))
        using (SolidBrush b = new SolidBrush(Color.FromArgb(28, 38, 60))) g.FillPath(b, p);
        if (valor <= 0) return;
        float w = (float)Math.Max(r.Height, r.Width * valor);
        RectangleF rf = new RectangleF(r.X, r.Y, w, r.Height);
        using (GraphicsPath p = Dibujo.Redondeado(rf, r.Height / 2))
        {
            using (LinearGradientBrush lg = new LinearGradientBrush(r, Tema.Acento, Tema.Cian, LinearGradientMode.Horizontal)) g.FillPath(lg, p);
            if (valor < 1) Dibujo.Brillo(g, p, rf, brillo, 150, Math.Min(120, rf.Width));
        }
    }
    protected override void Dispose(bool d) { if (d && reloj != null) { reloj.Stop(); reloj.Dispose(); } base.Dispose(d); }
}

/// Boton circular de la barra superior (fijar, minimizar, maximizar, cerrar) con un glifo de Segoe MDL2 Assets.
class BotonCirculo : Control
{
    bool hover;
    public string Glifo = "", GlifoMarcado = null;
    public Color Tono = Color.FromArgb(240, 101, 92);
    public bool Marcable, Marcado;
    public BotonCirculo()
    {
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint |
                 ControlStyles.SupportsTransparentBackColor, true);
        BackColor = Color.Transparent;
        Cursor = Cursors.Hand;
    }
    protected override void OnMouseEnter(EventArgs e) { hover = true; Invalidate(); base.OnMouseEnter(e); }
    protected override void OnMouseLeave(EventArgs e) { hover = false; Invalidate(); base.OnMouseLeave(e); }
    protected override void OnClick(EventArgs e) { if (Marcable) { Marcado = !Marcado; Invalidate(); } base.OnClick(e); }
    protected override void OnPaint(PaintEventArgs e)
    {
        Graphics g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
        Color c = (Marcable && !Marcado) ? Color.FromArgb(125, 140, 160) : Tono;
        float m = Width * 0.09f;
        RectangleF r = new RectangleF(m, m, Width - 2 * m - 1, Height - 2 * m - 1);
        using (SolidBrush b = new SolidBrush(Color.FromArgb(hover || (Marcable && Marcado) ? 80 : 30, c))) g.FillEllipse(b, r);
        using (Pen p = new Pen(Color.FromArgb(235, c), 1.6f)) g.DrawEllipse(p, r);
        string gl = (Marcable && Marcado && GlifoMarcado != null) ? GlifoMarcado : Glifo;
        using (Font f = Tema.F("Segoe MDL2 Assets", 9f))
        using (SolidBrush b = new SolidBrush(Color.FromArgb(240, 245, 248)))
        {
            StringFormat sf = new StringFormat();
            sf.Alignment = StringAlignment.Center;
            sf.LineAlignment = StringAlignment.Center;
            g.DrawString(gl, f, b, new RectangleF(0, 1, Width, Height), sf);
        }
    }
}


/// (1.9.29) «Como el inicio de una pelicula» (la persona eligio la propuesta 10 de 10): franjas negras, la foto de fondo,
/// «CINEMA PRODUCTIONS PRESENTA», el titulo espaciado, la version, la tira de 7 fotogramas que se llenan de color con el
/// avance (cada uno con un fundido; el que sigue late en blanco), el paso que corre con su porcentaje y una linea fina de
/// avance que sube PAREJO (no a saltos). Todo en blanco (la persona: «en vez de verde, blanco; más elegante»).
/// FLUIDEZ (la persona: «se ve trabada»): lo quieto (foto, velo, titulos, la tira vacia, las franjas) se pinta UNA vez en
/// una imagen; cada cuadro (30 por segundo) solo repinta la tira y la linea de avance. La foto ya no se acerca: en GDI+ el
/// acercamiento lento saltaba de pixel en pixel. Las fotos y el fondo van en el .exe (banner/peli_*.jpg; Unsplash).
class Pelicula : Control
{
    public Image Fondo, Logo, Marca;               // Marca: el logo «CINEMA PRODUCTIONS» en blanco (1.9.42)
    public Image[] Cuadros = new Image[0];
    Image[] grises;
    public float Esc = 1f;
    public bool Desinstalar;
    public string Version = "", Nota = "", TextoFinal = null, TextoError = null;
    public List<Paso> Pasos;
    public int PasoActual = 0;
    int estado;
    public int Estado { get { return estado; } set { estado = value; if (value == 1) { TextoFinal = null; TextoError = null; } Invalidate(); } }
    double fraccion, mostrado;
    public double Fraccion { get { return fraccion; } set { fraccion = Math.Max(0, Math.Min(1, value)); } }
    readonly System.Windows.Forms.Timer reloj;
    readonly Stopwatch reloj_t = Stopwatch.StartNew();
    double tAntes;
    Bitmap fijo;                                   // lo quieto, ya pintado
    readonly double[] llenoDesde = new double[16];   // cuando empezo a llenarse cada fotograma (para su fundido)

    public Pelicula()
    {
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint |
                 ControlStyles.ResizeRedraw, true);
        BackColor = Color.Black;
        for (int i = 0; i < llenoDesde.Length; i++) llenoDesde[i] = -1;
        reloj = new System.Windows.Forms.Timer();
        reloj.Interval = 16;
        reloj.Tick += delegate { Tic(); };
        reloj.Start();
    }

    // (24-dic) «¿Dónde lo instalo?»: en el sitio del avance, mientras la persona elige
    public static readonly Color FondoCaja = Color.FromArgb(14, 14, 15);
    public bool Eligiendo, HayProblema;
    public string Ruta = "", Linea1 = "";
    // la barra del disco: lo ocupado (blanco), lo que se le suma (oro, crece) y lo que queda libre
    string disco = "";
    double ocupado, suma, libreGB, sumaGB, tDisco = -1;

    public void PonerDisco(string nombre, double[] d)
    {
        disco = d == null ? "" : nombre;
        if (d == null || d[0] <= 0) return;
        ocupado = d[1] / d[0]; suma = Math.Min(1 - ocupado, d[2] / d[0]); sumaGB = d[2]; libreGB = d[3];
        tDisco = Ahora();
    }

    RectangleF ZonaDisco() { return new RectangleF(E(36), E(484), Width - E(72), E(24)); }

    void PintarDisco(Graphics g)
    {
        if (disco == "") return;
        double k = tDisco < 0 ? 1 : Math.Min(1, (Ahora() - tDisco) / 0.9);
        k = 1 - Math.Pow(1 - k, 4);
        RectangleF r = new RectangleF(E(72), E(493), Width - E(72) - E(40) - E(214), E(6));
        using (Font f = Tema.F("Segoe UI", 9.5f, FontStyle.Bold))
        using (SolidBrush b = new SolidBrush(Color.FromArgb(222, 230, 232))) g.DrawString(disco, f, b, E(38), E(486));
        using (GraphicsPath p = Dibujo.Redondeado(r, E(3)))
        {
            using (SolidBrush b = new SolidBrush(Color.FromArgb(46, 255, 255, 255))) g.FillPath(b, p);
            Region antes = g.Clip;
            g.SetClip(p, CombineMode.Intersect);
            float x1 = (float)(r.Width * ocupado * k), x2 = (float)(r.Width * suma * k);
            using (SolidBrush b = new SolidBrush(Color.FromArgb(150, 255, 255, 255))) g.FillRectangle(b, r.X, r.Y, x1, r.Height);
            Color oro = HayProblema ? Tema.Aviso : Color.FromArgb(244, 185, 58);
            using (SolidBrush b = new SolidBrush(oro)) g.FillRectangle(b, r.X + x1, r.Y, x2, r.Height);
            if (x2 > 1)                                        // un brillo que recorre lo que se le suma
            {
                float bx = r.X + x1 + (float)((Ahora() * 0.45) % 1.0) * (x2 + E(40)) - E(40);
                using (LinearGradientBrush lg = new LinearGradientBrush(new RectangleF(bx, r.Y, E(40), r.Height), Color.FromArgb(0, 255, 255, 255), Color.FromArgb(170, 255, 255, 255), 0f))
                    g.FillRectangle(lg, RectangleF.Intersect(new RectangleF(bx, r.Y, E(40), r.Height), new RectangleF(r.X + x1, r.Y, x2, r.Height)));
            }
            g.Clip = antes;
        }
        string t = (sumaGB > 0 ? "+" + Instalador.EnGigas(sumaGB) + "  ·  " : "") + Instalador.EnGigas(libreGB) + " GB libres";
        using (StringFormat sf = new StringFormat())
        using (Font f = Tema.F("Segoe UI", 9.5f))
        using (SolidBrush b = new SolidBrush(Color.FromArgb(200, 210, 214)))
        { sf.Alignment = StringAlignment.Far; g.DrawString(t, f, b, new RectangleF(Width - E(40) - E(204), E(486), E(206), E(20)), sf); }
    }

    void PintarEleccion(Graphics g)
    {
        using (Font f = Tema.F("Segoe UI", 10.5f, FontStyle.Bold))
            g.DrawString("¿Dónde lo instalo?", f, Brushes.White, E(38), E(394));
        RectangleF caja = new RectangleF(E(40), E(421), Width - E(80), E(44));
        using (GraphicsPath p = Dibujo.Redondeado(caja, E(22)))
        using (SolidBrush b = new SolidBrush(FondoCaja))
        using (Pen pen = new Pen(Color.FromArgb(HayProblema ? 255 : 120, HayProblema ? Tema.Aviso : Color.White), 1f))
        { g.FillPath(b, p); g.DrawPath(pen, p); }
        using (StringFormat sf = new StringFormat(StringFormatFlags.NoWrap))
        using (Font f = Tema.F("Segoe UI", 12f))
        {
            sf.LineAlignment = StringAlignment.Center;
            sf.Trimming = StringTrimming.EllipsisPath;
            g.DrawString(Ruta, f, Brushes.White, new RectangleF(caja.X + E(16), caja.Y, caja.Width - E(172), caja.Height), sf);
        }
        using (Font f = Tema.F("Segoe UI", 9.5f))
        using (SolidBrush a = new SolidBrush(HayProblema ? Tema.Aviso : Color.FromArgb(222, 230, 232)))
            g.DrawString(Linea1, f, a, E(38), E(467));
        PintarDisco(g);
    }

    float E(float v) { return v * Esc; }
    double Ahora() { return reloj_t.Elapsed.TotalSeconds; }
    RectangleF ZonaTira() { return new RectangleF(E(40), E(262), Width - E(80), E(124)); }
    RectangleF ZonaAvance() { return new RectangleF(0, E(400), Width, E(56)); }

    void Tic()
    {
        Form f = FindForm();
        if (!Visible || f == null || f.WindowState == FormWindowState.Minimized) return;
        double t = Ahora(), dt = Math.Min(0.1, t - tAntes);
        tAntes = t;
        double meta = TextoFinal != null && TextoError == null ? 1.0 : fraccion;
        double antes = mostrado;
        mostrado += (meta - mostrado) * Math.Min(1, dt * 4.0);
        if (Math.Abs(meta - mostrado) < 0.0004) mostrado = meta;
        // solo lo que se mueve: la tira (late el fotograma que sigue y se funden los que se llenan) y el avance
        Rectangle tira = Rectangle.Ceiling(ZonaTira());
        tira.Inflate(4, 4);
        Invalidate(tira);
        if (Eligiendo) { if (suma > 0 || t - tDisco < 1.2) Invalidate(Rectangle.Ceiling(ZonaDisco())); return; }
        if (Math.Abs(antes - mostrado) > 1e-6 || ((int)(t * 2)) != ((int)((t - dt) * 2))) Invalidate(Rectangle.Ceiling(ZonaAvance()));
    }

    protected override void OnResize(EventArgs e) { if (fijo != null) { fijo.Dispose(); fijo = null; } base.OnResize(e); }

    Image Gris(Image im)
    {
        Bitmap b = new Bitmap(im.Width, im.Height);
        using (Graphics g = Graphics.FromImage(b))
        using (ImageAttributes ia = new ImageAttributes())
        {
            float l = 0.33f;
            ColorMatrix cm = new ColorMatrix(new float[][] {
                new float[] { 0.30f * l, 0.30f * l, 0.30f * l, 0, 0 },
                new float[] { 0.59f * l, 0.59f * l, 0.59f * l, 0, 0 },
                new float[] { 0.11f * l, 0.11f * l, 0.11f * l, 0, 0 },
                new float[] { 0, 0, 0, 1, 0 },
                new float[] { 0, 0, 0, 0, 1 } });
            ia.SetColorMatrix(cm);
            g.DrawImage(im, new Rectangle(0, 0, im.Width, im.Height), 0, 0, im.Width, im.Height, GraphicsUnit.Pixel, ia);
        }
        return b;
    }

    static void Cubrir(Graphics g, Image im, RectangleF r, ImageAttributes ia)
    {
        float s = Math.Max(r.Width / im.Width, r.Height / im.Height);
        float w = im.Width * s, h = im.Height * s;
        float sw = r.Width / s, sh = r.Height / s;                  // el pedazo de la imagen que se ve (centrado)
        float sx = (im.Width - sw) / 2, sy = (im.Height - sh) / 2;
        Rectangle dst = Rectangle.Round(r);
        if (ia == null) g.DrawImage(im, dst, sx, sy, sw, sh, GraphicsUnit.Pixel);
        else g.DrawImage(im, dst, sx, sy, sw, sh, GraphicsUnit.Pixel, ia);
    }

    // texto con letras separadas (el «tracking» de los titulos de cine), centrado en cx
    public static void Espaciado(Graphics g, string t, Font f, Brush b, float cx, float y, float sep)
    {
        StringFormat sf = StringFormat.GenericTypographic;
        float[] w = new float[t.Length];
        float total = 0, hueco = g.MeasureString("n", f, PointF.Empty, sf).Width * 0.6f;
        for (int i = 0; i < t.Length; i++)
        {
            w[i] = t[i] == ' ' ? hueco : g.MeasureString(t[i].ToString(), f, PointF.Empty, sf).Width;
            total += w[i] + (i < t.Length - 1 ? sep : 0);
        }
        float x = cx - total / 2;
        for (int i = 0; i < t.Length; i++) { if (t[i] != ' ') g.DrawString(t[i].ToString(), f, b, x, y, sf); x += w[i] + sep; }
    }

    // ---- lo quieto: una vez por tamaño
    void PintarFijo()
    {
        fijo = new Bitmap(Math.Max(1, Width), Math.Max(1, Height));
        using (Graphics g = Graphics.FromImage(fijo))
        {
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.InterpolationMode = InterpolationMode.HighQualityBicubic;
            g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
            float W = Width, H = Height, barraAlta = E(70);
            g.Clear(Color.Black);
            RectangleF cine = new RectangleF(0, barraAlta, W, H - 2 * barraAlta);
            if (Fondo != null) Cubrir(g, Fondo, cine, null);
            using (SolidBrush velo = new SolidBrush(Color.FromArgb(120, 0, 0, 0))) g.FillRectangle(velo, cine);
            using (LinearGradientBrush pie = new LinearGradientBrush(new RectangleF(0, cine.Y + cine.Height * 0.35f - 1, W, cine.Height * 0.65f + 2),
                   Color.FromArgb(0, 0, 0, 0), Color.FromArgb(235, 0, 0, 0), 90f))
                g.FillRectangle(pie, 0, cine.Y + cine.Height * 0.35f, W, cine.Height * 0.65f);
            g.FillRectangle(Brushes.Black, 0, 0, W, barraAlta);
            g.FillRectangle(Brushes.Black, 0, H - barraAlta, W, barraAlta);

            if (Logo != null) g.DrawImage(Logo, E(26), E(20), E(30), E(30));
            using (Font f = Tema.F("Segoe UI", 9.5f, FontStyle.Bold))
            using (SolidBrush b = new SolidBrush(Color.FromArgb(200, 210, 215)))
                g.DrawString((Desinstalar ? "Desinstalar " : "Instalar ") + Instalador.NOMBRE, f, b, E(64), E(26));
            using (Font f1 = Tema.F("Segoe UI", 8.5f, FontStyle.Bold))
            using (SolidBrush oro = new SolidBrush(Color.FromArgb(226, 176, 79)))
            {
                if (Marca != null)
                {
                    // (1.9.42, la persona: «reemplaza el texto Cinema Productions por esto [su logo]») el logo y «PRESENTA»
                    float alto = E(17), ancho = alto * Marca.Width / Marca.Height;
                    StringFormat sf = StringFormat.GenericTypographic;
                    float wp = 0;
                    foreach (char c in "PRESENTA") wp += g.MeasureString(c.ToString(), f1, PointF.Empty, sf).Width + E(6);
                    float x0 = W / 2f - (ancho + E(14) + wp) / 2f;
                    g.DrawImage(Marca, new RectangleF(x0, E(113), ancho, alto));
                    Espaciado(g, "PRESENTA", f1, oro, x0 + ancho + E(14) + wp / 2f, E(116), E(6));
                }
                else
                    Espaciado(g, "CINEMA PRODUCTIONS PRESENTA", f1, oro, W / 2, E(116), E(6));
            }
            using (Font f2 = Tema.F("Segoe UI Light", 30f))
            using (SolidBrush bl = new SolidBrush(Color.White))
                Espaciado(g, Desinstalar ? "DESINSTALAR" : "TRÁILER AUTOMÁTICO", f2, bl, W / 2, E(138), E(8));
            using (Font f3 = Tema.F("Segoe UI", 9f))
            using (SolidBrush gr = new SolidBrush(Color.FromArgb(175, 190, 195)))
                Espaciado(g, Desinstalar ? "TRÁILER AUTOMÁTICO" : "VERSIÓN " + Version, f3, gr, W / 2, E(206), E(3));

            RectangleF tira = ZonaTira();
            using (GraphicsPath p = Dibujo.Redondeado(tira, E(8)))
            using (SolidBrush b = new SolidBrush(Color.FromArgb(20, 20, 20))) g.FillPath(b, p);
            using (SolidBrush hoyo = new SolidBrush(Color.FromArgb(4, 4, 4)))
                for (float x = tira.X + E(14); x < tira.Right - E(14); x += E(21))
                {
                    using (GraphicsPath h1 = Dibujo.Redondeado(new RectangleF(x, tira.Y + E(7), E(10), E(7)), E(2))) g.FillPath(hoyo, h1);
                    using (GraphicsPath h2 = Dibujo.Redondeado(new RectangleF(x, tira.Bottom - E(14), E(10), E(7)), E(2))) g.FillPath(hoyo, h2);
                }
            using (Font f = Tema.F("Segoe UI", 8.5f))
            using (SolidBrush b = new SolidBrush(Color.FromArgb(140, 155, 160)))
            {
                StringFormat sf = new StringFormat(); sf.Alignment = StringAlignment.Center; sf.LineAlignment = StringAlignment.Center;
                g.DrawString(Nota, f, b, new RectangleF(E(170), H - barraAlta, W - E(170) - E(280), barraAlta), sf);
            }
        }
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        if (fijo == null || fijo.Width != Width || fijo.Height != Height) { if (fijo != null) fijo.Dispose(); PintarFijo(); }
        Graphics g = e.Graphics;
        g.DrawImage(fijo, e.ClipRectangle, e.ClipRectangle, GraphicsUnit.Pixel);     // solo el pedazo que se repinta
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.InterpolationMode = InterpolationMode.HighQualityBilinear;
        g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
        float W = Width;
        double t = Ahora();

        // los fotogramas: se llenan de color con el avance (fundido de medio segundo); el que sigue late en blanco
        RectangleF tira = ZonaTira();
        if (e.ClipRectangle.IntersectsWith(Rectangle.Ceiling(tira)))
        {
            int n = Math.Max(1, Cuadros.Length);
            if (grises == null && Cuadros.Length > 0) { grises = new Image[Cuadros.Length]; for (int i = 0; i < Cuadros.Length; i++) grises[i] = Gris(Cuadros[i]); }
            bool listo = TextoFinal != null && TextoError == null;
            int llenos = listo ? n : (int)Math.Floor(mostrado * n + 1e-6);
            float hueco = E(8), cw = (tira.Width - E(36) - hueco * (n - 1)) / n, ch = E(78);
            for (int i = 0; i < Cuadros.Length; i++)
            {
                RectangleF r = new RectangleF(tira.X + E(18) + i * (cw + hueco), tira.Y + (tira.Height - ch) / 2, cw, ch);
                if (i < llenos && llenoDesde[i] < 0) llenoDesde[i] = t;
                if (i >= llenos) llenoDesde[i] = -1;
                double a = llenoDesde[i] < 0 ? 0 : Math.Min(1, (t - llenoDesde[i]) / 0.5);
                a = a * a * (3 - 2 * a);
                using (GraphicsPath p = Dibujo.Redondeado(r, E(5)))
                {
                    Region antes = g.Clip;
                    g.SetClip(p, CombineMode.Intersect);
                    Cubrir(g, grises[i], r, null);
                    if (a > 0)
                    {
                        if (a >= 1) Cubrir(g, Cuadros[i], r, null);
                        else using (ImageAttributes ia = new ImageAttributes())
                        {
                            ColorMatrix cm = new ColorMatrix(); cm.Matrix33 = (float)a; ia.SetColorMatrix(cm);
                            Cubrir(g, Cuadros[i], r, ia);
                        }
                    }
                    g.Clip = antes;
                    if (i == llenos && !listo && TextoError == null)
                    {
                        int al = (int)(120 + 120 * (0.5 + 0.5 * Math.Sin(t * 3.2)));
                        using (Pen pen = new Pen(Color.FromArgb(al, 255, 255, 255), E(1.6f))) g.DrawPath(pen, p);
                    }
                }
            }
        }

        if (Eligiendo) { PintarEleccion(g); return; }

        // el paso que corre, el porcentaje (parejo) y la linea fina de avance
        RectangleF zona = ZonaAvance();
        if (e.ClipRectangle.IntersectsWith(Rectangle.Ceiling(zona)))
        {
            string texto;
            Color colTexto = Color.White;
            if (TextoError != null) { texto = "No se pudo terminar: mira «Ver detalles» y pulsa REINTENTAR"; colTexto = Tema.Error; }
            else if (TextoFinal != null) texto = TextoFinal;
            else if (Pasos != null && PasoActual < Pasos.Count)
                texto = Pasos[PasoActual].Accion.TrimEnd('.', '…') + "  ·  escena " + (PasoActual + 1) + " de " + Pasos.Count;
            else texto = "Preparando…";
            float yTexto = E(410);
            using (Font f = Tema.F("Segoe UI", 11.5f, TextoFinal != null ? FontStyle.Bold : FontStyle.Regular))
            using (SolidBrush b = new SolidBrush(colTexto))
                g.DrawString(texto, f, b, E(40), yTexto);
            if (TextoError == null)
                using (Font f = Tema.F("Segoe UI Light", 15f))
                using (SolidBrush b = new SolidBrush(Color.White))
                {
                    string pc = ((int)Math.Round(mostrado * 100)) + " %";
                    SizeF sz = g.MeasureString(pc, f);
                    g.DrawString(pc, f, b, W - E(40) - sz.Width, yTexto - E(4));
                }
            RectangleF linea = new RectangleF(E(40), E(446), W - E(80), E(3));
            using (SolidBrush b = new SolidBrush(Color.FromArgb(40, 255, 255, 255))) g.FillRectangle(b, linea);
            using (SolidBrush b = new SolidBrush(TextoError != null ? Tema.Error : Color.FromArgb(235, 255, 255, 255)))
                g.FillRectangle(b, linea.X, linea.Y, linea.Width * (float)mostrado, linea.Height);
        }
    }

    protected override void Dispose(bool disposing) { if (disposing) { reloj.Dispose(); if (fijo != null) fijo.Dispose(); } base.Dispose(disposing); }
}

/// (1.9.29, la persona: «en vez de verde, blanco; todo más elegante») El boton del instalador: pastilla de contorno blanco fino y
/// texto espaciado; al pasar, un velo blanco; «Lleno» (ya instalado) = blanca llena con el texto negro.
class BotonFino : Control
{
    bool hover, abajo;
    bool lleno;
    public float Esc = 1f;
    public bool Lleno { get { return lleno; } set { lleno = value; Invalidate(); } }
    public BotonFino()
    {
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint |
                 ControlStyles.ResizeRedraw, true);
        BackColor = Color.Black;
        Cursor = Cursors.Hand;
        Font = Tema.F("Segoe UI", 9.5f, FontStyle.Bold);
    }
    protected override void OnMouseEnter(EventArgs e) { hover = true; Invalidate(); base.OnMouseEnter(e); }
    protected override void OnMouseLeave(EventArgs e) { hover = abajo = false; Invalidate(); base.OnMouseLeave(e); }
    protected override void OnMouseDown(MouseEventArgs e) { abajo = true; Invalidate(); base.OnMouseDown(e); }
    protected override void OnMouseUp(MouseEventArgs e) { abajo = false; Invalidate(); base.OnMouseUp(e); }
    protected override void OnEnabledChanged(EventArgs e) { Cursor = Enabled ? Cursors.Hand : Cursors.Default; Invalidate(); base.OnEnabledChanged(e); }
    protected override void OnTextChanged(EventArgs e) { Invalidate(); base.OnTextChanged(e); }
    protected override void OnPaint(PaintEventArgs e)
    {
        Graphics g = e.Graphics;
        g.Clear(BackColor);
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
        float m = abajo ? 2.5f : 1f;
        RectangleF r = new RectangleF(m, m, Width - 2 * m - 1, Height - 2 * m - 1);
        bool activo = Enabled;
        using (GraphicsPath p = Dibujo.Redondeado(r, r.Height / 2))
        {
            int fondo = lleno ? (hover ? 255 : 238) : (activo && hover ? 40 : 8);
            using (SolidBrush b = new SolidBrush(Color.FromArgb(fondo, 255, 255, 255))) g.FillPath(b, p);
            if (!lleno) using (Pen pen = new Pen(Color.FromArgb(activo ? 215 : 150, 255, 255, 255), 1f)) g.DrawPath(pen, p);
        }
        Color c = lleno ? Color.FromArgb(10, 10, 10) : Color.FromArgb(activo ? 255 : 210, 255, 255, 255);
        using (SolidBrush b = new SolidBrush(c))
            Pelicula.Espaciado(g, Text, Font, b, Width / 2f, (Height - Font.GetHeight(g)) / 2f + 1, 2.2f * Esc);
    }
}

/// La lista de PASOS: un circulo por paso (· pendiente, arco que gira = en curso, ✓ hecho con un saltito, ! aviso, ✗ error, – omitido)
/// y el nombre, a color. El paso en curso late y su circulo gira (reloj de 40 ms solo mientras hay uno en curso).
class ListaPasos : Control
{
    public List<Paso> Pasos;
    public float Esc = 1f;
    readonly System.Windows.Forms.Timer reloj;
    float fase;
    readonly Dictionary<Paso, float> popup = new Dictionary<Paso, float>();
    readonly Dictionary<Paso, EstadoPaso> vistos = new Dictionary<Paso, EstadoPaso>();
    public ListaPasos()
    {
        SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.ResizeRedraw, true);
        BackColor = Tema.Fondo;
        reloj = new System.Windows.Forms.Timer();
        reloj.Interval = 33;
        reloj.Tick += delegate
        {
            fase += 0.045f;
            bool hay = false;
            if (Pasos != null)
                foreach (Paso p in Pasos)
                {
                    if (p.Estado == EstadoPaso.EnCurso) hay = true;
                    EstadoPaso antes;
                    if (!vistos.TryGetValue(p, out antes)) antes = EstadoPaso.Pendiente;
                    if (antes != p.Estado) { vistos[p] = p.Estado; if (p.Estado == EstadoPaso.Hecho) popup[p] = 0f; }
                }
            List<Paso> fin = new List<Paso>();
            foreach (Paso p in new List<Paso>(popup.Keys)) { popup[p] += 0.06f; hay = true; if (popup[p] >= 1f) fin.Add(p); }
            foreach (Paso p in fin) popup.Remove(p);
            if (hay) Invalidate();
        };
        reloj.Start();
    }
    protected override void OnPaint(PaintEventArgs e)
    {
        Graphics g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.ClearTypeGridFit;
        using (Font fp = Tema.F("Segoe UI", 9f, FontStyle.Bold))
            TextRenderer.DrawText(g, "PASOS", fp, new Point((int)(4 * Esc), 0), Tema.Suave, TextFormatFlags.NoPadding);
        if (Pasos == null) return;
        using (Font f = Tema.F("Segoe UI", 10.5f))
        using (Font fb = Tema.F("Segoe UI", 10.5f, FontStyle.Bold))
        {
            int y = (int)(26 * Esc), alto = (int)(32 * Esc);
            foreach (Paso p in Pasos)
            {
                Color c;
                switch (p.Estado)
                {
                    case EstadoPaso.EnCurso: c = Tema.EnCurso; break;
                    case EstadoPaso.Hecho: c = Tema.Ok; break;
                    case EstadoPaso.Aviso: c = Tema.Aviso; break;
                    case EstadoPaso.Error: c = Tema.Error; break;
                    default: c = Tema.Pendiente; break;
                }
                float cx = 13 * Esc, cy = y + alto / 2f, rad = 8.5f * Esc;
                float pop = 0f;
                if (popup.ContainsKey(p)) pop = (float)Math.Sin(popup[p] * Math.PI) * 0.35f;
                rad *= 1f + pop;
                if (p.Estado == EstadoPaso.EnCurso)
                {
                    float late = 0.5f + 0.5f * (float)Math.Sin(fase * 2.2f);
                    using (SolidBrush b = new SolidBrush(Color.FromArgb((int)(30 + 40 * late), c))) g.FillEllipse(b, cx - rad * 1.7f, cy - rad * 1.7f, rad * 3.4f, rad * 3.4f);
                    using (Pen pp = new Pen(Color.FromArgb(70, c), 2f * Esc)) g.DrawEllipse(pp, cx - rad, cy - rad, rad * 2, rad * 2);
                    using (Pen pa = new Pen(c, 2.6f * Esc)) { pa.StartCap = LineCap.Round; pa.EndCap = LineCap.Round; g.DrawArc(pa, cx - rad, cy - rad, rad * 2, rad * 2, fase * 360f / 1.2f, 110f); }
                }
                else if (p.Estado == EstadoPaso.Hecho)
                {
                    using (SolidBrush b = new SolidBrush(c)) g.FillEllipse(b, cx - rad, cy - rad, rad * 2, rad * 2);
                    using (Pen pc = new Pen(Color.FromArgb(6, 22, 14), 2.2f * Esc))
                    {
                        pc.StartCap = LineCap.Round; pc.EndCap = LineCap.Round; pc.LineJoin = LineJoin.Round;
                        g.DrawLines(pc, new PointF[] { new PointF(cx - rad * 0.45f, cy + rad * 0.02f), new PointF(cx - rad * 0.1f, cy + rad * 0.38f), new PointF(cx + rad * 0.5f, cy - rad * 0.34f) });
                    }
                }
                else if (p.Estado == EstadoPaso.Aviso || p.Estado == EstadoPaso.Error)
                {
                    using (SolidBrush b = new SolidBrush(c)) g.FillEllipse(b, cx - rad, cy - rad, rad * 2, rad * 2);
                    TextRenderer.DrawText(g, p.Estado == EstadoPaso.Aviso ? "!" : "✗", fb, new Rectangle((int)(cx - rad), (int)(cy - rad), (int)(rad * 2), (int)(rad * 2)),
                                          Color.FromArgb(10, 14, 20), TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPadding | TextFormatFlags.NoPrefix);
                }
                else
                {
                    using (Pen pp = new Pen(Color.FromArgb(120, c), 1.6f * Esc)) g.DrawEllipse(pp, cx - rad, cy - rad, rad * 2, rad * 2);
                    if (p.Estado == EstadoPaso.Omitido) using (Pen pp = new Pen(c, 1.6f * Esc)) g.DrawLine(pp, cx - rad * 0.4f, cy, cx + rad * 0.4f, cy);
                }
                string t = p.Titulo;
                if (p.Estado == EstadoPaso.EnCurso && p.Progreso >= 0 && p.Progreso < 100) t += "   " + p.Progreso + " %";
                TextRenderer.DrawText(g, t, p.Estado == EstadoPaso.EnCurso ? fb : f, new Rectangle((int)(34 * Esc), y, Width - (int)(34 * Esc), alto), p.Estado == EstadoPaso.EnCurso ? Color.White : c,
                                      TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
                y += alto;
            }
        }
    }
    protected override void Dispose(bool d) { if (d && reloj != null) { reloj.Stop(); reloj.Dispose(); } base.Dispose(d); }
}
