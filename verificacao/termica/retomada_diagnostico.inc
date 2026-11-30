// Experimento D85: somente casos descartaveis, nao e retomada validada.
    preparaRetomadaD85
    {
        type coded;
        libs (utilityFunctionObjects);
        name preparaRetomadaD85Impl;
        codeInclude
        #{
            #include "fvCFD.H"
        #};
        codeOptions
        #{
            -I$(LIB_SRC)/finiteVolume/lnInclude
        #};
        codeLibs
        #{
            -lfiniteVolume
        #};
        codeRead
        #{
            const fvMesh& mesh = time_.lookupObject<fvMesh>(polyMesh::defaultRegion);
            volScalarField& dpdt = mesh.lookupObjectRef<volScalarField>("dpdt");
            dpdt.writeOpt(IOobject::AUTO_WRITE);
            if (time_.value() > 0 && time_.value() == time_.startTime().value())
            {
                volScalarField dpdtSalvo
                (
                    IOobject("dpdt", time_.timeName(), mesh,
                        IOobject::MUST_READ, IOobject::NO_WRITE, false),
                    mesh
                );
                dpdt == dpdtSalvo;
                volScalarField pressaoSalva
                (
                    IOobject("p_rgh", time_.timeName(), mesh,
                        IOobject::MUST_READ, IOobject::NO_WRITE, false),
                    mesh
                );
                volScalarField& pressao = mesh.lookupObjectRef<volScalarField>("p_rgh");
                pressao == pressaoSalva;
                volScalarField& K = mesh.lookupObjectRef<volScalarField>("K");
                K.oldTime();
                Info<< "D85: pressao, dpdt e historico de K restaurados" << endl;
            }
        #};
        codeExecute #{ #};
    }
