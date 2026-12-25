#version 440
// (24-dic, la persona: «menos texto, motion graphics») LA FOTO DE LAS DEMOSTRACIONES (FotoDemo.qml): una foto pequeña con las
// esquinas curvas y lo que le pasa antes de que un ajuste la arregle: ruido, desenfoque, movida, a cuadritos, otra luz. Todo de
// una pasada, sin capas ni máscaras. «corte»: a su izquierda la foto ya está arreglada (0 = nada, 1 = entera).
// Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/foto_demo.frag
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float width;        // tamaño del hueco
    float height;
    float radio;        // de las esquinas
    float razon;        // ancho / alto de la foto
    float px;           // lo que mide de ancho la foto, en píxeles
    float zoom;         // 1 = llena su hueco
    float sx;           // qué parte queda al centro, de 0 a 1
    float sy;
    float borroso;      // radio del desenfoque, en puntos del hueco
    float estela;       // cuánto se arrastra hacia la izquierda, en puntos
    float bloque;       // lado de cada cuadrito, en puntos (0 = ninguno)
    float grano;        // ruido, de 0 a 1
    float semilla;      // qué ruido
    float luz;          // 1 = como es
    float gris;         // 0 a color · 1 blanco y negro
    float corte;
    float fa;           // si es una franja de una foto mayor: de dónde a dónde (de 0 a 1, de arriba abajo)
    float fb;
    float rf;           // ancho / alto de esa foto entera (0 = no es una franja)
    vec4 tinte;         // el color de la luz y cuánto (a), sin premultiplicar
};
layout(binding = 1) uniform sampler2D src;

float azar(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233)) + semilla * 3.7) * 43758.5453); }

void main() {
    vec2 tam = vec2(width, height);
    vec2 q = abs((qt_TexCoord0 - 0.5) * tam) - tam * 0.5 + radio;
    float sd = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - radio;
    float cob = clamp(0.5 - sd / max(fwidth(sd), 0.0001), 0.0, 1.0);

    // el trozo de la foto que llena el hueco
    float r = rf > 0.0 ? rf : width / max(height, 1.0);
    vec2 f = (razon > r ? vec2(r / razon, 1.0) : vec2(1.0, razon / r)) / max(zoom, 0.01);
    vec2 c0 = clamp(vec2(sx, sy), f * 0.5, 1.0 - f * 0.5);
    float mal = qt_TexCoord0.x < corte ? 0.0 : 1.0;           // a la izquierda del corte, ya arreglada
    vec2 p = qt_TexCoord0;
    if (bloque > 0.5 && mal > 0.5) p = (floor(p * tam / bloque) + 0.5) * bloque / tam;
    if (rf > 0.0) p.y = mix(fa, fb, p.y);
    vec2 uv = c0 + (p - 0.5) * f;
    vec2 punto = f / tam;                                     // un punto del hueco, en la foto
    float base = log2(max(1.0, punto.x * px));                // la foto es mayor que el hueco: su copia reducida

    vec3 c;
    if (borroso * mal > 0.25) {                               // un disco de 21 puntos sobre la copia reducida
        c = vec3(0.0);
        float lod = base + max(0.0, log2(borroso * 0.42));
        for (int i = 0; i < 21; i++) {
            float a = float(i) * 2.39996, d = sqrt((float(i) + 0.5) / 21.0) * borroso;
            c += textureLod(src, clamp(uv + vec2(cos(a), sin(a)) * d * punto, 0.002, 0.998), lod).rgb;
        }
        c /= 21.0;
    } else if (estela * mal > 0.5) {                          // copias hacia la izquierda, cada vez más flojas
        c = vec3(0.0);
        float suma = 0.0;
        for (int i = 0; i < 18; i++) {
            float k = float(i) / 17.0, w = 1.0 - 0.78 * k;
            c += texture(src, clamp(uv + vec2(k * estela * punto.x, 0.0), 0.002, 0.998)).rgb * w;
            suma += w;
        }
        c /= suma;
    } else c = texture(src, clamp(uv, 0.002, 0.998)).rgb;

    c = mix(c, c * tinte.rgb * 1.35 + tinte.rgb * 0.06, tinte.a) * luz;
    if (grano * mal > 0.004) {                                // más en lo oscuro, como en la cámara
        vec2 celda = floor(qt_TexCoord0 * tam / max(1.0, width / 190.0));
        float n = azar(celda) - 0.5, m = azar(celda + 31.0) - 0.5;
        float osc = 1.0 - 0.55 * dot(c, vec3(0.299, 0.587, 0.114));
        c += grano * osc * vec3(n + m * 0.55, n - m * 0.35, n + m * 0.75) * 0.44;
    }
    c = clamp(c, 0.0, 1.0);
    c = mix(c, vec3(dot(c, vec3(0.299, 0.587, 0.114))), gris);
    fragColor = vec4(c, 1.0) * (cob * qt_Opacity);
}
