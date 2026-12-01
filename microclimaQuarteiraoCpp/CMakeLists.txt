cmake_minimum_required(VERSION 3.20)
project(microclimaQuarteiraoCpp LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_compile_options(-Wall -Wextra -Wpedantic)

add_library(mqcNucleo STATIC
    nucleo/src/constantes.cpp
)
target_include_directories(mqcNucleo PUBLIC nucleo/include)

enable_testing()

add_executable(teste_constantes testes/teste_constantes.cpp)
target_include_directories(teste_constantes PRIVATE testes)
target_link_libraries(teste_constantes PRIVATE mqcNucleo)
add_test(NAME constantes COMMAND teste_constantes)
