#include "mqc/geometria.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace mqc
{

double area(const Poligono& poligono)
{
    if (poligono.size() < 3)
    {
        return 0.0;
    }
    const Ponto& origem = poligono[0];
    double total = 0.0;
    for (std::size_t i = 1; i + 1 < poligono.size(); ++i)
    {
        Ponto a, b;
        for (int j = 0; j < 3; ++j)
        {
            a[j] = poligono[i][j] - origem[j];
            b[j] = poligono[i + 1][j] - origem[j];
        }
        const double c0 = a[1]*b[2] - a[2]*b[1];
        const double c1 = a[2]*b[0] - a[0]*b[2];
        const double c2 = a[0]*b[1] - a[1]*b[0];
        total += 0.5*std::sqrt(c0*c0 + c1*c1 + c2*c2);
    }
    return total;
}

Poligono recorta(const Poligono& poligono, int eixo, double limite, int lado)
{
    Poligono saida;
    if (poligono.empty())
    {
        return saida;
    }
    Ponto anterior = poligono.back();
    bool dentroAnterior = lado*(anterior[eixo] - limite) >= 0;
    for (const Ponto& atual : poligono)
    {
        const bool dentroAtual = lado*(atual[eixo] - limite) >= 0;
        if (dentroAtual != dentroAnterior)
        {
            const double frac =
                (limite - anterior[eixo])/(atual[eixo] - anterior[eixo]);
            Ponto p;
            for (int i = 0; i < 3; ++i)
            {
                p[i] = anterior[i] + frac*(atual[i] - anterior[i]);
            }
            saida.push_back(p);
        }
        if (dentroAtual)
        {
            saida.push_back(atual);
        }
        anterior = atual;
        dentroAnterior = dentroAtual;
    }
    return saida;
}

namespace
{

struct Ponto2
{
    double x, y;
};

double cruz2(const Ponto2& a, const Ponto2& b, const Ponto2& c)
{
    return (b.x - a.x)*(c.y - a.y) - (b.y - a.y)*(c.x - a.x);
}

} // namespace

std::vector<Poligono> triangula(const Poligono& vertices)
{
    const std::size_t n = vertices.size();
    double normal[3] = {0.0, 0.0, 0.0};
    for (std::size_t i = 0; i < n; ++i)
    {
        const Ponto& p = vertices[i];
        const Ponto& q = vertices[(i + 1) % n];
        normal[0] += p[1]*q[2] - p[2]*q[1];
        normal[1] += p[2]*q[0] - p[0]*q[2];
        normal[2] += p[0]*q[1] - p[1]*q[0];
    }
    int eixo = 0;
    for (int i = 1; i < 3; ++i)
    {
        if (std::fabs(normal[i]) > std::fabs(normal[eixo]))
        {
            eixo = i;
        }
    }
    int e[2];
    for (int i = 0, k = 0; i < 3; ++i)
    {
        if (i != eixo)
        {
            e[k++] = i;
        }
    }
    std::vector<Ponto2> pontos;
    for (const Ponto& p : vertices)
    {
        pontos.push_back({p[e[0]], p[e[1]]});
    }

    double soma = 0.0;
    for (std::size_t i = 0; i < n; ++i)
    {
        const Ponto2& a = pontos[i];
        const Ponto2& b = pontos[(i + 1) % n];
        soma += a.x*b.y - b.x*a.y;
    }
    if (std::fabs(soma) < 1e-14)
    {
        throw std::invalid_argument("face com projecao degenerada");
    }
    const double sinal = soma > 0 ? 1.0 : -1.0;
    const double eps = 1e-12*std::fabs(soma);

    std::vector<std::size_t> indices(n);
    for (std::size_t i = 0; i < n; ++i)
    {
        indices[i] = i;
    }
    std::vector<Poligono> triangulos;
    while (indices.size() > 3)
    {
        const std::size_t m = indices.size();
        bool achou = false;
        for (std::size_t pos = 0; pos < m; ++pos)
        {
            const std::size_t anterior = indices[(pos + m - 1) % m];
            const std::size_t atual = indices[pos];
            const std::size_t seguinte = indices[(pos + 1) % m];
            const Ponto2& a = pontos[anterior];
            const Ponto2& b = pontos[atual];
            const Ponto2& c = pontos[seguinte];
            if (sinal*cruz2(a, b, c) <= eps)
            {
                continue;
            }
            bool contem = false;
            for (std::size_t k : indices)
            {
                if (k == anterior || k == atual || k == seguinte)
                {
                    continue;
                }
                const Ponto2& pk = pontos[k];
                if
                (
                    sinal*cruz2(a, b, pk) >= -eps
                 && sinal*cruz2(b, c, pk) >= -eps
                 && sinal*cruz2(c, a, pk) >= -eps
                )
                {
                    contem = true;
                    break;
                }
            }
            if (contem)
            {
                continue;
            }
            triangulos.push_back
            (
                {vertices[anterior], vertices[atual], vertices[seguinte]}
            );
            indices.erase(indices.begin() + pos);
            achou = true;
            break;
        }
        if (!achou)
        {
            throw std::invalid_argument
            (
                "face nao triangulavel: degenerada ou auto-intersectante"
            );
        }
    }
    triangulos.push_back
    (
        {vertices[indices[0]], vertices[indices[1]], vertices[indices[2]]}
    );
    return triangulos;
}

double areaTriangulada(const Poligono& vertices)
{
    double total = 0.0;
    for (const Poligono& tri : triangula(vertices))
    {
        total += area(tri);
    }
    return total;
}

std::array<double, 4> fracoes
(
    const Poligono& vertices, double xCentro, double yCentro
)
{
    bool finito = vertices.size() >= 3
        && std::isfinite(xCentro) && std::isfinite(yCentro);
    for (const Ponto& p : vertices)
    {
        for (double x : p)
        {
            finito = finito && std::isfinite(x);
        }
    }
    if (!finito)
    {
        throw std::invalid_argument("geometria invalida");
    }

    const std::vector<Poligono> triangulos = triangula(vertices);
    double total = 0.0;
    for (const Poligono& tri : triangulos)
    {
        total += area(tri);
    }
    if (total <= 0)
    {
        throw std::invalid_argument("face com area nula");
    }

    std::array<double, 4> areas = {0.0, 0.0, 0.0, 0.0};
    for (const Poligono& tri : triangulos)
    {
        for (int ix = 0; ix < 2; ++ix)
        {
            const int sx = ix == 0 ? -1 : 1;
            for (int iy = 0; iy < 2; ++iy)
            {
                const int sy = iy == 0 ? -1 : 1;
                areas[2*ix + iy] +=
                    area(recorta(recorta(tri, 0, xCentro, sx), 1, yCentro, sy));
            }
        }
    }
    const double soma = areas[0] + areas[1] + areas[2] + areas[3];
    // Mesmo criterio do math.isclose(rel_tol=1e-8, abs_tol=1e-12)
    const double tol = std::max
    (
        1e-8*std::max(std::fabs(soma), std::fabs(total)), 1e-12
    );
    if (!(std::fabs(soma - total) <= tol))
    {
        throw std::invalid_argument
        (
            "face degenerada sobre plano de corte ou area inconsistente"
        );
    }
    for (double& a : areas)
    {
        a /= soma;
    }
    return areas;
}

} // namespace mqc
