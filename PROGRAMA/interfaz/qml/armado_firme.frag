#version 440
// (27-dic, mejora 3170) SIN TEMBLOR (ArmadoMomento.qml): la toma tiembla dentro de su cuadro, las esquinas la agarran y se vuelven de oro, y su pulso,
// debajo, se queda en una línea quieta. Todo de una pasada: la ventana solo mueve `t`
// Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/armado_firme.frag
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
    float anchoL;      // la línea del pulso: su ancho y su altura en la escena
    float altoL;
    float sigue;       // 1 = viene de otra toma: la línea de oro de antes se va
    vec4 caja;         // la foto: x, y, ancho, alto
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

float tiembla(float s) { return smoothstep(0.0, 0.4, s) * (1.0 - smoothstep(1.7, 2.6, s)); }
float pulso(float u) {
    float s = t - (1.0 - u) * 1.3;      // a la derecha, ahora; hacia la izquierda, lo de antes
    return 34.0 * tiembla(s) * (ruido(0.0, s * 9.0) * 0.6 + ruido(5.0, s * 23.0) * 0.8) * min(1.0, u * 14.0) * min(1.0, (1.0 - u) * 16.0);
}
void main() {
    vec2 T = vec2(width, height), p = qt_TexCoord0 * T, m = caja.zw * 0.5, c = caja.xy + m, q = p - c;
    float k = tiembla(t), g = k * 0.026 * ruido(2.0, t * 7.0);
    vec2 s = k * vec2(24.0 * ruido(0.0, t * 9.0), 15.0 * ruido(1.0, t * 9.0));
    vec4 o = vec4(0.0);
    // la foto: su cuadro no se mueve; lo que se grabó, sí
    vec2 v = (mat2(cos(g), sin(g), -sin(g), cos(g)) * q + s) / (1.15 * caja.zw) + 0.5;
    pon(o, toma(v, caja.z / caja.w), 0.5 - curvo(q, m, radio));
    // las cuatro esquinas: van con el temblor y, al agarrarla, se cierran y se vuelven de oro
    float e = pasa((t - 2.3) / 0.65), l = smoothstep(2.35, 2.9, t);
    vec2 w = abs(q - s * 0.5) - (m + 11.0 + 20.0 * (1.0 - e));
    float d = min(segm(w, vec2(-30.0, 0.0), vec2(0.0)), segm(w, vec2(0.0, -30.0), vec2(0.0))) - trazo * 0.5;
    pon(o, mix(blanco.rgb, oro.rgb, l), (0.5 - d) * smoothstep(0.25, 0.7, t) * 0.95);
    // el pulso
    float u = (p.x - c.x) / anchoL + 0.5, f = smoothstep(2.6, 3.5, t) * 1.03;
    if (u > -0.02 && u < 1.02 && abs(p.y - altoL) < 60.0) {
        float h = 1.0 / anchoL, y = pulso(u), y2 = (pulso(u + h) - pulso(u - h)) * 0.5;
        float r = abs(p.y - altoL - y) / sqrt(1.0 + y2 * y2) - trazo * 0.5, hasta = sale((t - 0.1) / 1.0);
        float ver = clamp((hasta - u) * anchoL, 0.0, 1.0) * step(0.0, u) * step(u, 1.0);
        pon(o, mix(blanco.rgb, oro.rgb, smoothstep(u - 0.03, u + 0.005, f)), (0.5 - r) * ver * 0.95);
        float vieja = sigue * (1.0 - smoothstep(0.0, 0.3, t));
        pon(o, oro.rgb, (0.5 - abs(p.y - altoL) + trazo * 0.5) * vieja * step(0.0, u) * step(u, 1.0));
        pon(o, oro.rgb, (0.5 + 5.0 - length(vec2((u - f) * anchoL, p.y - altoL))) * step(0.004, f) * (1.0 - smoothstep(0.97, 1.02, f)));
    }
    fragColor = o * qt_Opacity;
}
