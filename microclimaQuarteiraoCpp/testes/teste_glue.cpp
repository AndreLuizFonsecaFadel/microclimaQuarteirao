#include "leitor_referencia.hpp"
#include "mqc/glue.hpp"

#include <cmath>
#include <cstdio>
#include <fstream>
#include <functional>
#include <stdexcept>

// Compara o glue CFD <-> zonas com a referencia gravada pelo oraculo Python
// (verificacao/termica/gera_referencia_glue_cpp.py; formato descrito la).
namespace
{

struct Passo
{
    double delta = 0;
    std::vector<std::array<double, 5>> dados;   // area T qdot qr prim, por face
    std::vector<ref::EsperadoCasa> casas;
    std::vector<double> aplicadas;
};

struct Referencia
{
    mqc::ContratoZonas contrato;
    std::vector<std::string> ordemPatches;
    std::map<std::string, mqc::PatchCfd> faces;   // pesos e area geometrica
    std::vector<Passo> passos;
    std::vector<std::string> mutacoes;
};

Referencia leReferencia(const std::string& caminho)
{
    std::ifstream arq(caminho);
    CHECK(arq.good());
    Referencia r;
    std::string patch;
    int restantes = 0;
    std::string linha;
    while (std::getline(arq, linha))
    {
        std::istringstream in(linha);
        std::string k;
        in >> k;
        if (k == "glue")
        {
            in >> r.contrato.temperaturaCeuK;
        }
        else if (k == "patch")
        {
            in >> patch >> restantes;
            r.ordemPatches.push_back(patch);
            r.faces[patch].reserve(restantes);
        }
        else if (k == "face")
        {
            mqc::FaceCfd f;
            in >> f.areaGeometricaM2;
            double w;
            while (in >> w)
            {
                f.pesos.push_back(w);
            }
            CHECK(!f.pesos.empty());
            r.faces[patch].push_back(f);
        }
        else if (k == "passo")
        {
            r.passos.emplace_back();
            in >> r.passos.back().delta;
        }
        else if (k == "dado")
        {
            std::array<double, 5> d;
            in >> d[0] >> d[1] >> d[2] >> d[3] >> d[4];
            r.passos.back().dados.push_back(d);
        }
        else if (k == "rcasa")
        {
            r.passos.back().casas.emplace_back();
        }
        else if (k == "taplic")
        {
            double t;
            in >> t;
            r.passos.back().aplicadas.push_back(t);
        }
        else if (k == "mutacao")
        {
            std::string nome;
            in >> nome;
            r.mutacoes.push_back(nome);
        }
        else if (k == "fimpasso" || k == "fim")
        {
        }
        else if
        (
            !ref::leLinhaCasa(k, in, r.contrato.casas)
         && !ref::leLinhaResultado(k, in, r.passos.back().casas.back())
        )
        {
            std::fprintf(stderr, "linha desconhecida: %s\n", k.c_str());
            CHECK(false);
        }
    }
    return r;
}

// Faces do CFD de um passo: geometria fixa mais os dados do instante
mqc::Patches montaPatches(const Referencia& r, const Passo& p)
{
    mqc::Patches patches;
    std::size_t k = 0;
    for (const std::string& nome : r.ordemPatches)
    {
        mqc::PatchCfd faces = r.faces.at(nome);
        for (mqc::FaceCfd& f : faces)
        {
            const auto& d = p.dados.at(k++);
            f.areaM2 = d[0];
            f.temperaturaK = d[1];
            f.qdotWm2 = d[2];
            f.qrWm2 = d[3];
            f.qPrimarioWm2 = d[4];
        }
        patches[nome] = std::move(faces);
    }
    CHECK(k == p.dados.size());
    return patches;
}

mqc::Componente* primeiroCfd(mqc::ContratoZonas& contrato)
{
    for (mqc::Casa& casa : contrato.casas)
    {
        for (mqc::Zona& zona : casa.zonas)
        {
            for (mqc::Componente& c : zona.componentes)
            {
                if (c.patchCfd)
                {
                    return &c;
                }
            }
        }
    }
    return nullptr;
}

// Mesmas mutacoes que o gerador aplica no Python (aplica_mutacao)
void aplicaMutacao
(
    const std::string& nome, mqc::ContratoZonas& contrato,
    mqc::EstadoContrato& estado, mqc::Patches& patches
)
{
    mqc::Componente* c = primeiroCfd(contrato);
    CHECK(c != nullptr);
    mqc::PatchCfd& faces = patches.at(*c->patchCfd);
    if (nome == "dado_nao_finito")
    {
        faces[0].qdotWm2 = std::nan("");
    }
    else if (nome == "area_da_face_inconsistente")
    {
        faces[0].areaM2 *= 1.01;
    }
    else if (nome == "area_do_componente_inconsistente")
    {
        c->areaM2 *= 1.01;
    }
    else if (nome == "solar_negativo")
    {
        for (mqc::FaceCfd& f : faces)
        {
            f.qrWm2 = -100.0;
            f.qPrimarioWm2 = 0.0;
        }
    }
    else if (nome == "absortancia_nula")
    {
        c->absortanciaSolarExterna = 0.0;
    }
    else if (nome == "componente_duplicado")
    {
        for (mqc::Casa& casa : contrato.casas)
        {
            for (mqc::Zona& z : casa.zonas)
            {
                std::vector<mqc::Componente*> cfd;
                for (mqc::Componente& k : z.componentes)
                {
                    if (k.patchCfd)
                    {
                        cfd.push_back(&k);
                    }
                }
                if (cfd.size() >= 2)
                {
                    cfd[1]->patchCfd = cfd[0]->patchCfd;
                    return;
                }
            }
        }
        CHECK(false);
    }
    else if (nome == "face_sem_componente")
    {
        c->patchCfd.reset();
    }
    else if (nome == "patch_inexistente")
    {
        c->patchCfd = "patch_que_nao_existe";
    }
    else if (nome == "estado_sem_casa")
    {
        estado.erase(contrato.casas.back().nome);
    }
    else
    {
        std::fprintf(stderr, "mutacao desconhecida: %s\n", nome.c_str());
        CHECK(false);
    }
}

void testaCadeia(const Referencia& r, ref::Diferencas& dif)
{
    mqc::EstadoContrato estado = mqc::inicializa(r.contrato);
    double maxAplicada = 0;
    for (std::size_t ip = 0; ip < r.passos.size(); ++ip)
    {
        const Passo& passo = r.passos[ip];
        const std::string id = "passo " + std::to_string(ip);
        const mqc::SaidaTroca saida = mqc::processa
        (
            r.contrato, montaPatches(r, passo), estado, passo.delta
        );
        CHECK(saida.casas.size() == passo.casas.size());
        for (std::size_t ic = 0; ic < passo.casas.size(); ++ic)
        {
            ref::comparaResultadoCasa
            (
                saida.casas.at(ic), passo.casas[ic],
                id + " casa " + r.contrato.casas[ic].nome, dif
            );
        }
        std::size_t k = 0;
        for (const std::string& nome : r.ordemPatches)
        {
            const std::vector<double>& obtidas = saida.temperaturaAplicadaK.at(nome);
            CHECK(obtidas.size() == r.faces.at(nome).size());
            for (double t : obtidas)
            {
                const double d = std::fabs(t - passo.aplicadas.at(k++));
                maxAplicada = std::max(maxAplicada, d);
                if (!(d <= ref::tolTemperaturaK))
                {
                    std::fprintf
                    (
                        stderr, "%s %s: T aplicada difere %.3g K\n",
                        id.c_str(), nome.c_str(), d
                    );
                    CHECK(d <= ref::tolTemperaturaK);
                }
            }
        }
        CHECK(k == passo.aplicadas.size());
        estado = saida.estado;
    }
    std::printf
    (
        "cadeia: %zu passos; maior |dT| zonas %.3g K, potencia %.3g W, "
        "T aplicada %.3g K\n",
        r.passos.size(), dif.maxT, dif.maxP, maxAplicada
    );
}

void testaMutacoes(const Referencia& r)
{
    CHECK(r.mutacoes.size() >= 9);
    for (const std::string& nome : r.mutacoes)
    {
        mqc::ContratoZonas contrato = r.contrato;
        mqc::EstadoContrato estado = mqc::inicializa(contrato);
        mqc::Patches patches = montaPatches(r, r.passos.at(0));
        aplicaMutacao(nome, contrato, estado, patches);
        bool lancou = false;
        try
        {
            mqc::processa(contrato, patches, estado, r.passos[0].delta);
        }
        catch (const std::exception&)
        {
            lancou = true;
        }
        if (!lancou)
        {
            std::fprintf(stderr, "mutacao %s: Python recusou, C++ aceitou\n",
                         nome.c_str());
        }
        CHECK(lancou);
    }
}

// Cada rank so ve as suas faces; so as somas atravessam ranks. Dividir as faces
// em duas metades (o primeiro patch inteiro em `a`, ausente de `b`) tem de
// dar as mesmas somas, e as temperaturas aplicadas tem de ser as mesmas.
void testaDivisaoEntreRanks(const Referencia& r)
{
    const Passo& passo = r.passos.at(0);
    const mqc::Patches todas = montaPatches(r, passo);
    mqc::Patches a, b;
    for (const auto& [nome, faces] : todas)
    {
        const bool primeiro = nome == r.ordemPatches.front();
        const std::size_t meio = primeiro ? faces.size() : (faces.size() + 1)/2;
        a[nome].assign(faces.begin(), faces.begin() + meio);
        if (faces.size() > meio)
        {
            b[nome].assign(faces.begin() + meio, faces.end());
        }
    }
    CHECK(b.size() < a.size());   // rank sem nenhuma face do primeiro patch

    const mqc::SomasCfd inteira = mqc::agrega(r.contrato, todas);
    const mqc::SomasCfd sa = mqc::agrega(r.contrato, a);
    const mqc::SomasCfd sb = mqc::agrega(r.contrato, b);
    CHECK(sa.size() == inteira.size() && sb.size() == inteira.size());
    mqc::SomasCfd soma;
    double maxRel = 0;
    for (const auto& [chave, s] : inteira)
    {
        mqc::SomaCfd t;
        t.areaM2 = sa.at(chave).areaM2 + sb.at(chave).areaM2;
        t.areaQdot = sa.at(chave).areaQdot + sb.at(chave).areaQdot;
        t.areaQr = sa.at(chave).areaQr + sb.at(chave).areaQr;
        t.areaQPrimario = sa.at(chave).areaQPrimario + sb.at(chave).areaQPrimario;
        soma[chave] = t;
        maxRel = std::max(maxRel, std::fabs(t.areaM2 - s.areaM2)/s.areaM2);
        CHECK_PROXIMO(t.areaQr, s.areaQr, 1e-12);
        CHECK_PROXIMO(t.areaQPrimario, s.areaQPrimario, 1e-12);
        CHECK(std::fabs(t.areaQdot - s.areaQdot) <= 1e-12*(1.0 + std::fabs(s.areaQdot)));
    }
    CHECK(maxRel < 1e-12);

    const mqc::EstadoContrato estado = mqc::inicializa(r.contrato);
    const std::vector<mqc::ResultadoCasa> casas =
        mqc::resolveContrato(r.contrato, soma, estado, passo.delta);
    const mqc::TemperaturasCfd temp = mqc::temperaturasExternas(r.contrato, casas);
    const auto ta = mqc::distribui(a, temp);
    const auto tb = mqc::distribui(b, temp);
    const mqc::SaidaTroca ref = mqc::processa(r.contrato, todas, estado, passo.delta);
    for (const auto& [nome, valores] : ref.temperaturaAplicadaK)
    {
        std::vector<double> juntas = ta.at(nome);
        const auto it = tb.find(nome);
        if (it != tb.end())
        {
            juntas.insert(juntas.end(), it->second.begin(), it->second.end());
        }
        CHECK(juntas.size() == valores.size());
        for (std::size_t i = 0; i < valores.size() && i < juntas.size(); ++i)
        {
            CHECK(std::fabs(juntas[i] - valores[i]) <= 1e-9);
        }
    }
}

void testaGeometriaEQuadrante()
{
    // Quadrado no plano z=0 inteiro no quadrante 0 (x e y abaixo dos cortes)
    const mqc::GeometriaFace g = mqc::preparaFace
    (
        {{0, 0, 0}, {0.4, 0, 0}, {0.4, 0.4, 0}, {0, 0.4, 0}}, 0.5, 0.5
    );
    CHECK_PROXIMO(g.areaM2, 0.16, 1e-12);
    CHECK_PROXIMO(g.pesos[0], 1.0, 1e-12);
    CHECK(g.pesos[1] == 0.0 && g.pesos[2] == 0.0 && g.pesos[3] == 0.0);

    // Quadrado centrado nos cortes: um quarto em cada quadrante
    const mqc::GeometriaFace h = mqc::preparaFace
    (
        {{0, 0, 0}, {1, 0, 0}, {1, 1, 0}, {0, 1, 0}}, 0.5, 0.5
    );
    for (double p : h.pesos)
    {
        CHECK_PROXIMO(p, 0.25, 1e-12);
    }

    // Peso declarado vence a geometria: a mesma face, que a geometria divide
    // em quatro, vai inteira para o quadrante 2; a area triangulada nao muda
    const mqc::GeometriaFace d = mqc::preparaFaceDeclarada
    (
        {{0, 0, 0}, {1, 0, 0}, {1, 1, 0}, {0, 1, 0}}, {0.0, 0.0, 1.0, 0.0}
    );
    CHECK_PROXIMO(d.areaM2, h.areaM2, 1e-12);
    CHECK(d.pesos[2] == 1.0 && d.pesos[0] == 0.0);
    for (const std::vector<double>& ruim :
         {std::vector<double>{0.5, 0.4, 0.0, 0.0},
          std::vector<double>{1.5, -0.5, 0.0, 0.0},
          std::vector<double>{NAN, 0.0, 0.0, 0.0},
          std::vector<double>{}})
    {
        bool lancou = false;
        try
        {
            mqc::validaPesosDeclarados("p", ruim);
        }
        catch (const std::invalid_argument&)
        {
            lancou = true;
        }
        CHECK(lancou);
    }

    CHECK(mqc::quadranteDaZona("casa_A_q0") == 0);
    CHECK(mqc::quadranteDaZona("casa_C_terreo_q3") == 3);
    for (const char* ruim : {"casa_A", "casa_A_q", "casa_A_q4", "casa_A_q12"})
    {
        bool lancou = false;
        try
        {
            mqc::quadranteDaZona(ruim);
        }
        catch (const std::invalid_argument&)
        {
            lancou = true;
        }
        CHECK(lancou);
    }
}

} // namespace

// Sem argumento usa a referencia sintetica versionada; com um caminho, usa uma
// referencia feita de rodada real (converte_gravacao_glue_cpp.py), sem as
// assercoes de forma da sintetica.
void executa(const std::string& caminho)
{
    const Referencia r = leReferencia(caminho);
    CHECK(!r.contrato.casas.empty());
    CHECK(!r.passos.empty());
    ref::Diferencas dif;
    testaCadeia(r, dif);
    testaMutacoes(r);
    testaDivisaoEntreRanks(r);
}

// Composicao que nao e o E4 (referencia_glue_composicao.txt): zonas sem sufixo
// _q<n>, com a fatia declarada, patch dividido entre duas zonas e pesos de
// comprimento diferente de quatro
void testaFormaDaComposicao(const Referencia& r)
{
    CHECK(r.contrato.casas.size() == 3);
    std::size_t zonas = 0;
    for (const mqc::Casa& casa : r.contrato.casas)
    {
        zonas += casa.zonas.size();
        for (const mqc::Zona& z : casa.zonas)
        {
            CHECK(z.fatia.has_value());
            CHECK(z.nome.find("_q") == std::string::npos);
        }
    }
    CHECK(zonas == 11);
    CHECK(r.passos.size() == 3);
    bool dividido = false;
    bool fatiaAlemDeQuatro = false;
    for (const auto& [patch, faces] : r.faces)
    {
        const std::vector<double>& w = faces.front().pesos;
        std::size_t positivos = 0;
        for (double v : w)
        {
            positivos += v > 0.0;
        }
        dividido = dividido || positivos > 1;
        fatiaAlemDeQuatro = fatiaAlemDeQuatro || w.size() > 4;
    }
    CHECK(dividido);
    CHECK(fatiaAlemDeQuatro);
}

int main(int argc, char** argv)
{
    testaGeometriaEQuadrante();

    if (argc >= 2)
    {
        executa(argv[1]);
        return mqcTeste::resultado();
    }

    const Referencia e4 = leReferencia
        (std::string(MQC_DIR_DADOS) + "/referencia_glue.txt");
    CHECK(e4.contrato.casas.size() == 4);
    CHECK(e4.ordemPatches.size() == 47);
    CHECK(e4.passos.size() == 3);
    executa(std::string(MQC_DIR_DADOS) + "/referencia_glue.txt");

    testaFormaDaComposicao(leReferencia
        (std::string(MQC_DIR_DADOS) + "/referencia_glue_composicao.txt"));
    executa(std::string(MQC_DIR_DADOS) + "/referencia_glue_composicao.txt");
    return mqcTeste::resultado();
}
