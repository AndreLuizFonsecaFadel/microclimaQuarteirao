#include "mqc/saida_json.hpp"

#include <charconv>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <utility>

// std::to_chars de double so existe no libstdc++ a partir do GCC 11
#if defined(__cpp_lib_to_chars) && __cpp_lib_to_chars >= 201611L
#define MQC_TEM_TO_CHARS 1
#endif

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

// Leitor do subconjunto que o proprio escritor emite (objetos, listas, numeros,
// textos ASCII); qualquer outra coisa e erro
class Leitor
{
public:
    explicit Leitor(const std::string& s) : s_(s) {}

    Json documento()
    {
        Json j = valor();
        espaco();
        if (i_ != s_.size())
        {
            erro("texto apos o documento");
        }
        return j;
    }

private:
    const std::string& s_;
    std::size_t i_ = 0;

    [[noreturn]] void erro(const std::string& m) const
    {
        throw std::invalid_argument(
            "JSON invalido na posicao " + std::to_string(i_) + ": " + m);
    }

    void espaco()
    {
        while (i_ < s_.size() && (s_[i_] == ' ' || s_[i_] == '\n'
            || s_[i_] == '\r' || s_[i_] == '\t'))
        {
            ++i_;
        }
    }

    void espera(char c)
    {
        espaco();
        if (i_ >= s_.size() || s_[i_] != c)
        {
            erro(std::string("esperado '") + c + "'");
        }
        ++i_;
    }

    std::string cadeia()
    {
        espera('"');
        std::string r;
        while (i_ < s_.size() && s_[i_] != '"')
        {
            char c = s_[i_++];
            if (c == '\\')
            {
                if (i_ >= s_.size())
                {
                    erro("escape truncado");
                }
                const char e = s_[i_++];
                switch (e)
                {
                    case '"': c = '"'; break;
                    case '\\': c = '\\'; break;
                    case 'n': c = '\n'; break;
                    case 'r': c = '\r'; break;
                    case 't': c = '\t'; break;
                    default: erro("escape nao suportado");
                }
            }
            r += c;
        }
        if (i_ >= s_.size())
        {
            erro("texto sem fechamento");
        }
        ++i_;
        return r;
    }

    Json numero()
    {
        const std::size_t ini = i_;
        bool inteiro = true;
        while (i_ < s_.size() && std::string("+-0123456789.eE").find(s_[i_]) != std::string::npos)
        {
            if (s_[i_] == '.' || s_[i_] == 'e' || s_[i_] == 'E')
            {
                inteiro = false;
            }
            ++i_;
        }
        const std::string token = s_.substr(ini, i_ - ini);
        if (token.empty())
        {
            erro("valor inesperado");
        }
        char* fim = nullptr;
        if (inteiro)
        {
            const long v = std::strtol(token.c_str(), &fim, 10);
            if (*fim != '\0')
            {
                erro("numero invalido: " + token);
            }
            return Json::inteiroDe(v);
        }
        const double v = std::strtod(token.c_str(), &fim);
        if (*fim != '\0' || !std::isfinite(v))
        {
            erro("numero invalido: " + token);
        }
        return Json::num(v);
    }

    Json valor()
    {
        espaco();
        if (i_ >= s_.size())
        {
            erro("fim inesperado");
        }
        const char c = s_[i_];
        if (c == '{')
        {
            ++i_;
            Json j = Json::obj();
            espaco();
            if (i_ < s_.size() && s_[i_] == '}')
            {
                ++i_;
                return j;
            }
            for (;;)
            {
                espaco();
                const std::string chave = cadeia();
                espera(':');
                j.com(chave, valor());
                espaco();
                if (i_ < s_.size() && s_[i_] == ',')
                {
                    ++i_;
                    continue;
                }
                espera('}');
                return j;
            }
        }
        if (c == '[')
        {
            ++i_;
            Json j = Json::lst();
            espaco();
            if (i_ < s_.size() && s_[i_] == ']')
            {
                ++i_;
                return j;
            }
            for (;;)
            {
                j.lista.push_back(valor());
                espaco();
                if (i_ < s_.size() && s_[i_] == ',')
                {
                    ++i_;
                    continue;
                }
                espera(']');
                return j;
            }
        }
        if (c == '"')
        {
            return Json::str(cadeia());
        }
        return numero();
    }
};

const Json& filho(const Json& j, const std::string& chave)
{
    if (j.tipo != Json::Tipo::objeto)
    {
        throw std::invalid_argument("estado: esperado objeto em '" + chave + "'");
    }
    for (const auto& par : j.objeto)
    {
        if (par.first == chave)
        {
            return par.second;
        }
    }
    throw std::invalid_argument("estado: chave ausente '" + chave + "'");
}

double comoDouble(const Json& j, const std::string& onde)
{
    if (j.tipo == Json::Tipo::numero)
    {
        return j.numero;
    }
    if (j.tipo == Json::Tipo::inteiro)
    {
        return static_cast<double>(j.inteiro);
    }
    throw std::invalid_argument("estado: esperado numero em " + onde);
}

// Mesmo conjunto de chaves nos dois lados, sem repeticao nem sobra
void confereChaves(const Json& j, std::size_t esperado, const std::string& onde)
{
    if (j.tipo != Json::Tipo::objeto || j.objeto.size() != esperado)
    {
        throw std::invalid_argument("estado diferente do contrato em " + onde);
    }
}

} // namespace

EstadoRetomada leEstadoJson(const std::string& texto, const EstadoContrato& modelo)
{
    const Json raiz = Leitor(texto).documento();
    if (filho(raiz, "versao").tipo != Json::Tipo::inteiro
        || filho(raiz, "versao").inteiro != 1)
    {
        throw std::invalid_argument("estado: versao nao suportada");
    }
    const Json& jcasas = filho(filho(raiz, "estado_termico"), "casas");
    confereChaves(jcasas, modelo.size(), "casas");

    EstadoRetomada r;
    r.tempoS = comoDouble(filho(raiz, "tempo_s"), "tempo_s");
    const Json& passos = filho(raiz, "passos");
    if (passos.tipo != Json::Tipo::inteiro || passos.inteiro < 0)
    {
        throw std::invalid_argument("estado: passos invalido");
    }
    r.passos = static_cast<int>(passos.inteiro);

    for (const auto& casaModelo : modelo)
    {
        const std::string& nomeCasa = casaModelo.first;
        const Json& jzonas = filho(filho(jcasas, nomeCasa), "zonas");
        confereChaves(jzonas, casaModelo.second.size(), "zonas de " + nomeCasa);
        EstadoCasa casa;
        for (const auto& zonaModelo : casaModelo.second)
        {
            const std::string onde = nomeCasa + "/" + zonaModelo.first;
            const Json& jz = filho(jzonas, zonaModelo.first);
            const Json& jsup = filho(jz, "superficies");
            confereChaves(jsup, zonaModelo.second.superficies.size(), "superficies de " + onde);
            EstadoZona zona;
            zona.tArInternoK = comoDouble(
                filho(jz, "temperatura_ar_interno_K"), onde + " T ar");
            for (const auto& spModelo : zonaModelo.second.superficies)
            {
                const Json& js = filho(jsup, spModelo.first);
                const std::size_t n = (spModelo.second.tFaceExternaK ? 1 : 0)
                    + (spModelo.second.tFaceInternaK ? 1 : 0);
                confereChaves(js, n, "superficie " + onde + "/" + spModelo.first);
                EstadoSuperficie s;
                const std::string ondeSp = onde + "/" + spModelo.first;
                if (spModelo.second.tFaceExternaK)
                {
                    s.tFaceExternaK = comoDouble(
                        filho(js, "temperatura_face_externa_K"), ondeSp);
                }
                if (spModelo.second.tFaceInternaK)
                {
                    s.tFaceInternaK = comoDouble(
                        filho(js, "temperatura_face_interna_K"), ondeSp);
                }
                zona.superficies[spModelo.first] = s;
            }
            casa[zonaModelo.first] = std::move(zona);
        }
        r.estado[nomeCasa] = std::move(casa);
    }
    return r;
}

namespace
{

// Os p digitos significativos de |v| em texto "d.ddde+XX" tem de voltar ao
// mesmo double. O candidato de snprintf e o decimal de p digitos mais proximo
// de v; se ele cai fora do intervalo de arredondamento (assimetrico nas
// potencias de dois), o vizinho do outro lado pode estar dentro.
bool candidatoComDigitos(double v, int p, std::string& digitos, int& expoente)
{
    char buf[48];
    std::snprintf(buf, sizeof(buf), "%.*e", p - 1, v);
    const char* const e = std::strchr(buf, 'e');
    std::string d;
    for (const char* c = buf; c < e; ++c)
    {
        if (*c != '.')
        {
            d += *c;
        }
    }
    const int exp10 = std::atoi(e + 1);
    if (std::strtod(buf, nullptr) == v)
    {
        digitos = d;
        expoente = exp10;
        return true;
    }
    const std::uint64_t n = std::stoull(d);
    std::uint64_t limite = 1;
    for (int i = 0; i < p - 1; ++i)
    {
        limite *= 10;
    }
    for (const int passo : {-1, 1})
    {
        const std::uint64_t m = passo < 0 ? n - 1 : n + 1;
        if (m < limite || m > limite*10)
        {
            continue;
        }
        const std::string texto = std::to_string(m) + "e" + std::to_string(exp10 - (p - 1));
        if (std::strtod(texto.c_str(), nullptr) == v)
        {
            digitos = std::to_string(m);
            expoente = exp10 + static_cast<int>(digitos.size()) - p;
            return true;
        }
    }
    return false;
}

// Texto "d.ddde+XX" mais curto que volta ao mesmo double. Com std::to_chars
// disponivel e o caminho padrao (cerca de 150x mais rapido); o caminho portavel
// (GCC < 11) e o unico em GCC 8 e e conferido contra o to_chars e contra o
// json.dumps do Python nos testes. Existe um decimal de p digitos dentro do
// intervalo de arredondamento sempre que existe um de p-1, o que permite busca
// binaria; a tentativa de 17 digitos sempre volta ao mesmo double.
std::string cientificoMaisCurto(double valor, bool portavel)
{
#ifdef MQC_TEM_TO_CHARS
    if (!portavel)
    {
        char buf[40];
        const auto r = std::to_chars(buf, buf + sizeof(buf), valor, std::chars_format::scientific);
        return std::string(buf, r.ptr);
    }
#else
    (void)portavel;
#endif
    const double v = std::fabs(valor);
    std::string digitos;
    int expoente = 0;
    int baixo = 1;
    int alto = 17;
    candidatoComDigitos(v, alto, digitos, expoente);
    while (baixo < alto)
    {
        const int meio = (baixo + alto)/2;
        std::string d;
        int x = 0;
        if (candidatoComDigitos(v, meio, d, x))
        {
            digitos = d;
            expoente = x;
            alto = meio;
        }
        else
        {
            baixo = meio + 1;
        }
    }
    while (digitos.size() > 1 && digitos.back() == '0')
    {
        digitos.pop_back();
    }
    char ex[16];
    std::snprintf(ex, sizeof(ex), "e%c%02d", expoente < 0 ? '-' : '+', std::abs(expoente));
    std::string r = valor < 0 ? "-" : "";
    r += digitos.substr(0, 1);
    if (digitos.size() > 1)
    {
        r += "." + digitos.substr(1);
    }
    return r + ex;
}

std::string formata(double valor, bool portavel)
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
    const std::string cient = cientificoMaisCurto(valor, portavel);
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

}  // namespace

std::string formataDouble(double valor)
{
    return formata(valor, false);
}

std::string formataDoublePortavel(double valor)
{
    return formata(valor, true);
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
