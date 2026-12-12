// ============================================================================
// gemm_bench.cpp - benchmark de multiplicacao de matrizes densas em FP32.
//
// Mede a mesma operacao C = A*B de tres formas: CPU (OpenBLAS/cblas_sgemm),
// uma GPU (cuBLAS/cublasSgemm) e duas GPUs no mesmo no (divisao por linhas).
// A saida e uma linha CSV por execucao, consumida pelos jobs Slurm.
// ============================================================================

// Nota 1: os dois primeiros cabecalhos vem do toolkit CUDA. Eles declaram as
// funcoes de runtime (cudaMalloc, cudaMemcpy) e a API cuBLAS. O terceiro vem do
// OpenBLAS e define a interface BLAS em C: sem ele o compilador nao conhece
// cblas_sgemm. Incluir o cabecalho nao basta para linkar; a biblioteca precisa
// aparecer no CMakeLists (CUDA::cudart, CUDA::cublas, BLAS::BLAS).
#include <cublas_v2.h>
#include <cuda_runtime.h>
#include <cblas.h>

// Nota 2: cabecalhos da biblioteca padrao. <chrono> mede tempo com relogio de
// alta resolucao; <random> gera os dados de entrada; <algorithm> fornece
// std::sort, usado para extrair a mediana; <iomanip> controla a precisao
// impressa no CSV.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <numeric>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>

// Nota 3: macro que envolve chamadas CUDA. A construcao "do { ... } while(0)"
// permite usar a macro como uma unica instrucao, exigindo o ponto e virgula
// final. Se fosse apenas "{ ... }", o uso dentro de um "if" sem chaves quebraria.
// O parametro x e avaliado uma unica vez (armazenado em "e"), o que evita
// executar a chamada CUDA duas vezes em caso de erro.
#define CUDA_CHECK(x) do { cudaError_t e=(x); if(e!=cudaSuccess) \
  throw std::runtime_error(std::string("CUDA: ")+cudaGetErrorString(e)); } while(0)
// Nota 4: mesma ideia para cuBLAS, que tem seu proprio tipo de status e nao
// fornece mensagem textual; por isso imprimimos apenas o codigo numerico.
#define CUBLAS_CHECK(x) do { cublasStatus_t s=(x); if(s!=CUBLAS_STATUS_SUCCESS) \
  throw std::runtime_error("cuBLAS failure code "+std::to_string((int)s)); } while(0)

// Nota 5: steady_clock e monotonico (nunca anda para tras, ao contrario de
// system_clock, que pode ser ajustado por NTP). Para medir duracao isso importa:
// um salto de horario produziria um tempo negativo.
using Clock = std::chrono::steady_clock;

// Nota 6: agregado simples com valores padrao, sem construtor explicito. Em C++
// o inicializador "= valor" define o padrao do membro, entao um Args declarado
// sem argumentos ja vem com modo cpu, N=2048 e 5 repeticoes medidas.
struct Args {
  std::string mode = "cpu";
  int n = 2048;
  int reps = 5;
  int device = 0;
};

// Nota 7: analisador de argumentos escrito a mao, em vez de getopt, para manter
// o binario portavel e sem dependencias. argv[0] e o nome do programa, por isso
// o laco comeca em 1. A comparacao "i+1<argc" impede ler alem do fim do vetor
// quando a opcao aparece sem valor (ex.: "./gemm_bench --n").
Args parse(int argc, char** argv) {
  Args a;
  for (int i=1; i<argc; ++i) {
    std::string k=argv[i];
    if (k=="--mode" && i+1<argc) a.mode=argv[++i];
    else if (k=="--n" && i+1<argc) a.n=std::stoi(argv[++i]);
    else if (k=="--reps" && i+1<argc) a.reps=std::stoi(argv[++i]);
    else if (k=="--device" && i+1<argc) a.device=std::stoi(argv[++i]);
    else if (k=="--help") {
      std::cout << "--mode cpu|gpu|multi-gpu --n N --reps R [--device D]\n";
      std::exit(0);
    } else throw std::runtime_error("Argumento desconhecido: "+k);
  }
  if (a.n<256 || a.reps<1) throw std::runtime_error("Use n>=256 e reps>=1");
  return a;
}

// Nota 8: preenche o vetor com valores pseudoaleatorios, mas a semente e fixa.
// Isso torna o benchmark reproduzivel: duas execucoes com o mesmo N operam sobre
// dados identicos. Nao e aleatoriedade estatistica, e determinismo de entrada.
void fill(std::vector<float>& v, unsigned seed) {
  std::mt19937 gen(seed);
  std::uniform_real_distribution<float> dist(-1.0f,1.0f);
  for (auto& x:v) x=dist(gen);
}

// Nota 9: GEMM quadrado de ordem N executa N^3 multiplicacoes e N^3 adicoes, ou
// seja, 2*N^3 operacoes de ponto flutuante. Dividir por 1e9 converte para GFLOP/s.
// Esta formula e a definicao de desempenho usada no artigo.
double gflops(int n, double sec) {
  return (2.0 * n * n * n) / (sec * 1.0e9);
}

// Nota 10: erro absoluto maximo, elemento a elemento. E a metrica de validacao
// numerica entre o resultado da GPU e a referencia da CPU: se um unico elemento
// divergir muito, a comparacao falha naquele ponto.
double max_abs_diff(const std::vector<float>& a, const std::vector<float>& b) {
  double m=0;
  for (size_t i=0;i<a.size();++i) m=std::max(m,(double)std::abs(a[i]-b[i]));
  return m;
}

// Nota 10b: estatisticas descritivas das repeticoes. A mediana sozinha nao mostra
// dispersao, entao reportamos tambem media, desvio padrao amostral (divisor n-1),
// minimo, maximo e coeficiente de variacao (CV = desvio/media). As amostras
// individuais viajam no CSV para que a analise possa ser refeita sem reexecutar.
struct Stats {
  double median=0, mean=0, stddev=0, min=0, max=0, cv_pct=0;
  std::string samples;  // tempos separados por ';' na ordem de medicao
};

// summarize recebe o vetor POR VALOR: ordena a propria copia para achar a mediana
// sem destruir a ordem cronologica que o chamador ainda pode querer.
Stats summarize(std::vector<double> t) {
  Stats s;
  if (t.empty()) return s;
  char buf[32];
  for (size_t i=0;i<t.size();++i) {
    std::snprintf(buf,sizeof(buf),"%.10g",t[i]);
    if (i) s.samples += ";";
    s.samples += buf;
  }
  std::sort(t.begin(),t.end());
  s.median = t[t.size()/2];
  s.min = t.front();
  s.max = t.back();
  // Nota 10c: acumular em double evita perda de precisao que ocorreria ao somar
  // milissegundos em float. O divisor n-1 (variancia amostral) e o correto quando
  // as repeticoes sao uma amostra do comportamento, nao a populacao inteira.
  double sum = std::accumulate(t.begin(),t.end(),0.0);
  s.mean = sum / static_cast<double>(t.size());
  double acc = 0.0;
  for (double x : t) acc += (x-s.mean)*(x-s.mean);
  s.stddev = t.size()>1 ? std::sqrt(acc/static_cast<double>(t.size()-1)) : 0.0;
  s.cv_pct = s.mean>0 ? 100.0*s.stddev/s.mean : 0.0;
  return s;
}

// Nota 10d: GFLOP/s e uma transformacao nao linear do tempo (1/t). Calcular a
// media de GFLOP/s a partir da media de tempo daria um valor errado, entao
// convertemos cada amostra e resumimos o conjunto transformado.
Stats gflops_stats(int n, const std::vector<double>& times) {
  std::vector<double> g;
  g.reserve(times.size());
  for (double t : times) g.push_back(gflops(n,t));
  return summarize(g);
}

// Nota 11: versao de referencia em CPU. Dois detalhes metodologicos:
// (a) o laco roda reps+1 vezes e descarta r==0, porque a primeira chamada paga
//     custos de primeiro toque na memoria e de ajuste de threads do OpenBLAS;
// (b) reporta-se a mediana, nao a media: a mediana e resistente a um pico
//     isolado de interferencia (outro processo no no, por exemplo).
void cpu(const Args& a, const std::vector<float>& A, const std::vector<float>& B,
         std::vector<float>& C) {
  std::vector<double> times;
  for (int r=0;r<a.reps+1;++r) {
    auto t0=Clock::now();
    // Nota 12: assinatura de cblas_sgemm: (ordem, transA, transB, M, N, K,
    // alpha, A, lda, B, ldb, beta, C, ldc). "lda" e o espacamento entre linhas
    // consecutivas da matriz, que aqui vale N porque a matriz e N x N densa e
    // contigua. alpha=1 e beta=0 significam C = 1*A*B + 0*C (sobrescreve C).
    cblas_sgemm(CblasRowMajor,CblasNoTrans,CblasNoTrans,
                a.n,a.n,a.n,1.0f,A.data(),a.n,B.data(),a.n,0.0f,C.data(),a.n);
    auto t1=Clock::now();
    // Nota 13: duration<double> converte a diferenca de time_points para segundos
    // em ponto flutuante, que e a unidade usada pela formula de GFLOP/s.
    if (r>0) times.push_back(std::chrono::duration<double>(t1-t0).count());
  }
  Stats s = summarize(times);
  Stats g = gflops_stats(a.n, times);
  std::cout << "mode=cpu,n="<<a.n<<",reps="<<a.reps
            <<",median_s="<<std::setprecision(8)<<s.median
            <<",mean_s="<<s.mean
            <<",stddev_s="<<s.stddev
            <<",min_s="<<s.min
            <<",max_s="<<s.max
            <<",cv_pct="<<s.cv_pct
            <<",gflops="<<gflops(a.n,s.median)
            <<",gflops_mean="<<g.mean
            <<",gflops_stddev="<<g.stddev
            <<",samples_s="<<s.samples<<"\n";
}

// Nota 14: uma GPU. O trecho ilustra o ciclo de vida tipico de memoria em CUDA:
// alocar (cudaMalloc) -> copiar para o dispositivo (H2D) -> calcular -> copiar de
// volta (D2H) -> liberar (cudaFree). Toda alocacao precisa do Free correspondente,
// caso contrario a memoria do dispositivo vaza e o proximo job nao a recupera.
void gpu_single(const Args& a, const std::vector<float>& A, const std::vector<float>& B,
                std::vector<float>& C) {
  // Nota 15: cudaSetDevice define qual GPU este processo/thread enxerga como
  // "atual". Todas as chamadas seguintes (cudaMalloc, cudaMemcpy, cublasSgemm)
  // se referem a esse dispositivo ate uma nova troca.
  CUDA_CHECK(cudaSetDevice(a.device));
  float *dA=nullptr,*dB=nullptr,*dC=nullptr;
  // Nota 16: bytes e o tamanho total da matriz em bytes. O cast para (size_t)
  // evita overflow de int quando N*a.n*sizeof(float) passa de 2 GB.
  size_t bytes=(size_t)a.n*a.n*sizeof(float);
  CUDA_CHECK(cudaMalloc(&dA,bytes)); CUDA_CHECK(cudaMalloc(&dB,bytes));
  CUDA_CHECK(cudaMalloc(&dC,bytes));
  auto total0=Clock::now();
  CUDA_CHECK(cudaMemcpy(dA,A.data(),bytes,cudaMemcpyHostToDevice));
  CUDA_CHECK(cudaMemcpy(dB,B.data(),bytes,cudaMemcpyHostToDevice));
  auto total1=Clock::now();

  cublasHandle_t h; CUBLAS_CHECK(cublasCreate(&h));
  const float alpha=1.0f,beta=0.0f;
  std::vector<double> times;
  for (int r=0;r<a.reps+1;++r) {
    // Nota 17: cudaDeviceSynchronize antes de t0 garante que nenhum kernel
    // anterior ainda esteja na fila. Sem isso, o tempo medido poderia incluir
    // trabalho da repeticao anterior, pois lancar um kernel e assincrono.
    CUDA_CHECK(cudaDeviceSynchronize());
    auto t0=Clock::now();
    // Nota 18: truque central do codigo. cuBLAS trabalha em coluna-maior, mas
    // A e B estao em linha-maior. Como (A*B)^T = B^T*A^T, calcular em coluna
    // maior B^T*A^T produz exatamente a transposta do que queremos, que na
    // memoria e o mesmo que C em linha-maior. Por isso as matrizes sao passadas
    // invertidas (dB, dA) e nenhuma transposicao real e feita.
    // Row-major C=A*B equivale a col-major C^T=B^T*A^T.
    CUBLAS_CHECK(cublasSgemm(h,CUBLAS_OP_N,CUBLAS_OP_N,a.n,a.n,a.n,
      &alpha,dB,a.n,dA,a.n,&beta,dC,a.n));
    // Nota 19: sincronizar DEPOIS de lancar o kernel e obrigatorio: sem essa
    // espera, t1 seria medido logo apos o lancamento e o kernel ainda estaria
    // executando, produzindo um tempo quase nulo e um GFLOP/s absurdo.
    CUDA_CHECK(cudaDeviceSynchronize());
    auto t1=Clock::now();
    if (r>0) times.push_back(std::chrono::duration<double>(t1-t0).count());
  }
  Stats s = summarize(times);
  Stats g = gflops_stats(a.n, times);
  // Nota 20: a copia D2H e cronometrada separadamente porque, para matrizes
  // pequenas, ela domina o tempo total. A saida reporta tres grandezas
  // distintas: o tempo do kernel, os tempos de transferencia e o tempo
  // end-to-end (transferencia + calculo + retorno). Elas NAO sao intercambiaveis:
  // comparar speedup de kernel com tempo de CPU superestima o ganho real.
  auto copy0=Clock::now();
  CUDA_CHECK(cudaMemcpy(C.data(),dC,bytes,cudaMemcpyDeviceToHost));
  auto copy1=Clock::now();
  double transfer_in=std::chrono::duration<double>(total1-total0).count();
  double transfer_out=std::chrono::duration<double>(copy1-copy0).count();
  // Nota 20b: as transferencias sao medidas uma vez, mas variam junto com o
  // kernel. Reconstruir o end-to-end por amostra permite reportar a dispersao
  // do caminho completo, nao so a do kernel.
  std::vector<double> e2e;
  e2e.reserve(times.size());
  for (double t : times) e2e.push_back(transfer_in + t + transfer_out);
  Stats e = summarize(e2e);
  std::cout << "mode=gpu,n="<<a.n<<",device="<<a.device<<",reps="<<a.reps
    <<",median_kernel_s="<<std::setprecision(8)<<s.median
    <<",mean_kernel_s="<<s.mean
    <<",stddev_kernel_s="<<s.stddev
    <<",min_kernel_s="<<s.min
    <<",max_kernel_s="<<s.max
    <<",cv_kernel_pct="<<s.cv_pct
    <<",gflops="<<gflops(a.n,s.median)
    <<",gflops_mean="<<g.mean
    <<",gflops_stddev="<<g.stddev
    <<",h2d_s="<<transfer_in<<",d2h_s="<<transfer_out
    <<",end_to_end_s="<<e.median
    <<",stddev_e2e_s="<<e.stddev
    <<",samples_kernel_s="<<s.samples<<"\n";
  cublasDestroy(h); cudaFree(dA); cudaFree(dB); cudaFree(dC);
}

// Nota 21: versao com duas GPUs. ATENCAO ao que este modo NAO e: nao ha MPI,
// nao ha comunicacao entre nos e nao ha escalonamento distribuido. As duas placas
// estao no mesmo no fisico, compartilhando a mesma CPU e a mesma memoria host.
// O que se mede e apenas a divisao de trabalho entre dois aceleradores locais.
void gpu_multi(const Args& a, const std::vector<float>& A, const std::vector<float>& B,
               std::vector<float>& C) {
  int count=0; CUDA_CHECK(cudaGetDeviceCount(&count));
  // Nota 22: o teste falha cedo e com mensagem clara. Se o Slurm nao alocou as
  // duas GPUs (por exemplo, com --gres=gpu:1), o processo veria apenas uma e o
  // resultado nao seria o esperado; melhor abortar do que medir a configuracao errada.
  if (count<2) throw std::runtime_error("Menos de duas GPUs visíveis ao job Slurm");
  // Nota 23: struct local que agrupa, por dispositivo, o identificador, o numero
  // de linhas atribuidas, o deslocamento na matriz original e os ponteiros de
  // GPU. Organizar assim evita repetir variaveis soltas para cada placa.
  struct Dev { int id, rows, offset; float *a=nullptr,*b=nullptr,*c=nullptr; cublasHandle_t h{}; };
  std::vector<Dev> ds;
  // Nota 24: divisao por linhas. A GPU 0 fica com N/2 linhas e a GPU 1 com o
  // resto, o que tambem funciona para N impar. Cada bloco de A e independente,
  // por isso nao ha necessidade de sincronizacao durante o calculo.
  int first=a.n/2;
  int rows[2]={first,a.n-first}, offsets[2]={0,first};
  size_t bbytes=(size_t)a.n*a.n*sizeof(float);
  for(int i=0;i<2;++i) {
    Dev d; d.id=i; d.rows=rows[i]; d.offset=offsets[i];
    CUDA_CHECK(cudaSetDevice(i));
    CUDA_CHECK(cudaMalloc(&d.a,(size_t)d.rows*a.n*sizeof(float)));
    CUDA_CHECK(cudaMalloc(&d.b,bbytes));
    CUDA_CHECK(cudaMalloc(&d.c,(size_t)d.rows*a.n*sizeof(float)));
    CUDA_CHECK(cudaMemcpy(d.a,A.data()+(size_t)d.offset*a.n,
      (size_t)d.rows*a.n*sizeof(float),cudaMemcpyHostToDevice));
    CUDA_CHECK(cudaMemcpy(d.b,B.data(),bbytes,cudaMemcpyHostToDevice));
    CUBLAS_CHECK(cublasCreate(&d.h));
    ds.push_back(d);
  }
  const float alpha=1.0f,beta=0.0f;
  std::vector<double> times;
  for(int r=0;r<a.reps+1;++r) {
    // Nota 25: sincroniza as duas placas antes de comecar a contar. Como cada
    // GPU tem sua propria fila, e preciso esperar nas duas para que t0 marque um
    // instante em que nenhuma delas ainda esta ocupada.
    for(auto& d:ds) { CUDA_CHECK(cudaSetDevice(d.id)); CUDA_CHECK(cudaDeviceSynchronize()); }
    auto t0=Clock::now();
    for(auto& d:ds) {
      CUDA_CHECK(cudaSetDevice(d.id));
      // Nota 26: cada dispositivo usa seu proprio handle cuBLAS e seu proprio
      // conjunto de ponteiros. Lancar em sequencia e correto porque os lancamentos
      // sao assincronos: a GPU 0 comeca a calcular enquanto o host prepara a GPU 1.
      // Row-major block C=A_block*B usando B^T*A_block^T.
      CUBLAS_CHECK(cublasSgemm(d.h,CUBLAS_OP_N,CUBLAS_OP_N,
        a.n,d.rows,a.n,&alpha,d.b,a.n,d.a,a.n,&beta,d.c,a.n));
    }
    for(auto& d:ds) { CUDA_CHECK(cudaSetDevice(d.id)); CUDA_CHECK(cudaDeviceSynchronize()); }
    auto t1=Clock::now();
    if(r>0) times.push_back(std::chrono::duration<double>(t1-t0).count());
  }
  for(auto& d:ds) {
    CUDA_CHECK(cudaSetDevice(d.id));
    CUDA_CHECK(cudaMemcpy(C.data()+(size_t)d.offset*a.n,d.c,
      (size_t)d.rows*a.n*sizeof(float),cudaMemcpyDeviceToHost));
  }
  Stats s = summarize(times);
  Stats g = gflops_stats(a.n, times);
  std::cout << "mode=multi-gpu,n="<<a.n<<",devices=2,reps="<<a.reps
    <<",median_kernel_s="<<std::setprecision(8)<<s.median
    <<",mean_kernel_s="<<s.mean
    <<",stddev_kernel_s="<<s.stddev
    <<",min_kernel_s="<<s.min
    <<",max_kernel_s="<<s.max
    <<",cv_kernel_pct="<<s.cv_pct
    <<",gflops="<<gflops(a.n,s.median)
    <<",gflops_mean="<<g.mean
    <<",gflops_stddev="<<g.stddev
    <<",samples_kernel_s="<<s.samples<<"\n";
  for(auto& d:ds) {
    CUDA_CHECK(cudaSetDevice(d.id)); cublasDestroy(d.h);
    cudaFree(d.a); cudaFree(d.b); cudaFree(d.c);
  }
}

int main(int argc,char** argv) {
  // Nota 27: todo o corpo fica em um try/catch porque as macros de verificacao
  // lancam excecao. Assim, um erro de CUDA vira mensagem legivel no stderr e um
  // codigo de saida nao zero, que o Slurm registra como falha do job.
  try {
    Args a=parse(argc,argv);
    // Nota 28: as quatro matrizes ocupam 4*N^2*4 bytes. Para N=8192 isso passa de
    // 1 GB, por isso o vetor e alocado no heap (std::vector), nao na pilha.
    size_t elems=(size_t)a.n*a.n;
    std::vector<float> A(elems),B(elems),C(elems,0),Cref(elems,0);
    // Nota 29: sementes fixas e distintas, para A e B nao serem iguais. A
    // reproducibilidade do benchmark depende dessas constantes.
    fill(A,42); fill(B,1337);
    if(a.mode=="cpu") cpu(a,A,B,C);
    else if(a.mode=="gpu") gpu_single(a,A,B,C);
    else if(a.mode=="multi-gpu") gpu_multi(a,A,B,C);
    else throw std::runtime_error("Modo deve ser cpu, gpu ou multi-gpu");

    // Referência independente CPU para validação de correção.
    // Nota 30: quando o modo e GPU, uma segunda multiplicacao e feita na CPU com
    // OpenBLAS e comparada com o resultado do dispositivo. Isso valida a
    // correcao, nao o desempenho: um kernel rapido que produz a matriz errada
    // nao serve. O limiar 0.05 e folgado de proposito, proporcional ao erro de
    // arredondamento esperado em FP32 com somas de ordem diferente.
    if(a.mode!="cpu") {
      cblas_sgemm(CblasRowMajor,CblasNoTrans,CblasNoTrans,
        a.n,a.n,a.n,1.0f,A.data(),a.n,B.data(),a.n,0.0f,Cref.data(),a.n);
      double err=max_abs_diff(C,Cref);
      std::cout << "max_abs_error="<<std::setprecision(10)<<err<<"\n";
      // Nota 31: std::isfinite detecta NaN e infinito, que passariam silenciosamente
      // por uma comparacao comum com 0.05 (toda comparacao com NaN resulta falsa).
      if(!std::isfinite(err) || err>0.05) return 3;
    }
    return 0;
  } catch(const std::exception& e) {
    std::cerr<<"ERROR: "<<e.what()<<"\n";
    // Nota 32: codigos distintos por categoria: 2 = falha de configuracao ou de
    // API; 3 = resultado numerico invalido. Facilita triagem pelos logs do Slurm.
    return 2;
  }
}
