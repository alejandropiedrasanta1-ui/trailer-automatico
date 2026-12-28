#version 440
// (27-dic, mejora 3170) LAS TOMAS SE UNEN (ArmadoMomento.qml): ya en fila, se cierran en un hilo de oro (`cierra`) y el hilo se abre en el video (`t`)
// Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/armado_abre.frag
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
    float radio;
    float cierra;      // 0-1: la fila se hace hilo
    float hilo;        // px de ancho del hilo
    float altoH;       // a qué altura va
    vec4 caja;         // el video, abierto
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

void main() {
    vec2 p = qt_TexCoord0 * vec2(width, height), m = caja.zw * 0.5, c = caja.xy + m;
    float a = sale(t / 0.85), y = mix(altoH, c.y, a), h = m.y * a;
    vec2 q = p - vec2(c.x, y);
    vec4 o = vec4(0.0);
    if (t > 0.0) {
        float r = min(radio, h), d = curvo(q, vec2(m.x, max(h, 1.0)), r);
        pon(o, toma(q / caja.zw + 0.5, caja.z / caja.w), 0.5 - d);
        pon(o, oro.rgb, (0.5 - abs(d) + trazo * 0.5) * (1.0 - smoothstep(0.35, 1.0, t)));
        // el triángulo, a pluma
        float n = smoothstep(0.55, 1.25, t) * 188.0, g = min(segm(q, vec2(-20.0, -32.0), mix(vec2(-20.0, -32.0), vec2(36.0, 0.0), clamp(n / 64.5, 0.0, 1.0))),
            min(n > 64.5 ? segm(q, vec2(36.0, 0.0), mix(vec2(36.0, 0.0), vec2(-20.0, 32.0), clamp((n - 64.5) / 64.5, 0.0, 1.0))) : 999.0,
                n > 129.0 ? segm(q, vec2(-20.0, 32.0), mix(vec2(-20.0, 32.0), vec2(-20.0, -32.0), clamp((n - 129.0) / 59.0, 0.0, 1.0))) : 999.0));
        if (n > 0.0) { pon(o, vec3(0.0), (1.0 - smoothstep(0.0, 14.0, g)) * 0.25); pon(o, blanco.rgb, 0.5 - g + trazo * 0.85); }
    } else pon(o, oro.rgb, (0.5 - max(abs(p.y - altoH) - trazo * 0.6, abs(p.x - c.x) - hilo * 0.5)) * cierra);
    fragColor = o * qt_Opacity;
}
