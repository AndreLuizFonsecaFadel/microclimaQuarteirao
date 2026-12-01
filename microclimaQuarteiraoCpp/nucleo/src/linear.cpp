#include "mqc/linear.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <utility>

namespace mqc
{

std::vector<double> resolveLinear
(
    std::vector<std::vector<double>> a, std::vector<double> b
)
{
    const std::size_t n = b.size();
    for (std::size_t i = 0; i < n; ++i)
    {
        a[i].push_back(b[i]);
    }
    for (std::size_t k = 0; k < n; ++k)
    {
        std::size_t piv = k;
        for (std::size_t i = k + 1; i < n; ++i)
        {
            if (std::fabs(a[i][k]) > std::fabs(a[piv][k]))
            {
                piv = i;
            }
        }
        if (std::fabs(a[piv][k]) < 1e-14)
        {
            throw std::runtime_error("jacobiana singular");
        }
        if (piv != k)
        {
            std::swap(a[k], a[piv]);
        }
        for (std::size_t i = k + 1; i < n; ++i)
        {
            const double fator = a[i][k]/a[k][k];
            if (fator == 0.0)
            {
                continue;
            }
            for (std::size_t j = k; j <= n; ++j)
            {
                a[i][j] -= fator*a[k][j];
            }
        }
    }
    std::vector<double> x(n, 0.0);
    for (std::size_t ii = n; ii-- > 0;)
    {
        double soma = 0.0;
        for (std::size_t j = ii + 1; j < n; ++j)
        {
            soma += a[ii][j]*x[j];
        }
        x[ii] = (a[ii][n] - soma)/a[ii][ii];
    }
    return x;
}

double norma(const std::vector<double>& v)
{
    double m = 0.0;
    for (double q : v)
    {
        m = std::max(m, std::fabs(q));
    }
    return m;
}

} // namespace mqc
