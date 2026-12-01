#include "externalCoupled.H"
#include "addToRunTimeSelectionTable.H"

namespace Foam
{
namespace functionObjects
{

class acoplamentoEsparso : public externalCoupled
{
    label intervalo_;
    label anterior_;

public:
    TypeName("acoplamentoEsparso");

    acoplamentoEsparso(const word& nome, const Time& tempo, const dictionary& dict)
    :
        externalCoupled(nome, tempo, dict),
        intervalo_(dict.get<label>("intervaloPassos")),
        anterior_(-1)
    {
        if (intervalo_ < 1)
        {
            FatalIOErrorInFunction(dict) << "intervaloPassos deve ser positivo"
                << exit(FatalIOError);
        }
    }

    virtual bool execute()
    {
        if (anterior_ < 0 || time_.timeIndex() - anterior_ >= intervalo_
            || time_.writeTime() || time_.value() >= time_.endTime().value())
        {
            externalCoupled::execute(0);
            anterior_ = time_.timeIndex();
        }
        return true;
    }
};

defineTypeNameAndDebug(acoplamentoEsparso, 0);
addToRunTimeSelectionTable(functionObject, acoplamentoEsparso, dictionary);

}
}
