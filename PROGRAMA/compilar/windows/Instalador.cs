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
// "--tarea <nombre> <estado.txt>": también las IA (25-dic, la persona: «que el instalador traiga todas»; compilar/CONTRATO_IAS.md). Al terminar abre el programa y se cierra (como CineCaptions). Opciones: /silencioso
// /desinstalar  /casa=<carpeta>  /dir=<carpeta del programa>  /actualizar  /sinescritorio  /noabrir  ·  para mirarlo sin
// instalar: /vista [/elegir] [/captura=<png> /en=<segundos>] [/pantalla=1366x768@125] [/raton=x,y] [/detalles] [/escena=mudanza@0.4 | ias@0.4]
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
    void Queda(string texto);                       // y en pequeño, lo que falta
    void Parte(int i, double parte);                // cuánto va ese paso, fino (0 a 1)
    void IA(int va, int de, string nombre, string para);      // la que se está poniendo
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
    static volatile bool dejarlo = false;                                             // «Más tarde» o la X: vale también para la tarea que aún no ha empezado
    static int salida = 0;                                                            // con qué código salió la última tarea
    public static string AMedias = null;                                              // la carpeta a la que se estaba pasando todo cuando se cerró: se propone esa y sigue
    public static string CarpetaIAs = null;                                           // dónde dijo la persona que están las piezas de las IA
    // {código, número, dato} si las IA no se terminaron de poner (CONTRATO_IAS.md); «bajar» es nuestro: no están junto al instalador y hay que preguntar
    public static string[] FalloIA = null;
    public static bool DeInternetSi = false;                                          // la persona dijo «Traer de internet»
    static bool deInternet = false;
    public static string Velocidad = "";                                              // «24 MB/s» cuando las IA vienen de internet
    static long iasAntes = 0;                                                         // lo que ya ocupan las que tiene
    // (1.9.29) /vista: la ventana con un avance simulado, SIN instalar nada (para probar el diseño);
    // /captura=<png> /en=<segundos>: guarda la ventana en esa imagen a los N segundos y se cierra
    public static bool Vista = false;
    public static string Captura = null;
    public static double CapturaEn = 3;
    public static string Pantalla = null;                        // /pantalla=1366x768@125, con /vista: como se vería en esa (tamaño y escala de Windows)
    public static string Raton = null;                           // /raton=x,y, con /vista: como si el ratón estuviera ahí (otra pantalla)
    public static string Escena = null;                          // /escena=mudanza@0.4 o /escena=ias@0.4, con /vista: empieza ahí
    public static bool Detalles = false;                         // /detalles, con /vista: con «Ver detalles» ya abierto
    /// <summary>Una captura de las pruebas (probar_instalador.py): la ventana se hace entera, pero ni se ve ni quita el teclado a nadie.</summary>
    public static bool Callado { get { return PRUEBA && Vista && Captura != null || Sola; } }
    /// <summary>Otra de las pruebas: la ventana de verdad, sin verse, pulsa ella sola lo que pulsaría la persona y se cierra al terminar.</summary>
    public static bool Sola { get { return PRUEBA && Environment.GetEnvironmentVariable("TRAILER_INSTALADOR_SOLA") == "1"; } }
    /// <summary>TRAILER_INSTALADOR_FOTOS=<carpeta>, con Sola: no pulsa ni se cierra sola; se le pide con mensajes (0x8001 pulsar · 0x8002 foto, <carpeta>\<n>.png · 0x8003 «Más tarde»).</summary>
    public static string Fotos { get { return Sola ? Environment.GetEnvironmentVariable("TRAILER_INSTALADOR_FOTOS") : null; } }
    public static string Resultado = null;                       // por qué no se pudo, o null

    [STAThread]
    static int Main(string[] args)
    {
        bool silencioso = false, desinstalar = false, dicha = false;                 // dicha: la carpeta viene en las opciones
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
            else if (x.StartsWith("/escena=")) Escena = x.Substring(8);
            else if (x == "/detalles") Detalles = true;
            else if (x.StartsWith("/dir=")) { Destino = a.Substring(5).Trim('"').TrimEnd('\\'); Casa = CasaDe(Destino); EnSuSitio = dicha = true; }
            else if (x.StartsWith("/casa=")) { PonerCasa(CarpetaPara(a.Substring(6).Trim('"'))); dicha = true; }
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
        if (Elegir && !dicha && !Vista) { AMedias = QuedoAMedias(); if (AMedias != null) PonerCasa(AMedias); }
        // (27-dic, la persona: «que de verdad instale solo en una carpeta») uno de los de antes, repartido por la carpeta del usuario: se propone juntarlo todo en
        // <su disco>\TrailerAutomatico (en el mismo disco solo cambia de sitio: ni se copia ni pide espacio); «donde estaba» sigue a un toque
        if (Elegir && Antes == null && Casa == null) PonerCasa(Sugerida());
        if (Elegir && Casa == null && Junta() != null) PonerCasa(CarpetaPara(Junta()));
        if (!Vista)
            Anotar("=== " + (desinstalar ? "Desinstalar" : "Instalar") + " " + VERSION + (silencioso ? " en silencio" : " con ventana") + " en " + Destino);
        // (24-dic) uno a la vez: dos instaladores abiertos se pisaban los archivos y la carpeta se quedaba sin programa
        bool solo = true;
        Mutex turno = Vista ? null : new Mutex(true, "Local\\TrailerAutomatico.Instalador", out solo);
        if (!solo)
        {
            seSabeDonde = Casa == null || MismaRuta(Casa, CasaAntes);      // (que quede escrito, si la carpeta es la de siempre: en silencio no se entera nadie)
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
        return Sola && Resultado != null ? 1 : 0;
    }

    /// <summary>La persona cierra la ventana a mitad: a la tarea que corre se le pide parar, y para en un punto bueno (lo ya copiado
    /// queda y la próxima vez sigue). false = no había ninguna.</summary>
    public static bool PararTarea()
    {
        Process p = enMarcha;
        dejarlo = true;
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
        if (Vista)                                               // (la película entera, sin mirar el equipo)
        {
            List<Paso> w = new List<Paso> {
                new Paso("Cerrar la versión anterior", "Preparando...", 0.3), new Paso("Copiar el programa", "Copiando...", 6.0),
                new Paso("Pasar lo que ya tenías", "Pasando lo tuyo...", 12.0), new Paso("Accesos directos", "Accesos directos...", 0.4),
                new Paso("Fuentes, color y carpetas", "Fuentes y color...", 1.2), new Paso("Poner las IA", "Preparando...", 11.0) };
            w[2].Escena = 1;
            w[5].Escena = 2;
            return w;
        }
        List<Paso> l = new List<Paso> {
            new Paso("Cerrar la versión anterior", "Preparando...", 0.3),
            new Paso("Copiar el programa", "Copiando...", 6.0) };
        if (Casa != null) l.Add(new Paso("Pasar lo que ya tenías", "Pasando lo tuyo...", HayQuePasar() ? Math.Max(2.0, Math.Min(40.0, DatosAntes / (double)GB * 0.4)) : 0.3));
        if (Casa != null && HayQuePasar() && DiscoDeAntes() != DiscoDe(Casa)) l[2].Escena = 1;
        l.Add(new Paso("Accesos directos", "Accesos directos...", 0.4));
        l.Add(new Paso("Fuentes, color y carpetas", "Fuentes y color...", 1.2));
        if (ConIAs)
        {
            double gb = Math.Max(IAsPorPoner(Casa), GB) / (double)GB;
            Paso ia = new Paso("Poner las IA", "Preparando...", ResumenIAs() == null ? 20.0 : Math.Max(1.0, Math.Min(30.0, gb * 0.4)));
            ia.Escena = 2;
            l.Add(ia);
        }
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

    /// <summary>Dónde se propone juntar uno de los de antes: su mismo disco. En las pruebas, solo donde se diga: la raíz de verdad ni se toca.</summary>
    static string Junta() { return PRUEBA ? Environment.GetEnvironmentVariable("TRAILER_INSTALADOR_JUNTA") : Path.GetPathRoot(DatosViejos() ?? Antes); }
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

    /// <summary>La letra del disco de una carpeta: «D:».</summary>
    public static string DiscoDe(string ruta) { try { return Path.GetPathRoot(Path.GetFullPath(ruta)).TrimEnd('\\').ToUpperInvariant(); } catch { return ""; } }
    public static string DiscoDeAntes() { return DiscoDe(CasaAntes ?? DatosViejos() ?? Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData)); }

    /// <summary>La carpeta que se quedó a medias la última vez (la apunta la mudanza donde está lo de antes: mudanza.CORTADA), o null. Cerrar dice
    /// «la próxima vez sigue donde iba»: para que sea verdad, se propone esa.</summary>
    static string QuedoAMedias()
    {
        try
        {
            string yo = PRUEBA ? Environment.GetEnvironmentVariable("USERPROFILE") : Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            string[] sitios = CasaAntes != null ? new string[] { Path.Combine(CasaAntes, "Datos"), CasaAntes } : new string[] { DatosViejos(), Path.Combine(yo ?? "", ".trailer_automatico") };
            foreach (string d in sitios)                         // (se apunta en dos: si la persona borra uno, queda el otro)
            {
                string f = d == null ? null : Path.Combine(d, "mudanza_cortada.txt");
                if (f == null || !File.Exists(f)) continue;
                string[] l = File.ReadAllLines(f, Encoding.UTF8);
                for (int i = l.Length - 1; i >= 0; i--)          // a medias, o entera pero sin llegar a registrarse (se fue la luz en ese momento)
                    if (l[i].Trim() != "" && (Directory.Exists(Path.Combine(l[i].Trim(), ".mudanza")) || File.Exists(Path.Combine(l[i].Trim(), MARCA_CASA)))) return l[i].Trim();
            }
        }
        catch { }
        return null;
    }

    /// <summary>«Dejarlo donde estaba»: se actualiza en su carpeta de siempre y no se pasa nada.</summary>
    public static void DondeEstaba() { Destino = Antes; Casa = CasaAntes; }

    // ------------------------------------------------------------------ las IA (compilar/CONTRATO_IAS.md)
    /// <summary>(27-dic, la persona: «que el instalador de verdad descargue las IA locales») Sin su carpeta al lado, el instalador las baja de su página oficial
    /// (nucleo/ia_origen.py). Cada una: «id|carpeta|lo que se baja|lo que ocupa|en qué equipos»; lo escribe compilar/ia/origenes.py, no se toca a mano.</summary>
    static readonly string IAS_DE_INTERNET = "motor_cuda|motor|2275648184|4046190902|w4,w6,w10,w12;motor_cpu|motor|330969626|1165912302|w0;motor_voz|motor_voz|76911558|240236895|w0,w4,w6,w10,w12;llama_cpp|llama_cpp/b13435|656421109|1312842218|w6,w10,w12;gemma_12b_qat|gguf/gemma_12b_qat|7145181440|7145181440|w12;siglip_grande|modelos/siglip_grande|4582799248|4582799248|w10,w12;siglip_gigante|modelos/siglip_gigante|7526433818|7526433818|w16;clip_bigg|modelos/clip_bigg|10162056792|10162056792|w16;siglip|modelos/siglip|1539456768|1539456768|w0,w4,w6,w10,w12;clip|modelos/clip|1714264421|1714264421|w0,w4,w6,w10,w12;videoprism_lvt|modelos/videoprism_lvt|2323099394|2323099394|w12;xclip_grande|modelos/xclip_grande|2306633278|2306633278|w10,w12;florence_grande|modelos/florence_grande|1558929750|1558929750|w12;florence|modelos/florence|468567567|468567567|w0,w4,w6,w10,w12;da3_mono_large|modelos/da3_mono_large|1337427536|1339364441|w0,w4,w6,w10,w12;dfine_x|modelos/dfine_x|251629665|251629665|w6,w10,w12;vitpose_large|modelos/vitpose_large|1737719833|1737719833|w6,w10,w12;sam21_tiny|modelos/sam21_tiny|311947528|311947528|w6,w10,w12;sam21_grande|modelos/sam21_grande|897924583|897924583|w10,w12;lr_asd|modelos/lr_asd|3530265|3530265|w0,w4,w6,w10,w12;cohere_transcribe_2|modelos/cohere_transcribe_2|4314422299|4314422299|w10,w12;whisper_grande|modelos/whisper_grande|3090837754|3090837754|w10,w12;whisper|modelos/whisper|1621667428|1621667428|w0,w4,w6,w10,w12;nemotron3_diarization|modelos/nemotron3_diarization|702716989|702716989|w0,w4,w6,w10,w12;wavlm|modelos/wavlm|404609959|404609959|w0,w4,w6,w10,w12;voz_isolator_v15|modelos/voz_isolator_v15|523752190|523752190|w6,w10,w12;voz_reuse|modelos/voz_reuse|38608922|38608922|w6,w10,w12;melbandroformer|modelos/melbandroformer|913106920|913106920|w10,w12;oido_ast|earshot/hf/models--MIT--ast-finetuned-audioset-10-10-0.4593|346433173|346433173|w0,w4,w6,w10,w12;oido_clap|earshot/hf/models--laion--larger_clap_general|779697144|779697144|w10,w12;d3_flash|gguf/d3_flash|7227254688|7227254688|w12;d3_mini|gguf/d3_mini|4074418304|4074418304|w6,w10;qwen3_17b|modelos/qwen3_17b|3457092951|3457092951|w6,w10";
    public static bool IAsDeInternet = false;                                         // no hay carpeta IA: salen de internet, durante la instalación
    /// <summary>¿Van las IA? Con su carpeta al lado o, si no, de internet.</summary>
    public static bool ConIAs { get { return (!PRUEBA || Environment.GetEnvironmentVariable("TRAILER_INSTALADOR_IAS") == "1") && ResumenIAs() != null; } }

    /// <summary>(25-dic) No todas van en todos: las que este equipo puede mover. Tiene que dar SIEMPRE lo mismo que paquete_ia.nivel(), que es quien las pone (si no,
    /// a un equipo modesto se le decía «no cabe» sin ser verdad): lo compara probar_instalador.py, sección Y.</summary>
    public static string NivelDe(double video, double ram)
    {
        if (video < 6 - 0.3) return video < 2.5 ? "w0" : "w4";   // sin NVIDIA (o de las que PyTorch ya no conoce) · de menos de 6 GB (una de 6 dice un poco menos)
        if (video < 10 || (ram > 0 && ram < 24)) return "w6";
        return video >= 12 ? "w12" : "w10";
    }

    static string NivelIAs()
    {
        string n = Environment.GetEnvironmentVariable("TRAILER_IA_NIVEL");
        return string.IsNullOrEmpty(n) ? NivelDe(CudaVieja() ? 0 : VideoNvidia(), Ram()) : n;
    }

    [DllImport("nvml.dll")] static extern int nvmlInit_v2();
    [DllImport("nvml.dll")] static extern int nvmlShutdown();
    [DllImport("nvml.dll")] static extern int nvmlDeviceGetCount_v2(out uint n);
    [DllImport("nvml.dll")] static extern int nvmlDeviceGetHandleByIndex_v2(uint i, out IntPtr d);
    [DllImport("nvml.dll")] static extern int nvmlDeviceGetCudaComputeCompatibility(IntPtr d, out int mayor, out int menor);

    /// <summary>(25-dic) ¿Sus NVIDIA son todas de antes de la serie 16/20? PyTorch y llama.cpp ya no las conocen: como rendimiento.cuda_vieja. Si NVML (la trae el
    /// controlador) no está o no contesta, no.</summary>
    static bool CudaVieja()
    {
        try
        {
            if (nvmlInit_v2() != 0) return false;
            try
            {
                uint n; double g = 0;
                if (nvmlDeviceGetCount_v2(out n) != 0) return false;
                for (uint i = 0; i < n; i++)
                {
                    IntPtr d; int a, b;
                    if (nvmlDeviceGetHandleByIndex_v2(i, out d) == 0 && nvmlDeviceGetCudaComputeCompatibility(d, out a, out b) == 0) g = Math.Max(g, a + b / 10.0);
                }
                return g > 0 && g < 7.45;
            }
            finally { nvmlShutdown(); }
        }
        catch (Exception) { return false; }
    }

    /// <summary>La memoria de la mayor tarjeta NVIDIA, en GB con un decimal; 0 = no hay. Como equipo._gpus y rendimiento.vram_gb: el mismo registro de Windows.</summary>
    const double GIB = 1073741824.0;                             // (así miden la memoria Python y Windows; GB, los discos)
    static double VideoNvidia()
    {
        double mayor = 0;
        string fingida = Environment.GetEnvironmentVariable("TRAILER_VRAM_GB");
        if (!string.IsNullOrEmpty(fingida) && double.TryParse(fingida, System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out mayor)) return mayor;
        mayor = 0;
        try
        {
            using (RegistryKey k = Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"))
                foreach (string n in k.GetSubKeyNames())
                    try
                    {
                        uint cual;
                        if (!uint.TryParse(n, out cual)) continue;
                        using (RegistryKey t = k.OpenSubKey(n))
                        {
                            if ((t.GetValue("DriverDesc") as string ?? "").IndexOf("nvidia", StringComparison.OrdinalIgnoreCase) < 0) continue;
                            object m = t.GetValue("HardwareInformation.qwMemorySize");
                            byte[] y = m == null ? t.GetValue("HardwareInformation.MemorySize") as byte[] : null;
                            if (m == null && y == null) m = t.GetValue("HardwareInformation.MemorySize");
                            double b = m is long ? (long)m : m is int ? (uint)(int)m : y != null && y.Length >= 4 ? BitConverter.ToUInt32(y, 0) : 0;
                            mayor = Math.Max(mayor, Math.Round(b / GIB, 1));
                        }
                    }
                    catch { }                                    // (hay claves de ahí que no se dejan leer)
        }
        catch { }
        return mayor;
    }

    [StructLayout(LayoutKind.Sequential)] struct EstadoMemoria { public uint largo, carga; public ulong total, libre, pagina, paginaLibre, virtual_, virtualLibre, extra; }
    [DllImport("kernel32.dll")] static extern bool GlobalMemoryStatusEx(ref EstadoMemoria m);

    static double Ram()
    {
        EstadoMemoria m = new EstadoMemoria();
        m.largo = (uint)Marshal.SizeOf(typeof(EstadoMemoria));
        return GlobalMemoryStatusEx(ref m) ? Math.Round(m.total / GIB, 1) : 0;
    }

    /// <summary>{cuántas IA, bytes} de IA\resumen.txt para este equipo, si las piezas están junto a este instalador; null = se traen de internet.</summary>
    static long[] resumenIAs = null;
    static bool resumenVisto = false;
    public static long[] ResumenIAs()
    {
        if (resumenVisto) return resumenIAs;
        resumenVisto = true;
        try
        {
            string yo = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location), arriba = Path.GetDirectoryName(yo);
            foreach (string d in new string[] { Path.Combine(yo, "IA"), yo, arriba == null ? null : Path.Combine(arriba, "IA") })
            {
                string f = d == null ? null : Path.Combine(d, "resumen.txt");
                if (f == null || !File.Exists(f)) continue;
                Dictionary<string, long> dice = new Dictionary<string, long>();
                foreach (string l in File.ReadAllLines(f, Encoding.UTF8))
                {
                    int i = l.IndexOf('=');
                    long cuanto;
                    if (i > 0 && long.TryParse(l.Substring(i + 1).Trim(), out cuanto)) dice[l.Substring(0, i).Trim()] = cuanto;
                }
                long n, b;
                string nivel = NivelIAs();
                if (!dice.TryGetValue("windows_" + nivel, out b)) dice.TryGetValue("windows", out b);      // (un paquete de antes de los niveles)
                if (!dice.TryGetValue("ias_" + nivel, out n)) dice.TryGetValue("ias", out n);
                if (b > 0) return resumenIAs = new long[] { n, b };
            }
            long cuantas = 0, ocupan = 0;
            foreach (string[] p in IAsDeAqui()) { cuantas++; ocupan += long.Parse(p[3]); }
            if (cuantas > 0) { IAsDeInternet = true; return resumenIAs = new long[] { cuantas, ocupan }; }
        }
        catch { }
        return null;
    }

    /// <summary>Las de internet que van en este equipo: {id, carpeta, lo que se baja, lo que ocupa, equipos}.</summary>
    static List<string[]> IAsDeAqui()
    {
        List<string[]> l = new List<string[]>();
        // (31-dic) con 15 GB de video o más, también las de w16: como paquete_ia.niveles
        string puesto = Environment.GetEnvironmentVariable("TRAILER_IA_NIVEL");
        bool muyGrande = puesto == "w16" || (string.IsNullOrEmpty(puesto) && NivelIAs() == "w12" && VideoNvidia() >= 15);
        foreach (string x in IAS_DE_INTERNET.Split(';'))
        {
            string[] p = x.Split('|');
            if (p.Length != 5) continue;
            string[] en = p[4].Split(',');
            if (Array.IndexOf(en, NivelIAs()) >= 0 || (muyGrande && (Array.IndexOf(en, "w12") >= 0 || Array.IndexOf(en, "w16") >= 0))) l.Add(p);
        }
        return l;
    }

    /// <summary>De las de internet, las que todavía no están en sus datos: {cuántas, lo que se baja, lo que ocupan}. Como ia_origen.puesta: un motor de antes no vale.</summary>
    static long[] IAsQueFaltan(string casa)
    {
        List<string> donde = new List<string>();
        foreach (string d in new string[] { casa == null ? null : Path.Combine(casa, "Datos"), CasaAntes == null ? null : Path.Combine(CasaAntes, "Datos"), DatosViejos() })
            if (d != null && Directory.Exists(Path.Combine(d, "ia"))) donde.Add(Path.Combine(d, "ia"));
        long[] r = new long[] { 0, 0, 0 };
        foreach (string[] p in IAsDeAqui())
        {
            bool esta = false;
            foreach (string d in donde)
                try
                {
                    string dice = Path.Combine(d, "origen.json");
                    if (Directory.Exists(Path.Combine(d, p[1].Replace('/', '\\'))) && (!p[0].StartsWith("motor") || File.Exists(dice) && File.ReadAllText(dice).Contains("\"" + p[0] + "\""))) esta = true;
                }
                catch { }
            if (!esta) { r[0]++; r[1] += long.Parse(p[2]); r[2] += long.Parse(p[3]); }
        }
        return r;
    }

    /// <summary>« Faltan 8 IA: siguen donde iban.», si se dejaron para después; vacío si están todas, si no se empezó, o si no se sabe (no hay carpeta IA al lado).</summary>
    static string IAsPendientes(string casa)
    {
        try
        {
            long[] r = ConIAs ? ResumenIAs() : null;
            if (r != null && IAsDeInternet) return BajaIAs(casa);
            string puestas = Path.Combine(casa, "Datos", "ia", "paquete.json");
            if (r == null || !File.Exists(puestas)) return "";
            long faltan = r[0] - System.Text.RegularExpressions.Regex.Matches(File.ReadAllText(puestas), "\"huella\"").Count;      // (una por IA: paquete_ia._apuntar)
            return faltan <= 0 ? "" : faltan == 1 ? " Falta una IA: sigue donde iba." : " Faltan " + faltan + " IA: siguen donde iban.";
        }
        catch { return ""; }
    }

    /// <summary>Lo que ocuparán las IA que falten (0 si ya están, o si no se sabe porque se traen de internet).</summary>
    static long IAsPorPoner(string casa)
    {
        long[] r = ConIAs ? ResumenIAs() : null;
        if (r == null) return 0;
        if (IAsDeInternet) { long[] f = IAsQueFaltan(casa); return f[0] == 0 ? 0 : f[2] + 3 * GB; }
        foreach (string d in new string[] { casa == null ? null : Path.Combine(casa, "Datos"), CasaAntes == null ? null : Path.Combine(CasaAntes, "Datos"), DatosViejos() })
            if (d != null && File.Exists(Path.Combine(d, "ia", "paquete.json"))) return 0;
        return Math.Max(0, r[1] - iasAntes) + 3 * GB;
    }

    /// <summary>« Baja sus 27 IA: 48 GB.», o las que falten; vacío si están todas.</summary>
    static string BajaIAs(string casa)
    {
        long[] f = IAsQueFaltan(casa);
        return f[0] == 0 ? "" : f[0] == ResumenIAs()[0] ? " Baja sus " + f[0] + " IA: " + Gigas(f[1]) + " GB." : f[0] == 1 ? " Baja la IA que falta: " + Gigas(f[1]) + " GB." : " Baja las " + f[0] + " IA que faltan: " + Gigas(f[1]) + " GB.";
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
        string datos = CasaAntes != null ? Path.Combine(CasaAntes, "Datos") : DatosViejos();
        if (datos != null) iasAntes = Ocupa(Path.Combine(datos, "ia"), false);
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
        return n + IAsPorPoner(casa);
    }

    /// <summary>Lo que ya hay ahí de una vez anterior: no hace falta otra vez ese sitio. A medias (mudanza.LLEVO), o entero (mudanza.LLEGO): se fue la luz antes de
    /// registrarla, o se vuelve a una que no se ha liberado. (Con un enlace en «Datos», lo de verdad está en otra.)</summary>
    static long YaLlego(string casa)
    {
        long n = 0;
        string datos = Path.Combine(casa, "Datos");
        try
        {
            string f = Path.Combine(casa, ".mudanza", "llevo.txt");
            if (!File.Exists(f) && Directory.Exists(datos) && (File.GetAttributes(datos) & FileAttributes.ReparsePoint) == 0) f = Path.Combine(datos, "llego.txt");
            if (File.Exists(f)) long.TryParse(File.ReadAllText(f).Trim(), out n);
        }
        catch { }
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
            long libres = Libres(casa);
            if (libres < hace)
                return "No cabe: hacen falta " + Gigas(hace) + " GB y en " + raiz.TrimEnd('\\') + " hay " + Gigas(libres) + " GB libres.";
            return null;
        }
        catch (Exception ex) { return "Esa carpeta no sirve: " + ex.Message; }
    }

    /// <summary>Los discos de esta computadora: {raíz, bytes libres}. En las pruebas, las carpetas que se digan (TRAILER_INSTALADOR_DISCOS=carpeta=libres;…):
    /// la raíz de los de verdad ni se toca.</summary>
    static List<KeyValuePair<string, long>> Discos()
    {
        List<KeyValuePair<string, long>> l = new List<KeyValuePair<string, long>>();
        string fingidos = PRUEBA ? Environment.GetEnvironmentVariable("TRAILER_INSTALADOR_DISCOS") : null;
        if (!string.IsNullOrEmpty(fingidos))
            foreach (string x in fingidos.Split(';')) l.Add(new KeyValuePair<string, long>(x.Substring(0, x.LastIndexOf('=')), long.Parse(x.Substring(x.LastIndexOf('=') + 1))));
        else
            foreach (DriveInfo d in DriveInfo.GetDrives())
                try { if (d.DriveType == DriveType.Fixed && d.IsReady) l.Add(new KeyValuePair<string, long>(d.RootDirectory.FullName, d.AvailableFreeSpace)); } catch { }
        return l;
    }

    static long Libres(string casa)
    {
        if (PRUEBA) foreach (KeyValuePair<string, long> d in Discos()) if (Dentro(casa, d.Key)) return d.Value;
        return new DriveInfo(Path.GetPathRoot(Path.GetFullPath(casa))).AvailableFreeSpace;
    }

    /// <summary>Si en esa carpeta no cabe: la misma en el disco con más sitio donde sí cabe, o null.</summary>
    public static string OtroDisco(string casa)
    {
        string mejor = null;
        long sitio = 0;
        foreach (KeyValuePair<string, long> d in Discos())
            try
            {
                if (d.Value <= sitio || Dentro(casa, d.Key)) continue;
                string c = CarpetaPara(d.Key);
                if (Problema(c) == null) { mejor = c; sitio = d.Value; }
            }
            catch { }
        return mejor;
    }

    /// <summary>Qué va a pasar con la carpeta que se ve, en una frase corta (lo del sitio lo cuenta la barra del disco).</summary>
    public static string Explicar(string casa)
    {
        bool yaEsCasa = casa != null && File.Exists(Path.Combine(casa, MARCA_CASA));       // (25-dic) el disco está, con otra letra: su trabajo es este
        if (SinDisco != null && !yaEsCasa) return "Tu trabajo está en " + SinDisco + ", que no está conectado. Conéctalo y vuelve a abrirme.";
        if (casa == null) return DatosAntes < 0 ? "Midiendo lo que ya tienes…" : "Se actualiza donde está." + (ConIAs && IAsDeInternet ? BajaIAs(null) : " Con CAMBIAR, todo junto en otra carpeta o disco.");
        if (MismaRuta(casa, CasaAntes)) return "Se actualiza aquí mismo." + IAsPendientes(casa);
        if (AMedias != null && MismaRuta(casa, AMedias)) return YaLlego(casa) > 0 ? "Sigo donde iba: ya hay " + Gigas(YaLlego(casa)) + " GB aquí." : "Sigo donde iba.";
        if (DatosAntes < 0 && Antes != null) return "Midiendo lo que ya tienes…";
        if (DatosAntes <= 0 && yaEsCasa) return "Tu trabajo ya está aquí: sigues donde lo dejaste.";
        long[] ia = ConIAs ? ResumenIAs() : null;
        string y = ia == null || IAsPorPoner(casa) == 0 ? "" : IAsDeInternet ? BajaIAs(casa) : " Con sus " + ia[0] + " IA.";      // (si no están junto al instalador, se pregunta al final)
        return (DatosAntes > 0 ? "Lo que ya tienes pasa aquí, sin perder nada." : "") + y;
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
            new Paso("Cerrar el programa", "Cerrando...", 0.5),
            new Paso("Quitar accesos y registro", "Accesos directos...", 0.5),
            new Paso("Borrar el programa", "Quitando...", 2.0) };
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
            if (YaTermino(p.Id)) continue;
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
    // (25-dic, VISTO: un proceso ya terminado que un controlador no soltaba seguía en la lista de Windows, y el instalador decía «Hay un
    // armado corriendo» hasta reiniciar el equipo) ¿Ese proceso YA terminó, aunque Windows lo siga nombrando?
    static bool YaTermino(int id)
    {
        try { using (Process p = Process.GetProcessById(id)) return p.HasExited; }
        catch (ArgumentException) { return true; }               // ya no está
        catch { return false; }                                  // está, y no deja mirarlo: cuenta como vivo
    }

    // (2-dic) ¿Hay un armado en marcha? (el proceso del armado es el mismo .exe con «--trabajo»)
    static bool ArmadoCorriendo()
    {
        if (PRUEBA) return Environment.GetEnvironmentVariable("TRAILER_INSTALADOR_ARMANDO") == "1";      // (la persona puede estar armando mientras se prueba)
        try
        {
            using (System.Management.ManagementObjectSearcher s = new System.Management.ManagementObjectSearcher(
                "SELECT ProcessId, CommandLine FROM Win32_Process WHERE Name='" + EXE + "'"))
            {
                foreach (System.Management.ManagementObject o in s.Get())
                {
                    string linea = o["CommandLine"] as string;
                    // (20-dic) «--preparacion» (trabajo_aparte.PREPARACIONES: AUTOMATICO 1-3 al abrir, el plan
                    // adelantado...) no es un armado: se corta con el programa y se rehace la próxima vez
                    if (linea != null && linea.IndexOf("--trabajo", StringComparison.OrdinalIgnoreCase) >= 0
                        && linea.IndexOf("--preparacion", StringComparison.OrdinalIgnoreCase) < 0
                        && !YaTermino(Convert.ToInt32(o["ProcessId"])))
                        return true;
                }
            }
        }
        catch { }
        return false;
    }

    const string APARTADOS = "_apartados.txt";                   // en la carpeta del programa: los «x.viejo» que seguían en uso (mudanza.limpiar_apartados)

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern Microsoft.Win32.SafeHandles.SafeFileHandle CreateFileW(string ruta, uint acceso, uint comparte, IntPtr nada, uint como, uint marcas, IntPtr plantilla);

    /// <summary>¿Se deja renombrar, aunque esté en uso? Un .exe o una .dll cargados, sí; lo que otro programa abrió sin permitirlo (un sonido en DaVinci), no.</summary>
    static bool SePuedeApartar(string f)
    {
        for (int k = 0; k < 5; k++)                              // (el antivirus lo tiene un instante)
        {
            using (Microsoft.Win32.SafeHandles.SafeFileHandle h = CreateFileW(f, 0x10000, 7, IntPtr.Zero, 3, 0, IntPtr.Zero)) if (!h.IsInvalid) return true;
            Thread.Sleep(200);
        }
        return false;
    }

    static void Renombrar(string a, string b)
    {
        for (int k = 0; ; k++)
            try { File.Move(a, b); return; }
            catch (Exception) { if (k >= 5) throw; Thread.Sleep(200); }
    }

    static readonly byte[] unTrozo = new byte[1 << 20], otroTrozo = new byte[1 << 20];

    static int paciencia = 25;                                    // cinco segundos en total: con cien archivos así no se espera por cada uno

    /// <summary>¿Son iguales por dentro? null: pesan lo mismo y uno no se deja leer (se insiste un segundo: el antivirus lo tiene un instante).</summary>
    static bool? MismoContenido(string a, string b)
    {
        for (int k = 0; ; k++)
        {
            bool? igual = Comparar(a, b);
            if (igual != null || k >= 5 || paciencia <= 0) return igual;
            paciencia--;
            Thread.Sleep(200);
        }
    }

    static bool? Comparar(string a, string b)
    {
        try
        {
            if (new FileInfo(a).Length != new FileInfo(b).Length) return false;
            using (FileStream f = new FileStream(a, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
            using (FileStream g = new FileStream(b, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                for (int n; (n = f.Read(unTrozo, 0, unTrozo.Length)) > 0; )
                {
                    int m = 0;
                    for (int k; m < n && (k = g.Read(otroTrozo, m, n - m)) > 0; ) m += k;
                    if (m != n) return false;
                    for (int i = 0; i < n; i++) if (unTrozo[i] != otroTrozo[i]) return false;
                }
            return true;
        }
        catch { return null; }
    }

    /// <summary>Los «x.viejo» de otra actualización que ya nadie usa se van. Si se cortó justo entre apartar uno y poner el nuevo, el de antes vuelve a su sitio. Devuelve cuántos siguen en uso.</summary>
    static int LimpiarApartados(string programa)
    {
        string lista = Path.Combine(programa, APARTADOS);
        List<string> quedan = new List<string>();
        try
        {
            if (!File.Exists(lista)) return 0;
            foreach (string l in File.ReadAllLines(lista, Encoding.UTF8))
            {
                System.Text.RegularExpressions.Match m = System.Text.RegularExpressions.Regex.Match(l.Trim(), @"^(.+)\.viejo\d*$");
                string f = m.Success ? Path.Combine(programa, m.Value) : "";
                if (f == "" || !Dentro(f, programa) || !File.Exists(f)) continue;
                string suyo = Path.Combine(programa, m.Groups[1].Value);
                try
                {
                    if (!File.Exists(suyo)) { Renombrar(f, suyo); continue; }
                    File.SetAttributes(f, FileAttributes.Normal);
                    File.Delete(f);
                }
                catch { quedan.Add(l.Trim()); }
            }
            if (quedan.Count > 0) File.WriteAllLines(lista, quedan.ToArray(), new UTF8Encoding(false)); else File.Delete(lista);
        }
        catch { }
        return quedan.Count;
    }

    // (25-dic, MEDIDO con el programa de verdad: abierto y sin hacer nada, de sus 4.427 archivos solo estos dos no se dejan ni renombrar. Los coge al arrancar y no los suelta hasta que
    // acaba. Trabajando coge alguno más, pero un instante —el .pkg—: para eso se insiste en SePuedeApartar y en Renombrar)
    static readonly string[] LOS_QUE_COGE = { EXE, "_internal\\base_library.zip" };

    /// <summary>¿Es uno de esos dos, pesa lo mismo y es lo mismo en el fondo? Entonces se puede dejar el de antes hasta la próxima (la 1.9.147 lo hacía por el peso, y con todos:
    /// con un .qml o un .py sería una mezcla de verdad). El .exe es el arrancador: de una versión a otra cambian la fecha y el número, unos bytes; en otro arrancador, miles.
    /// El .zip son los módulos de Python: los mismos y uno a uno iguales, aunque vayan en otro orden.</summary>
    static bool DaIgualElDeAntes(string rel, string nuevo, string viejo)
    {
        try
        {
            if (Array.FindIndex(LOS_QUE_COGE, delegate(string s) { return string.Equals(s, rel, StringComparison.OrdinalIgnoreCase); }) < 0) return false;
            byte[] a = Entero(nuevo), b = Entero(viejo);
            if (a.Length != b.Length) return false;
            if (rel.EndsWith(".zip", StringComparison.OrdinalIgnoreCase)) return MismosModulos(a, b);
            int distintos = 0;
            for (int i = 0; i < a.Length; i++) if (a[i] != b[i]) distintos++;
            return distintos <= 1024;
        }
        catch { return false; }
    }

    static byte[] Entero(string f)
    {
        using (FileStream s = new FileStream(f, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
        using (MemoryStream m = new MemoryStream()) { s.CopyTo(m); return m.ToArray(); }
    }

    static bool MismosModulos(byte[] a, byte[] b)
    {
        using (ZipArchive x = new ZipArchive(new MemoryStream(a), ZipArchiveMode.Read), y = new ZipArchive(new MemoryStream(b), ZipArchiveMode.Read))
        {
            if (x.Entries.Count == 0 || x.Entries.Count != y.Entries.Count) return false;
            foreach (ZipArchiveEntry e in x.Entries)
            {
                ZipArchiveEntry f = y.GetEntry(e.FullName);
                if (f == null || f.Length != e.Length) return false;
                using (Stream p = e.Open(), q = f.Open())
                    for (int c; (c = p.ReadByte()) >= 0; ) if (c != q.ReadByte()) return false;
            }
            return true;
        }
    }

    /// <summary>Lo que se le dice si no se puede: sin nombres de archivos (van al registro) y con lo que lo arregla.</summary>
    const string REINICIA = "Otro programa no suelta unos archivos. Reinicia el equipo y vuelve a abrirme; mientras, sigue la versión que tenías.";

    // (2-dic) La version nueva (carpeta «desde», ya entera) encima de la instalada, archivo por archivo, cuando la carpeta no se puede cambiar entera (DaVinci
    // tiene abiertos sonidos del programa; un proceso que Windows no suelta, sus .dll). (25-dic, VISTO al instalar de verdad: «sin cambios» lo decía el tamaño, y
    // de 34 archivos ocupados dejó 2 que sí habían cambiado, el .exe uno de ellos.) Lo que es igual POR DENTRO se deja; lo que cambió se aparta como «x.viejo» —en
    // uso no se deja pisar, pero sí renombrar— y el nuevo ocupa su sitio. Primero se mira TODO: si uno no se deja apartar (y no DaIgualElDeAntes), no se toca nada y devuelve el motivo.
    // Si algo falla a mitad, todo vuelve a como estaba. null = hecho.
    static string CopiarEncima(string desde, string hacia, IVista v)
    {
        string lista = Path.Combine(hacia, APARTADOS);
        List<string[]> cambian = new List<string[]>();           // {el nuevo, su sitio, a dónde se aparta el de antes o null}
        List<string> mal = new List<string>(), apunte = new List<string>(), quedan = new List<string>();
        int iguales = 0, sinLeer = 0, puestos = 0;
        foreach (string x in Directory.GetFiles(desde, "*", SearchOption.AllDirectories))
        {
            string rel = x.Substring(desde.Length).TrimStart('\\', '/');
            int corte = rel.IndexOfAny(new char[] { '\\', '/' });
            string primero = corte < 0 ? rel : rel.Substring(0, corte);
            if (primero.EndsWith(".x"))                // lo que la vuelta atras aparto con «.x»
                rel = primero.Substring(0, primero.Length - 2) + rel.Substring(primero.Length);
            string d = Path.Combine(hacia, rel), aparte = null;
            if (File.Exists(d))
            {
                bool? igual = MismoContenido(x, d);
                if (igual == true) { iguales++; continue; }
                // (quien lo abrió no deja ni leerlo, y pesa lo mismo: un sonido, una foto o una fuente se dejan, como siempre; de lo que es programa no se sabe, y no se mezcla)
                if (igual == null && rel.StartsWith("_internal\\recursos\\", StringComparison.OrdinalIgnoreCase)) { iguales++; sinLeer++; continue; }
                if (!SePuedeApartar(d))
                {
                    if (DaIgualElDeAntes(rel, x, d)) { quedan.Add(rel); continue; }
                    if (mal.Count == 3) { mal.Add("…"); break; }
                    mal.Add(rel);
                    continue;
                }
                aparte = ".viejo";
                for (int k = 2; File.Exists(d + aparte); k++) aparte = ".viejo" + k;
                apunte.Add(rel + aparte);
                aparte = d + aparte;
            }
            cambian.Add(new string[] { x, d, aparte });
        }
        if (mal.Count > 0)
            return "archivos ocupados que cambiaron: " + string.Join(", ", mal.ToArray());
        try
        {
            if (LimpiarApartados(hacia) > 0) apunte.AddRange(File.ReadAllLines(lista, Encoding.UTF8));      // (los de otra actualización, aún en uso)
            if (apunte.Count > 0) File.WriteAllLines(lista, apunte.ToArray(), new UTF8Encoding(false));     // (antes de empezar: si se corta, se sabe)
            foreach (string[] p in cambian)
            {
                if (p[2] != null) Renombrar(p[1], p[2]); else Directory.CreateDirectory(Path.GetDirectoryName(p[1]));
                puestos++;
                Renombrar(p[0], p[1]);
            }
        }
        catch (Exception ex)
        {
            for (int k = puestos - 1; k >= 0; k--)
            {
                try { if (File.Exists(cambian[k][1])) Renombrar(cambian[k][1], cambian[k][0]); } catch { }
                try { if (cambian[k][2] != null) Renombrar(cambian[k][2], cambian[k][1]); } catch { }
            }
            LimpiarApartados(hacia);
            return "un archivo no se dejó cambiar: " + ex.Message;
        }
        if (quedan.Count > 0) L(v, "El programa abierto no suelta " + string.Join(" ni ", quedan.ToArray()) + ". Se queda el de antes, que es el mismo salvo la fecha o el orden: lo cambia la próxima actualización.");
        int enUso = LimpiarApartados(hacia);                     // los que ya nadie usa, ahora; los demás, al abrir el programa o en la próxima
        L(v, string.Format("Cambiados {0} archivos; {1} iguales se dejaron{2}; {3} de la versión anterior siguen en uso: se quitan al abrir el programa.",
                           cambian.Count, iguales, sinLeer > 0 ? " (" + sinLeer + " sin poder leerlos: pesan lo mismo)" : "", enUso));
        return null;
    }

    static void Borrar(string carpeta)
    {
        try { if (Directory.Exists(carpeta)) Directory.Delete(carpeta, true); } catch { }
        try { if (Directory.Exists(carpeta)) Vaciar(carpeta); } catch { }      // (paraba en el primer archivo en uso, y dejaba 1-2 GB)
    }

    /// <summary>Quita de una carpeta del instalador todo lo que se deje. Un enlace ni se sigue ni se quita: lo que hay al otro lado no es de aquí.</summary>
    static void Vaciar(string carpeta)
    {
        foreach (string f in Directory.GetFiles(carpeta))
            try { File.SetAttributes(f, FileAttributes.Normal); File.Delete(f); } catch { }
        foreach (string d in Directory.GetDirectories(carpeta))
            if ((File.GetAttributes(d) & FileAttributes.ReparsePoint) == 0) Vaciar(d);
        try { Directory.Delete(carpeta, false); } catch { }
    }

    /// <summary>Las «_anterior», «_anterior2»… que quedaron en la carpeta del programa, la última primero.</summary>
    static string[] Quedaron(string nombre)
    {
        string[] hay = Directory.GetDirectories(Destino, nombre + "*");
        Array.Sort(hay, delegate(string a, string b) { return a.Length != b.Length ? b.Length - a.Length : string.CompareOrdinal(b, a); });
        return hay;
    }

    /// <summary>La carpeta de trabajo de esta vez, siempre sin estrenar: si de otra quedó «_anterior» (algo la tiene en uso y no se deja borrar), «_anterior2».
    /// (25-dic, DEMOSTRADO: con la misma, el cambio fallaba, la vuelta atrás ponía la versión de antes encima de la nueva, y decía «Terminado bien».)</summary>
    static string SinEstrenar(string nombre)
    {
        string[] hay = Quedaron(nombre);
        int n = 1;
        if (hay.Length > 0 && !int.TryParse(Path.GetFileName(hay[0]).Substring(nombre.Length), out n)) n = 1;
        string d = Path.Combine(Destino, nombre + (hay.Length == 0 ? "" : (++n).ToString()));      // (siempre el número siguiente: el más alto es la última)
        while (Directory.Exists(d) || File.Exists(d)) d = Path.Combine(Destino, nombre + (++n));
        return d;
    }

    /// <summary>(25-dic) Lo que el programa dejó de usar en la 1.9.148 (licencias que no dejan repartirlo): no se le devuelve a nadie al actualizar.</summary>
    static readonly string[] YA_NO_SE_USAN = { "modelos\\face_landmarker.task", "modelos\\rvm_mobilenetv3_fp32.onnx", "fuentes\\lemonmilk-light.otf", "fuentes\\lemonmilk-bold.otf" };

    /// <summary>(30-nov) Mueve de «desde» a «hacia» cada archivo que la version nueva NO trae (misma ruta relativa). faltan: los que algo tiene en uso y tampoco se
    /// dejan copiar; entonces «desde» no se puede borrar: ahí va la música de la persona.</summary>
    static int DevolverRecursos(string desde, string hacia, ref int faltan)
    {
        int n = 0;
        if (!Directory.Exists(desde)) return 0;
        foreach (string f in Directory.GetFiles(desde, "*", SearchOption.AllDirectories))
        {
            string rel = f.Substring(desde.Length).TrimStart('\\', '/');
            string d = Path.Combine(hacia, rel);
            if (File.Exists(d)) continue;
            if (Array.IndexOf(YA_NO_SE_USAN, rel.Replace('/', '\\').ToLowerInvariant()) >= 0) continue;
            try
            {
                Directory.CreateDirectory(Path.GetDirectoryName(d));
                try { if (faltan > 3) File.Move(f, d); else Renombrar(f, d); }      // (con muchos en uso, sin insistir en cada uno)
                catch (Exception)
                {
                    File.Copy(f, d + ".~trailer", true);                             // (abierto se deja copiar; con otro nombre hasta que esté entero)
                    File.Move(d + ".~trailer", d);
                }
                n++;
            }
            catch (Exception) { faltan++; }
        }
        return n;
    }

    [DllImport("kernel32.dll")] static extern uint SetThreadExecutionState(uint como);

    public static string Instalar(IVista v)
    {
        // que la computadora no se duerma a mitad: 112 GB de un disco a otro, o las IA de internet, son muchos minutos sin tocar el ratón
        try { SetThreadExecutionState(0x80000001); } catch { }
        yaInstalado = dejarlo = false;
        try { string mal = InstalarTodo(v); yaInstalado = mal == null; return mal; }
        finally { try { SetThreadExecutionState(0x80000000); } catch { } }
    }

    static string InstalarTodo(IVista v)
    {
        int paso = 0;
        // (24-dic) con casa hay un paso más, «Pasar lo que ya tenías» (solo la primera vez que se instala en ella)
        bool conCasa = Casa != null, estrena = conCasa && !EnSuSitio && !Actualizando && !MismaRuta(Casa, CasaAntes),
             otroSitio = !EnSuSitio && !Actualizando && Antes != null && !MismaRuta(Antes, Destino);
        bool habiaPrograma = false, habiaMarca = conCasa && File.Exists(Path.Combine(Casa, MARCA_CASA));
        int iPasar = 2, iAccesos = conCasa ? 3 : 2, iFin = iAccesos + 1, iIA = iFin + 1;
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
            Directory.CreateDirectory(Destino);
            foreach (string q in Quedaron("_anterior"))
                if (!Directory.Exists(interno) && Directory.Exists(Path.Combine(q, "_internal")))
                    // una instalacion anterior se corto en pleno cambio: la version de antes vuelve a su sitio
                    foreach (string x in Directory.GetFileSystemEntries(q))
                    {
                        string a = Path.Combine(Destino, Path.GetFileName(x));
                        if (!File.Exists(a) && !Directory.Exists(a)) try { Mover(x, a); } catch { }
                    }
            // (25-dic, DEMOSTRADO: si se cortó con la nueva ya puesta y su música aún en la anterior, aquí se borraba. Y con la 1.9.147, tras aquella mezcla, lo que
            // quedara de la versión instalada, su música incluida, estaba en «_nueva\_internal.x»; a la tercera, en una «_internal.x» suelta)
            foreach (string cual in new string[] { "_anterior", "_nueva", "_internal.x" })
                foreach (string q in Quedaron(cual))
                {
                    int siguen = 0;
                    DevolverRecursos(Path.Combine(cual == "_internal.x" ? q : Path.Combine(q, cual == "_nueva" ? "_internal.x" : "_internal"), "recursos"), Path.Combine(interno, "recursos"), ref siguen);
                    if (siguen == 0) Borrar(q);
                }
            foreach (string f in Directory.GetFiles(Destino, "*.x")) try { File.Delete(f); } catch { }      // (el .exe de entonces, igual)
            LimpiarApartados(Destino);
            string nueva = SinEstrenar("_nueva"), vieja = SinEstrenar("_anterior");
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
                // fallaba siempre) se pone ENCIMA, archivo por archivo. Antes se comprueba todo: lo que no cambió se deja; lo que
                // cambió y está en uso se aparta; si algo no se deja apartar, no se toca nada (sigue la anterior entera).
                string falla = CopiarEncima(nueva, Destino, v);
                if (falla != null)
                {
                    Borrar(nueva);
                    try { if (Directory.GetFileSystemEntries(vieja).Length == 0) Directory.Delete(vieja); } catch { }
                    L(v, "No se pudo cambiar a la versión nueva (" + ex.Message.TrimEnd('.') + "; " + falla + "). Sigue la anterior, entera.");
                    throw new Exception(REINICIA);
                }
                encima = true;
            }
            if (encima)
            {
                L(v, "Versión nueva puesta encima de la anterior (había archivos del programa en uso).");
                Borrar(nueva);
                try { if (Directory.GetFileSystemEntries(vieja).Length == 0) Directory.Delete(vieja); } catch { }
            }
            else
                L(v, "Versión anterior cambiada por la nueva.");
            string previos = Path.Combine(Destino, "_recursos_previos");      // (de un instalador anterior cortado)
            int devueltos = 0, faltaron = 0;
            devueltos += DevolverRecursos(previos, Path.Combine(interno, "recursos"), ref faltaron);
            devueltos += DevolverRecursos(Path.Combine(vieja, "_internal", "recursos"), Path.Combine(interno, "recursos"), ref faltaron);
            if (devueltos > 0) L(v, "Música, efectos, fuentes y plantillas que ya tenías: " + devueltos + " archivos conservados.");
            if (faltaron > 0) L(v, faltaron + " archivos tuyos no se dejaron mover: siguen en " + vieja + " y vuelven al abrir el programa.");
            else { Borrar(previos); Borrar(vieja); }
            Borrar(nueva);
            P(v, 1, EstadoPaso.Hecho, -1);
            copiado = true;

            string exe = Path.Combine(Destino, EXE);
            if (conCasa)
            {
                paso = iPasar;
                P(v, iPasar, EstadoPaso.EnCurso, 0);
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
                // la marca, con todo ya pasado: si se corta antes y alguien abre el programa de esa carpeta, sin ella trabaja con lo de siempre, que
                // sigue entero (con ella se abría vacío y empezaba otra vida)
                File.WriteAllText(Path.Combine(Casa, MARCA_CASA),
                    "Aquí vive Tráiler automático: el programa, sus datos, la inteligencia artificial, tu trabajo y los videos terminados.\r\n" +
                    "No borres este archivo: así sabe el programa que todo va en esta carpeta.\r\n", Encoding.UTF8);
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
                yaInstalado = true;
                if (ConIAs) { paso = iIA; PonerIAs(v, iIA); }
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
            yaInstalado = true;
            if (ConIAs) { paso = iIA; PonerIAs(v, iIA); }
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

    /// <summary>Las IA: las pone el programa recién copiado, de las piezas que vienen con el instalador o de internet. Nunca deshace la instalación: si no se
    /// terminan, el programa ya funciona, y FalloIA dice qué pasó para que la ventana ofrezca lo que toca.</summary>
    public static void PonerIAs(IVista v, int paso)
    {
        try { PonerlasDeVerdad(v, paso); }
        catch (Exception ex)
        {
            FalloIA = new string[] { "otro", "0", "" };
            L(v, "Las IA no se pudieron poner: " + ex.Message);
            P(v, paso, EstadoPaso.Aviso, -1);
        }
    }

    static void PonerlasDeVerdad(IVista v, int paso)
    {
        string exe = Path.Combine(Destino, EXE), aqui = CarpetaIAs ?? Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
        FalloIA = null;
        P(v, paso, EstadoPaso.EnCurso, 0);
        if (dejarlo) { FalloIA = new string[] { "cancelado", "0", "" }; P(v, paso, EstadoPaso.Omitido, -1); return; }      // (cerró la ventana antes de llegar aquí)
        if (IAsDeInternet && v != null) DeInternetSi = true;      // (27-dic) lo dijo la primera pantalla, con su tamaño: se bajan ahora. En silencio, no: nadie se queda horas sin programa
        if (!DeInternetSi)                                       // ¿están todas junto al instalador (o en otro disco)? Bajar decenas de GB no se hace sin preguntar
        {
            string c = Tarea(exe, "cuanto_ias", 120, null, paso, aqui);
            if (salida == 2) { P(v, paso, EstadoPaso.Omitido, -1); return; }                  // un programa que aún no sabe ponerlas
            string[] x = (c ?? "").Split('|');
            long bajar;
            if (x[0] == "OK" && x.Length >= 5 && long.TryParse(x[4], out bajar) && bajar > 0)
            {
                L(v, "Faltan IA por bajar: " + Gigas(bajar) + " GB.");
                if (v != null) FalloIA = new string[] { "bajar", x[4], x.Length > 5 ? x[5] : "" };      // (en silencio, actualizándose solo, no se deja a nadie horas sin programa)
                P(v, paso, EstadoPaso.Omitido, -1);
                return;
            }
        }
        if (dejarlo) { FalloIA = new string[] { "cancelado", "0", "" }; P(v, paso, EstadoPaso.Omitido, -1); return; }
        string r = Tarea(exe, "poner_ias", 0, v, paso, aqui);
        if (r != null && r.StartsWith("OK|")) { L(v, r.Substring(3)); P(v, paso, EstadoPaso.Hecho, -1); return; }
        if (salida == 2) { FalloIA = null; P(v, paso, EstadoPaso.Omitido, -1); return; }      // un programa que aún no sabe ponerlas
        if (FalloIA == null) FalloIA = new string[] { "otro", "0", "" };
        L(v, "Las IA no se terminaron de poner (" + FalloIA[0] + "): " + (r == null ? "sin respuesta" : r.Substring(r.IndexOf('|') + 1)));
        P(v, paso, FalloIA[0] == "cancelado" ? EstadoPaso.Omitido : EstadoPaso.Aviso, -1);
    }

    public static void OtraVezIAs(IVista v, int paso)
    {
        try { SetThreadExecutionState(0x80000001); } catch { }
        dejarlo = false;
        PonerIAs(v, paso);
        try { SetThreadExecutionState(0x80000000); } catch { }
    }

    /// <summary>«Más tarde»: a las IA se les pide parar; lo puesto se queda y otro día sigue.</summary>
    public static void DejarIAs() { dejarlo = true; try { File.WriteAllText(estadoMarcha + ".parar", ""); } catch { } }

    static readonly string VIGILAR = PRUEBA ? Environment.GetEnvironmentVariable("TRAILER_INSTALADOR_PROCESO") : APP;
    static DateTime vigilado = DateTime.MinValue;
    static bool yaInstalado = false;                             // con todo en su sitio, el programa se puede abrir aunque las IA sigan bajando

    /// <summary>Mientras se pasa lo de antes, el programa no se abre: lo que se hiciera en él se quedaría atrás. Si alguien lo abre, se cierra (se abre
    /// solo al terminar). La conexión con Claude, sin ventana, no estorba.</summary>
    static void QueNoSeAbra(Process tarea, DateTime desde)
    {
        if (yaInstalado || VIGILAR == null || (DateTime.Now - vigilado).TotalSeconds < 1) return;
        vigilado = DateTime.Now;
        foreach (Process q in Process.GetProcessesByName(VIGILAR))
            using (q)
                try
                {
                    if (q.Id == tarea.Id || q.MainWindowHandle == IntPtr.Zero || q.StartTime < desde) continue;
                    q.CloseMainWindow();
                    if (!q.WaitForExit(3000)) q.Kill();
                    Anotar("Se abrió el programa a mitad: se cerró. Se abre solo al terminar.");
                }
                catch { }
    }

    static string Tiempo(long s)
    {
        long m = Math.Max(1, (s + 30) / 60);
        return m >= 60 ? m / 60 + " h " + (m % 60).ToString("00") + " min" : m + " min";
    }

    /// <summary>Una línea de lo que va diciendo la tarea. Devuelve true si es la última (OK o ERROR).</summary>
    static bool Linea(string l, string tarea, IVista v, int paso)
    {
        string[] x = l.Split(new char[] { '|' }, 3);
        int n;
        if (x[0] == "OK" || x[0] == "ERROR") return true;
        if (x[0] == "PROGRESO" && x.Length == 3 && int.TryParse(x[1], out n))
        {
            P(v, paso, EstadoPaso.EnCurso, n);
            if (tarea == "mudar") porDonde = n;
            if (tarea != "mudar" && tarea != "poner_ias") { L(v, x[2]); return false; }
            if (v == null) return false;
            if (tarea == "mudar")                                // «58,3 de 112,0 GB · faltan 9.000 archivos · quedan 3 min»: a la izquierda lo que va; a la derecha, lo que falta
            {
                string[] y = x[2].Split(new string[] { " · " }, StringSplitOptions.None);
                string falta_ = y[y.Length - 1].StartsWith("queda") ? y[y.Length - 1].Substring(y[y.Length - 1].IndexOf(' ') + 1) : "";
                v.Decir(paso, y[0]);
                v.Queda(falta_);
            }
        }
        if (tarea != "poner_ias") return false;
        x = l.Split('|');
        int va, de;
        long puestos, total, porS, falta;
        if (x[0] == "IA" && x.Length >= 6 && int.TryParse(x[1], out va) && int.TryParse(x[2], out de)) { Anotar("IA " + va + " de " + de + ": " + x[4] + " (" + x[5] + ")"); if (v != null) v.IA(va, de, x[4], x[5]); }
        else if (x[0] == "BYTES" && x.Length >= 5 && long.TryParse(x[1], out puestos) && long.TryParse(x[2], out total) && long.TryParse(x[3], out porS) && long.TryParse(x[4], out falta))
        {
            if (v == null) return false;
            if (total > 0) v.Parte(paso, puestos / (double)total);
            v.Queda(falta > 45 ? Tiempo(falta) : "");
            Velocidad = deInternet && porS > 0 ? (porS / 1e6).ToString(porS < 1e7 ? "0.#" : "0", new System.Globalization.CultureInfo("es-ES")) + " MB/s" : "";
        }
        else if (x[0] == "FUENTE" && x.Length > 1) { deInternet = x[1] == "internet"; Anotar(deInternet ? "Las IA salen de internet" : "Las IA salen de " + x[x.Length - 1]); }
        else if (x[0] == "AVISO" && x.Length > 1) L(v, x[1]);
        else if (x[0] == "FALLO" && x.Length > 3) FalloIA = new string[] { x[1], x[2], x[3] };
        return false;
    }

    /// <summary>Una tarea del programa recién copiado, leyendo lo que va diciendo. segundos: lo más que puede tardar; 0 = lo que haga falta mientras siga
    /// diciendo algo (4 minutos callada = colgada).</summary>
    static string Tarea(string exe, string tarea, int segundos, IVista v, int paso, string extra = null)
    {
        string estado = Path.Combine(Temporal(), "trailer_" + tarea + ".txt");
        try { File.Delete(estado); File.Delete(estado + ".parar"); } catch { }
        estadoMarcha = estado;
        porDonde = 0;
        deInternet = false;
        Velocidad = "";
        ProcessStartInfo si = new ProcessStartInfo(exe, "--tarea " + tarea + " \"" + estado + "\"" + (extra == null ? "" : " \"" + (extra.EndsWith("\\") ? extra + "." : extra) + "\""));
        si.WorkingDirectory = Path.GetDirectoryName(exe);
        si.UseShellExecute = false;
        si.CreateNoWindow = true;
        si.EnvironmentVariables.Remove("TRAILER_CASA_VIEJA");
        si.EnvironmentVariables.Remove("TRAILER_PROGRAMA_VIEJO");
        si.EnvironmentVariables.Remove("TRAILER_CASA");
        if (tarea == "mudar" && Casa != null) si.EnvironmentVariables["TRAILER_CASA"] = Casa;      // (la marca de la carpeta se pone al terminar)
        if (Casa != null && CasaAntes != null && !MismaRuta(Casa, CasaAntes)) si.EnvironmentVariables["TRAILER_CASA_VIEJA"] = CasaAntes;
        if (Casa != null && Antes != null && !MismaRuta(Antes, Destino)) si.EnvironmentVariables["TRAILER_PROGRAMA_VIEJO"] = Antes;
        DateTime desde = DateTime.Now, vida = desde;
        Process p = enMarcha = Process.Start(si);
        bool otroSitio = Antes != null && !MismaRuta(Antes, Destino);
        string ultima = null, resto = "";
        long leido = 0;
        Decoder letras = Encoding.UTF8.GetDecoder();
        byte[] b = new byte[1 << 16];
        char[] c = new char[(1 << 16) + 8];
        while (segundos > 0 ? (DateTime.Now - desde).TotalSeconds < segundos : (DateTime.Now - vida).TotalSeconds < 240)
        {
            Thread.Sleep(200);
            bool acabo = p.HasExited;                 // (se mira ANTES de leer: lo último que escribió no se pierde)
            if (dejarlo && !acabo && !File.Exists(estado + ".parar")) try { File.WriteAllText(estado + ".parar", ""); } catch { }
            if (otroSitio) QueNoSeAbra(p, desde);
            try
            {
                if (File.Exists(estado))
                    // (1.6.0) leerlo DEJANDO escribir: con File.ReadAllLines el programa no podia anotar mientras se
                    // leia («Permission denied: trailer_instalar.txt», 13-nov) y la tarea se caia. (25-dic) Y solo lo nuevo: con horas de IA son miles de líneas
                    using (FileStream fs = new FileStream(estado, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete))
                    {
                        if (fs.Length < leido) { leido = 0; resto = ""; }
                        fs.Position = leido;
                        for (int n; (n = fs.Read(b, 0, b.Length)) > 0; ) { leido += n; vida = DateTime.Now; resto += new string(c, 0, letras.GetChars(b, 0, n, c, 0)); }
                    }
            }
            catch { }
            for (int corte; ultima == null && (corte = resto.IndexOf('\n')) >= 0; )
            {
                string l = resto.Substring(0, corte).TrimEnd('\r');
                resto = resto.Substring(corte + 1);
                if (Linea(l, tarea, v, paso)) ultima = l;
            }
            if (ultima != null || acabo) break;
        }
        // (24-dic) ya contestó: solo falta que el proceso salga (15-30 ms). Antes se daba por «tardó demasiado» 1 de cada 10 veces y,
        // con la mudanza BIEN hecha, se deshacía la instalación
        bool salio = p.WaitForExit(ultima != null ? 20000 : 0);
        if (!salio) try { p.Kill(); } catch { }
        salida = salio ? p.ExitCode : -1;
        return ultima ?? (salio ? null : "ERROR|tardó demasiado");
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
            foreach (string q in Quedaron("_nueva")) Borrar(q);            // (1.9.44) restos de una instalacion cortada
            foreach (string q in Quedaron("_anterior")) Borrar(q);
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

// (25-dic) El avance también en el icono de la barra de tareas: con la ventana minimizada, una hora de copia se sigue viendo
[ComImport, Guid("ea1afb91-9e28-4b86-90e9-9e9f8a5eefaf"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface ITaskbarList3
{
    void HrInit();
    void AddTab(IntPtr h);
    void DeleteTab(IntPtr h);
    void ActivateTab(IntPtr h);
    void SetActiveAlt(IntPtr h);
    void MarkFullscreenWindow(IntPtr h, [MarshalAs(UnmanagedType.Bool)] bool si);
    void SetProgressValue(IntPtr h, ulong va, ulong de);
    void SetProgressState(IntPtr h, int estado);
}
[ComImport, Guid("56fdf344-fd6d-11d0-958a-006097c9a090"), ClassInterface(ClassInterfaceType.None)]
class TaskbarCom { }

static class BarraDeTareas
{
    static ITaskbarList3 b;
    static bool falla = Instalador.Callado;
    /// <summary>va: 0 a 1; estado: 2 avanzando, 4 error, 8 en pausa, 0 nada.</summary>
    public static void Poner(IntPtr h, double va, int estado)
    {
        if (falla) return;
        try
        {
            if (b == null) { b = (ITaskbarList3)new TaskbarCom(); b.HrInit(); }
            b.SetProgressState(h, estado);
            if (estado != 0) b.SetProgressValue(h, (ulong)(1000 * va), 1000);
        }
        catch { falla = true; }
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
    LinkLabel lnkDetalles, lnkAntes, lnkLuego;      // «Dejarlo donde estaba» (al elegir) y «Más tarde» (si faltan las IA)
    bool enIAs, faltanIAs;                          // poniendo las IA: el botón es «MÁS TARDE» · instalado, pero sin todas las IA
    string notaDeSiempre, otroDisco;                // otroDisco: en la carpeta elegida no cabe y en esta sí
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
        quieta = Instalador.Callado;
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
                    try { File.WriteAllLines(Instalador.Captura + ".dice.txt", new string[] { boton.Text, boton.Enabled ? "sí" : "no", banner.Linea1, banner.Ruta }); } catch { }
                    trabajando = false; Close();
                };
                tc.Start();
            }
        };
    }

    protected override bool ShowWithoutActivation { get { return Instalador.Callado; } }

    /// <summary>En las pruebas la ventana no se deja mover por otros: hay programas (un dock) que recolocan las recién abiertas, y se medía eso.</summary>
    bool quieta = false;
    [StructLayout(LayoutKind.Sequential)] struct DondeVa { public IntPtr h, tras; public int x, y, an, al; public uint como; }
    protected override void WndProc(ref Message m)
    {
        if (m.Msg == 0x8001 && Instalador.Sola) { Pulsar(); return; }      // (la prueba pulsa el botón grande: a una ventana que no se ve, Windows no le da los clics)
        if (m.Msg == 0x8002 && Instalador.Fotos != null)
        {
            string f = Path.Combine(Instalador.Fotos, (int)m.WParam + ".png");
            try
            {
                using (Bitmap bm = new Bitmap(Width, Height)) { DrawToBitmap(bm, new Rectangle(0, 0, Width, Height)); bm.Save(f); }
                File.WriteAllLines(f + ".txt", new string[] { boton.Text, boton.Enabled ? "sí" : "no", banner.TextoFinal ?? banner.Linea1 ?? "", lnkLuego.Visible ? "Más tarde" : "" });
            }
            catch { }
            return;
        }
        if (m.Msg == 0x8003 && Instalador.Fotos != null) { if (lnkLuego.Visible) Close(); return; }
        if (quieta && m.Msg == 0x46)                             // WM_WINDOWPOSCHANGING
        {
            DondeVa d = (DondeVa)Marshal.PtrToStructure(m.LParam, typeof(DondeVa));
            d.como |= 2;                                         // SWP_NOMOVE
            Marshal.StructureToPtr(d, m.LParam, false);
        }
        base.WndProc(ref m);
    }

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
        banner.Nota = notaDeSiempre = desinstalar ? "Tus eventos terminados y tu material no se tocan"
                                                  : "";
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
        boton.Click += delegate { Pulsar(); };
        banner.Controls.Add(boton);

        bCambiar = new BotonFino();
        bCambiar.Esc = esc;
        bCambiar.Text = "CAMBIAR…";
        bCambiar.BackColor = Pelicula.FondoCaja;
        bCambiar.SetBounds(E(AnchoBase - 40 - 136 - 6), E(421 + 6), E(136), E(32));
        using (GraphicsPath p = Dibujo.Redondeado(new RectangleF(0, 0, bCambiar.Width, bCambiar.Height), bCambiar.Height / 2f)) bCambiar.Region = new Region(p);      // (sus esquinas tapaban el borde de la caja)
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

        lnkDetalles = EnLaFranja("Ver detalles", 40);
        lnkDetalles.LinkClicked += delegate { AlternarDetalles(); };
        lnkAntes = EnLaFranja("Dejarlo donde estaba", 138);
        lnkAntes.Visible = false;
        lnkAntes.LinkClicked += delegate { Instalador.DondeEstaba(); Eleccion(null); };
        lnkLuego = EnLaFranja("Más tarde", 528);
        lnkLuego.Visible = false;
        lnkLuego.LinkClicked += delegate { lnkLuego.Visible = false; faltanIAs = false; boton.Enabled = false; if (Instalador.NoAbrir) Close(); else AbrirPrograma(false); };

        log = new RichTextBox();
        log.SetBounds(E(24), E(10), E(AnchoBase - 48), E(ExtraDetalles - 22));
        log.ReadOnly = true;
        log.BackColor = Tema.FondoLog;
        log.ForeColor = Color.FromArgb(176, 176, 182);
        log.Font = Tema.F("Consolas", 8.5f);
        log.BorderStyle = BorderStyle.None;
        log.Visible = false;
        cuerpo.Controls.Add(log);
    }

    /// <summary>El botón grande: hace lo que dice en cada momento.</summary>
    void Pulsar()
    {
        if (!boton.Enabled) return;
        if (enIAs)                                       // lo puesto se queda: al volver a abrir el instalador sigue
        {
            boton.Enabled = false;
            boton.Text = "UN MOMENTO…";
            Instalador.DejarIAs();
            return;
        }
        if (faltanIAs)
        {
            if (Instalador.FalloIA != null && Instalador.FalloIA[0] == "bajar") Instalador.DeInternetSi = true;
            if (Instalador.FalloIA != null && Instalador.FalloIA[0] == "faltan_piezas")
            {
                string d = null;
                try { d = ElegirCarpeta.Preguntar(Handle, Path.GetDirectoryName(Application.ExecutablePath)); } catch { }
                if (d == null) return;
                Instalador.CarpetaIAs = d;
            }
            OtraVezIAs();
            return;
        }
        if (eligiendo && otroDisco != null)
        {
            Instalador.PonerCasa(otroDisco);
            Eleccion(Instalador.Problema(Instalador.Casa));
            return;
        }
        if (eligiendo)
        {
            string mal = Instalador.Casa == null ? null : Instalador.Problema(Instalador.Casa);
            if (mal != null) { Eleccion(mal); return; }
            eligiendo = banner.Eligiendo = bCambiar.Visible = lnkAntes.Visible = false;
            pasos = Instalador.PasosInstalar();              // (con lo que haya que pasar)
            lista.Pasos = banner.Pasos = pasos;
            Empezar();
            return;
        }
        if (terminado && !error) { if (!desinstalar && !Instalador.Vista) Instalador.Abrir(); Close(); }
        else if (terminado && error) { Empezar(); }
        else Empezar();
    }

    LinkLabel EnLaFranja(string texto, float x)
    {
        LinkLabel l = new LinkLabel();
        l.Text = texto;
        l.LinkColor = Color.FromArgb(222, 230, 232);
        l.ActiveLinkColor = Color.White;
        l.LinkBehavior = LinkBehavior.AlwaysUnderline;
        l.Font = Tema.F("Segoe UI", 10f);
        l.BackColor = Color.Black;
        l.AutoSize = true;
        l.Location = new Point(E(x), E(AltoBase - Franja + 24));
        banner.Controls.Add(l);
        return l;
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
        using (Pen pen = new Pen(Color.FromArgb(44, 44, 48), 2))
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
        bool antes = quieta;
        quieta = false;
        if (Bottom > libre.Bottom) Top = Math.Max(libre.Top, libre.Bottom - Height);
        quieta = antes;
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
        lnkAntes.Visible = Instalador.Antes != null && !aqui;    // (con CAMBIAR no había manera de volver a «donde está»)
        boton.Text = Instalador.Antes == null ? "INSTALAR" : aqui ? "ACTUALIZAR" : "PASAR TODO AQUÍ";
        otroDisco = null;
        boton.Enabled = boton.Lleno = problema == null;
        if (problema != null && problema.StartsWith("No cabe")) BuscarOtroDisco(Instalador.Casa);
        banner.Invalidate();
        if (Instalador.Sola && Instalador.Fotos == null && Instalador.DatosAntes >= 0 && boton.Enabled && !trabajando && Instalador.Resultado == null)
            BeginInvoke((MethodInvoker)delegate { if (eligiendo) Pulsar(); });
        if (!primera || Instalador.DatosAntes >= 0) return;
        Thread mide = new Thread(delegate ()                      // cuánto ocupa lo que ya tiene: puede tardar unos segundos
        {
            Instalador.MedirAntes();
            try { BeginInvoke((MethodInvoker)delegate { if (eligiendo && !banner.HayProblema) Eleccion(Instalador.Casa == null ? null : Instalador.Problema(Instalador.Casa)); }); } catch { }
        });
        mide.IsBackground = true;
        mide.Start();
    }

    /// <summary>Ahí no cabe: ¿en qué otro disco sí? En su hilo (un disco dormido tarda segundos en contestar); si lo hay, el botón lleva a él.</summary>
    void BuscarOtroDisco(string casa)
    {
        Thread busca = new Thread(delegate ()
        {
            string otro = Instalador.OtroDisco(casa);
            if (otro == null) return;
            try
            {
                BeginInvoke((MethodInvoker)delegate
                {
                    if (!eligiendo || trabajando || boton.Enabled || Instalador.Casa != casa) return;      // (mientras, eligió otra; o ya es REINTENTAR)
                    otroDisco = otro;
                    boton.Text = "USAR " + Instalador.DiscoDe(otro);
                    boton.Enabled = boton.Lleno = true;
                    if (Instalador.Sola && Instalador.Fotos == null) Pulsar();
                });
            }
            catch (InvalidOperationException) { }                // (ya se cerró la ventana)
        });
        busca.IsBackground = true;
        busca.Start();
    }

    void Empezar()
    {
        if (trabajando) return;
        trabajando = true;
        terminado = error = false;
        foreach (Paso p in pasos) { p.Estado = EstadoPaso.Pendiente; p.Progreso = -1; p.Fino = -1; }
        banner.De = Instalador.Vista ? "C:" : Instalador.DiscoDeAntes();
        banner.A = Instalador.Vista ? "D:" : Instalador.DiscoDe(Instalador.Destino);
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
    static readonly string[][] IAS_DE_MENTIRA = {
        new string[] { "Gemma 4 12B", "mira y describe cada toma" }, new string[] { "SigLIP 2", "busca los momentos" }, new string[] { "CLIP", "puntúa lo bonito de cada cuadro" },
        new string[] { "Whisper large-v3", "da la segunda opinión de lo dicho" }, new string[] { "SAM 2.1", "sigue a la festejada" }, new string[] { "AST", "oye aplausos, risas y vítores" },
        new string[] { "Voice Isolator 1.5", "limpia la voz de música y gente" }, new string[] { "Depth Anything 3", "da profundidad a las fotos" } };

    string Simular()
    {
        Log("Vista del instalador: no se instala nada.");
        if ((Instalador.Escena ?? "").StartsWith("falta=")) { Instalador.FalloIA = (Instalador.Escena.Substring(6) + ",,").Split(','); return null; }      // /escena=falta=bajar,27600000000
        string[] esc = (Instalador.Escena ?? "").Split('@');
        int cual = esc[0] == "mudanza" ? 1 : esc[0] == "ias" ? 2 : 0, empieza = cual == 0 ? 0 : Math.Max(0, pasos.FindIndex(delegate (Paso p) { return p.Escena == cual; }));
        double desde = 0;
        if (esc.Length == 2) double.TryParse(esc[1], System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out desde);
        for (int i = 0; i < pasos.Count; i++)
        {
            if (i < empieza) { PasoCambiado(i, EstadoPaso.Hecho, 100); continue; }
            PasoCambiado(i, EstadoPaso.EnCurso, 0);
            int n = pasos[i].Escena == 2 ? 31 * 8 : (int)Math.Max(4, pasos[i].Peso * 6), ia = 0;      // (2 s por IA)
            for (int k = i == empieza ? (int)(desde * n) + 1 : 1; k <= n; k++)
            {
                double f = k / (double)n;
                int falta = (int)Math.Ceiling((1 - f) * 9);
                if (pasos[i].Escena == 1)
                {
                    Decir(i, (112 * f).ToString("0.0", new System.Globalization.CultureInfo("es-ES")) + " de 112,0 GB");
                    Queda(falta > 0 ? falta + " min" : "");
                }
                if (pasos[i].Escena == 2)
                {
                    int va = 1 + (k - 1) / 8;
                    if (va != ia) { ia = va; string[] x = IAS_DE_MENTIRA[va % IAS_DE_MENTIRA.Length]; IA(va, 31, x[0], x[1]); }
                    Queda(falta > 0 ? falta + " min" : "");
                }
                Thread.Sleep(250);
                PasoCambiado(i, EstadoPaso.EnCurso, k * 100 / n);
                Parte(i, f);
            }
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
        Instalador.Resultado = res;
        if (Instalador.Sola && Instalador.Fotos == null)
        {
            bool pide = res == null && Instalador.FalloIA != null && Instalador.FalloIA[0] == "bajar" && Environment.GetEnvironmentVariable("TRAILER_INSTALADOR_BAJAR") == "1";
            BeginInvoke((MethodInvoker)delegate { if (pide) Pulsar(); else Close(); });      // («TRAER DE INTERNET», si la prueba lo pide)
        }
        bool avisos = false;
        foreach (Paso p in pasos) if (p.Estado == EstadoPaso.Aviso) avisos = true;
        banner.Estado = error ? 3 : 2;
        barra.Valor = error ? barra.Valor : 1.0;
        lblPct.Text = error ? "" : "100 %";
        boton.Enabled = true;
        boton.Lleno = !error;
        banner.Fraccion = error ? banner.Fraccion : 1.0;
        banner.TextoError = error ? res : null;
        banner.Queda = "";
        banner.Nota = notaDeSiempre;
        enIAs = false;
        faltanIAs = !error && !desinstalar && Instalador.FalloIA != null && Instalador.FalloIA[0] != "cancelado";
        BarraDeTareas.Poner(Handle, 1, error ? 4 : faltanIAs ? 8 : 0);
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
        else if (faltanIAs)                          // el programa ya funciona; las IA, no todas: qué pasó y qué se puede hacer
        {
            string[] f = Instalador.FalloIA;
            double b;
            double.TryParse(f[1], System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out b);
            banner.TextoFinal = f[0] == "sin_internet" ? "Instalado. Sin internet: las IA se bajan solas al abrir el programa"
                              : f[0] == "siguen" ? (f[2] == "1" ? "Instalado. Falta una IA: se baja sola" : "Instalado. Faltan " + f[2] + " IA: se bajan solas") + " al abrir el programa"
                              : f[0] == "bajar" ? "Instalado. Las IA pesan " + Instalador.EnGigas(b) + " GB" : f[0] == "sin_sitio" ? "Instalado. A las IA les faltan " + Instalador.EnGigas(b) + " GB libres en " + f[2].TrimEnd('\\')
                              : f[0] == "faltan_piezas" ? "Instalado. " + (b >= 1e8 ? "Faltan " + Instalador.EnGigas(b) + " GB de IA" : b > 0 ? "Falta una IA" : "Faltan las IA") + ": ¿dónde está su carpeta?"
                              : "Instalado. Las IA se quedaron a medias";
            boton.Text = f[0] == "bajar" ? "TRAER DE INTERNET" : f[0] == "faltan_piezas" ? "BUSCAR CARPETA" : "REINTENTAR";
            lnkLuego.Visible = true;
        }
        else
        {
            lblEstado.Text = avisos ? "¡Listo, con avisos!" : "¡Listo!";
            lblInfo.Text = avisos ? "Se instaló, pero algo quedó con aviso: mira «Ver detalles»."
                                  : "Ya está en el Escritorio y en el menú Inicio. Abre el programa, sube tu material y pulsa el botón del centro.";
            boton.Text = "ABRIR";
            bool luego = Instalador.FalloIA != null && Instalador.FalloIA[0] == "cancelado";      // («MÁS TARDE»)
            banner.TextoFinal = avisos ? "¡Listo, con avisos! Mira «Ver detalles»" : luego ? (Instalador.IAsDeInternet ? "¡Listo! Las IA siguen solas al abrir el programa" : "¡Listo! Para seguir con las IA, vuelve a abrirme") : "¡Listo!";
            if (Instalador.NoAbrir) boton.Text = "CERRAR";
            else
            {   // la persona: "cuando se termine de instalar se abre automaticamente y se cierra el instalador"
                lblInfo.Text = (avisos ? "Se instaló con avisos (el programa te los muestra). " : "") +
                               "Abriendo " + Instalador.NOMBRE + "...";
                AbrirPrograma(avisos);
            }
        }
    }

    /// <summary>Otra vez solo las IA (el programa ya está instalado).</summary>
    void OtraVezIAs()
    {
        int i = pasos.FindIndex(delegate (Paso p) { return p.Escena == 2; });
        if (trabajando || i < 0) return;
        trabajando = true;
        terminado = faltanIAs = lnkLuego.Visible = false;
        pasos[i].Fino = -1;
        boton.Lleno = false;
        banner.Estado = 1;
        hilo = new Thread(delegate ()
        {
            Instalador.OtraVezIAs(this, i);
            try { BeginInvoke((MethodInvoker)delegate { Terminar(null); }); } catch (InvalidOperationException) { }
        });
        hilo.IsBackground = true;
        hilo.Start();
    }

    // sin esperas: el programa se abre YA y esta ventana se queda hasta que la suya se ve (asi no hay un momento con la pantalla
    // vacia); con avisos, un instante mas para poder leerlos
    void AbrirPrograma(bool conAvisos)
    {
        banner.Abriendo = true;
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

    public void PasoCambiado(int i, EstadoPaso estado, int progreso)
    {
        if (InvokeRequired) { BeginInvoke((MethodInvoker)delegate { PasoCambiado(i, estado, progreso); }); return; }
        if (i < 0 || i >= pasos.Count) return;
        bool empieza = estado == EstadoPaso.EnCurso && pasos[i].Estado != EstadoPaso.EnCurso;
        pasos[i].Estado = estado;
        pasos[i].Progreso = progreso;
        if (empieza)
        {
            lblEstado.Text = pasos[i].Accion;
            pasos[i].Fino = -1;
            banner.Queda = "";
            banner.PasoActual = i;
            if (!desinstalar)
            {
                enIAs = pasos[i].Escena == 2;
                boton.Enabled = enIAs;
                boton.Text = enIAs ? "MÁS TARDE" : "INSTALANDO…";
                banner.Nota = pasos[i].Escena > 0 ? "Puedes cerrar: luego sigue donde iba" : notaDeSiempre;
            }
        }
        Sumar();
    }

    /// <summary>La barra de todo: lo que pesa cada paso y cuánto va el que corre.</summary>
    void Sumar()
    {
        double total = 0, hecho = 0;
        foreach (Paso p in pasos)
        {
            total += p.Peso;
            if (p.Estado == EstadoPaso.Hecho || p.Estado == EstadoPaso.Aviso || p.Estado == EstadoPaso.Omitido) hecho += p.Peso;
            else if (p.Estado == EstadoPaso.EnCurso) hecho += p.Peso * (p.Fino >= 0 ? Math.Min(1, p.Fino) : Math.Max(0, p.Progreso) / 100.0);
        }
        double f = total > 0 ? hecho / total : 0;
        barra.Valor = f;
        lblPct.Text = ((int)Math.Round(f * 100)) + " %";
        banner.Fraccion = f;                       // la pelicula lo sigue sola, pareja (su reloj repinta solo lo que cambia)
        if (trabajando) BarraDeTareas.Poner(Handle, f, 2);
    }

    public void Parte(int i, double parte)
    {
        if (InvokeRequired) { BeginInvoke((MethodInvoker)delegate { Parte(i, parte); }); return; }
        if (i < 0 || i >= pasos.Count) return;
        pasos[i].Fino = parte;
        Sumar();
    }

    public void Queda(string texto)
    {
        if (InvokeRequired) { BeginInvoke((MethodInvoker)delegate { Queda(texto); }); return; }
        banner.Queda = texto;
    }

    public void IA(int va, int de, string nombre, string para)
    {
        if (InvokeRequired) { BeginInvoke((MethodInvoker)delegate { IA(va, de, nombre, para); }); return; }
        banner.PonerIA(va, de, nombre, para);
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
        // (con Windows apagándose no se pregunta nada: se para en un punto bueno y ya)
        if (trabajando && !Instalador.Sola && e.CloseReason != CloseReason.WindowsShutDown && MessageBox.Show(desinstalar ? "Todavía está trabajando. ¿Cerrar de todos modos?" : "¿Cerrar? La próxima vez sigue donde iba.",
                Instalador.NOMBRE, MessageBoxButtons.YesNo, MessageBoxIcon.Warning) != DialogResult.Yes)
        {
            e.Cancel = true;
            return;
        }
        if (trabajando)
        {
            Hide();
            hilo.Join(Instalador.PararTarea() ? 25000 : 2000);  // que deje todo como estaba antes de irse (entre dos tareas, un momento: que no empiece otra sola)
        }
        base.OnFormClosing(e);
    }
}

// ---------------------------------------------------------------------- piezas de interfaz de CineCaptions

enum EstadoPaso { Pendiente, EnCurso, Hecho, Aviso, Error, Omitido }

class Paso
{
    public string Titulo;              // en la lista de PASOS (corto)
    public string Accion;              // titulo grande de la derecha mientras corre ("Copiando...")
    public string Detalle = "";
    public EstadoPaso Estado = EstadoPaso.Pendiente;
    public int Progreso = -1;          // 0-100 dentro del paso, -1 = sin dato
    public double Peso = 1;            // cuanto pesa en la barra general
    public double Fino = -1;           // cuánto va, con decimales (0 a 1); -1 = lo que diga Progreso
    public int Escena = 0;             // lo que se dibuja mientras corre: 0 la tira · 1 de un disco a otro · 2 las IA
    public Paso(string t, string accion, double peso) { Titulo = t; Accion = accion; Peso = peso; }
}

static class Tema
{
    public static readonly Color Fondo = Color.FromArgb(8, 12, 20);          // BG_COLOR del programa
    public static readonly Color FondoLog = Color.FromArgb(9, 9, 10);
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
/// (25-dic, la persona: «agrega más motion graphics», «menos texto, más movimiento», «nada retro») En una pieza negra, como la de Isla, se cuenta lo que se
/// está haciendo: copiar el programa = las fotos toman color; pasar lo de antes = vuelan de un disco al otro, que se llena; poner las IA = cada una, con su
/// icono de trazo y una palabra, hace lo suyo sobre una foto (la mira, encuentra la cara, oye, escribe…) y enciende su punto. Una se funde en la otra.
class Pelicula : Control
{
    public Image Fondo, Logo, Marca;               // Marca: el logo «CINEMA PRODUCTIONS» en blanco (1.9.42)
    public Image[] Cuadros = new Image[0];
    Image[] grises;
    public float Esc = 1f;
    public bool Desinstalar;
    public string Version = "", Queda = "", TextoFinal = null, TextoError = null;
    string nota = "";
    public string Nota { get { return nota; } set { if (nota == value) return; nota = value; if (fijo != null) { fijo.Dispose(); fijo = null; } Invalidate(); } }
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

    // ------------------------------------------------------------------ las escenas
    static readonly Color GRIS = Color.FromArgb(118, 118, 124);
    public string De = "", A = "";                 // «C:» y «D:»
    int pintada = -1, vaIA, deIA;
    string palabra = "Las IA", haceIA = "motor", palabraAntes = "", haceAntes = "";      // (mientras el programa mira cuáles faltan)
    Bitmap dejada;                                 // la escena que se va, mientras se funde
    double tCambio = -9, tIA = -9, parte;
    static readonly Random AZAR = new Random(4);
    static readonly PointF[] GRANO = Array.ConvertAll(new float[220], new Converter<float, PointF>(delegate (float _) { return new PointF((float)AZAR.NextDouble(), (float)AZAR.NextDouble()); }));

    // qué hace cada IA: {lo que se dibuja, la palabra, y cómo empieza lo que dice de ella el programa}. La primera que encaje; «cara » con espacio =
    // la palabra entera («características» no es una cara, y «describe» no es escribir)
    static readonly string[][] OFICIOS = {
        new string[] { "voz", "Limpia la voz", "limpia la voz", "limpia el audio", "ruido de la voz", "mejora la voz", "separa la voz", "voces", "quita el eco" },
        new string[] { "cara", "Reconoce caras", "cara ", "caras ", "rostro", "reconoce a", "ojos ", "sonris", "gesto" },
        new string[] { "oye", "Oye", "oye ", "oído", "oido", "voz ", "habla", "dice ", "dicen ", "dicho", "escucha", "audio ", "sonido", "vítor", "aplauso" },
        new string[] { "ritmo", "Siente el ritmo", "músic", "music", "ritmo", "pulso", "canci", "beat" },
        new string[] { "escribe", "Escribe", "escrib", "texto", "título", "letra", "traduc", "guion", "redacta" },
        new string[] { "recorta", "Recorta", "recort", "separa", "fondo ", "silueta", "máscara", "profundidad" },
        new string[] { "mueve", "Sigue el movimiento", "movimiento", "mueve", "estabil", "sigue ", "cámara lenta", "fluid" },
        new string[] { "limpia", "Limpia", "ruido", "limpi", "nitid", "nítid", "restaur", "resoluci", "borros", "agranda" },
        new string[] { "motor", "Se prepara", "motor", "librer", "acelera", "tarjeta", "hace andar" },
        new string[] { "ve", "Ve" } };

    public static string[] Oficio(string nombre, string para)
    {
        char[] c = (" " + para + " " + nombre + " ").ToLowerInvariant().ToCharArray();
        for (int i = 0; i < c.Length; i++) if (!char.IsLetterOrDigit(c[i])) c[i] = ' ';
        string dice = new string(c);
        foreach (string[] o in OFICIOS)
            for (int j = 2; j < o.Length; j++) if (dice.IndexOf(" " + o[j], StringComparison.Ordinal) >= 0) return o;
        return OFICIOS[OFICIOS.Length - 1];
    }

    public void PonerIA(int va, int de, string nombre, string para)
    {
        string[] o = Oficio(nombre, para);
        para = para.Trim();
        string corta = para.Length > 0 && para.Length <= 40 ? char.ToUpper(para[0]) + para.Substring(1) : o[1];      // la frase del índice, entera: «Ve» a secas parecía roto
        if (va != vaIA) { tIA = Ahora(); palabraAntes = palabra; haceAntes = haceIA; }
        vaIA = va; deIA = de; palabra = corta; haceIA = o[0];
        Invalidate(Rectangle.Ceiling(ZonaAvance()));
    }

    int EscenaAhora()
    {
        return Desinstalar || Eligiendo || TextoFinal != null || TextoError != null || Pasos == null || PasoActual >= Pasos.Count ? 0 : Pasos[PasoActual].Escena;
    }

    static double Suave(double x) { x = Math.Max(0, Math.Min(1, x)); return x * x * (3 - 2 * x); }
    static double Frena(double x) { x = Math.Max(0, Math.Min(1, x)); return 1 - Math.Pow(1 - x, 4); }
    static Color Con(double alfa, Color c) { return Color.FromArgb((int)Math.Max(0, Math.Min(255, alfa)), c); }

    void PintarEscena(Graphics g, int cual, RectangleF z, double t)
    {
        using (GraphicsPath p = Dibujo.Redondeado(z, E(30)))      // la pieza negra: todo pasa dentro
        {
            using (SolidBrush b = new SolidBrush(Color.Black)) g.FillPath(b, p);
            GraphicsState antes = g.Save();
            g.SetClip(p, CombineMode.Intersect);
            if (cual == 1) PintarDiscos(g, z, t);
            else if (cual == 2) PintarIAs(g, z, t);
            else PintarTira(g, z, t);
            g.Restore(antes);
        }
    }

    /// <summary>Una foto en su marco redondeado, con esa opacidad.</summary>
    void Foto(Graphics g, Image im, RectangleF r, double alfa)
    {
        if (alfa <= 0.004 || r.Width < 1 || r.Height < 1) return;
        using (GraphicsPath p = Dibujo.Redondeado(r, E(10)))
        {
            Region antes = g.Clip;
            g.SetClip(p, CombineMode.Intersect);
            if (alfa >= 0.995) Cubrir(g, im, r, null);
            else using (ImageAttributes ia = new ImageAttributes())
            {
                ColorMatrix cm = new ColorMatrix(); cm.Matrix33 = (float)alfa; ia.SetColorMatrix(cm);
                Cubrir(g, im, r, ia);
            }
            g.Clip = antes;
            antes.Dispose();
        }
    }

    // ------------------------------------------------------------------ iconos de trazo, en una rejilla de 24 (M L H V C Z, como los de Isla)
    static readonly Dictionary<string, string> TRAZOS = new Dictionary<string, string> {
        { "ve", "M2 12 C5 5.4 19 5.4 22 12 C19 18.6 5 18.6 2 12 Z M15 12 C15 13.66 13.66 15 12 15 C10.34 15 9 13.66 9 12 C9 10.34 10.34 9 12 9 C13.66 9 15 10.34 15 12 Z" },
        { "cara", "M3 7 V5.5 C3 4.1 4.1 3 5.5 3 H7 M17 3 H18.5 C19.9 3 21 4.1 21 5.5 V7 M21 17 V18.5 C21 19.9 19.9 21 18.5 21 H17 M7 21 H5.5 C4.1 21 3 19.9 3 18.5 V17 M8 14 C9 16.4 15 16.4 16 14 M9 8.6 V9.6 M15 8.6 V9.6" },
        { "oye", "M6 8.5 C6 4.9 8.9 2 12.5 2 C16.1 2 19 4.9 19 8.5 C19 14.5 13 14.5 13 18.5 C13 20.4 11.4 22 9.5 22 C7.6 22 6 20.4 6 18.5 M15 8.5 C15 7.1 13.9 6 12.5 6 C11.1 6 10 7.1 10 8.5 V9.5 C11.1 9.5 12 10.4 12 11.5 C12 12.6 11.1 13.5 10 13.5" },
        { "ritmo", "M9 18 V5 L21 3 V16 M9 18 C9 19.66 7.66 21 6 21 C4.34 21 3 19.66 3 18 C3 16.34 4.34 15 6 15 C7.66 15 9 16.34 9 18 Z M21 16 C21 17.66 19.66 19 18 19 C16.34 19 15 17.66 15 16 C15 14.34 16.34 13 18 13 C19.66 13 21 14.34 21 16 Z" },
        { "escribe", "M4 7.5 V4 H20 V7.5 M12 4 V20 M8.5 20 H15.5" },
        { "recorta", "M16 8 C16 10.2 14.2 12 12 12 C9.8 12 8 10.2 8 8 C8 5.8 9.8 4 12 4 C14.2 4 16 5.8 16 8 Z M4 21 C4 17.4 7.6 15 12 15 C16.4 15 20 17.4 20 21" },
        { "mueve", "M9 19 H17.5 C19.4 19 21 17.4 21 15.5 C21 13.6 19.4 12 17.5 12 H6.5 C4.6 12 3 10.4 3 8.5 C3 6.6 4.6 5 6.5 5 H15 M12.4 2.4 L15 5 L12.4 7.6" },
        { "voz", "M12 2 C10.3 2 9 3.3 9 5 V12 C9 13.7 10.3 15 12 15 C13.7 15 15 13.7 15 12 V5 C15 3.3 13.7 2 12 2 Z M19 10.5 V12 C19 15.9 15.9 19 12 19 C8.1 19 5 15.9 5 12 V10.5 M12 19 V22" },
        { "limpia", "M12 3 C12.8 8.2 15.8 11.2 21 12 C15.8 12.8 12.8 15.8 12 21 C11.2 15.8 8.2 12.8 3 12 C8.2 11.2 11.2 8.2 12 3 Z M19.5 3 V6 M21 4.5 H18" },
        { "motor", "M7 5 H17 C18.1 5 19 5.9 19 7 V17 C19 18.1 18.1 19 17 19 H7 C5.9 19 5 18.1 5 17 V7 C5 5.9 5.9 5 7 5 Z M10 10 H14 V14 H10 Z M9 2 V5 M15 2 V5 M9 19 V22 M15 19 V22 M2 9 H5 M2 15 H5 M19 9 H22 M19 15 H22" } };
    static readonly Dictionary<string, List<PointF[]>> hechos = new Dictionary<string, List<PointF[]>>();

    static List<PointF[]> Trazo(string cual)
    {
        List<PointF[]> r;
        if (hechos.TryGetValue(cual, out r)) return r;
        string d;
        r = new List<PointF[]>();
        if (!TRAZOS.TryGetValue(cual, out d)) d = TRAZOS["ve"];
        string[] x = d.Split(' ');
        PointF q = PointF.Empty, ini = PointF.Empty;
        using (GraphicsPath p = new GraphicsPath())
        {
            for (int i = 0; i < x.Length; )
            {
                char c = x[i][0];
                if (c == 'Z') { p.CloseFigure(); q = ini; i++; continue; }
                float a = Num(x[i].Substring(1));
                if (c == 'H' || c == 'V') { PointF n = c == 'H' ? new PointF(a, q.Y) : new PointF(q.X, a); p.AddLine(q, n); q = n; i++; continue; }
                float b = Num(x[i + 1]);
                if (c == 'M') { p.StartFigure(); q = ini = new PointF(a, b); i += 2; continue; }
                if (c == 'L') { p.AddLine(q, new PointF(a, b)); q = new PointF(a, b); i += 2; continue; }
                PointF n3 = new PointF(Num(x[i + 4]), Num(x[i + 5]));                                             // C
                p.AddBezier(q, new PointF(a, b), new PointF(Num(x[i + 2]), Num(x[i + 3])), n3);
                q = n3; i += 6;
            }
            p.Flatten(null, 0.05f);
            using (GraphicsPathIterator it = new GraphicsPathIterator(p))
            using (GraphicsPath s = new GraphicsPath())
            {
                bool cerrada;
                it.Rewind();
                while (it.NextSubpath(s, out cerrada) > 0)
                {
                    List<PointF> l = new List<PointF>(s.PathPoints);
                    if (cerrada) l.Add(l[0]);
                    r.Add(l.ToArray());
                }
            }
        }
        return hechos[cual] = r;
    }
    static float Num(string s) { return float.Parse(s, System.Globalization.CultureInfo.InvariantCulture); }

    /// <summary>El icono, dibujándose: hecho va de 0 a 1.</summary>
    void Icono(Graphics g, string cual, float x, float y, float lado, double hecho, double alfa)
    {
        if (alfa <= 0.004 || hecho <= 0) return;
        GraphicsState antes = g.Save();
        g.TranslateTransform(x, y);
        g.ScaleTransform(lado / 24f, lado / 24f);
        using (Pen pen = new Pen(Con(255 * alfa, Color.White), 1.7f))
        {
            pen.StartCap = pen.EndCap = LineCap.Round;
            pen.LineJoin = LineJoin.Round;
            foreach (PointF[] l in Trazo(cual))
            {
                if (hecho >= 1) { g.DrawLines(pen, l); continue; }
                double largo = 0;
                for (int i = 1; i < l.Length; i++) largo += Lejos(l[i - 1], l[i]);
                double queda = largo * hecho;
                List<PointF> va = new List<PointF>(); va.Add(l[0]);
                for (int i = 1; i < l.Length && queda > 0; i++)
                {
                    double d = Lejos(l[i - 1], l[i]);
                    float k = d <= 0 ? 1 : (float)Math.Min(1, queda / d);
                    va.Add(new PointF(l[i - 1].X + (l[i].X - l[i - 1].X) * k, l[i - 1].Y + (l[i].Y - l[i - 1].Y) * k));
                    queda -= d;
                }
                if (va.Count > 1) g.DrawLines(pen, va.ToArray());
            }
        }
        g.Restore(antes);
    }
    static double Lejos(PointF a, PointF b) { return Math.Sqrt((a.X - b.X) * (a.X - b.X) + (a.Y - b.Y) * (a.Y - b.Y)); }

    // ---- de un disco al otro: las fotos salen de uno, que sigue lleno, y llenan el otro
    void PintarDiscos(Graphics g, RectangleF z, double t)
    {
        float cy = z.Y + z.Height * 0.56f, an = E(104), al = E(54);
        RectangleF a = new RectangleF(z.X + E(34), cy - al / 2, an, al), b = new RectangleF(z.Right - E(34) - an, cy - al / 2, an, al);
        double entra = Frena((t - tCambio) / 0.8);
        a.X -= (float)((1 - entra) * E(50)); b.X += (float)((1 - entra) * E(50));
        PointF p0 = new PointF(a.Right - E(6), cy), p1 = new PointF(b.X + E(6), cy);
        const int N = 5;
        const double CRUZA = 3.4;
        double llega = 0;
        for (int i = 0; i < N && Cuadros.Length > 0; i++)
        {
            double v = t / CRUZA + i / (double)N, u = v - Math.Floor(v), e = Suave(u);
            PointF q = new PointF((float)(p0.X + (p1.X - p0.X) * e), (float)(cy - 4 * E(24) * e * (1 - e)));      // un arco bajito
            float s = (float)(0.55 + 0.45 * Math.Sin(Math.PI * u)), w = E(72) * s, h = E(48) * s;
            if (u > 0.94) llega = Math.Max(llega, Math.Sin(Math.PI * (u - 0.94) / 0.06));
            GraphicsState antes = g.Save();
            g.TranslateTransform(q.X, q.Y);
            g.RotateTransform((float)(Math.Sin(u * Math.PI * 2 + i) * 4));
            Foto(g, Cuadros[((int)Math.Floor(v) + i * 3) % Cuadros.Length], new RectangleF(-w / 2, -h / 2, w, h), entra);
            g.Restore(antes);
        }
        Disco(g, a, De, 1, GRIS, 0);                             // (el de antes no se vacía: nada se borra)
        Disco(g, b, A, parte, Color.White, llega);
    }

    void Disco(Graphics g, RectangleF r, string letra, double lleno, Color c, double late)
    {
        r.Inflate((float)(late * E(2)), (float)(late * E(2)));
        RectangleF va = new RectangleF(r.X, r.Y, (float)(r.Width * Math.Max(0, Math.Min(1, lleno))), r.Height);
        using (GraphicsPath p = Dibujo.Redondeado(r, E(15)))
        using (StringFormat sf = new StringFormat())
        using (Font f = Tema.F("Segoe UI Semibold", 15f))
        {
            sf.Alignment = sf.LineAlignment = StringAlignment.Center;
            using (SolidBrush b = new SolidBrush(Color.FromArgb(24, 24, 26))) g.FillPath(b, p);
            g.DrawString(letra, f, Brushes.White, r, sf);
            GraphicsState antes = g.Save();
            g.SetClip(p, CombineMode.Intersect);
            g.SetClip(va, CombineMode.Intersect);
            using (SolidBrush b = new SolidBrush(c == GRIS ? Color.FromArgb(58, 58, 62) : c)) g.FillRectangle(b, va);
            g.DrawString(letra, f, c == GRIS ? Brushes.White : Brushes.Black, r, sf);      // la letra cambia de color por donde ya se llenó
            g.Restore(antes);
        }
    }

    // ---- las IA: una foto, lo que hace con ella, su icono y una palabra; y un punto por IA
    /// <summary>La letra de esa frase: la de siempre o, si no cabe hasta los puntos, un poco más chica.</summary>
    static Font QueQuepa(Graphics g, string frase, float ancho)
    {
        const float GRANDE = 21f, CHICA = 13f;
        using (Font f = Tema.F("Segoe UI Semibold", GRANDE))
        {
            float mide = g.MeasureString(frase == "" ? " " : frase, f, 9999, StringFormat.GenericTypographic).Width * 1.04f;
            return Tema.F("Segoe UI Semibold", mide <= ancho ? GRANDE : Math.Max(CHICA, GRANDE * ancho / mide));
        }
    }

    void PintarIAs(Graphics g, RectangleF z, double t)
    {
        if (Cuadros.Length == 0) return;
        double u = t - tIA, e = Frena(u / 0.55), entra = Frena((t - tCambio) / 0.8);
        float m = E(17), al = z.Height - 2 * m, an = al * 1.5f;
        RectangleF r = new RectangleF(z.X + m, z.Y + m, an, al);
        int i = (vaIA % Cuadros.Length + Cuadros.Length) % Cuadros.Length, antes = (i + Cuadros.Length - 1) % Cuadros.Length;
        float baja = (al + m) * (float)(1 - e);                  // la foto que llega empuja a la que se va
        if (e < 1 && vaIA > 1) Foto(g, Cuadros[antes], new RectangleF(r.X, r.Y - (al + m) + baja, an, al), entra);
        Hace(g, new RectangleF(r.X, r.Y + (vaIA > 1 ? baja : 0), an, al), i, u, t, entra);
        // el icono se dibuja, y la palabra
        float lado = E(32), x = r.Right + E(30), y = z.Y + z.Height / 2;
        double sale = Frena(u / 0.25), llega = Frena((u - 0.12) / 0.5);
        int n = deIA, filas = n > 24 ? 4 : n > 10 ? 3 : n > 5 ? 2 : 1, cols = Math.Max(1, (n + filas - 1) / filas);
        float paso = E(13), x0 = z.Right - E(34) - (cols - 1) * paso, y0 = z.Y + z.Height / 2 - (filas - 1) * paso / 2;      // la rejilla: un punto por IA
        float cabe = x0 - E(26) - (x + lado + E(14));
        using (Font f = QueQuepa(g, palabra, cabe), fa = QueQuepa(g, palabraAntes, cabe))
        using (StringFormat sf = new StringFormat(StringFormatFlags.NoWrap))
        {
            sf.LineAlignment = StringAlignment.Center;
            if (sale < 1 && palabraAntes != "")
            {
                Icono(g, haceAntes, x, y - lado / 2 - (float)(sale * E(14)), lado, 1, 1 - sale);
                using (SolidBrush b = new SolidBrush(Con(255 * (1 - sale), Color.White))) g.DrawString(palabraAntes, fa, b, new RectangleF(x + lado + E(14), y - E(30) - (float)(sale * E(14)), z.Width, E(60)), sf);
            }
            Icono(g, haceIA, x, y - lado / 2, lado, Suave((u - 0.12) / 0.7), entra);
            using (SolidBrush b = new SolidBrush(Con(255 * llega * entra, Color.White)))
                g.DrawString(palabra, f, b, new RectangleF(x + lado + E(14), y - E(30) + (float)((1 - llega) * E(14)), z.Width, E(60)), sf);
        }
        for (int k = 0; k < n; k++)
        {
            bool hecho = k < vaIA - 1, esta = k == vaIA - 1;
            double salta = k == vaIA - 2 ? Math.Sin(Math.PI * Math.Min(1, u / 0.45)) : 0;      // la que acaba de quedar puesta
            float ra = E((float)(hecho ? 2.7 + 2.0 * salta : esta ? 3.0 + 1.1 * Math.Sin(t * 4.4) : 2.7));
            Color c = hecho ? Color.White : esta ? Con(170 + 85 * Math.Sin(t * 4.4), Color.White) : Color.FromArgb(52, 52, 56);
            using (SolidBrush b = new SolidBrush(Con(c.A * entra, c))) g.FillEllipse(b, x0 + (k % cols) * paso - ra, y0 + (k / cols) * paso - ra, 2 * ra, 2 * ra);
        }
    }

    /// <summary>Lo que hace la IA que va, encima de su foto. u: segundos desde que empezó; t: el reloj.</summary>
    void Hace(Graphics g, RectangleF r, int i, double u, double t, double alfa)
    {
        double k = Frena((u - 0.12) / 0.6);
        GraphicsState antes = g.Save();
        if (haceIA == "ve" || haceIA == "limpia" || haceIA == "recorta" || haceIA == "motor")
        {
            Foto(g, grises[i], r, alfa);
            float x = r.X + r.Width * (float)(0.5 - 0.5 * Math.Cos(Math.Max(0, u - 0.12) * 1.7));
            if (haceIA == "recorta")                             // la persona, separada del fondo
            {
                RectangleF q = new RectangleF(r.X + r.Width * 0.33f, r.Y + r.Height * (float)(1 - 0.94 * k), r.Width * 0.36f, r.Height * 1.3f);
                using (GraphicsPath marco = Dibujo.Redondeado(r, E(10)))
                using (GraphicsPath p = Dibujo.Redondeado(q, q.Width / 2))
                {
                    g.SetClip(p, CombineMode.Intersect);
                    Foto(g, Cuadros[i], r, alfa);
                    g.Restore(antes); antes = g.Save();
                    g.SetClip(marco, CombineMode.Intersect);
                    using (Pen pen = new Pen(Color.White, E(1.7f))) { pen.DashPattern = new float[] { 4, 3 }; pen.DashOffset = (float)(-t * 9); g.DrawPath(pen, p); }
                }
            }
            else
            {
                g.SetClip(new RectangleF(r.X, r.Y, Math.Max(0.1f, x - r.X), r.Height), CombineMode.Intersect);
                Foto(g, Cuadros[i], r, alfa);
                g.Restore(antes); antes = g.Save();
                if (haceIA == "limpia")
                {
                    g.SetClip(new RectangleF(x, r.Y, Math.Max(0.1f, r.Right - x), r.Height), CombineMode.Intersect);
                    for (int n = 0; n < GRANO.Length; n++)
                        using (SolidBrush b = new SolidBrush(Con(alfa * (n % 2 == 0 ? 170 : 100), n % 3 == 0 ? Color.Black : Color.White)))
                            g.FillRectangle(b, r.X + r.Width * ((GRANO[n].X + (float)(Math.Floor(t * 12) * 0.37)) % 1f), r.Y + r.Height * GRANO[n].Y, E(1.4f), E(1.4f));
                    g.Restore(antes); antes = g.Save();
                }
                if (k > 0) using (Pen pen = new Pen(Con(255 * k * alfa, Color.White), E(2f))) { pen.StartCap = pen.EndCap = LineCap.Round; g.DrawLine(pen, x, r.Y - E(5), x, r.Bottom + E(5)); }
            }
        }
        else if (haceIA == "cara")
        {
            Foto(g, Cuadros[5 % Cuadros.Length], r, alfa);       // (la de la quinceañera: su cara está a 0,53 · 0,25 de la foto)
            PointF q = new PointF(r.X + r.Width * 0.53f, r.Y + r.Height * 0.27f);
            float ra = (float)(r.Height * (0.62 - 0.40 * k) + E(1.2f) * Math.Sin(t * 3) * k);
            using (GraphicsPath p = Dibujo.Redondeado(r, E(10)))
            {
                g.SetClip(p, CombineMode.Intersect);
                using (GraphicsPath fuera = new GraphicsPath())
                {
                    fuera.AddRectangle(RectangleF.Inflate(r, 2, 2));
                    fuera.AddEllipse(q.X - ra, q.Y - ra, 2 * ra, 2 * ra);
                    using (SolidBrush b = new SolidBrush(Con(150 * k, Color.Black))) g.FillPath(b, fuera);
                }
                using (Pen pen = new Pen(Color.White, E(2f))) g.DrawEllipse(pen, q.X - ra, q.Y - ra, 2 * ra, 2 * ra);
            }
        }
        else
        {
            Foto(g, Cuadros[i], r, alfa * (1 - 0.62 * k));       // (se apaga un poco: lo que importa va encima)
            using (GraphicsPath p = Dibujo.Redondeado(r, E(10))) g.SetClip(p, CombineMode.Intersect);
            if (haceIA == "oye" || haceIA == "ritmo" || haceIA == "voz")      // la onda de la voz, o las barras de la música
            {
                int n = haceIA == "ritmo" ? 11 : 19;
                float w = r.Width * 0.82f / n;
                for (int j = 0; j < n; j++)
                {
                    double limpio = Math.Abs(Math.Sin(j * 0.61 + t * 5.3) * Math.Sin(j * 0.23 - t * 2.1)) * Math.Sin(Math.PI * (j + 0.5) / n);
                    double sucio = GRANO[(j * 7 + (int)(t * 14)) % GRANO.Length].X * 0.8;
                    double h = haceIA == "ritmo" ? 0.22 + 0.78 * Math.Pow(Math.Abs(Math.Sin(t * 3.1 + j * j * 0.37)), 2)
                             : haceIA == "voz" ? (j / (double)n < (0.5 - 0.5 * Math.Cos(Math.Max(0, u - 0.12) * 1.7)) ? limpio : sucio) : limpio;      // (por donde pasa, el ruido se va)
                    float al = Math.Max(E(3), (float)(r.Height * 0.66 * h * k)), x = r.X + r.Width * 0.09f + j * w;
                    using (GraphicsPath p = Dibujo.Redondeado(new RectangleF(x + w * 0.2f, haceIA == "ritmo" ? r.Bottom - r.Height * 0.15f - al : r.Y + (r.Height - al) / 2, w * 0.6f, al), w * 0.3f)) g.FillPath(Brushes.White, p);
                }
            }
            else if (haceIA == "escribe")                        // tres renglones que se van escribiendo
            {
                double v = (Math.Max(0, u - 0.15) % 3.0) / 1.9;
                float[] largo = { 0.70f, 0.56f, 0.36f };
                for (int j = 0; j < 3; j++)
                {
                    double q = Math.Max(0, Math.Min(1, v * 3 - j));
                    if (q <= 0) continue;
                    RectangleF l = new RectangleF(r.X + r.Width * 0.15f, r.Y + r.Height * (0.28f + 0.19f * j), Math.Max(E(5), (float)(r.Width * largo[j] * q)), E(5));
                    using (GraphicsPath p = Dibujo.Redondeado(l, E(2.5f))) g.FillPath(Brushes.White, p);
                    if (q < 1) g.FillRectangle(Brushes.White, l.Right + E(3), l.Y - E(4), E(1.8f), E(13));
                }
            }
            else                                                 // sigue lo que se mueve
                for (int j = 26; j >= 0; j--)
                {
                    double v = u * 1.9 - j * 0.035;
                    float ra = E((float)(j == 0 ? 5 : 2.8 * (1 - j / 27.0)));
                    PointF q = new PointF(r.X + r.Width * (float)(0.5 + 0.33 * Math.Sin(v)), r.Y + r.Height * (float)(0.5 + 0.27 * Math.Sin(v * 2 + 0.6)));
                    using (SolidBrush b = new SolidBrush(Con(j == 0 ? 255 : k * 200 * (1 - j / 27.0), Color.White))) g.FillEllipse(b, q.X - ra, q.Y - ra, 2 * ra, 2 * ra);
                }
        }
        g.Restore(antes);
    }

    // ---- las siete fotos, que toman color con el avance (cada una con un fundido de medio segundo; la que sigue late)
    // (25-dic, la persona: «mejora el instalador y mejora los motion graphics») la línea del programa, también aquí: siete tomas con su ritmo que llegan una
    // tras otra. Eligiendo, la cabeza las recorre y cada una da su golpe; instalando, la cabeza va por donde va la instalación y detrás todo toma color;
    // al acabar se juntan en un video, con su ▶ y un aro que anda mientras se abre el programa. Desinstalando, al revés: el color se va.
    static readonly float[] LARGOS = { 96, 66, 118, 74, 104, 72, 88 };
    public bool Abriendo;                          // el programa se está abriendo: el aro anda
    double tLista = -1;
    static double Sale(double x) { x = Math.Max(0, Math.Min(1, x)); return 1 - Math.Pow(1 - x, 4); }
    static double Pasa(double x) { x = Math.Max(0, Math.Min(1, x)); return x < 0.5 ? 4 * x * x * x : 1 - Math.Pow(2 - 2 * x, 3) / 2; }
    static float Mix(double a, double b, double f) { return (float)(a + (b - a) * f); }

    void PintarTira(Graphics g, RectangleF z, double t)
    {
        int n = Cuadros.Length;
        if (n == 0) return;
        bool listo = TextoFinal != null && TextoError == null;
        if (!listo) tLista = -1; else if (tLista < 0 && mostrado > 0.995) tLista = t;
        double junta = tLista < 0 || Desinstalar ? 0 : Pasa((t - tLista - 0.15) / 0.75);
        float m = E(17), hueco = E(6), total = 0, largo = z.Width - 2 * m, ch = z.Height - 2 * m, x = z.X + m;
        for (int i = 0; i < n; i++) total += LARGOS[i % LARGOS.Length];
        float k = (largo - hueco * (n - 1)) / total;
        double vuelta = t % 6.4;                                        // eligiendo: 3,4 s de paseo y descansa
        float cabeza = x + largo * (float)(Eligiendo ? Pasa((vuelta - 0.6) / 3.4) : mostrado);
        double viva = Eligiendo ? Suave((vuelta - 0.4) / 0.4) * (1 - Suave((vuelta - 4.0) / 0.5)) : 1;
        float alto = z.Height - E(16), ancho = alto * 1.5f;
        RectangleF centro = new RectangleF(z.X + (z.Width - ancho) / 2, z.Y + E(8), ancho, alto);
        int queda = Math.Min(4, n - 1);                                 // la que se queda al juntarse
        RectangleF[] r = new RectangleF[n];
        double[] entra = new double[n];
        for (int i = 0; i < n; i++)
        {
            float w = LARGOS[i % LARGOS.Length] * k;
            entra[i] = Sale((t - 0.3 - i * 0.07) / 0.6);
            double paso = (cabeza - x) / Esc, golpe = paso > 0 && !listo ? Math.Exp(-paso / 55) * viva * (Desinstalar ? 0 : 1) : 0;
            r[i] = new RectangleF(x, z.Y + m + E(34) * (float)(1 - entra[i]), w, ch);
            r[i].Inflate(w * 0.02f * (float)golpe, ch * 0.06f * (float)golpe);
            if (junta > 0) r[i] = new RectangleF(Mix(r[i].X, centro.X, junta), Mix(r[i].Y, centro.Y, junta), Mix(r[i].Width, centro.Width, junta), Mix(r[i].Height, centro.Height, junta));
            x += w + hueco;
        }
        for (int o = 0; o < n; o++)
        {
            int i = o == n - 1 ? queda : o < queda ? o : o + 1;         // la que se queda, encima
            double alfa = entra[i] * (i == queda ? 1 : 1 - Math.Max(0, Math.Min(1, junta * 1.8 - 0.8)));
            if (Eligiendo || listo && !Desinstalar) { Foto(g, Cuadros[i], r[i], alfa); continue; }
            Foto(g, grises[i], r[i], alfa);
            RectangleF color = Desinstalar ? RectangleF.FromLTRB(cabeza, z.Y, z.Right, z.Bottom) : RectangleF.FromLTRB(z.X, z.Y, cabeza, z.Bottom);
            if (color.Width <= 0 || !color.IntersectsWith(r[i])) continue;
            GraphicsState antes = g.Save();
            g.SetClip(color, CombineMode.Intersect);
            Foto(g, Cuadros[i], r[i], alfa);
            g.Restore(antes);
        }
        double seVe = Estado == 0 && !Eligiendo ? 0 : viva * Suave((t - 0.8) / 0.3) * (listo ? 1 - Suave((mostrado - 0.99) / 0.01) : 1);
        if (seVe > 0.01)                                                // la cabeza; parada, su punto respira
        {
            Color co = TextoError != null ? Tema.Error : Color.White;
            float rad = E(5.5f) * (float)(1 + (Eligiendo ? 0 : 0.22 * Math.Sin(t * 3.4)));
            using (SolidBrush b = new SolidBrush(Con(255 * seVe, co)))
            {
                g.FillRectangle(b, cabeza - E(1.5f), z.Y + E(8), E(3), z.Height - E(16));
                g.FillEllipse(b, cabeza - rad, z.Y + E(10) - rad, 2 * rad, 2 * rad);
            }
        }
        double play = tLista < 0 || Desinstalar ? 0 : Sale((t - tLista - 0.8) / 0.4);
        if (play > 0.01)
        {
            float cx = z.X + z.Width / 2, cy = z.Y + z.Height / 2, ra = E(23) * (float)play, d = ra * 0.42f;
            g.FillEllipse(Brushes.White, cx - ra, cy - ra, 2 * ra, 2 * ra);
            g.FillPolygon(Brushes.Black, new PointF[] { new PointF(cx - d * 0.72f, cy - d), new PointF(cx + d * 1.05f, cy), new PointF(cx - d * 0.72f, cy + d) });
            if (Abriendo) using (Pen pen = new Pen(Con(235 * play, Color.White), E(2.6f)))
            { pen.StartCap = pen.EndCap = LineCap.Round; g.DrawArc(pen, cx - E(32), cy - E(32), E(64), E(64), (float)(t * 250 % 360), 84); }
        }
    }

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
        if (Pasos != null && PasoActual < Pasos.Count)
        {
            double va = Pasos[PasoActual].Fino >= 0 ? Pasos[PasoActual].Fino : Math.Max(0, Pasos[PasoActual].Progreso) / 100.0;
            parte = va < parte - 0.2 ? va : parte + (va - parte) * Math.Min(1, dt * 4.0);
        }
        if (t < 1.0) { Invalidate(); return; }      // al abrir, del negro a la foto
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
        PointF[] dst = { new PointF(r.X, r.Y), new PointF(r.Right, r.Y), new PointF(r.X, r.Bottom) };      // (con decimales: lo que se mueve no salta de píxel en píxel)
        g.DrawImage(im, dst, new RectangleF(sx, sy, sw, sh), GraphicsUnit.Pixel, ia);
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
            // (25-dic) la pareja, a la derecha y con la cara libre; el nombre, a la izquierda sobre lo oscuro (antes, título, versión y tira iban encima de ellos)
            if (Fondo != null)
                using (Bitmap vuelta = new Bitmap(Fondo))
                {
                    vuelta.RotateFlip(RotateFlipType.RotateNoneFlipX);
                    float s = Math.Max(cine.Width / vuelta.Width, cine.Height / vuelta.Height) * 1.2f, h = vuelta.Height * s;
                    g.SetClip(cine);
                    g.DrawImage(vuelta, new RectangleF(0, cine.Y - (h - cine.Height) * 0.9f, vuelta.Width * s, h));
                    g.ResetClip();
                }
            using (LinearGradientBrush velo = new LinearGradientBrush(new RectangleF(-1, cine.Y, W + 2, cine.Height), Color.FromArgb(205, 0, 0, 0), Color.FromArgb(30, 0, 0, 0), 0f)) g.FillRectangle(velo, cine);
            using (LinearGradientBrush pie = new LinearGradientBrush(new RectangleF(0, cine.Y + cine.Height * 0.3f - 1, W, cine.Height * 0.5f + 2),
                   Color.FromArgb(0, 0, 0, 0), Color.Black, 90f))
                g.FillRectangle(pie, 0, cine.Y + cine.Height * 0.3f, W, cine.Height * 0.5f);
            g.FillRectangle(Brushes.Black, 0, cine.Y + cine.Height * 0.8f - 1, W, cine.Height * 0.2f + 2);
            g.FillRectangle(Brushes.Black, 0, 0, W, barraAlta);
            g.FillRectangle(Brushes.Black, 0, H - barraAlta, W, barraAlta);

            if (Logo != null) g.DrawImage(Logo, E(26), E(20), E(30), E(30));
            using (Font f = Tema.F("Segoe UI", 9.5f))
            using (SolidBrush b = new SolidBrush(Color.FromArgb(150, 150, 156)))
                g.DrawString(Version, f, b, E(64), E(26));
            if (Marca != null) g.DrawImage(Marca, new RectangleF(E(41), E(112), E(15) * Marca.Width / Marca.Height, E(15)));
            using (Font f2 = Tema.F("Segoe UI Semibold", 31f))
                g.DrawString(Desinstalar ? "Desinstalar" : Instalador.NOMBRE, f2, Brushes.White, new PointF(E(38), E(134)), StringFormat.GenericTypographic);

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

        // la escena de lo que se está haciendo; al cambiar, una se funde en la otra
        RectangleF tira = ZonaTira();
        Rectangle marco = Rectangle.Ceiling(tira);
        marco.Inflate(4, 4);
        if (e.ClipRectangle.IntersectsWith(marco))
        {
            if (grises == null && Cuadros.Length > 0) { grises = new Image[Cuadros.Length]; for (int i = 0; i < Cuadros.Length; i++) grises[i] = Gris(Cuadros[i]); }
            int cual = EscenaAhora();
            if (pintada >= 0 && cual != pintada)
            {
                if (dejada != null) dejada.Dispose();
                dejada = new Bitmap(marco.Width, marco.Height);
                using (Graphics h = Graphics.FromImage(dejada))
                {
                    h.TranslateTransform(-marco.X, -marco.Y);
                    h.SmoothingMode = SmoothingMode.AntiAlias;
                    h.InterpolationMode = InterpolationMode.HighQualityBilinear;
                    h.TextRenderingHint = System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
                    h.DrawImage(fijo, marco, marco, GraphicsUnit.Pixel);
                    PintarEscena(h, pintada, tira, t);
                }
                tCambio = t;
            }
            pintada = cual;
            PintarEscena(g, cual, tira, t);
            double k = (t - tCambio) / 0.5;
            if (dejada != null && k < 1)
                using (ImageAttributes ia = new ImageAttributes())
                {
                    ColorMatrix cm = new ColorMatrix(); cm.Matrix33 = (float)(1 - Suave(k)); ia.SetColorMatrix(cm);
                    g.DrawImage(dejada, marco, 0, 0, marco.Width, marco.Height, GraphicsUnit.Pixel, ia);
                }
            else if (dejada != null) { dejada.Dispose(); dejada = null; }
        }

        if (Eligiendo) PintarEleccion(g); else PintarAvance(g, e.ClipRectangle);
        double abre = Suave(t / 0.9);                                  // al abrir, del negro a la foto
        if (abre < 0.995) using (SolidBrush b = new SolidBrush(Con(255 * (1 - abre), Color.Black))) g.FillRectangle(b, e.ClipRectangle);
    }

    void PintarAvance(Graphics g, Rectangle clip)
    {
        if (Estado == 0) return;                                       // (desinstalar, aún sin pulsar: no hay nada que contar)
        float W = Width;

        // el paso que corre, el porcentaje (parejo) y la linea fina de avance
        RectangleF zona = ZonaAvance();
        if (clip.IntersectsWith(Rectangle.Ceiling(zona)))
        {
            string texto;
            Color colTexto = Color.White;
            if (TextoError != null) { texto = "No se pudo terminar"; colTexto = Tema.Error; }
            else if (TextoFinal != null) texto = TextoFinal;
            else if (EscenaAhora() == 2 && deIA > 0) texto = vaIA + " de " + deIA + (Instalador.Velocidad == "" ? "" : "  ·  " + Instalador.Velocidad);
            else if (Pasos != null && PasoActual < Pasos.Count) texto = Pasos[PasoActual].Accion.TrimEnd('.', '…');
            else texto = "Preparando";
            float yTexto = E(410);
            using (Font f = Tema.F("Segoe UI", 11.5f, TextoFinal != null ? FontStyle.Bold : FontStyle.Regular))
            using (SolidBrush b = new SolidBrush(colTexto))
                g.DrawString(texto, f, b, E(40), yTexto);
            if (TextoError == null)
                using (Font f = Tema.F("Segoe UI Semibold", 19f))
                using (SolidBrush b = new SolidBrush(Color.White))
                {
                    string pc = Queda != "" && TextoFinal == null && EscenaAhora() > 0 ? Queda : ((int)Math.Round(mostrado * 100)) + " %";      // lo que falta; si no se sabe, el %
                    SizeF sz = g.MeasureString(pc, f);
                    if (TextoFinal == null) g.DrawString(pc, f, b, W - E(36) - sz.Width, yTexto - E(9));
                }
            if (EscenaAhora() == 0 && TextoError == null) return;      // (la cabeza de la tira ya dice por dónde va)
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
        using (StringFormat sf = new StringFormat(StringFormatFlags.NoWrap))
        using (Font f = Tema.F("Segoe UI Semibold", 10.5f))
        { sf.Alignment = sf.LineAlignment = StringAlignment.Center; g.DrawString(Bonito(Text), f, b, new RectangleF(0, 0, Width, Height - 1), sf); }
    }

    /// <summary>«PASAR TODO AQUÍ» → «Pasar todo aquí»; los discos («USAR D:») y las IA se quedan en mayúsculas.</summary>
    static string Bonito(string t)
    {
        string[] p = t.Split(' ');
        for (int i = 0; i < p.Length; i++)
            if (!p[i].EndsWith(":") && p[i] != "IA" && p[i].Length > 0) p[i] = i == 0 ? p[i].Substring(0, 1) + p[i].Substring(1).ToLower() : p[i].ToLower();
        return string.Join(" ", p);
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
