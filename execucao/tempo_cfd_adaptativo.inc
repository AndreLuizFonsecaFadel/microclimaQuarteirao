    tempoCfdAdaptativo
    {
        type coded;
        libs (utilityFunctionObjects);
        name tempoCfdAdaptativoImpl;
        executeControl timeStep;
        executeInterval 1;
        codeInclude
        #{
            #include <fstream>
            #include <iomanip>
            #include <cstdio>
        #};
        codeExecute
        #{
            if (Pstream::master())
            {
                const fileName destino(time_.globalPath()/"comms"/"tempo_cfd");
                const fileName temporario(destino + ".tmp");
                std::ofstream out(temporario.c_str());
                out << time_.timeIndex() << " " << std::setprecision(17)
                    << time_.value() << " " << time_.deltaTValue() << std::endl;
                out.close();
                if (!out || std::rename(temporario.c_str(), destino.c_str()) != 0)
                {
                    FatalErrorInFunction << "Falha ao publicar tempo CFD"
                        << exit(FatalError);
                }
            }
        #};
    }
