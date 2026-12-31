#version 440
// (31-dic, mejora 3308) SONIDOS Y LUCES (ArmadoMomento.qml): tres golpes, cada uno más fuerte. Con cada uno la toma salta, una luz la cruza
// y su borde se va en ondas; debajo, el sonido se levanta donde sonó y ahí se queda
// Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/armado_golpe.frag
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
    float semilla;
    float anchoL;
    float altoL;
    vec4 caja;
    vec4 oro;
    vec4 blanco;
};
layout(binding = 1) uniform sampler2D a;
layout(binding = 2) uniform sampler2D b;
float sale(float x) { x = 1.0 - clamp(x, 0.0, 1.0); return 1.0 - x * x * x * x; }                      // llega rápido y se posa
float pasa(float x) { x = clamp(x, 0.0, 1.0) - 1.0; return 1.0 + 2.2 * x * x * x + 1.2 * x * x; }     // se pasa un poco y vuelve
float va(float a, float b, float x) { return smoothstep(a, b, x); }
float curvo(vec2 q, vec2 m, float r) { vec2 w = abs(q) - m + r; return length(max(w, 0.0)) + min(max(w.x, w.y), 0.0) - r; }
// el punto de la imagen que llena un hueco de proporción r; una de pie en un hueco acostado, un poco más arriba (ahí están las caras)
vec2 recorte(float razon, float r, vec2 p) {
    vec2 f = razon > r ? vec2(r / razon, 1.0) : vec2(1.0, razon / r), c = vec2(0.5, razon < 0.9 && r > 1.0 ? 0.36 : 0.5);
    return clamp(clamp(c, f * 0.5, 1.0 - f * 0.5) + (p - 0.5) * f, 0.0, 1.0);
}
void pon(inout vec4 o, vec3 c, float f) { f = clamp(f, 0.0, 1.0); o = vec4(c * f + o.rgb * (1.0 - f), f + o.a * (1.0 - f)); }      // encima, ya multiplicado
vec3 toma(vec2 p, float r) {
    vec3 A = razonA > 0.0 ? texture(a, recorte(razonA, r, p)).rgb : vec3(0.05), B = razonB > 0.0 ? texture(b, recorte(razonB, r, p)).rgb : vec3(0.05);
    return mix(A, B, mezcla);
}

float azar(float n) { return fract(sin(n * 127.1) * 43758.5453); }
void main() {
    vec2 p = qt_TexCoord0 * vec2(width, height), m = caja.zw * 0.5, q = p - caja.xy - m;
    vec3 cuando = vec3(0.75, 1.65, 2.60), fuerza = vec3(0.55, 0.72, 1.0);
    float salta = 0.0, luz = 0.0;
    vec4 o = vec4(0.0);
    for (int i = 0; i < 3; i++) {
        float s = t - cuando[i], f = fuerza[i];
        if (s < 0.0) continue;
        salta += f * exp(-s * 6.5) * min(1.0, s * 30.0);
        luz += f * exp(-s * 5.0);
        // las ondas: el propio borde, que se va
        for (int j = 0; j < 3; j++) {
            float x = (s - float(j) * 0.10) / 1.05;
            if (x <= 0.0 || x >= 1.0) continue;
            float lejos = (36.0 + 22.0 * f) * sale(x);
            pon(o, mix(blanco.rgb, oro.rgb, 0.25 + 0.75 * f), (trazo * 0.5 + 0.4 - abs(curvo(q, m + lejos, radio + lejos))) * f * (1.0 - x) * (0.75 - 0.2 * float(j)));
        }
    }
    float e = 1.0 + 0.045 * salta, d = curvo(q / e, m, radio) * e;
    vec2 u = q / (caja.zw * e) + 0.5;
    vec3 c = toma((u - 0.5) / (1.02 + 0.05 * salta) + 0.5, caja.z / caja.w);
    // la luz del golpe: entra por una esquina y otra, cálida
    vec2 foco = t < cuando.y ? vec2(0.02, 0.05) : t < cuando.z ? vec2(0.98, 0.10) : vec2(0.5, 0.0);
    c = 1.0 - (1.0 - c) * (1.0 - luz * mix(vec3(1.0), oro.rgb, 0.8) * 0.85 * exp(-2.1 * length((u - foco) * vec2(1.0, 0.75))));
    c += 0.16 * salta;
    pon(o, min(c, 1.0), 0.5 - d);
    // el sonido de debajo
    vec2 w = p - vec2(width * 0.5, altoL);
    float paso = 9.0, n = floor(w.x / paso + 0.5), x0 = n * paso, ax = x0 / anchoL + 0.5;
    if (ax > 0.0 && ax < 1.0) {
        float alto = 2.0 + 5.0 * azar(n + semilla * 13.0), mio = 0.0;
        for (int i = 0; i < 3; i++) {
            float s = t - cuando[i], z = (ax - (0.2 + 0.3 * float(i))) * anchoL / 34.0;
            float g = exp(-z * z) * step(0.0, s) * fuerza[i];
            alto += g * 52.0 * (0.45 + 0.55 * azar(n * 1.7 + float(i))) * (pasa(s / 0.35) * (0.62 + 0.38 * exp(-s * 3.0)));
            mio = max(mio, g);
        }
        float pasada = va(0.0, 0.012, t / 3.35 - ax);                                                     // lo que ya sonó, encendido
        vec3 k = mix(vec3(0.34), mix(blanco.rgb, oro.rgb, clamp(mio * 1.8, 0.0, 1.0)), pasada);
        pon(o, k, 0.5 - curvo(w - vec2(x0, 0.0), vec2(1.7, alto), 1.7));
    }
    fragColor = o * qt_Opacity;
}
