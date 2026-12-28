#version 440
// (27-dic, mejora 3170) LA VOZ LIMPIA (ArmadoMomento.qml): una línea recorre el sonido; delante, el ruido; detrás, solo la voz, en oro donde se
// habla fuerte. Arriba, quien habla, con su anillo al paso de la línea
// Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/armado_voz.frag
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float width;
    float height;
    float t;           // s de esta pasada: lo mueve todo
    float mezcla;      // 0 = la imagen a, 1 = la imagen b
    float razonA;      // ancho / alto (0 = todavía no hay)
    float razonB;
    float trazo;       // px de las líneas
    float semilla;     // cada voz, su frase
    vec4 cara;         // x, y y radio del retrato; w = el del anillo
    vec4 banda;        // x, y (el centro), ancho y medio alto de las barras
    vec4 oro;
    vec4 blanco;
};
layout(binding = 1) uniform sampler2D a;
layout(binding = 2) uniform sampler2D b;
float azar(float n) { return fract(sin(n * 127.1) * 43758.5453); }
// un ruido suave de -1 a 1; `k` = cuál
float ruido(float k, float u) { float i = floor(u), f = fract(u); f = f * f * (3.0 - 2.0 * f); return mix(azar(i + k * 57.0), azar(i + 1.0 + k * 57.0), f) * 2.0 - 1.0; }
float sale(float x) { x = 1.0 - clamp(x, 0.0, 1.0); return 1.0 - x * x * x * x; }                      // llega rápido y se posa
float pasa(float x) { x = clamp(x, 0.0, 1.0) - 1.0; return 1.0 + 2.2 * x * x * x + 1.2 * x * x; }     // se pasa un poco y vuelve
float segm(vec2 p, vec2 a, vec2 b) { vec2 q = p - a, w = b - a; return length(q - w * clamp(dot(q, w) / max(dot(w, w), 0.0001), 0.0, 1.0)); }
float curvo(vec2 q, vec2 m, float r) { vec2 w = abs(q) - m + r; return length(max(w, 0.0)) + min(max(w.x, w.y), 0.0) - r; }
// el punto de la imagen que llena un hueco de proporción r; una de pie en un hueco acostado, un poco más arriba (ahí están las caras)
vec2 recorte(float razon, float r, vec2 p) {
    vec2 f = razon > r ? vec2(r / razon, 1.0) : vec2(1.0, razon / r), c = vec2(0.5, razon < 0.9 && r > 1.0 ? 0.36 : 0.5);
    return clamp(clamp(c, f * 0.5, 1.0 - f * 0.5) + (p - 0.5) * f, 0.0, 1.0);
}
vec3 toma(vec2 p, float r) {
    vec3 A = razonA > 0.0 ? texture(a, recorte(razonA, r, p)).rgb : vec3(0.05), B = razonB > 0.0 ? texture(b, recorte(razonB, r, p)).rgb : vec3(0.05);
    return mix(A, B, mezcla);
}
void pon(inout vec4 o, vec3 c, float f) { f = clamp(f, 0.0, 1.0); o = vec4(c * f + o.rgb * (1.0 - f), f + o.a * (1.0 - f)); }      // encima, ya multiplicado

float frase(float k) {
    float s = semilla * 2.37;
    return clamp(max(0.0, sin(k * 0.33 + s) * 0.5 + sin(k * 0.11 + 1.0 + s * 1.7) * 0.6 + 0.25) * (0.6 + 0.4 * sin(k * 1.7 + s * 0.6)), 0.06, 1.0);
}
void main() {
    vec2 p = qt_TexCoord0 * vec2(width, height), q = p - cara.xy;
    vec4 o = vec4(0.0);
    float f = smoothstep(1.1, 3.0, t), cor = banda.x + (banda.z + 90.0) * f, llega = sale(t / 0.6);
    // las barras
    float paso = banda.z / 74.0, k = floor((p.x - banda.x) / paso);
    if (k >= 0.0 && k < 74.0 && abs(p.y - banda.y) < banda.w * 1.25) {
        float x = banda.x + (k + 0.5) * paso, v = frase(k) * (0.84 + 0.16 * sin(t * 7.0 + k * 0.6));
        float sucio = max(v * 0.8, 0.22 + 0.55 * abs(ruido(mod(k, 6.0), t * 8.0 + k * 3.1))) * 0.87;
        float lim = f <= 0.0 ? 0.0 : clamp((cor - x) / 80.0, 0.0, 1.0), h = banda.w * mix(sucio, v, pasa(lim)) * llega;
        float d = length(vec2(p.x - x, max(abs(p.y - banda.y) - h, 0.0))) - 0.19 * paso;
        pon(o, mix(vec3(0.40), mix(blanco.rgb, oro.rgb, smoothstep(0.42, 0.48, v)), smoothstep(0.0, 0.8, lim)), (0.5 - d) * llega);
    }
    // la línea que limpia
    float ve = smoothstep(1.0, 1.2, t) * (1.0 - smoothstep(banda.x + banda.z - 10.0, banda.x + banda.z + 30.0, cor));
    pon(o, blanco.rgb, (0.5 - abs(p.x - cor) + trazo * 0.5) * ve * step(abs(p.y - banda.y), banda.w * 1.2));
    // quien habla: sin color hasta que se oye bien; luego late con su voz
    float late = 1.0 + 0.035 * max(0.0, sin(t * 7.0)) * smoothstep(2.6, 3.2, t), r = cara.z * late;
    vec3 c = toma(q / (2.0 * r) + 0.5, 1.0);
    pon(o, mix(vec3(dot(c, vec3(0.299, 0.587, 0.114))) * 0.8, c, 0.15 + 0.85 * f), (0.5 - length(q) + r) * llega);
    float a = atan(q.x, -q.y) / 6.2831853; a = a < 0.0 ? a + 1.0 : a;
    pon(o, vec3(1.0), (0.5 - abs(length(q) - cara.w) + trazo * 0.5) * 0.13 * llega);
    pon(o, oro.rgb, (0.5 - abs(length(q) - cara.w) + trazo * 0.5) * clamp((f - a) * 6.2831853 * cara.w + 0.5, 0.0, 1.0) * step(0.001, f));
    fragColor = o * qt_Opacity;
}
