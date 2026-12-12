cmake_minimum_required(VERSION 3.24)
project(hpc_ia_gemm LANGUAGES CXX CUDA)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CUDA_STANDARD 17)
set(CMAKE_CUDA_STANDARD_REQUIRED ON)

find_package(BLAS REQUIRED)
find_package(CUDAToolkit REQUIRED)

# O alvo BLAS::BLAS não carrega diretórios de include; cblas.h precisa ser localizado.
find_path(CBLAS_INCLUDE_DIR
  NAMES cblas.h
  HINTS ${BLAS_INCLUDE_DIRS}
  PATH_SUFFIXES include openblas
)
if(NOT CBLAS_INCLUDE_DIR)
  message(FATAL_ERROR "cblas.h não encontrado; verifique o prefixo do OpenBLAS no ambiente Spack")
endif()

# NVIDIA A2 = GA107 = sm_86; sobrescreva com -DGEMM_CUDA_ARCHITECTURES se necessário.
set(GEMM_CUDA_ARCHITECTURES 86 CACHE STRING "Arquiteturas CUDA alvo")

add_executable(gemm_bench src/gemm_bench.cpp)
target_include_directories(gemm_bench PRIVATE ${CBLAS_INCLUDE_DIR})
target_link_libraries(gemm_bench PRIVATE BLAS::BLAS CUDA::cudart CUDA::cublas)
target_compile_options(gemm_bench PRIVATE
  $<$<COMPILE_LANGUAGE:CXX>:-O3>
  $<$<COMPILE_LANGUAGE:CUDA>:-O3>
)
set_target_properties(gemm_bench PROPERTIES CUDA_ARCHITECTURES ${GEMM_CUDA_ARCHITECTURES})
