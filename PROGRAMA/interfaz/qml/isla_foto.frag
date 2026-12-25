#version 440
// (25-dic, estilo «Isla») LA FOTO: dos imágenes que se funden, cada una con su recorte (ya encuadrado) y las esquinas de curva continua.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float width;
    float height;
    float radio;
    float mezcla;      // 0 = la primera, 1 = la segunda
    float hayA;        // ¿ya está leída?
    float hayB;
    float oscuro;      // 0-1: se apaga
    float pie;         // 0-1: sombra abajo, para leer encima
    vec4 ra;           // qué trozo de cada una (x, y, ancho, alto; de 0 a 1)
    vec4 rb;
    vec4 base;         // el color mientras no hay foto
};
layout(binding = 1) uniform sampler2D a;
layout(binding = 2) uniform sampler2D b;
float dist(vec2 p, vec2 m, float r) {
    float s = min(m.x, m.y);
    r = min(r, s);
    float f = clamp((s - r) / max(1.0, s * 0.30), 0.0, 1.0), n = mix(2.0, 2.4, f);
    r = min(r * mix(1.0, 1.12, f), s);
    vec2 q = abs(p) - m + r, w = max(q, 0.0);
    float l = f < 0.001 ? length(w) : pow(pow(w.x, n) + pow(w.y, n), 1.0 / n);
    return min(max(q.x, q.y), 0.0) + l - r;
}
void main() {
    vec2 t = qt_TexCoord0, m = vec2(width, height) * 0.5;
    vec4 x = mix(base, texture(a, ra.xy + t * ra.zw), hayA), y = mix(base, texture(b, rb.xy + t * rb.zw), hayB);
    vec4 c = mix(x, y, mezcla);
    c.rgb *= (1.0 - oscuro) * (1.0 - pie * smoothstep(0.52, 1.0, t.y) * 0.62);
    float d = dist((t - 0.5) * vec2(width, height), m, radio);
    float o = clamp(0.5 - d / max(0.0001, fwidth(d)), 0.0, 1.0);
    fragColor = vec4(c.rgb, 1.0) * o * qt_Opacity;
}
