#version 440
// (4-dic) Un arco con puntas redondas (el avance del orbe y el aro del paso que corre), dibujado en la tarjeta de
// video. Antes eran Shape + PathAngleArc: cada cambio de angulo hacia que QQuickShape rehiciera el trazo al pulir el
// cuadro y llamara update() ahi mismo, y un QQuickWidget lo toma como OTRO cuadro 5 ms despues: MEDIDO, Trabajo.qml
// pintaba ~120 c/s mientras avanzaba (62 con los arcos escondidos). Aqui el angulo es solo un numero para la GPU.
// Se compila con  python PROGRAMA/herramientas/sombreador.py PROGRAMA/interfaz/qml/arco.frag  (con la versión de Windows ya
// compilada dentro: 23-dic, MEDIDO, su primer pintado baja de 9 ms a 0,6; los mismos píxeles)
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec4 col;        // color SIN premultiplicar (r, g, b, a)
    float width;     // tamano del item
    float height;
    float radio;     // del centro del trazo al centro del item
    float grosor;    // ancho del trazo
    float inicio;    // grados: 0 = a la derecha, crece en el sentido del reloj (como PathAngleArc)
    float barrido;   // grados que recorre (0 .. 360)
};

void main() {
    vec2 p = (qt_TexCoord0 - 0.5) * vec2(width, height);
    float d = abs(length(p) - radio);                 // distancia al trazo
    float sw = radians(clamp(barrido, 0.0, 360.0));
    if (sw < 6.2831) {                                // fuera del arco: distancia a la punta redonda mas cercana
        float a0 = radians(inicio);
        if (mod(atan(p.y, p.x) - a0, 6.2831853) > sw) {
            vec2 e0 = radio * vec2(cos(a0), sin(a0));
            vec2 e1 = radio * vec2(cos(a0 + sw), sin(a0 + sw));
            d = min(length(p - e0), length(p - e1));
        }
    }
    float cob = clamp((grosor * 0.5 - d) / max(fwidth(d), 0.0001) + 0.5, 0.0, 1.0);   // borde suave de 1 pixel
    fragColor = vec4(col.rgb * col.a, col.a) * (cob * qt_Opacity);
}
