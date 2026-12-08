// Saida JSON: o texto tem de ser igual, byte a byte, ao do json.dumps do
// Python (referencias geradas por verificacao/termica/gera_referencia_json_cpp.py).

#include "mqc/saida_json.hpp"
#include "teste_minimo.hpp"

#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <sstream>
#include <stdexcept>
#include <string>

namespace
{

const std::string dados = MQC_DIR_DADOS;

std::string leArquivo(const std::string& nome)
{
    std::ifstream arq(dados + "/" + nome);
    CHECK(arq.good());
    return std::string(std::istreambuf_iterator<char>(arq), {});
}

mqc::ResultadoSuperficie sup(const std::string& nome, double interna)
{
    mqc::ResultadoSuperficie s;
    s.nome = nome;
    s.tFaceInternaK = interna;
    return s;
}

mqc::ResultadoSuperficie sup(const std::string& nome, double externa, double interna)
{
    mqc::ResultadoSuperficie s = sup(nome, interna);
    s.tFaceExternaK = externa;
    return s;
}

mqc::ResultadoZona zona(const std::string& nome, double t, std::vector<mqc::ResultadoSuperficie> s)
{
    mqc::ResultadoZona z;
    z.nome = nome;
    z.tArInternoK = t;
    z.superficies = std::move(s);
    return z;
}

void testaDoubles()
{
    std::istringstream is(leArquivo("referencia_json_doubles.txt"));
    std::string hex, repr;
    int n = 0;
    while (is >> hex >> repr)
    {
        const double v = std::strtod(hex.c_str(), nullptr);
        const std::string obtido = mqc::formataDouble(v);
        if (obtido != repr)
        {
            std::fprintf(stderr, "double %s: obtido %s, esperado %s\n",
                         hex.c_str(), obtido.c_str(), repr.c_str());
            CHECK(obtido == repr);
        }
        const std::string portavel = mqc::formataDoublePortavel(v);
        if (portavel != repr)
        {
            std::fprintf(stderr, "double %s (portavel): obtido %s, esperado %s\n",
                         hex.c_str(), portavel.c_str(), repr.c_str());
            CHECK(portavel == repr);
        }
        ++n;
    }
    CHECK(n >= 10000);
}

// Em GCC >= 11 formataDouble usa std::to_chars e o caminho portavel (o unico
// do GCC 8) tem de dar o mesmo texto; as potencias de dois sao o caso em que o
// decimal mais proximo pode cair fora do intervalo de arredondamento.
void testaCaminhosIguais()
{
    std::uint64_t estado = 0x9e3779b97f4a7c15ULL;
    for (int i = 0; i < 100000; ++i)
    {
        estado = estado*6364136223846793005ULL + 1442695040888963407ULL;
        double v;
        std::uint64_t bits = estado;
        if (i % 2)
        {
            std::memcpy(&v, &bits, sizeof(v));
        }
        else
        {
            v = 250.0 + static_cast<double>(bits >> 11)*0x1p-53*100.0;
        }
        if (std::isfinite(v))
        {
            CHECK(mqc::formataDouble(v) == mqc::formataDoublePortavel(v));
        }
    }
    for (int e = -1074; e <= 1023; ++e)
    {
        const double p = std::ldexp(1.0, e);
        for (double v : {std::nextafter(p, 0.0), p, std::nextafter(p, HUGE_VAL)})
        {
            if (v > 0 && std::isfinite(v))
            {
                CHECK(mqc::formataDouble(v) == mqc::formataDoublePortavel(v));
            }
        }
    }
}

void testaTroca()
{
    mqc::ResultadoCasa a;
    a.nome = "A";
    a.iteracoesNewton = 2;
    a.residuoMaximoFinalWm2 = 9.913721526441958e-08;
    a.zonas.push_back(zona("terreo_q0", 293.15016515641673,
    {
        sup("parede_sul", 293.1741938918421, 293.15130469940385),
        sup("janela_sul", 293.3182051484382, 293.15321613177434),
        sup("parede_terreo_q0_q1", 293.1512995132466)
    }));
    a.zonas.push_back(zona("terreo_q1", 290.0, {sup("parede_terreo_q0_q1", 291.25)}));
    a.interfaces.push_back({"parede_terreo_q0_q1", "terreo_q0", "terreo_q1", -0.005170412246200382});

    mqc::ResultadoCasa b;
    b.nome = "B";
    b.zonas.push_back(zona("unica", 1e-5, {}));

    const std::string obtido = mqc::jsonTroca({a, b}, 0.2, 19.79583999999997, 100);
    CHECK(obtido == leArquivo("referencia_json_troca.json"));
}

void testaEstado()
{
    mqc::EstadoZona z;
    z.tArInternoK = 293.15016515641673;
    z.superficies["parede_sul"].tFaceExternaK = 293.1741938918421;
    z.superficies["parede_sul"].tFaceInternaK = 293.15130469940385;
    z.superficies["parede_terreo_q0_q1"].tFaceInternaK = 293.1512995132466;
    z.superficies["vazia"];
    mqc::EstadoContrato estado;
    estado["A"]["terreo_q0"] = z;
    estado["B"];
    CHECK(mqc::jsonEstado(estado, 60.0, 306) == leArquivo("referencia_json_estado.json"));

    // Ida e volta exata: a retomada depende de nao perder nenhum bit
    const std::string texto = mqc::jsonEstado(estado, 60.0, 306);
    const mqc::EstadoRetomada lido = mqc::leEstadoJson(texto, estado);
    CHECK(lido.passos == 306);
    CHECK(lido.tempoS == 60.0);
    CHECK(mqc::jsonEstado(lido.estado, lido.tempoS, lido.passos) == texto);
    const mqc::EstadoZona& zl = lido.estado.at("A").at("terreo_q0");
    CHECK(zl.tArInternoK == z.tArInternoK);
    CHECK(*zl.superficies.at("parede_sul").tFaceExternaK == *z.superficies.at("parede_sul").tFaceExternaK);
    CHECK(!zl.superficies.at("parede_terreo_q0_q1").tFaceExternaK);

    // Estado de outro contrato ou texto malformado e recusado
    auto recusa = [&](const std::string& t, const mqc::EstadoContrato& modelo)
    {
        try
        {
            mqc::leEstadoJson(t, modelo);
        }
        catch (const std::invalid_argument&)
        {
            return true;
        }
        return false;
    };
    mqc::EstadoContrato maior = estado;
    maior["A"]["terreo_q0"].superficies["extra"].tFaceInternaK = 1.0;
    CHECK(recusa(texto, maior));
    mqc::EstadoContrato semFaceExterna = estado;
    semFaceExterna["A"]["terreo_q0"].superficies["parede_sul"].tFaceExternaK.reset();
    CHECK(recusa(texto, semFaceExterna));
    CHECK(recusa(texto.substr(0, texto.size() / 2), estado));
    CHECK(recusa(texto + "x", estado));
    std::string outraVersao = texto;
    outraVersao.replace(outraVersao.find("\"versao\": 1"), 11, "\"versao\": 2");
    CHECK(recusa(outraVersao, estado));
}

void testaRecusas()
{
    bool lancou = false;
    try
    {
        mqc::formataDouble(std::nan(""));
    }
    catch (const std::invalid_argument&)
    {
        lancou = true;
    }
    CHECK(lancou);

    mqc::ResultadoCasa c;
    c.nome = "nome\xc3\xa7";
    lancou = false;
    try
    {
        mqc::jsonTroca({c}, 1, 1, 1);
    }
    catch (const std::invalid_argument&)
    {
        lancou = true;
    }
    CHECK(lancou);
}

} // namespace

int main()
{
    testaDoubles();
    testaCaminhosIguais();
    testaTroca();
    testaEstado();
    testaRecusas();
    return mqcTeste::resultado();
}
