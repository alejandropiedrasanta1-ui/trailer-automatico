#version 440
// (22-dic) Un cuadro con esquinas curvas para las escenas del armado (ArmadoCuadro.qml): recorta la imagen a su hueco,
// pasa de una a otra, se acerca, pierde el color y lleva su borde, todo en la tarjeta de video y de UNA pasada: sin capas
// (`layer`) ni máscaras, que en un QQuickWidget cuestan un dibujo aparte por cada foto.
// Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/armado_cuadro.frag  (lleva dentro la versión
// de Windows ya compilada: sin ella, la primera foto paraba la ventana 13-25 ms)
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float width;        // tamano del item
    float height;
    float radio;        // de las esquinas
    float mezcla;       // 0 = la imagen a, 1 = la imagen b
    float razonA;       // ancho / alto de cada imagen (0 = todavia no hay)
    float razonB;
    float zoomA;        // 1 = justo su hueco
    float zoomB;
    float entera;       // 1 = una imagen de pie en un hueco acostado se ve ENTERA, con ella misma detras, oscura
    float gris;         // 0 = color, 1 = blanco y negro
    float luz;          // 1 = como es
    float borde;        // ancho del borde
    vec4 colorBorde;    // los colores llegan ya multiplicados por su transparencia (asi los manda ShaderEffect)
    vec4 fondo;
    vec4 tinte;
    float desenfoca;    // cuánto se va el foco a medio cambio de una imagen a otra (0 = nada)
};
layout(binding = 1) uniform sampler2D a;
layout(binding = 2) uniform sampler2D b;

// el punto de la imagen que toca: recortada al hueco; una imagen de pie, un poco mas arriba (ahi estan las caras)
vec2 recorte(float razon, float zoom, float r, vec2 p) {
    vec2 f = razon > r ? vec2(r / razon, 1.0) : vec2(1.0, razon / r);
    vec2 c = vec2(0.5, razon < 0.9 && r > 1.0 ? 0.36 : 0.5);
    f /= max(zoom, 0.01);
    return clamp(c, f * 0.5, 1.0 - f * 0.5) + (p - 0.5) * f;
}

// ese punto, con el foco ido: un disco de nueve sobre la imagen reducida
vec3 foco(sampler2D s, vec2 uv, float n) {
    if (n < 0.05) return texture(s, uv).rgb;
    vec2 r = 1.1 * exp2(n) * max(fwidth(uv), vec2(0.00001));
    float b = max(0.0, n - 0.3);
    vec3 c = texture(s, uv, b).rgb * 0.20;
    c += (texture(s, uv + r * vec2(1.0, 0.0), b).rgb + texture(s, uv - r * vec2(1.0, 0.0), b).rgb
        + texture(s, uv + r * vec2(0.0, 1.0), b).rgb + texture(s, uv - r * vec2(0.0, 1.0), b).rgb) * 0.12;
    c += (texture(s, uv + r * vec2(0.7, 0.7), b).rgb + texture(s, uv - r * vec2(0.7, 0.7), b).rgb
        + texture(s, uv + r * vec2(0.7, -0.7), b).rgb + texture(s, uv - r * vec2(0.7, -0.7), b).rgb) * 0.08;
    return c;
}

void main() {
    vec2 tam = vec2(width, height);
    float niebla = desenfoca * 4.0 * mezcla * (1.0 - mezcla);
    float r = width / max(height, 1.0);
    vec2 q = abs((qt_TexCoord0 - 0.5) * tam) - tam * 0.5 + radio;
    float sd = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - radio;
    float px = max(fwidth(sd), 0.0001);

    vec3 ca = fondo.rgb, cb = fondo.rgb;
    if (razonA > 0.0) {
        // un hueco mucho mas ancho que su imagen (una toma larga en la linea) la repite a lo largo, como en un editor: una
        // sola, recortada, era una banda borrosa. La raya oscura entre una y otra tapa el salto
        vec2 p = qt_TexCoord0;
        float ra = r, junta = 0.0;
        if (r > 2.6 * razonA && entera < 0.5 && razonB <= 0.0) {
            float n = floor(r / razonA + 0.5), u = p.x * n;
            p.x = fract(u);
            ra = r / n;
            float d = min(p.x, 1.0 - p.x) * width / n;
            junta = u > 0.5 && u < n - 0.5 ? 1.0 - clamp(d / px - 0.6, 0.0, 1.0) : 0.0;
        }
        ca = foco(a, recorte(razonA, zoomA, ra, p), niebla) * (1.0 - 0.72 * junta);
        if (entera > 0.5 && razonA < 0.8 * r) {
            float x = (qt_TexCoord0.x - 0.5) * r / razonA;
            ca = abs(x) < 0.5 ? foco(a, vec2(x, qt_TexCoord0.y - 0.5) / max(zoomA, 1.0) + 0.5, niebla)
                              : texture(a, recorte(razonA, zoomA * 1.1, r, qt_TexCoord0), 4.5).rgb * 0.26;
        }
    }
    if (razonB > 0.0) {
        cb = foco(b, recorte(razonB, zoomB, r, qt_TexCoord0), niebla);
        if (entera > 0.5 && razonB < 0.8 * r) {
            float x = (qt_TexCoord0.x - 0.5) * r / razonB;
            cb = abs(x) < 0.5 ? foco(b, vec2(x, qt_TexCoord0.y - 0.5) / max(zoomB, 1.0) + 0.5, niebla)
                              : texture(b, recorte(razonB, zoomB * 1.1, r, qt_TexCoord0), 4.5).rgb * 0.26;
        }
    }
    vec3 c = mix(ca, cb, mezcla);
    c = mix(c, vec3(dot(c, vec3(0.299, 0.587, 0.114))), gris) * luz;
    c = c * (1.0 - tinte.a) + tinte.rgb;
    float bor = borde > 0.0 ? clamp((sd + borde) / px + 0.5, 0.0, 1.0) : 0.0;
    c = c * (1.0 - colorBorde.a * bor) + colorBorde.rgb * bor;
    float cob = clamp(0.5 - sd / px, 0.0, 1.0);
    fragColor = vec4(c, 1.0) * (cob * qt_Opacity);
}
