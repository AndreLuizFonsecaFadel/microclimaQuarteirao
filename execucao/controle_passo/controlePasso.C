#include "timeFunctionObject.H"
#include "addToRunTimeSelectionTable.H"
#include "Time.H"
#include <cmath>
#include <limits>

namespace Foam
{
namespace functionObjects
{

class controlePasso : public timeFunctionObject
{
    scalar tetoInicial_;
    scalar periodo_;
    scalar fator_;
    scalar intervaloEscrita_;

public:
    TypeName("controlePasso");

    controlePasso(const word& nome, const Time& tempo, const dictionary& dict)
    :
        timeFunctionObject(nome, tempo),
        tetoInicial_(0),
        periodo_(0),
        fator_(0),
        intervaloEscrita_(0)
    {
        read(dict);
    }

    virtual bool read(const dictionary& dict)
    {
        tetoInicial_ = dict.get<scalar>("tetoInicial");
        periodo_ = dict.get<scalar>("periodo");
        fator_ = dict.get<scalar>("fator");
        intervaloEscrita_ = dict.get<scalar>("intervaloEscrita");
        if (tetoInicial_ <= 0 || periodo_ <= 0 || fator_ < 1 ||
            intervaloEscrita_ <= 0)
        {
            FatalIOErrorInFunction(dict) << "Parametros de passo invalidos"
                << exit(FatalIOError);
        }
        return true;
    }

    virtual bool adjustTimeStep()
    {
        const scalar t = time_.value();
        const scalar eps = 8*std::numeric_limits<scalar>::epsilon()
                         * max(1.0, mag(t));
        const scalar etapa = floor((t + eps)/periodo_);
        const scalar teto = tetoInicial_*pow(fator_, etapa);
        const scalar proximaEtapa = (etapa + 1)*periodo_;
        const scalar proximaEscrita =
            (floor((t + eps)/intervaloEscrita_) + 1)*intervaloEscrita_;
        const scalar restante = min(min(proximaEtapa, proximaEscrita),
                                   time_.endTime().value()) - t;
        if (restante <= 0 || teto <= 0)
        {
            FatalErrorInFunction << "Tempo ou teto invalido" << exit(FatalError);
        }
        scalar dt = min(time_.deltaTValue(), teto);
        if (restante <= 1.5*dt)
        {
            dt = restante/ceil(restante/dt - 1e-12);
        }
        const_cast<Time&>(time_).setDeltaT(dt, false);
        return true;
    }

    virtual bool execute() { return true; }
    virtual bool write() { return true; }
};

defineTypeNameAndDebug(controlePasso, 0);
addToRunTimeSelectionTable(functionObject, controlePasso, dictionary);

}
}
