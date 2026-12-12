#!/usr/bin/env python3
"""Consolida os CSVs do gemm_bench com estatística descritiva.

Uso: python3 scripts/summarize.py [reports_dir]

Lê os *.csv gerados pelos jobs (ignora results.csv, cohorts.csv e comparisons.csv),
lê o nó de cada job em metadata-*<jobid>.txt e produz:

  results.csv      uma linha por (nó, N, modo) com mediana, média, desvio padrão,
                   CV, mínimo, máximo, GFLOP/s e as amostras brutas
  comparisons.csv  uma linha por (nó, N) com speedups e incerteza propagada
  summary.md       tabelas em Markdown prontas para o relatório

Regras estatísticas:
  * cada amostra é uma repetição medida dentro de um job; amostras de jobs
    diferentes do mesmo (nó, N, modo) são agrupadas (pooled);
  * desvio padrão usa divisor n-1 (amostral);
  * incerteza do speedup assume medidas independentes:
        sigma(S) / S = sqrt((sigma_tc/tc)^2 + (sigma_tg/tg)^2)
"""
from __future__ import annotations

import csv
import glob
import math
import os
import re
import statistics
import sys

JOBID_RE = re.compile(r"-(\d+)\.csv$")
OUTPUTS = {"results.csv", "comparisons.csv", "cohorts.csv"}

# Nome do campo de tempo e de amostras por modo.
TIME_FIELD = {
    "cpu": ("median_s", "samples_s"),
    "gpu": ("median_kernel_s", "samples_kernel_s"),
    "multi-gpu": ("median_kernel_s", "samples_kernel_s"),
}
MODE_LABEL = {
    "cpu": "CPU (OpenBLAS)",
    "gpu": "1 GPU (cuBLAS)",
    "multi-gpu": "2 GPUs (cuBLAS)",
}


def parse_csv(path: str) -> list[dict[str, str]]:
    """Lê linhas 'chave=valor,...' e anexa max_abs_error à linha anterior."""
    rows: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line:
                continue
            if line.startswith("max_abs_error="):
                if current is not None:
                    current["max_abs_error"] = line.split("=", 1)[1]
                continue
            if not line.startswith("mode="):
                continue
            current = dict(part.split("=", 1) for part in line.split(","))
            rows.append(current)
    return rows


def node_from_metadata(reports: str, jobid: str) -> str:
    """Extrai o nó do metadata do job; o nome do CSV não é fonte confiável."""
    for path in glob.glob(os.path.join(reports, f"metadata-*{jobid}.txt")):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("node="):
                    return line.split("=", 1)[1].strip()
    return "desconhecido"


def samples_of(row: dict[str, str], mode: str) -> list[float]:
    """Amostras individuais; cai para a mediana se o binário for antigo."""
    field = TIME_FIELD[mode][1]
    raw = row.get(field, "")
    if raw:
        try:
            return [float(x) for x in raw.split(";") if x.strip()]
        except ValueError:
            pass
    median = row.get(TIME_FIELD[mode][0])
    return [float(median)] if median else []


def e2e_samples(row: dict[str, str], kernel_samples: list[float]) -> list[float]:
    """Reconstrói end-to-end por amostra: H2D + kernel_i + D2H.

    As transferências são medidas uma única vez por job, então cada amostra usa a
    transferência do próprio job. Isso mantém a variabilidade apenas no kernel, que
    é exatamente o que o binário faz ao reportar stddev_e2e_s.
    """
    try:
        h2d = float(row.get("h2d_s", "nan"))
        d2h = float(row.get("d2h_s", "nan"))
    except ValueError:
        return []
    if math.isnan(h2d) or math.isnan(d2h):
        return []
    return [h2d + t + d2h for t in kernel_samples]


def describe(values: list[float], n: int) -> dict[str, float]:
    """Estatística descritiva de uma lista de tempos (segundos)."""
    gflops = [2.0 * n * n * n / (t * 1e9) for t in values]
    return {
        "n_samples": len(values),
        "median_s": statistics.median(values),
        "mean_s": statistics.fmean(values),
        "stddev_s": statistics.stdev(values) if len(values) > 1 else 0.0,
        "min_s": min(values),
        "max_s": max(values),
        "cv_pct": (
            100.0 * statistics.stdev(values) / statistics.fmean(values)
            if len(values) > 1 and statistics.fmean(values) > 0
            else 0.0
        ),
        "gflops": 2.0 * n * n * n / (statistics.median(values) * 1e9),
        "gflops_mean": statistics.fmean(gflops),
        "gflops_stddev": statistics.stdev(gflops) if len(gflops) > 1 else 0.0,
    }


def rel_sigma(mean: float, stddev: float) -> float:
    return stddev / mean if mean else 0.0


def main() -> int:
    reports = sys.argv[1] if len(sys.argv) > 1 else "reports"

    # (node, n, mode) -> lista de execuções (uma por job)
    runs: dict[tuple[str, int, str], list[dict]] = {}
    for path in sorted(glob.glob(os.path.join(reports, "*.csv"))):
        if os.path.basename(path) in OUTPUTS:
            continue
        match = JOBID_RE.search(path)
        jobid = match.group(1) if match else "0"
        node = node_from_metadata(reports, jobid)
        for row in parse_csv(path):
            mode = row["mode"]
            key = (node, int(row["n"]), mode)
            runs.setdefault(key, []).append(
                {"jobid": jobid, "row": row, "samples": samples_of(row, mode)}
            )

    # ---------------- results.csv (long format) ----------------
    result_rows: list[dict[str, object]] = []
    for (node, n, mode), entries in sorted(runs.items()):
        pooled = [x for e in entries for x in e["samples"]]
        if not pooled:
            continue
        stats = describe(pooled, n)
        medians = [statistics.median(e["samples"]) for e in entries if e["samples"]]
        stats.update(
            node=node,
            n=n,
            mode=mode,
            jobs=len(entries),
            between_job_stddev_s=(
                statistics.stdev(medians) if len(medians) > 1 else 0.0
            ),
            samples_s=";".join(f"{x:.9g}" for x in pooled),
        )
        if mode == "gpu":
            pooled_e2e = [
                x
                for e in entries
                for x in e2e_samples(e["row"], e["samples"])
            ]
            if pooled_e2e:
                e_stats = describe(pooled_e2e, n)
                stats.update(
                    e2e_median_s=e_stats["median_s"],
                    e2e_mean_s=e_stats["mean_s"],
                    e2e_stddev_s=e_stats["stddev_s"],
                    e2e_min_s=e_stats["min_s"],
                    e2e_max_s=e_stats["max_s"],
                    e2e_cv_pct=e_stats["cv_pct"],
                )
        if mode != "cpu":
            # Pior caso entre os jobs: a validação deve ser julgada pelo erro
            # máximo observado, não pela média.
            erros = []
            for e in entries:
                bruto = e["row"].get("max_abs_error")
                if bruto:
                    try:
                        erros.append(float(bruto))
                    except ValueError:
                        pass
            if erros:
                stats["max_abs_error"] = max(erros)
        result_rows.append(stats)

    fields = [
        "node", "n", "mode", "jobs", "n_samples",
        "median_s", "mean_s", "stddev_s", "min_s", "max_s", "cv_pct",
        "gflops", "gflops_mean", "gflops_stddev", "between_job_stddev_s",
        "e2e_median_s", "e2e_mean_s", "e2e_stddev_s", "e2e_min_s", "e2e_max_s",
        "e2e_cv_pct", "max_abs_error", "samples_s",
    ]
    with open(os.path.join(reports, "results.csv"), "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in result_rows:
            writer.writerow(
                {k: (f"{v:.9g}" if isinstance(v, float) else v) for k, v in row.items()}
            )

    index = {(r["node"], r["n"], r["mode"]): r for r in result_rows}

    # ---------------- comparisons.csv (speedups) ----------------
    comp_rows: list[dict[str, object]] = []
    for (node, n, mode), cpu in sorted(index.items()):
        if mode != "cpu":
            continue
        for gpu_mode, label in (("gpu", "gpu1"), ("multi-gpu", "gpu2")):
            gpu = index.get((node, n, gpu_mode))
            if not gpu:
                continue
            speedup = cpu["mean_s"] / gpu["mean_s"]
            err = speedup * math.hypot(
                rel_sigma(cpu["mean_s"], cpu["stddev_s"]),
                rel_sigma(gpu["mean_s"], gpu["stddev_s"]),
            )
            e2e: object = ""
            e2e_err: object = ""
            if gpu_mode == "gpu" and "e2e_mean_s" in gpu:
                e2e = cpu["mean_s"] / gpu["e2e_mean_s"]
                e2e_err = e2e * math.hypot(
                    rel_sigma(cpu["mean_s"], cpu["stddev_s"]),
                    rel_sigma(gpu["e2e_mean_s"], gpu["e2e_stddev_s"]),
                )
            comp_rows.append({
                "node": node,
                "n": n,
                "comparison": f"cpu_vs_{label}",
                "cpu_mean_s": cpu["mean_s"],
                "gpu_mean_s": gpu["mean_s"],
                "speedup": speedup,
                "speedup_stddev": err,
                "speedup_e2e": e2e,
                "speedup_e2e_stddev": e2e_err,
            })

    # 2 GPUs vs 1 GPU (eficiência do segundo dispositivo)
    for (node, n, mode), gpu2 in sorted(index.items()):
        if mode != "multi-gpu":
            continue
        gpu1 = index.get((node, n, "gpu"))
        if not gpu1:
            continue
        ratio = gpu1["mean_s"] / gpu2["mean_s"]
        comp_rows.append({
            "node": node,
            "n": n,
            "comparison": "gpu1_vs_gpu2",
            "cpu_mean_s": gpu1["mean_s"],
            "gpu_mean_s": gpu2["mean_s"],
            "speedup": ratio,
            "speedup_stddev": ratio * math.hypot(
                rel_sigma(gpu1["mean_s"], gpu1["stddev_s"]),
                rel_sigma(gpu2["mean_s"], gpu2["stddev_s"]),
            ),
            "speedup_e2e": "",
            "speedup_e2e_stddev": "",
        })

    comp_fields = [
        "node", "n", "comparison", "cpu_mean_s", "gpu_mean_s",
        "speedup", "speedup_stddev", "speedup_e2e", "speedup_e2e_stddev",
    ]
    with open(os.path.join(reports, "comparisons.csv"), "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=comp_fields)
        writer.writeheader()
        for row in comp_rows:
            writer.writerow(
                {k: (f"{v:.9g}" if isinstance(v, float) else v) for k, v in row.items()}
            )

    # ---------------- summary.md ----------------
    nodes = sorted({r["node"] for r in result_rows})
    sizes = sorted({r["n"] for r in result_rows})

    lines = [
        "# Resumo GEMM FP32 — CPU vs GPU",
        "",
        f"Nós: {', '.join(f'`{n}`' for n in nodes)}  ",
        "Estatística: desvio padrão amostral (n-1) sobre todas as repetições medidas; "
        "amostras de jobs diferentes do mesmo caso são agrupadas (pooled).",
        "",
        "## Medições por nó",
        "",
        "| Nó | N | Modo | Jobs | n | Mediana (ms) | Média (ms) | Desvio padrão (ms) | CV % | Mín–Máx (ms) | GFLOP/s (média ± dp) |",
        "|---|---:|---|---:|---:|---:|---:|---:|---:|---|---:|",
    ]
    for node in nodes:
        for n in sizes:
            for mode in ("cpu", "gpu", "multi-gpu"):
                row = index.get((node, n, mode))
                if not row:
                    continue
                lines.append(
                    f"| `{node}` | {n} | {MODE_LABEL[mode]} | {row['jobs']} | "
                    f"{row['n_samples']} | {row['median_s']*1e3:.3f} | "
                    f"{row['mean_s']*1e3:.3f} | {row['stddev_s']*1e3:.3f} | "
                    f"{row['cv_pct']:.2f} | {row['min_s']*1e3:.3f}–{row['max_s']*1e3:.3f} | "
                    f"{row['gflops_mean']:.1f} ± {row['gflops_stddev']:.1f} |"
                )

    # End-to-end de 1 GPU (H2D + kernel + D2H), reconstruído por amostra
    e2e_rows = [r for r in result_rows if "e2e_mean_s" in r]
    if e2e_rows:
        lines += [
            "",
            "## 1 GPU: end-to-end (H2D + kernel + D2H)",
            "",
            "| Nó | N | Mediana (ms) | Média (ms) | Desvio padrão (ms) | CV % | Mín–Máx (ms) |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
        for row in e2e_rows:
            lines.append(
                f"| `{row['node']}` | {row['n']} | {row['e2e_median_s']*1e3:.3f} | "
                f"{row['e2e_mean_s']*1e3:.3f} | {row['e2e_stddev_s']*1e3:.3f} | "
                f"{row['e2e_cv_pct']:.2f} | "
                f"{row['e2e_min_s']*1e3:.3f}–{row['e2e_max_s']*1e3:.3f} |"
            )

    if comp_rows:
        lines += [
            "",
            "## Speedups (média ± 1 desvio padrão)",
            "",
            "Incerteza propagada como medidas independentes: "
            "σ(S)/S = √[(σ_tc/tc)² + (σ_tg/tg)²].",
            "",
            "| Nó | N | Comparação | Speedup | Speedup end-to-end |",
            "|---|---:|---|---:|---:|",
        ]
        for row in comp_rows:
            e2e = (
                f"{row['speedup_e2e']:.2f} ± {row['speedup_e2e_stddev']:.2f}×"
                if row["speedup_e2e"] not in ("", None)
                else "—"
            )
            lines.append(
                f"| `{row['node']}` | {row['n']} | {row['comparison']} | "
                f"{row['speedup']:.2f} ± {row['speedup_stddev']:.2f}× | {e2e} |"
            )

    # Comparação CPU entre nós
    cpu_rows = [r for r in result_rows if r["mode"] == "cpu"]
    if len({r["node"] for r in cpu_rows}) > 1:
        lines += [
            "",
            "## CPU: comparação entre nós",
            "",
            "| N | Nó | GFLOP/s (média ± dp) | Relativo ao melhor |",
            "|---:|---|---:|---:|",
        ]
        for n in sizes:
            same_n = [r for r in cpu_rows if r["n"] == n]
            if not same_n:
                continue
            best = max(r["gflops_mean"] for r in same_n)
            for row in same_n:
                lines.append(
                    f"| {n} | `{row['node']}` | {row['gflops_mean']:.1f} ± "
                    f"{row['gflops_stddev']:.1f} | {row['gflops_mean']/best:.3f}× |"
                )

    # Dispersão entre jobs (repetibilidade de curto prazo)
    multi = [r for r in result_rows if r["jobs"] > 1]
    if multi:
        lines += [
            "",
            "## Variabilidade entre jobs (mesmo nó, mesmo N)",
            "",
            "| Nó | N | Modo | Jobs | dp entre medianas dos jobs (ms) |",
            "|---|---:|---|---:|---:|",
        ]
        for row in multi:
            lines.append(
                f"| `{row['node']}` | {row['n']} | {MODE_LABEL[row['mode']]} | "
                f"{row['jobs']} | {row['between_job_stddev_s']*1e3:.3f} |"
            )

    lines += [
        "",
        "> Nós compartilhados: números **indicativos**, não uma janela controlada.",
        "> `speedup` usa tempos médios; `end-to-end` inclui H2D + kernel + D2H.",
        "> Speedups são calculados contra a CPU **do mesmo nó**.",
        "",
    ]
    with open(os.path.join(reports, "summary.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))

    print(f"gerado: results.csv ({len(result_rows)} linhas)")
    print(f"gerado: comparisons.csv ({len(comp_rows)} linhas)")
    print("gerado: summary.md")
    print(f"nós: {', '.join(nodes)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
