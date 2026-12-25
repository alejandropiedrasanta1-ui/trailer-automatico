#version 440
// (25-dic, estilo «Isla») LIMPIAR UNA TOMA (IslaEscenaLimpia.qml): a la izquierda de la línea, ya limpia; a la derecha, como se grabó: con grano y
// apagada. El grano cambia con `semilla`.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float width;
    float height;
    float radio;
    float f;           // 0-1: por dónde va la línea
    float grano;       // px de cada grano
    float semilla;
    float grosor;      // px de la línea
    float mezcla;
    float hayA;
    float hayB;
    vec4 ra;
    vec4 rb;
};
layout(binding = 1) uniform sampler2D a;
layout(binding = 2) uniform sampler2D b;
float azar(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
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
    vec2 t = qt_TexCoord0, T = vec2(width, height), p = t * T;
    vec3 c = mix(mix(vec3(0.09), texture(a, ra.xy + t * ra.zw).rgb, hayA), mix(vec3(0.09), texture(b, rb.xy + t * rb.zw).rgb, hayB), mezcla);
    float g = dot(c, vec3(0.299, 0.587, 0.114)), x = f * width;
    vec2 q = floor(p / max(1.0, grano));
    float n = azar(q + semilla * 17.0) - 0.5, m = azar(q.yx * 1.3 + semilla * 31.0) - 0.5;
    vec3 s = mix(c, vec3(g), 0.42) * 0.80 + 0.045 + (n * vec3(1.0, 0.94, 1.06) + m * vec3(0.35, -0.2, 0.4)) * (0.30 - 0.16 * g);
    c = mix(c, s, clamp(0.5 + p.x - x, 0.0, 1.0));
    float l = clamp(0.5 + grosor * 0.5 - abs(p.x - x), 0.0, 1.0) * step(0.001, f) * step(f, 0.999);
    c = mix(c, vec3(1.0), l);
    float d = dist(p - T * 0.5, T * 0.5, radio);
    fragColor = vec4(c, 1.0) * clamp(0.5 - d / max(0.0001, fwidth(d)), 0.0, 1.0) * qt_Opacity;
}
