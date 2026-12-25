#version 440
// (25-dic, estilo «Isla») EL HILO DEL AVANCE, el mismo en la pieza estirada (en barras, como una onda) y en la abierta (una línea): «onda» lo lleva de
// una a la otra. Lo ya hecho, blanco; lo que falta, apagado. Se mueve solo si «vida» > 0.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float width;
    float height;
    float n;           // cuántas barras
    float grosor;      // px de cada barra
    float linea;       // px de alto de la línea
    float t;           // s
    float vida;        // 0-1
    float avance;      // 0-1
    float onda;        // 0 línea, 1 barras
    vec4 hecho;
    vec4 falta;
};
void main() {
    vec2 p = qt_TexCoord0 * vec2(width, height);
    float paso = width / n, i = clamp(floor(p.x / paso), 0.0, n - 1.0), sep = smoothstep(0.0, 0.45, onda), alto = smoothstep(0.2, 1.0, onda);
    float base = abs(sin(i * 0.72 + 0.6) * cos(i * 0.27 + 0.4));
    float mueve = abs(sin(i * 0.72 + t * 3.1) * cos(i * 0.27 - t * 1.4));
    float h = mix(linea, (0.12 + 0.88 * mix(base, mueve, vida)) * height, alto);
    vec2 b = vec2(mix(paso * 0.5 + 0.6, grosor * 0.5, sep), max(h, mix(linea, grosor, sep)) * 0.5), q = vec2(p.x - (i + 0.5) * paso, p.y - height * 0.5);
    float r = min(mix(0.0, grosor * 0.5, sep), b.y);
    vec2 m = abs(q) - b + r;
    float d = length(max(m, 0.0)) + min(max(m.x, m.y), 0.0) - r, e = max(0.0001, fwidth(q.y));
    // las dos puntas de la línea, redondas
    vec2 z = abs(vec2(p.x - width * 0.5, q.y)) - vec2(width * 0.5, linea * 0.5) + linea * 0.5;
    float D = length(max(z, 0.0)) + min(max(z.x, z.y), 0.0) - linea * 0.5;
    float o = clamp(0.5 - d / e, 0.0, 1.0) * mix(clamp(0.5 - D / e, 0.0, 1.0), 1.0, sep);
    float x = mix(clamp(0.5 + (max(avance * width, linea) - p.x) / e, 0.0, 1.0), smoothstep(-0.5, 0.5, avance * n - i - 0.5), sep);
    vec4 c = mix(falta, hecho, x);
    fragColor = vec4(c.rgb * c.a, c.a) * o * qt_Opacity;
}
