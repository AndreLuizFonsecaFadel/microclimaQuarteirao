#include "argList.H"
#include "Time.H"
#include "fvMesh.H"
#include "IOdictionary.H"
#include "solarCalculator.H"
#include <cmath>

int main(int argc, char *argv[])
{
    using namespace Foam;
    #include "setRootCaseLists.H"
    #include "createTime.H"
    fvMesh mesh(IOobject(fvMesh::defaultRegion, runTime.timeName(),
                        runTime, IOobject::MUST_READ));

    Foam::IOdictionary radiation
    (
        Foam::IOobject
        (
            "radiationProperties", runTime.constant(), mesh,
            Foam::IOobject::MUST_READ, Foam::IOobject::NO_WRITE
        )
    );
    Foam::dictionary original(radiation.subDict("solarLoadCoeffs"));
    Foam::dictionary normalizado(original);
    const Foam::scalar inicio = original.get<Foam::scalar>("startTime");
    if (inicio != 5)
    {
        FatalErrorInFunction << "Teste requer inicio as 05h"
            << exit(FatalError);
    }
    Foam::solarCalculator nativo(original, mesh);
    Foam::scalar maiorDiferencaDireta = 0;
    Foam::scalar maiorDiferencaDifusa = 0;
    Foam::scalar maiorDirecao = 0;
    Foam::vectorField normais(6);
    normais[0] = Foam::vector(1, 0, 0);
    normais[1] = Foam::vector(-1, 0, 0);
    normais[2] = Foam::vector(0, 1, 0);
    normais[3] = Foam::vector(0, -1, 0);
    normais[4] = Foam::vector(0, 0, 1);
    normais[5] = Foam::vector(0, 0, -1);
    for (int segundos = 0; segundos <= 86400; segundos += 60)
    {
        runTime.setTime(Foam::scalar(segundos), segundos / 60);
        const Foam::scalar hora = inicio + std::fmod(segundos / 3600.0, 24.0);
        normalizado.set("startTime", inicio - 24.0*std::floor(hora / 24.0));
        Foam::solarCalculator referencia(normalizado, mesh);
        nativo.correctSunDirection();
        referencia.correctSunDirection();
        maiorDirecao = Foam::max(maiorDirecao,
            Foam::mag(nativo.direction() - referencia.direction()));
        maiorDiferencaDireta = Foam::max(maiorDiferencaDireta,
            Foam::mag(nativo.directSolarRad()*nativo.direction()
                    - referencia.directSolarRad()*referencia.direction()));
        const Foam::scalarField difNativo(nativo.diffuseSolarRad(normais));
        const Foam::scalarField difReferencia(referencia.diffuseSolarRad(normais));
        forAll(difNativo, i)
        {
            maiorDiferencaDifusa = Foam::max(maiorDiferencaDifusa,
                Foam::mag(difNativo[i] - difReferencia[i]));
        }
    }
    Foam::Info << "Maior diferenca de direcao: " << maiorDirecao << Foam::nl
        << "Maior diferenca de vetor direto W/m2: " << maiorDiferencaDireta << Foam::nl
        << "Maior diferenca difusa W/m2: " << maiorDiferencaDifusa << Foam::nl;
    if (maiorDirecao < 0.1)
    {
        FatalErrorInFunction << "Referencia nao detectou a diferenca de direcao"
            << exit(FatalError);
    }
    if (maiorDiferencaDireta > 1e-8 || maiorDiferencaDifusa > 1e-8)
    {
        FatalErrorInFunction << "Diferenca solar relevante no ciclo"
            << exit(FatalError);
    }
    return 0;
}
