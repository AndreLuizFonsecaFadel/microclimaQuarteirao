cmake_minimum_required(VERSION 3.20)
project(microclimaQuarteiraoCpp LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_compile_options(-Wall -Wextra -Wpedantic -ffp-contract=off)

add_library(mqcNucleo STATIC
    nucleo/src/constantes.cpp
    nucleo/src/contrato_texto.cpp
    nucleo/src/geometria.cpp
    nucleo/src/glue.cpp
    nucleo/src/linear.cpp
    nucleo/src/rede_multizona.cpp
    nucleo/src/saida_json.cpp
    nucleo/src/zonas.cpp
)
target_include_directories(mqcNucleo PUBLIC nucleo/include)

enable_testing()

find_package(Python3 COMPONENTS Interpreter REQUIRED)

add_executable(teste_constantes testes/teste_constantes.cpp)
target_include_directories(teste_constantes PRIVATE testes)
target_link_libraries(teste_constantes PRIVATE mqcNucleo)
add_test(NAME constantes COMMAND teste_constantes)

add_executable(teste_geometria testes/teste_geometria.cpp)
target_include_directories(teste_geometria PRIVATE testes)
target_link_libraries(teste_geometria PRIVATE mqcNucleo)
target_compile_definitions(teste_geometria PRIVATE
    MQC_DIR_DADOS="${CMAKE_CURRENT_SOURCE_DIR}/testes/dados")
add_test(NAME geometria COMMAND teste_geometria)

add_executable(teste_zonas testes/teste_zonas.cpp)
target_include_directories(teste_zonas PRIVATE testes)
target_link_libraries(teste_zonas PRIVATE mqcNucleo)
target_compile_definitions(teste_zonas PRIVATE
    MQC_DIR_DADOS="${CMAKE_CURRENT_SOURCE_DIR}/testes/dados")
add_test(NAME zonas COMMAND teste_zonas)

add_executable(teste_contrato testes/teste_contrato.cpp)
target_include_directories(teste_contrato PRIVATE testes)
target_link_libraries(teste_contrato PRIVATE mqcNucleo)
target_compile_definitions(teste_contrato PRIVATE
    MQC_DIR_DADOS="${CMAKE_CURRENT_SOURCE_DIR}/testes/dados")
add_test(NAME contrato COMMAND teste_contrato)

add_executable(teste_glue testes/teste_glue.cpp)
target_include_directories(teste_glue PRIVATE testes)
target_link_libraries(teste_glue PRIVATE mqcNucleo)
target_compile_definitions(teste_glue PRIVATE
    MQC_DIR_DADOS="${CMAKE_CURRENT_SOURCE_DIR}/testes/dados")
add_test(NAME glue COMMAND teste_glue)

add_executable(teste_json testes/teste_json.cpp)
target_include_directories(teste_json PRIVATE testes)
target_link_libraries(teste_json PRIVATE mqcNucleo)
target_compile_definitions(teste_json PRIVATE
    MQC_DIR_DADOS="${CMAKE_CURRENT_SOURCE_DIR}/testes/dados")
add_test(NAME json COMMAND teste_json)

add_test(NAME rede_multizona
    COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/testes/testa_rede_multizona.py)

add_executable(teste_rede_multizona testes/teste_rede_multizona.cpp)
target_include_directories(teste_rede_multizona PRIVATE testes)
target_link_libraries(teste_rede_multizona PRIVATE mqcNucleo)
add_test(NAME rede_multizona_cpp COMMAND teste_rede_multizona)
