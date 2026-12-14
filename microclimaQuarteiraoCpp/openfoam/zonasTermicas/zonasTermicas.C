// functionObject zonasTermicas: acopla o CFD as zonas termicas das casas sem
// passar por arquivo. Substitui o externalCoupled + termica/
// external_coupled_quadrantes.py (oraculo: tag oraculo-python-v1).
//
// A cada passo, ou a cada intervaloPassos (execute, ao final do passo, como o
// externalCoupled):
//   1. cada rank le T, qdot, qr e qPrimario das suas faces e soma por
//      (patch, fatia da zona) com mqc::agrega;
//   2. as somas, as unicas grandezas que cruzam ranks, sao somadas com
//      Pstream::listReduce, e o resultado e identico em todos os ranks;
//   3. todos os ranks resolvem as zonas com o mesmo estado e as mesmas somas,
//      o que dispensa broadcast (o solver custa ms; a mensagem custaria mais
//      do que a conta);
//   4. cada rank aplica na sua parte da parede refValue = T, refGrad = 0,
//      valueFraction = 1, o que o Python escrevia em T.in;
//   5. o mestre grava termica_trocas/troca_NNNN.json a cada troca e
//      termica_estado.json a cada escrita de campos e no fim, no formato do
//      Python (mqc/saida_json.hpp).

#include "fvMeshFunctionObject.H"
#include "addToRunTimeSelectionTable.H"
#include "volFields.H"
#include "OSspecific.H"
#include "OStringStream.H"
#include "IStringStream.H"
#include "Pstream.H"
#include "externalCoupledTemperatureMixedFvPatchScalarField.H"

#include "mqc/contrato_texto.hpp"
#include "mqc/glue.hpp"
#include "mqc/saida_json.hpp"

#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <iterator>
#include <set>
#include <stdexcept>
#include <string>

namespace Foam
{
namespace functionObjects
{

class zonasTermicas : public fvMeshFunctionObject
{
    // Contrato e estado entre trocas: identicos em todos os ranks
    mqc::ContratoTexto contratoTxt_;
    mqc::EstadoContrato estado_;

    // Faces locais por patch: pesos e area geometrica fixos, o resto por troca
    mqc::Patches patches_;
    std::map<std::string, label> idPatch_;

    word campoQr_;
    word campoQPrimario_;
    scalar relaxacao_;
    label digitosAplicados_;
    label intervalo_;
    label anterior_;
    scalar tempoAnterior_;
    label trocas_;
    bool log_;
    bool iniciado_;
    std::string pastaTrocas_;
    std::string arquivoEstado_;

    void prepara();
    void retoma(const dictionary& dict);
    void leFaces();
    void aplica(const std::map<std::string, std::vector<double>>& temperaturas);
    void escreve(const std::vector<mqc::ResultadoCasa>& casas, scalar delta);
    void escreveEstado() const;
    void abortaSeAlgumRankFalhou(const std::string& erro) const;

public:
    TypeName("zonasTermicas");

    zonasTermicas
    (
        const word& nome, const Time& tempo, const dictionary& dict
    )
    :
        fvMeshFunctionObject(nome, tempo, dict),
        relaxacao_(0.2),
        digitosAplicados_(0),
        intervalo_(1),
        anterior_(-1),
        tempoAnterior_(0),
        trocas_(0),
        log_(true),
        iniciado_(false)
    {
        read(dict);
    }

    virtual bool read(const dictionary& dict);
    virtual bool execute();
    virtual bool write();
    virtual bool end();
};

defineTypeNameAndDebug(zonasTermicas, 0);
addToRunTimeSelectionTable(functionObject, zonasTermicas, dictionary);


bool zonasTermicas::read(const dictionary& dict)
{
    fvMeshFunctionObject::read(dict);

    // Caminho relativo vale a partir do caso (a raiz, tambem em paralelo)
    fileName contrato = dict.get<fileName>("contrato");
    if (!contrato.isAbsolute())
    {
        contrato = time_.globalPath()/contrato;
    }
    campoQr_ = dict.getOrDefault<word>("campoQr", "qr");
    campoQPrimario_ = dict.getOrDefault<word>("campoQPrimario", "qprimaryRad_0");
    relaxacao_ = dict.getOrDefault<scalar>("relaxacao", 0.2);
    digitosAplicados_ = dict.getOrDefault<label>("digitosAplicados", 0);
    intervalo_ = dict.getOrDefault<label>("intervaloPassos", 1);
    if (dict.getOrDefault<label>("calcFrequency", 1) != 1)
    {
        FatalIOErrorInFunction(dict)
            << "calcFrequency nao e usado: troca esparsa e intervaloPassos"
            << exit(FatalIOError);
    }
    log_ = dict.getOrDefault<bool>("log", true);

    if
    (
        relaxacao_ <= 0 || relaxacao_ > 1 || intervalo_ < 1
     || digitosAplicados_ < 0 || digitosAplicados_ > 17
    )
    {
        FatalIOErrorInFunction(dict)
            << "relaxacao em (0, 1], intervaloPassos >= 1 e "
            << "digitosAplicados em [0, 17]" << exit(FatalIOError);
    }

    std::ifstream arq(contrato.c_str());
    if (!arq)
    {
        FatalIOErrorInFunction(dict)
            << "contrato nao encontrado: " << contrato << exit(FatalIOError);
    }
    try
    {
        contratoTxt_ = mqc::leContratoTexto(arq);
        mqc::validaPesosContraZonas(contratoTxt_);
        if (!iniciado_)
        {
            estado_ = mqc::inicializa(contratoTxt_.contrato);
        }
        prepara();
    }
    catch (const std::exception& e)
    {
        FatalIOErrorInFunction(dict)
            << "contrato " << contrato << ": " << e.what() << exit(FatalIOError);
    }

    pastaTrocas_ = (time_.globalPath()/"termica_trocas").c_str();
    arquivoEstado_ = (time_.globalPath()/"termica_estado.json").c_str();
    if (!iniciado_)
    {
        iniciado_ = true;
        if (time_.timeIndex() > 0)
        {
            retoma(dict);
        }
    }
    if (Pstream::master())
    {
        mkDir(fileName(pastaTrocas_));
    }
    return true;
}


void zonasTermicas::prepara()
{
    std::set<std::string> patchesCfd;
    for (const mqc::Casa& casa : contratoTxt_.contrato.casas)
    {
        for (const mqc::Zona& z : casa.zonas)
        {
            for (const mqc::Componente& p : z.componentes)
            {
                if (p.patchCfd)
                {
                    patchesCfd.insert(*p.patchCfd);
                }
            }
        }
    }

    patches_.clear();
    idPatch_.clear();
    const polyBoundaryMesh& bm = mesh_.boundaryMesh();
    const pointField& pontos = mesh_.points();

    for (const std::string& nome : patchesCfd)
    {
        // Patch de pesos declarados nao depende do corte dos quadrantes; os
        // demais, de nome casa_<casa>_<superficie>, dependem do corte da casa
        const auto declarados = contratoTxt_.pesos.find(nome);
        std::array<double, 2> corte = {{0.0, 0.0}};
        if (declarados == contratoTxt_.pesos.end())
        {
            const std::size_t a = nome.find('_');
            const std::size_t b = nome.find('_', a + 1);
            const std::string casa =
                (a == std::string::npos) ? "" : nome.substr(a + 1, b - a - 1);
            const auto achado = contratoTxt_.cortes.find(casa);
            if (achado == contratoTxt_.cortes.end())
            {
                throw std::invalid_argument
                (
                    "patch " + nome + ": sem 'corte' para a casa '" + casa
                  + "' e sem 'pesos' declarados"
                );
            }
            corte = achado->second;
        }

        // Patch ausente neste rank (decomposicao) conta como vazio
        const label id = bm.findPatchID(nome);
        mqc::PatchCfd& faces = patches_[nome];
        idPatch_[nome] = id;
        if (id < 0)
        {
            continue;
        }
        const polyPatch& pp = bm[id];
        faces.resize(pp.size());
        forAll(pp, i)
        {
            const face& f = mesh_.faces()[pp.start() + i];
            mqc::Poligono vertices;
            for (const label p : f)
            {
                vertices.push_back
                (
                    {{pontos[p].x(), pontos[p].y(), pontos[p].z()}}
                );
            }
            const mqc::GeometriaFace g =
                (declarados != contratoTxt_.pesos.end())
              ? mqc::preparaFaceDeclarada(vertices, declarados->second)
              : mqc::preparaFace
                (
                    vertices, corte[0], corte[1]
                );
            faces[i].pesos = g.pesos;
            faces[i].areaGeometricaM2 = g.areaM2;
        }
    }
}


void zonasTermicas::leFaces()
{
    const volScalarField& T = mesh_.lookupObject<volScalarField>("T");
    const volScalarField& qr = mesh_.lookupObject<volScalarField>(campoQr_);
    const volScalarField& qp =
        mesh_.lookupObject<volScalarField>(campoQPrimario_);

    for (auto& par : patches_)
    {
        const label id = idPatch_.at(par.first);
        if (id < 0)
        {
            continue;
        }
        const auto* bc =
            dynamic_cast<const externalCoupledTemperatureMixedFvPatchScalarField*>
            (
                &T.boundaryField()[id]
            );
        if (!bc)
        {
            throw std::runtime_error
            (
                "T no patch " + par.first + " nao e externalCoupledTemperature"
            );
        }

        // writeData calcula qdot como o externalCoupled; o texto fica em memoria
        OStringStream os;
        os.precision(17);
        bc->writeData(os);
        IStringStream is(os.str());

        const scalarField& qrp = qr.boundaryField()[id];
        const scalarField& qpp = qp.boundaryField()[id];
        mqc::PatchCfd& faces = par.second;
        for (std::size_t i = 0; i < faces.size(); ++i)
        {
            scalar area, temperatura, qdot, htc;
            is >> area >> temperatura >> qdot >> htc;
            faces[i].areaM2 = area;
            faces[i].temperaturaK = temperatura;
            faces[i].qdotWm2 = qdot;
            faces[i].qrWm2 = qrp[i];
            faces[i].qPrimarioWm2 = qpp[i];
        }
    }
}


// Excecao so num rank travaria os outros no reduce seguinte: decide em conjunto
void zonasTermicas::abortaSeAlgumRankFalhou(const std::string& erro) const
{
    label falhou = erro.empty() ? 0 : 1;
    reduce(falhou, maxOp<label>());
    if (falhou)
    {
        FatalErrorInFunction
            << "troca " << trocas_ + 1 << ": "
            << (erro.empty() ? std::string("falha em outro rank") : erro)
            << exit(FatalError);
    }
}


void zonasTermicas::aplica
(
    const std::map<std::string, std::vector<double>>& temperaturas
)
{
    volScalarField& T = mesh_.lookupObjectRef<volScalarField>("T");
    for (const auto& par : temperaturas)
    {
        const label id = idPatch_.at(par.first);
        if (id < 0)
        {
            continue;
        }
        auto& bc = refCast<externalCoupledTemperatureMixedFvPatchScalarField>
        (
            T.boundaryFieldRef()[id]
        );
        for (std::size_t i = 0; i < par.second.size(); ++i)
        {
            double t = par.second[i];
            if (digitosAplicados_ > 0)
            {
                // Diagnostico de paridade: o Python gravava T.in com %.12g
                char texto[40];
                std::snprintf(texto, sizeof(texto), "%.*g", digitosAplicados_, t);
                t = std::strtod(texto, nullptr);
            }
            bc.refValue()[i] = t;
            bc.refGrad()[i] = 0;
            bc.valueFraction()[i] = 1;
        }
    }
}


namespace
{

// Escreve num temporario e renomeia, para o leitor nunca ver arquivo pela
// metade (o Python tambem faz fsync; aqui nao, por custo em NFS a cada passo)
void gravaAtomico(const std::string& caminho, const std::string& texto)
{
    const std::string temporario = caminho + ".tmp";
    std::ofstream saida(temporario.c_str());
    saida << texto;
    saida.close();
    if (!saida || std::rename(temporario.c_str(), caminho.c_str()) != 0)
    {
        throw std::runtime_error("falha ao gravar " + caminho);
    }
}

} // namespace


void zonasTermicas::escreve
(
    const std::vector<mqc::ResultadoCasa>& casas, scalar delta
)
{
    if (!Pstream::master())
    {
        return;
    }
    const label indice = trocas_ + 1;
    char nome[32];
    std::snprintf(nome, sizeof(nome), "/troca_%04d.json", int(indice));
    try
    {
        gravaAtomico
        (
            pastaTrocas_ + nome,
            mqc::jsonTroca(casas, delta, time_.value(), int(indice))
        );
    }
    catch (const std::exception& e)
    {
        FatalErrorInFunction << e.what() << exit(FatalError);
    }
}


// Estado entre trocas, no formato do Python: serve a conferencia de fim de
// rodada e a uma futura retomada
void zonasTermicas::escreveEstado() const
{
    if (!Pstream::master() || trocas_ == 0)
    {
        return;
    }
    try
    {
        gravaAtomico
        (
            arquivoEstado_, mqc::jsonEstado(estado_, tempoAnterior_, int(trocas_))
        );
    }
    catch (const std::exception& e)
    {
        FatalErrorInFunction << e.what() << exit(FatalError);
    }
}


bool zonasTermicas::write()
{
    escreveEstado();
    return true;
}


bool zonasTermicas::end()
{
    escreveEstado();
    return true;
}


// Retomada: restaura o estado das zonas gravado junto do ultimo tempo escrito.
// O estado e o tempo gravado tem de ser os do tempo de partida do CFD, senao
// zonas e CFD ficariam em instantes diferentes.
void zonasTermicas::retoma(const dictionary& dict)
{
    try
    {
        std::ifstream arq(arquivoEstado_.c_str());
        if (!arq)
        {
            throw std::runtime_error("retomada sem " + arquivoEstado_);
        }
        const std::string texto
        (
            (std::istreambuf_iterator<char>(arq)), std::istreambuf_iterator<char>()
        );
        const mqc::EstadoRetomada lido = mqc::leEstadoJson(texto, estado_);
        if (std::abs(lido.tempoS - time_.value()) > 1e-3)
        {
            throw std::runtime_error
            (
                "estado em t = " + std::to_string(lido.tempoS)
              + " s, CFD retoma de t = " + std::to_string(time_.value()) + " s"
            );
        }
        estado_ = lido.estado;
        trocas_ = lido.passos;
        tempoAnterior_ = lido.tempoS;
    }
    catch (const std::exception& e)
    {
        FatalIOErrorInFunction(dict) << e.what() << exit(FatalIOError);
    }
    Info<< type() << ": retomada em t = " << tempoAnterior_
        << " com " << trocas_ << " trocas anteriores" << endl;
}


bool zonasTermicas::execute()
{
    // Mesma regra do acoplamentoEsparso do Python: primeiro passo, a cada
    // intervaloPassos, nas gravacoes e no ultimo passo
    if
    (
        anterior_ >= 0
     && time_.timeIndex() - anterior_ < intervalo_
     && !time_.writeTime()
     && time_.value() < time_.endTime().value()
    )
    {
        return true;
    }

    // delta como o Python: o deltaT do CFD a cada passo; o intervalo entre
    // trocas quando elas sao esparsas
    const scalar delta =
        (intervalo_ == 1) ? time_.deltaTValue() : time_.value() - tempoAnterior_;

    std::string erro;
    mqc::SomasCfd somas;
    try
    {
        leFaces();
        somas = mqc::agrega(contratoTxt_.contrato, patches_);
    }
    catch (const std::exception& e)
    {
        erro = e.what();
    }
    abortaSeAlgumRankFalhou(erro);

    // As chaves (uma por componente ligado ao CFD) sao iguais em todos os
    // ranks, na ordem do std::map: a lista tem o mesmo layout em todos
    scalarList lista(4*somas.size());
    label k = 0;
    for (const auto& par : somas)
    {
        lista[k++] = par.second.areaM2;
        lista[k++] = par.second.areaQdot;
        lista[k++] = par.second.areaQr;
        lista[k++] = par.second.areaQPrimario;
    }
    Pstream::listReduce(lista, sumOp<scalar>());
    k = 0;
    for (auto& par : somas)
    {
        par.second.areaM2 = lista[k++];
        par.second.areaQdot = lista[k++];
        par.second.areaQr = lista[k++];
        par.second.areaQPrimario = lista[k++];
    }

    mqc::SaidaTroca saida;
    try
    {
        saida.casas = mqc::resolveContrato
        (
            contratoTxt_.contrato, somas, estado_, delta
        );
        saida.temperaturaAplicadaK = mqc::distribui
        (
            patches_,
            mqc::temperaturasExternas(contratoTxt_.contrato, saida.casas),
            relaxacao_
        );
        for (const mqc::ResultadoCasa& casa : saida.casas)
        {
            estado_[casa.nome] = mqc::estadoDe(casa);
        }
    }
    catch (const std::exception& e)
    {
        erro = e.what();
    }
    abortaSeAlgumRankFalhou(erro);

    aplica(saida.temperaturaAplicadaK);
    escreve(saida.casas, delta);
    tempoAnterior_ = time_.value();
    anterior_ = time_.timeIndex();
    ++trocas_;

    if (log_)
    {
        Info<< type() << ": troca " << trocas_ << " t = " << time_.value()
            << " delta = " << delta << endl;
    }
    return true;
}

} // namespace functionObjects
} // namespace Foam
