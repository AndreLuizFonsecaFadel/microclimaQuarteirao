#!/usr/bin/env bash
# Constroi o nucleo C++ com GCC 8.5 (compilador padrao do sistema) e com o GCC
# do ambiente OpenFOAM v2606, roda a suite completa (ctest, que inclui a paridade
# byte a byte do JSON com o oraculo Python) em cada um e compila as tres
# bibliotecas do OpenFOAM numa pasta nomeada pelo hash do conjunto.
#
# Nada e escrito no repositorio nem em workspace/bibliotecas_*: tudo vai para
# SAIDA (padrao workspace/toolchains/<data>).
#
# Uso: bash microclimaQuarteiraoCpp/execucao/verifica_toolchains.sh [SAIDA]
#      MQC_ATIVAR=<ativar_v2606.sh> para outro ambiente OpenFOAM
set -uo pipefail

CPP=$(cd "$(dirname "$0")/.." && pwd)
RAIZ=$(cd "$CPP/.." && pwd)
ATIVAR="${MQC_ATIVAR:-$(cd "$RAIZ/.." && pwd)/ativar_v2606.sh}"
[ -f "$ATIVAR" ] || { echo "ERRO: $ATIVAR nao existe (defina MQC_ATIVAR)" >&2; exit 2; }
SAIDA="${1:-$RAIZ/workspace/toolchains/$(date +%y%m%d_%H%M%S)}"
[ ! -e "$SAIDA" ] || { echo "ERRO: $SAIDA existe; nao sobrescrevo" >&2; exit 2; }
mkdir -p "$SAIDA"
RESUMO="$SAIDA/resumo.txt"
FALHAS=0

constroi_e_testa() {
    local rotulo="$1" ativar="$2"
    (
        set +u
        set --  # o bashrc do OpenFOAM le $1: argumentos da funcao o fariam travar
        if [ -n "$ativar" ]; then source "$ativar" >/dev/null 2>&1; fi
        CXX=$(command -v g++)
        echo "compilador: $("$CXX" --version | head -1) ($CXX)"
        cmake -S "$CPP" -B "$SAIDA/$rotulo" -DCMAKE_CXX_COMPILER="$CXX" >/dev/null &&
            make -C "$SAIDA/$rotulo" -j8 >/dev/null 2>"$SAIDA/$rotulo.make.err" &&
            (cd "$SAIDA/$rotulo" && ctest 2>&1 | tail -4)
    ) >"$SAIDA/$rotulo.log" 2>&1
    local codigo=$?
    echo "== $rotulo (codigo $codigo) ==" | tee -a "$RESUMO"
    cat "$SAIDA/$rotulo.log" | tee -a "$RESUMO"
    [ "$codigo" = 0 ] || FALHAS=$((FALHAS + 1))
}

constroi_e_testa gcc_sistema ""
constroi_e_testa gcc_openfoam "$ATIVAR"

# Bibliotecas do OpenFOAM: copia de trabalho, destino em SAIDA/lib
FONTE="$SAIDA/fonte"
mkdir -p "$FONTE/microclimaQuarteiraoCpp/openfoam" "$FONTE/execucao" "$SAIDA/lib"
cp -rP "$CPP/nucleo" "$FONTE/microclimaQuarteiraoCpp/"
cp -rP "$CPP/openfoam/zonasTermicas" "$FONTE/microclimaQuarteiraoCpp/openfoam/"
cp -rP "$RAIZ/execucao/acoplamento_esparso" "$RAIZ/execucao/controle_passo" "$FONTE/execucao/"
(
    set +u
    source "$ATIVAR" >/dev/null 2>&1
    export FOAM_USER_LIBBIN="$SAIDA/lib"
    for pasta in "$FONTE/microclimaQuarteiraoCpp/openfoam/zonasTermicas" \
                 "$FONTE/execucao/acoplamento_esparso" "$FONTE/execucao/controle_passo"; do
        echo "wmake libso $(basename "$pasta")"
        (cd "$pasta" && wmake libso) || exit 1
    done
) >"$SAIDA/log.wmake" 2>&1
CODIGO_LIB=$?
echo "== bibliotecas OpenFOAM (codigo $CODIGO_LIB) ==" | tee -a "$RESUMO"
if [ "$CODIGO_LIB" = 0 ]; then
    (cd "$SAIDA/lib" && sha256sum libmicroclima*.so > "$SAIDA/SHA256.txt")
    HASH=$(sha256sum "$SAIDA/SHA256.txt" | cut -c1-12)
    mv "$SAIDA/lib" "$SAIDA/bibliotecas_$HASH"
    cp "$SAIDA/SHA256.txt" "$SAIDA/bibliotecas_$HASH/"
    cat "$SAIDA/SHA256.txt" | tee -a "$RESUMO"
    echo "pasta: $SAIDA/bibliotecas_$HASH" | tee -a "$RESUMO"
else
    FALHAS=$((FALHAS + 1))
    tail -5 "$SAIDA/log.wmake" | tee -a "$RESUMO"
fi
echo "falhas: $FALHAS" | tee -a "$RESUMO"
[ "$FALHAS" = 0 ]
