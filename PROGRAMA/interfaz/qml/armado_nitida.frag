#version 440
// (27-dic, mejora 3170) LIMPIA Y NÍTIDA (ArmadoMomento.qml): una línea recorre la toma; delante, como se grabó, con su grano y sin foco; detrás, clara.
// Después una lupa la enseña de cerca y, si el video sale en 4K, se escribe debajo
// Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/armado_nitida.frag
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
    float cuatro;      // 1 = sale en 4K
    float semilla;
    float lupa;        // px de su radio
    vec4 caja;
    vec4 mira;         // por dónde pasa la lupa, en la foto (0-1): de x, y a z, w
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

vec3 suave(vec2 p, float r, vec2 px) {
    vec3 c = toma(p, r) * 0.16;
    for (int i = 0; i < 12; i++) { float g = float(i) * 2.39996, n = sqrt((float(i) + 0.7) / 12.0); c += toma(p + vec2(cos(g), sin(g)) * n * 9.0 * px, r) * 0.07; }
    return c;
}
float parte(vec2 p, vec2 a, vec2 b, float de, float n) { float l = length(b - a), f = clamp((n - de) / l, 0.0, 1.0); return f <= 0.0 ? 999.0 : segm(p, a, mix(a, b, f)); }
void main() {
    vec2 p = qt_TexCoord0 * vec2(width, height), m = caja.zw * 0.5, c = caja.xy + m, q = p - c, v = q / caja.zw + 0.5;
    float r = caja.z / caja.w, f = smoothstep(0.7, 2.3, t), x = caja.x + caja.z * f, dentro = 0.5 - curvo(q, m, radio);
    vec4 o = vec4(0.0);
    if (dentro > 0.0) {
        vec3 L = toma(v, r), S = L;
        if (p.x > x - 1.0) {
            S = suave(v, r, 1.0 / caja.zw);
            vec2 g = floor(p / 1.6);
            float n = azar(dot(g, vec2(12.9898, 78.233)) * 0.0131 + floor(t * 12.0) * 7.7 + semilla) - 0.5, y = dot(S, vec3(0.299, 0.587, 0.114));
            S = mix(S, vec3(y), 0.30) * 0.86 + 0.02 + n * (0.17 - 0.09 * y);
        }
        pon(o, mix(L, S, clamp(0.5 + p.x - x, 0.0, 1.0)), dentro);
    }
    pon(o, blanco.rgb, (0.5 - abs(p.x - x) + trazo * 0.5) * step(0.001, f) * step(f, 0.999) * step(abs(q.y), m.y + 15.0));
    // la lupa
    float l = sale((t - 2.5) / 0.5) * (1.0 - smoothstep(4.0, 4.3, t));
    if (l > 0.0) {
        vec2 z = mix(mira.xy, mira.zw, smoothstep(2.6, 4.1, t)), cl = caja.xy + caja.zw * z, w = p - cl;
        float R = lupa * l, d = length(w);
        pon(o, vec3(0.0), (1.0 - smoothstep(R, R + 16.0, d)) * 0.35);
        pon(o, toma(z + w / (2.1 * caja.zw), r), 0.5 - d + R);
        pon(o, oro.rgb, 0.5 - abs(d - R) + trazo * 0.6);
    }
    // 4K, a pluma
    float n = cuatro * smoothstep(2.2, 3.3, t) * 62.0;
    if (n > 0.0) {
        vec2 w = p - vec2(c.x - 18.0, caja.y + caja.w + 34.0);
        float d = min(min(parte(w, vec2(0.0, 0.0), vec2(-22.0, 34.0), 0.0, n * 1.2), parte(w, vec2(-22.0, 34.0), vec2(12.0, 34.0), 40.5, n * 1.2)), parte(w, vec2(4.0, 12.0), vec2(4.0, 50.0), 0.0, n));
        d = min(d, min(parte(w, vec2(32.0, 0.0), vec2(32.0, 50.0), 0.0, n), min(parte(w, vec2(58.0, 0.0), vec2(32.0, 27.0), 0.0, n * 1.2), parte(w, vec2(40.0, 19.0), vec2(60.0, 50.0), 37.0, n * 1.2))));
        pon(o, oro.rgb, 0.5 - d + trazo * 0.6);
    }
    fragColor = o * qt_Opacity;
}
