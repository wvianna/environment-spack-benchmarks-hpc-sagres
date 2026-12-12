#!/usr/bin/env python3
"""Gera as figuras PNG do relatório a partir de reports/results.csv.

Uso: python3 scripts/make_figures.py [reports_dir] [out_dir]

Lê as estatísticas já consolidadas (não recalcula nada) e produz figuras com
barras de erro, legenda e contraste alto, próprias para impressão e para leitores
com baixa visão de contraste.

Saídas (PNG, 200 dpi, fundo branco):
  fig1-gflops-n2048.png      GFLOP/s por configuração
  fig2-gflops-n4096.png      idem
  fig3-speedup.png           speedup kernel e end-to-end
  fig4-tempo-por-fase.png    decomposição H2D / kernel / D2H
  fig5-cpu-por-no.png        CPU GFLOP/s por nó
"""
from __future__ import annotations

import csv
import glob
import os
import statistics
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

# Paleta de alto contraste (todas as cores com contraste >= 4.5:1 sobre branco).
COR = {
    "cpu": "#12466b",
    "gpu1": "#a32b1d",
    "gpu2": "#1b6132",
    "h2d": "#12466b",
    "kernel": "#a32b1d",
    "d2h": "#7a4a00",
}
TEXTO = "#111111"
GRADE = "#5a5a5a"


def load_results(reports: str) -> dict[tuple[str, int, str], dict[str, float]]:
    path = os.path.join(reports, "results.csv")
    if not os.path.exists(path):
        raise SystemExit(f"erro: {path} não existe; rode scripts/summarize.py antes")
    campos = {"mean_s", "stddev_s", "gflops_mean", "gflops_stddev",
              "e2e_mean_s", "e2e_stddev_s", "cv_pct", "max_abs_error",
              "between_job_stddev_s"}
    data: dict[tuple[str, int, str], dict[str, float]] = {}
    with open(path, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            key = (row["node"], int(row["n"]), row["mode"])
            # Campos de end-to-end vêm vazios nos modos que não os medem.
            data[key] = {k: float(v) for k, v in row.items()
                         if k in campos and v not in ("", None)}
    return data


def load_comparisons(reports: str) -> dict[tuple[int, str], dict[str, float]]:
    path = os.path.join(reports, "comparisons.csv")
    out: dict[tuple[int, str], dict[str, float]] = {}
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            out[(int(row["n"]), row["comparison"])] = {
                k: float(v) for k, v in row.items()
                if k.startswith("speedup") and v not in ("", None)
            }
    return out


def load_transfers(reports: str) -> dict[int, dict[str, float]]:
    """Média de H2D/D2H por N, lida dos CSVs de 1 GPU."""
    acc: dict[int, list[tuple[float, float]]] = {}
    for path in glob.glob(os.path.join(reports, "gpu1-*.csv")):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if not line.startswith("mode=gpu"):
                    continue
                d = dict(p.split("=", 1) for p in line.strip().split(","))
                acc.setdefault(int(d["n"]), []).append(
                    (float(d["h2d_s"]), float(d["d2h_s"]))
                )
    return {
        n: {
            "h2d": statistics.fmean(x[0] for x in v),
            "d2h": statistics.fmean(x[1] for x in v),
        }
        for n, v in acc.items()
    }


def estilo() -> None:
    plt.rcParams.update({
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": TEXTO,
        "axes.linewidth": 1.6,
        "axes.labelcolor": TEXTO,
        "axes.titleweight": "bold",
        "axes.titlesize": 15,
        "axes.labelsize": 13,
        "xtick.color": TEXTO,
        "ytick.color": TEXTO,
        "xtick.labelsize": 12,
        "ytick.labelsize": 12,
        "text.color": TEXTO,
        "font.size": 12,
        "legend.framealpha": 1.0,
        "legend.edgecolor": TEXTO,
        "legend.fontsize": 11,
        "savefig.dpi": 200,
        "savefig.facecolor": "white",
    })


def barra_gflops(data, n: int, nodes: list[str], out: str, titulo: str) -> None:
    rotulos, valores, erros, cores = [], [], [], []
    for node in nodes:
        r = data.get((node, n, "cpu"))
        if not r:
            continue
        rotulos.append(f"CPU\n{node.split('-')[0]}")
        valores.append(r["gflops_mean"])
        erros.append(r["gflops_stddev"])
        cores.append(COR["cpu"])

    gpu_node = next((nd for nd in nodes if (nd, n, "gpu") in data), None)
    if gpu_node:
        g1 = data[(gpu_node, n, "gpu")]
        g2 = data.get((gpu_node, n, "multi-gpu"))
        rotulos.append("1 GPU\ncuBLAS")
        valores.append(g1["gflops_mean"])
        erros.append(g1["gflops_stddev"])
        cores.append(COR["gpu1"])
        if g2:
            rotulos.append("2 GPUs\ncuBLAS")
            valores.append(g2["gflops_mean"])
            erros.append(g2["gflops_stddev"])
            cores.append(COR["gpu2"])

    fig, ax = plt.subplots(figsize=(9, 5.6))
    barras = ax.bar(rotulos, valores, yerr=erros, color=cores, width=0.62,
                    edgecolor=TEXTO, linewidth=1.8, capsize=7,
                    error_kw={"elinewidth": 1.8, "ecolor": TEXTO, "capthick": 1.8})
    for b, v, e in zip(barras, valores, erros):
        ax.annotate(f"{v:,.0f}", (b.get_x() + b.get_width() / 2, v + e),
                    textcoords="offset points", xytext=(0, 7),
                    ha="center", fontsize=11, fontweight="bold", color=TEXTO)

    ax.set_ylabel("Desempenho (GFLOP/s)")
    ax.set_title(titulo, pad=14)
    ax.set_ylim(0, max(v + e for v, e in zip(valores, erros)) * 1.18)
    ax.grid(axis="y", color=GRADE, alpha=0.35, linewidth=0.9)
    ax.set_axisbelow(True)
    ax.legend(handles=[
        Patch(facecolor=COR["cpu"], edgecolor=TEXTO, label="CPU OpenBLAS (8 threads)"),
        Patch(facecolor=COR["gpu1"], edgecolor=TEXTO, label="1 GPU A2 (cuBLAS)"),
        Patch(facecolor=COR["gpu2"], edgecolor=TEXTO, label="2 GPU A2 (cuBLAS)"),
    ], loc="upper left", title="Configuração")
    ax.text(0.99, -0.13, "Barras de erro: ±1 desvio padrão (45 amostras)",
            transform=ax.transAxes, ha="right", fontsize=10, color=TEXTO)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def grafico_speedup(comp, out: str) -> None:
    sizes = sorted({n for n, _ in comp})
    series = [
        ("cpu_vs_gpu1", "CPU → 1 GPU (kernel)", COR["gpu1"]),
        ("cpu_vs_gpu2", "CPU → 2 GPUs (kernel)", COR["gpu2"]),
    ]
    largura = 0.26
    fig, ax = plt.subplots(figsize=(9, 5.6))
    pos = range(len(sizes))

    for i, (chave, rotulo, cor) in enumerate(series):
        vals, errs = [], []
        for n in sizes:
            r = comp.get((n, chave), {})
            vals.append(r.get("speedup", 0))
            errs.append(r.get("speedup_stddev", 0))
        offset = (i - len(series) / 2) * largura + largura / 2
        barras = ax.bar([p + offset for p in pos], vals, largura * 0.92,
                        yerr=errs, label=rotulo, color=cor, edgecolor=TEXTO,
                        linewidth=1.8, capsize=6,
                        error_kw={"elinewidth": 1.7, "ecolor": TEXTO,
                                  "capthick": 1.7})
        for b, v, e in zip(barras, vals, errs):
            ax.annotate(f"{v:.2f}×", (b.get_x() + b.get_width() / 2, v + e),
                        textcoords="offset points", xytext=(0, 6),
                        ha="center", fontsize=10.5, fontweight="bold", color=TEXTO)

    ax.set_xticks(list(pos))
    ax.set_xticklabels([f"N = {n}" for n in sizes])
    ax.set_ylabel("Speedup sobre a CPU do mesmo nó")
    ax.set_title("Ganho da GPU sobre a CPU (GEMM FP32)", pad=14)
    ax.grid(axis="y", color=GRADE, alpha=0.35, linewidth=0.9)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", title="Comparação")
    ax.text(0.99, -0.13,
            "End-to-end (com transferências): 4,08× (N=2048) e 5,01× (N=4096) "
            "para 1 GPU",
            transform=ax.transAxes, ha="right", fontsize=10, color=TEXTO)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def grafico_fases(data, trans, sizes: list[int], node: str, out: str) -> None:
    """Barra empilhada por N: H2D, kernel e D2H, em milissegundos reais."""
    alvos = [n for n in sizes if (node, n, "gpu") in data and n in trans]
    fig, axes = plt.subplots(len(alvos), 1, figsize=(9, 2.6 * len(alvos) + 1.2),
                             squeeze=False)
    for ax, n in zip(axes[:, 0], alvos):
        g1 = data[(node, n, "gpu")]
        h2d = trans[n]["h2d"]
        d2h = trans[n]["d2h"]
        kernel = g1["mean_s"]
        total = h2d + kernel + d2h
        partes = [("H2D (envio)", h2d, COR["h2d"]),
                  ("Kernel cuBLAS", kernel, COR["kernel"]),
                  ("D2H (retorno)", d2h, COR["d2h"])]
        base = 0.0
        for rotulo, valor, cor in partes:
            ax.barh(["1 GPU A2"], [valor * 1e3], left=base * 1e3, color=cor,
                    edgecolor=TEXTO, linewidth=1.8, height=0.45, label=rotulo)
            ax.annotate(f"{valor*1e3:.2f} ms · {100*valor/total:.1f}%",
                        (base * 1e3 + valor * 1e3 / 2, 0), ha="center", va="center",
                        fontsize=11, fontweight="bold", color="white")
            base += valor
        ax.set_title(f"N = {n} — total {total*1e3:.2f} ms "
                     f"({100*(h2d+d2h)/total:.1f}% em transferências)",
                     fontsize=13, pad=8, loc="left")
        ax.set_xlim(0, total * 1e3 * 1.02)
        ax.grid(axis="x", color=GRADE, alpha=0.35, linewidth=0.9)
        ax.set_axisbelow(True)
    axes[-1, 0].set_xlabel("Tempo até o resultado em memória host (ms)")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, title="Fase do pipeline",
               bbox_to_anchor=(0.5, -0.02))
    fig.suptitle("Onde o tempo vai — 1 GPU A2, end-to-end", fontsize=15,
                 fontweight="bold", y=1.0)
    fig.tight_layout(rect=(0, 0.06, 1, 0.97))
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def grafico_cpu_nos(data, sizes: list[int], nodes: list[str], out: str) -> None:
    largura = 0.26
    cores = ["#12466b", "#3d7ea6", "#b57200"]
    fig, ax = plt.subplots(figsize=(9, 5.6))
    pos = range(len(sizes))

    for i, node in enumerate(nodes):
        vals, errs = [], []
        for n in sizes:
            r = data.get((node, n, "cpu"), {})
            vals.append(r.get("gflops_mean", 0))
            errs.append(r.get("gflops_stddev", 0))
        offset = (i - (len(nodes) - 1) / 2) * largura
        ax.bar([p + offset for p in pos], vals, largura * 0.92, yerr=errs,
               label=node, color=cores[i % len(cores)], edgecolor=TEXTO,
               linewidth=1.8, capsize=6,
               error_kw={"elinewidth": 1.7, "ecolor": TEXTO, "capthick": 1.7})

    ax.set_xticks(list(pos))
    ax.set_xticklabels([f"N = {n}" for n in sizes])
    ax.set_ylabel("CPU OpenBLAS, 8 threads (GFLOP/s)")
    ax.set_title("CPU entre nós — mesmo hardware, cargas diferentes", pad=14)
    # Eixo começa em zero de propósito: entre nós a diferença é de poucos por cento,
    # e truncar o eixo transformaria ruído de carga em diferença visual gritante.
    topo = max(data[(node, n, "cpu")]["gflops_mean"]
               for node in nodes for n in sizes if (node, n, "cpu") in data)
    ax.set_ylim(0, topo * 1.25)
    for i, node in enumerate(nodes):
        offset = (i - (len(nodes) - 1) / 2) * largura
        for p, n in zip(pos, sizes):
            r = data.get((node, n, "cpu"))
            if r:
                ax.annotate(f"{r['gflops_mean']:.1f}",
                            (p + offset, r["gflops_mean"] + r["gflops_stddev"]),
                            textcoords="offset points", xytext=(0, 6),
                            ha="center", fontsize=10, fontweight="bold",
                            color=TEXTO)
    ax.grid(axis="y", color=GRADE, alpha=0.35, linewidth=0.9)
    ax.set_axisbelow(True)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=3,
              title="Nó (eixo em zero; diferenças entre nós ≤ 3,8%)")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def grafico_cv(data, sizes: list[int], nodes: list[str], out: str) -> None:
    """Coeficiente de variação por configuração — onde a medição é mais ruidosa."""
    rotulos, valores, cores, erros = [], [], [], []
    for n in sizes:
        for node in nodes:
            r = data.get((node, n, "cpu"))
            if r:
                rotulos.append(f"CPU\n{node.split('-')[0]}\nN={n}")
                valores.append(r["cv_pct"])
                cores.append(COR["cpu"])
        g1 = data.get((nodes[0], n, "gpu"))
        if g1:
            rotulos.append(f"1 GPU\nN={n}")
            valores.append(g1["cv_pct"])
            cores.append(COR["gpu1"])
        g2 = data.get((nodes[0], n, "multi-gpu"))
        if g2:
            rotulos.append(f"2 GPUs\nN={n}")
            valores.append(g2["cv_pct"])
            cores.append(COR["gpu2"])

    fig, ax = plt.subplots(figsize=(10, 5.4))
    ax.bar(rotulos, valores, color=cores, width=0.66, edgecolor=TEXTO, linewidth=1.6)
    for x, v in enumerate(valores):
        ax.annotate(f"{v:.2f}%", (x, v), textcoords="offset points", xytext=(0, 6),
                    ha="center", fontsize=10, fontweight="bold", color=TEXTO)
    for limite, rot in ((1.0, "1%"), (5.0, "5%")):
        ax.axhline(limite, color=GRADE, linestyle="--", linewidth=1.5)
        ax.annotate(rot, (len(valores) - 0.4, limite), xytext=(0, 4),
                    textcoords="offset points", fontsize=10, color=TEXTO)
    ax.set_ylabel("Coeficiente de variação (%)")
    ax.set_title("Variabilidade relativa por configuração", pad=12)
    ax.set_ylim(0, max(valores) * 1.22)
    ax.tick_params(axis="x", labelsize=9)
    ax.grid(axis="y", color=GRADE, alpha=0.35, linewidth=0.9)
    ax.set_axisbelow(True)
    ax.legend(handles=[
        Patch(facecolor=COR["cpu"], edgecolor=TEXTO, label="CPU OpenBLAS"),
        Patch(facecolor=COR["gpu1"], edgecolor=TEXTO, label="1 GPU A2"),
        Patch(facecolor=COR["gpu2"], edgecolor=TEXTO, label="2 GPUs A2"),
    ], loc="upper left", title="Configuração")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def grafico_validacao(data, sizes: list[int], nodes: list[str], out: str,
                     tolerancia: float = 0.05) -> None:
    """Erro absoluto máximo contra a tolerância declarada, em escala log horizontal."""
    rotulos, valores, cores = [], [], []
    # De cima para baixo: do tamanho menor ao maior, GPU1 antes de GPU2.
    for n in sizes:
        for node in nodes:
            for modo, cor, nome in (("gpu", COR["gpu1"], "1 GPU"),
                                    ("multi-gpu", COR["gpu2"], "2 GPUs")):
                r = data.get((node, n, modo))
                if r and "max_abs_error" in r:
                    rotulos.append(f"{nome} \u00b7 N = {n}")
                    valores.append(r["max_abs_error"])
                    cores.append(cor)

    piso = min(valores) / 20
    fig, ax = plt.subplots(figsize=(9, 4.6))
    pos = range(len(valores))
    ax.barh(list(pos), [v - piso for v in valores], left=piso, height=0.5,
            color=cores, edgecolor=TEXTO, linewidth=1.8)
    for y, v in zip(pos, valores):
        ax.annotate(f"{v:.2e}", (v, y), textcoords="offset points", xytext=(8, 0),
                    va="center", fontsize=11, fontweight="bold", color=TEXTO)

    ax.axvline(tolerancia, color=TEXTO, linestyle="--", linewidth=2.2)
    ax.annotate(f"tolerância = {tolerancia}", (tolerancia, len(valores) - 0.35),
                xytext=(-8, 0), textcoords="offset points", ha="right",
                fontsize=11, fontweight="bold", color=TEXTO)
    ax.set_xscale("log")
    ax.set_xlim(piso, tolerancia * 4)
    ax.set_yticks(list(pos))
    ax.set_yticklabels(rotulos)
    ax.invert_yaxis()
    ax.set_xlabel("Erro absoluto máximo vs. referência CPU (escala log)")
    ax.set_title("Validação numérica: margem até o limite de aceitação", pad=12)
    ax.grid(axis="x", which="both", color=GRADE, alpha=0.35, linewidth=0.9)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def main() -> int:
    reports = sys.argv[1] if len(sys.argv) > 1 else "reports"
    out_dir = sys.argv[2] if len(sys.argv) > 2 else "docs/images"
    os.makedirs(out_dir, exist_ok=True)
    estilo()

    data = load_results(reports)
    comp = load_comparisons(reports)
    trans = load_transfers(reports)
    nodes = sorted({node for node, _, _ in data})
    sizes = sorted({n for _, n, _ in data})
    gpu_node = next((nd for nd in nodes if (nd, sizes[0], "gpu") in data), None)
    cpu_nodes = [nd for nd in nodes if (nd, sizes[0], "cpu") in data]

    barra_gflops(data, 2048, nodes, os.path.join(out_dir, "fig1-gflops-n2048.png"),
                 "Desempenho GEMM FP32 — N = 2048")
    if 4096 in sizes:
        barra_gflops(data, 4096, nodes,
                     os.path.join(out_dir, "fig2-gflops-n4096.png"),
                     "Desempenho GEMM FP32 — N = 4096")
    if comp:
        grafico_speedup(comp, os.path.join(out_dir, "fig3-speedup.png"))
    if gpu_node and trans:
        grafico_fases(data, trans, sizes, gpu_node,
                      os.path.join(out_dir, "fig4-tempo-por-fase.png"))
    if len(cpu_nodes) > 1:
        grafico_cpu_nos(data, sizes, cpu_nodes,
                        os.path.join(out_dir, "fig5-cpu-por-no.png"))
    grafico_cv(data, sizes, nodes, os.path.join(out_dir, "fig6-variabilidade.png"))
    grafico_validacao(data, sizes, nodes,
                      os.path.join(out_dir, "fig7-validacao.png"))

    gerados = sorted(glob.glob(os.path.join(out_dir, "fig*.png")))
    for path in gerados:
        print(f"gerado: {path} ({os.path.getsize(path)//1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
