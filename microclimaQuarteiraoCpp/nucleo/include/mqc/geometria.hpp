#pragma once

// Recorte de faces em quatro quadrantes. Porte de
// geometria/quadrantes_superficie.py (oraculo: tag oraculo-python-v1).
// Indice do quadrante: 2*ix + iy, com ix = 0 para x < xCentro e ix = 1 para
// x >= xCentro; idem para y.

#include <array>
#include <vector>

namespace mqc
{

using Ponto = std::array<double, 3>;
using Poligono = std::vector<Ponto>;

// Area de um poligono planar, por leque a partir do primeiro vertice
double area(const Poligono& poligono);

// Sutherland-Hodgman: mantem o lado em que lado*(coord[eixo]-limite) >= 0,
// com lado = +1 ou -1
Poligono recorta(const Poligono& poligono, int eixo, double limite, int lado);

// Orelhas (ear clipping) projetadas no plano dominante da normal.
// Lanca std::invalid_argument se a face for degenerada ou auto-intersectante.
std::vector<Poligono> triangula(const Poligono& vertices);

// Soma das areas dos triangulos de triangula(vertices)
double areaTriangulada(const Poligono& vertices);

// Fracao da area da face em cada quadrante. Lanca std::invalid_argument se a
// geometria for invalida, a area nula ou a soma dos recortes divergir da area.
std::array<double, 4> fracoes
(
    const Poligono& vertices, double xCentro, double yCentro
);

} // namespace mqc
