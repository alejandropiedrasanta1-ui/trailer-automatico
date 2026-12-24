#version 440
// (23-dic) LA FOTO de las escenas del análisis (AnalisisFoto.qml), de una sola pasada: recortada a su hueco con las esquinas
// curvas, de un cuadro a otro como quien cambia el foco de la cámara (uno se deshace y el otro se aclara), acercándose despacio,
// con sombra abajo para leer encima y, si no sirve, sin color. Una de pie va entera, sobre ella misma ampliada y oscura.
// Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/analisis_foto.frag
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float width;        // tamaño del hueco
    float height;
    float radio;        // de las esquinas
    float mezcla;       // 0 = la imagen a, 1 = la imagen b
    float razonA;       // ancho / alto de cada imagen (0 = todavía no hay)
    float razonB;
    float zoomA;        // 1 = justo su hueco
    float zoomB;
    float sitioA;       // si no cabe entera de alto, qué parte: 0 lo de arriba · 1 lo de abajo
    float sitioB;
    float nieblaA;      // desenfoque, en mitades de la imagen (0 nítida · 3 un octavo)
    float nieblaB;
    float pxA;          // lo que mide de ancho cada imagen, en píxeles
    float pxB;
    float lado;         // dónde va una foto de pie: 0,5 al centro
    float velo;         // sombra de abajo, de 0 a 1 del alto
    float gris;         // 0 a color · 1 blanco y negro
    float luz;          // 1 como es
    float borde;        // ancho del borde
    vec4 colorBorde;    // (llega ya multiplicado por su transparencia)
};
layout(binding = 1) uniform sampler2D a;
layout(binding = 2) uniform sampler2D b;

vec3 toma(sampler2D s, vec2 uv, float niebla, float px, float razon) {
    if (niebla < 0.04) return texture(s, uv).rgb;
    // un disco de nueve puntos sobre la imagen ya reducida: suave, sin cuadritos
    vec2 r = 0.85 * exp2(niebla) * vec2(1.0, razon) / px;
    float n = max(0.0, niebla - 0.4);
    vec3 c = textureLod(s, uv, n).rgb * 0.20;
    c += (textureLod(s, uv + r * vec2(1.0, 0.0), n).rgb + textureLod(s, uv - r * vec2(1.0, 0.0), n).rgb
        + textureLod(s, uv + r * vec2(0.0, 1.0), n).rgb + textureLod(s, uv - r * vec2(0.0, 1.0), n).rgb) * 0.12;
    c += (textureLod(s, uv + r * vec2(0.7, 0.7), n).rgb + textureLod(s, uv - r * vec2(0.7, 0.7), n).rgb
        + textureLod(s, uv + r * vec2(0.7, -0.7), n).rgb + textureLod(s, uv - r * vec2(0.7, -0.7), n).rgb) * 0.08;
    return c;
}

vec3 cuadro(sampler2D s, float razon, float zoom, float sitio, float niebla, float px, vec2 p) {
    float r = width / max(height, 1.0);
    if (razon < 0.8 * r && razon < 1.05) {                             // de pie: entera, y a los lados ella misma, lejos y a oscuras
        float w = razon / r;
        vec2 q = vec2((p.x - lado) / w + 0.5, (p.y - 0.5) / max(zoom, 1.0) + 0.5);
        q.x = (q.x - 0.5) / max(zoom, 1.0) + 0.5;
        vec2 f = vec2(1.0, razon / r) / 1.15;
        vec3 atras = toma(s, clamp(vec2(0.5, 0.42) + (p - 0.5) * f, 0.0, 1.0), 4.3 + log2(max(px, 64.0) / 448.0), px, razon) * 0.32;
        float ed = smoothstep(0.0, 1.5 / (w * width), min(q.x, 1.0 - q.x));      // (el filo, sin dientes)
        return mix(atras, toma(s, clamp(q, 0.0, 1.0), niebla, px, razon), ed);
    }
    vec2 f = (razon > r ? vec2(r / razon, 1.0) : vec2(1.0, razon / r)) / max(zoom, 0.01);
    vec2 c = vec2(0.5, mix(f.y * 0.5, 1.0 - f.y * 0.5, sitio));
    return toma(s, clamp(c, f * 0.5, 1.0 - f * 0.5) + (p - 0.5) * f, niebla, px, razon);
}

void main() {
    vec2 tam = vec2(width, height);
    vec2 q = abs((qt_TexCoord0 - 0.5) * tam) - tam * 0.5 + radio;
    float sd = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - radio;
    float px = max(fwidth(sd), 0.0001);

    vec3 fondo = vec3(0.043, 0.067, 0.075);
    vec3 ca = razonA > 0.0 ? cuadro(a, razonA, zoomA, sitioA, nieblaA, pxA, qt_TexCoord0) : fondo;
    vec3 cb = razonB > 0.0 ? cuadro(b, razonB, zoomB, sitioB, nieblaB, pxB, qt_TexCoord0) : fondo;
    vec3 c = mix(ca, cb, mezcla);
    c = mix(c, vec3(dot(c, vec3(0.299, 0.587, 0.114))), gris) * luz;
    // la sombra de abajo: honda en el borde y sin raya donde empieza
    float s = velo > 0.0 ? clamp((qt_TexCoord0.y - (1.0 - velo)) / velo, 0.0, 1.0) : 0.0;
    c = mix(c, vec3(0.024, 0.043, 0.051), 0.92 * s * s * (3.0 - 2.0 * s));
    float bor = borde > 0.0 ? clamp((sd + borde) / px + 0.5, 0.0, 1.0) : 0.0;
    c = c * (1.0 - colorBorde.a * bor) + colorBorde.rgb * bor;
    float cob = clamp(0.5 - sd / px, 0.0, 1.0);
    fragColor = vec4(c, 1.0) * (cob * qt_Opacity);
}
