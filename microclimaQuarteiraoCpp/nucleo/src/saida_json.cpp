#include "mqc/saida_json.hpp"

#include <charconv>
#include <cmath>
#include <cstdio>
#include <memory>
#include <stdexcept>
#include <utility>

namespace mqc
{

namespace
{

// Arvore minima, so o que o formato precisa. O objeto guarda os pares em
// std::map via vector ordenado na emissao (sort_keys).
struct Json
{
    enum class Tipo { numero, inteiro, texto, objeto, lista } tipo = Tipo::objeto;
    double numero = 0;
    long inteiro = 0;
    std::string texto;
    std::vector<std::pair<std::string, Json>> objeto;
    std::vector<Json> lista;

    static Json num(double v) { Json j; j.tipo = Tipo::numero; j.numero = v; return j; }
    static Json inteiroDe(long v) { Json j; j.tipo = Tipo::inteiro; j.inteiro = v; return j; }
    static Json str(const std::string& v) { Json j; j.tipo = Tipo::texto; j.texto = v; return j; }
    static Json obj() { return Json(); }
    static Json lst() { Json j; j.tipo = Tipo::lista; return j; }

    Json& com(const std::string& chave, Json valor)
    {
        objeto.emplace_back(chave, std::move(valor));
        return *this;
    }
};

std::string escapa(const std::string& s)
{
    std::string r = "\"";
    for (const unsigned char c : s)
    {
        if (c >= 0x80)
        {
            throw std::invalid_argument("nome nao ASCII em saida JSON: " + s);
        }
        switch (c)
        {
            case '"': r += "\\\""; break;
            case '\\': r += "\\\\"; break;
            case '\n': r += "\\n"; break;
            case '\r': r += "\\r"; break;
            case '\t': r += "\\t"; break;
            default:
                if (c < 0x20)
                {
                    char b[8];
                    std::snprintf(b, sizeof(b), "\\u%04x", c);
                    r += b;
                }
                else
                {
                    r += static_cast<char>(c);
                }
        }
    }
    return r + "\"";
}

void emite(const Json& j, int nivel, std::string& saida)
{
    const std::string recuo(2*(nivel + 1), ' ');
    const std::string recuoFim(2*nivel, ' ');
    switch (j.tipo)
    {
        case Json::Tipo::numero:
            saida += formataDouble(j.numero);
            break;
        case Json::Tipo::inteiro:
            saida += std::to_string(j.inteiro);
            break;
        case Json::Tipo::texto:
            saida += escapa(j.texto);
            break;
        case Json::Tipo::lista:
            if (j.lista.empty())
            {
                saida += "[]";
                break;
            }
            saida += "[\n";
            for (std::size_t i = 0; i < j.lista.size(); ++i)
            {
                saida += recuo;
                emite(j.lista[i], nivel + 1, saida);
                saida += (i + 1 < j.lista.size()) ? ",\n" : "\n";
            }
            saida += recuoFim + "]";
            break;
        case Json::Tipo::objeto:
        {
            if (j.objeto.empty())
            {
                saida += "{}";
                break;
            }
            std::vector<const std::pair<std::string, Json>*> ordem;
            for (const auto& par : j.objeto)
            {
                ordem.push_back(&par);
            }
            // sort_keys do Python: ordem por ponto de codigo; ASCII = bytes
            for (std::size_t i = 1; i < ordem.size(); ++i)
            {
                for (std::size_t k = i; k > 0 && ordem[k]->first < ordem[k - 1]->first; --k)
                {
                    std::swap(ordem[k], ordem[k - 1]);
                }
            }
            saida += "{\n";
            for (std::size_t i = 0; i < ordem.size(); ++i)
            {
                saida += recuo + escapa(ordem[i]->first) + ": ";
                emite(ordem[i]->second, nivel + 1, saida);
                saida += (i + 1 < ordem.size()) ? ",\n" : "\n";
            }
            saida += recuoFim + "}";
            break;
        }
    }
}

std::string serializa(const Json& j)
{
    std::string saida;
    emite(j, 0, saida);
    return saida + "\n";
}

Json jsonResultadoCasa(const ResultadoCasa& casa)
{
    Json zonas = Json::lst();
    for (const ResultadoZona& z : casa.zonas)
    {
        Json superficies = Json::lst();
        for (const ResultadoSuperficie& s : z.superficies)
        {
            Json js = Json::obj();
            js.com("nome", Json::str(s.nome));
            if (s.tFaceExternaK)
            {
                js.com("temperatura_face_externa_K", Json::num(*s.tFaceExternaK));
            }
            js.com("temperatura_face_interna_K", Json::num(s.tFaceInternaK));
            superficies.lista.push_back(std::move(js));
        }
        Json jz = Json::obj();
        jz.com("nome", Json::str(z.nome))
            .com("superficies", std::move(superficies))
            .com("temperatura_ar_interno_C", Json::num(z.tArInternoK - 273.15))
            .com("temperatura_ar_interno_K", Json::num(z.tArInternoK));
        zonas.lista.push_back(std::move(jz));
    }
    Json interfaces = Json::lst();
    for (const FluxoInterface& f : casa.interfaces)
    {
        Json jf = Json::obj();
        jf.com("nome", Json::str(f.nome))
            .com("potencia_a_para_b_W", Json::num(f.potenciaAParaBW))
            .com("zona_a", Json::str(f.zonaA))
            .com("zona_b", Json::str(f.zonaB));
        interfaces.lista.push_back(std::move(jf));
    }
    Json jc = Json::obj();
    jc.com("acoplamentos_interzonais", std::move(interfaces))
        .com("iteracoes_newton", Json::inteiroDe(casa.iteracoesNewton))
        .com("nome", Json::str(casa.nome))
        .com("residuo_maximo_final_W_m2", Json::num(casa.residuoMaximoFinalWm2))
        .com("zonas", std::move(zonas));
    return jc;
}

Json jsonEstadoCasa(const EstadoCasa& casa)
{
    Json zonas = Json::obj();
    for (const auto& par : casa)
    {
        Json superficies = Json::obj();
        for (const auto& sp : par.second.superficies)
        {
            Json js = Json::obj();
            if (sp.second.tFaceExternaK)
            {
                js.com("temperatura_face_externa_K", Json::num(*sp.second.tFaceExternaK));
            }
            if (sp.second.tFaceInternaK)
            {
                js.com("temperatura_face_interna_K", Json::num(*sp.second.tFaceInternaK));
            }
            superficies.com(sp.first, std::move(js));
        }
        Json jz = Json::obj();
        jz.com("superficies", std::move(superficies))
            .com("temperatura_ar_interno_K", Json::num(par.second.tArInternoK));
        zonas.com(par.first, std::move(jz));
    }
    Json jc = Json::obj();
    jc.com("zonas", std::move(zonas));
    return jc;
}

} // namespace

std::string formataDouble(double valor)
{
    if (!std::isfinite(valor))
    {
        throw std::invalid_argument("valor nao finito em saida JSON");
    }
    if (valor == 0)
    {
        return std::signbit(valor) ? "-0.0" : "0.0";
    }

    // Menor texto cientifico que volta ao mesmo double: d.ddde+XX
    char buf[40];
    const auto r = std::to_chars(buf, buf + sizeof(buf), valor, std::chars_format::scientific);
    const std::string cient(buf, r.ptr);
    const std::size_t e = cient.find('e');
    std::string mantissa = cient.substr(0, e);
    const int expoente = std::stoi(cient.substr(e + 1));

    std::string sinal;
    if (mantissa[0] == '-')
    {
        sinal = "-";
        mantissa.erase(0, 1);
    }
    std::string digitos;
    for (const char c : mantissa)
    {
        if (c != '.')
        {
            digitos += c;
        }
    }

    // repr do Python: notacao cientifica fora de [1e-4, 1e16)
    if (expoente < -4 || expoente >= 16)
    {
        std::string m = digitos.substr(0, 1);
        if (digitos.size() > 1)
        {
            m += "." + digitos.substr(1);
        }
        char ex[16];
        std::snprintf(ex, sizeof(ex), "e%c%02d", expoente < 0 ? '-' : '+', std::abs(expoente));
        return sinal + m + ex;
    }
    if (expoente >= 0)
    {
        const std::size_t inteira = static_cast<std::size_t>(expoente) + 1;
        if (digitos.size() <= inteira)
        {
            return sinal + digitos + std::string(inteira - digitos.size(), '0') + ".0";
        }
        return sinal + digitos.substr(0, inteira) + "." + digitos.substr(inteira);
    }
    return sinal + "0." + std::string(static_cast<std::size_t>(-expoente - 1), '0') + digitos;
}

std::string jsonTroca
(
    const std::vector<ResultadoCasa>& casas,
    double deltaTS, double tempoS, int indice
)
{
    Json lista = Json::lst();
    for (const ResultadoCasa& c : casas)
    {
        lista.lista.push_back(jsonResultadoCasa(c));
    }
    Json raiz = Json::obj();
    raiz.com("casas", std::move(lista))
        .com("delta_t_s", Json::num(deltaTS))
        .com("estado", Json::str("piloto experimental; nao e validacao fisica"))
        .com("indice_troca", Json::inteiroDe(indice))
        .com("metodologia", Json::str("quadrantes CFD por face"))
        .com("tempo_transiente_s", Json::num(tempoS))
        .com("versao", Json::inteiroDe(1));
    return serializa(raiz);
}

std::string jsonEstado
(
    const EstadoContrato& estado, double tempoS, int passos
)
{
    Json casas = Json::obj();
    for (const auto& par : estado)
    {
        casas.com(par.first, jsonEstadoCasa(par.second));
    }
    Json termico = Json::obj();
    termico.com("casas", std::move(casas));
    Json raiz = Json::obj();
    raiz.com("estado_termico", std::move(termico))
        .com("passos", Json::inteiroDe(passos))
        .com("tempo_s", Json::num(tempoS))
        .com("versao", Json::inteiroDe(1));
    return serializa(raiz);
}

} // namespace mqc
