#!/usr/bin/env python3
"""Consolida os CSVs do gemm_bench em results.csv e summary.md.

Uso: python3 scripts/summarize.py [reports_dir]

Lê apenas arquivos *.csv gerados pelos jobs (ignora results.csv). O nó de cada
execução é lido do metadata-*<jobid>.txt correspondente, então o mesmo
benchmark pode rodar em vários nós sem misturar resultados.
"""
from __future__ import annotations

import csv
import glob
import os
import re
import sys

JOBID_RE = re.compile(r"-(\d+)\.csv$")


def parse_csv(path: str) -> list[dict[str, str]]:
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


def main() -> int:
    reports = sys.argv[1] if len(sys.argv) > 1 else "reports"

    # (node, n, mode) -> (jobid, row). Se o mesmo caso rodar duas vezes,
    # vale a execução mais recente (maior job id).
    latest: dict[tuple[str, int, str], tuple[int, dict[str, str]]] = {}
    for path in sorted(glob.glob(os.path.join(reports, "*.csv"))):
        if os.path.basename(path) == "results.csv":
            continue
        match = JOBID_RE.search(path)
        jobid = int(match.group(1)) if match else 0
        node = node_from_metadata(reports, match.group(1)) if match else "desconhecido"
        for row in parse_csv(path):
            key = (node, int(row["n"]), row["mode"])
            if key not in latest or jobid > latest[key][0]:
                latest[key] = (jobid, row)

    nodes = sorted({node for node, _, _ in latest})
    sizes = sorted({n for _, n, _ in latest})

    out_rows: list[dict[str, object]] = []
    for node in nodes:
        for n in sizes:
            cpu_entry = latest.get((node, n, "cpu"))
            gpu1_entry = latest.get((node, n, "gpu"))
            gpu2_entry = latest.get((node, n, "multi-gpu"))
            if not any((cpu_entry, gpu1_entry, gpu2_entry)):
                continue

            row: dict[str, object] = {"node": node, "n": n}
            cpu_s = None
            if cpu_entry:
                cpu_s = float(cpu_entry[1]["median_s"])
                row["cpu_s"] = cpu_s
                row["cpu_gflops"] = float(cpu_entry[1]["gflops"])
            if gpu1_entry:
                kernel = float(gpu1_entry[1]["median_kernel_s"])
                e2e = float(gpu1_entry[1]["end_to_end_s"])
                row.update(
                    gpu1_kernel_s=kernel,
                    gpu1_gflops=float(gpu1_entry[1]["gflops"]),
                    gpu1_e2e_s=e2e,
                    max_abs_error=float(gpu1_entry[1].get("max_abs_error", "nan")),
                )
                if cpu_s:
                    row["speedup_kernel"] = cpu_s / kernel
                    row["speedup_e2e"] = cpu_s / e2e
            if gpu2_entry:
                kernel2 = float(gpu2_entry[1]["median_kernel_s"])
                row["gpu2_kernel_s"] = kernel2
                row["gpu2_gflops"] = float(gpu2_entry[1]["gflops"])
                if cpu_s:
                    row["speedup_gpu2"] = cpu_s / kernel2
                if gpu1_entry:
                    row["gpu2_over_gpu1"] = float(gpu1_entry[1]["median_kernel_s"]) / kernel2
            out_rows.append(row)

    fields = [
        "node", "n", "cpu_s", "cpu_gflops", "gpu1_kernel_s", "gpu1_gflops",
        "gpu1_e2e_s", "speedup_kernel", "speedup_e2e", "max_abs_error",
        "gpu2_kernel_s", "gpu2_gflops", "speedup_gpu2", "gpu2_over_gpu1",
    ]
    results = os.path.join(reports, "results.csv")
    with open(results, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in out_rows:
            writer.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v)
                             for k, v in row.items()})

    def fmt(row: dict[str, object], key: str, scale: float = 1.0, digits: int = 2) -> str:
        value = row.get(key)
        return "—" if value is None else f"{float(value) * scale:.{digits}f}"

    def fmt_ratio(row: dict[str, object], key: str) -> str:
        value = row.get(key)
        return "—" if value is None else f"{float(value):.2f}×"

    lines = [
        "# Resumo GEMM FP32 — CPU vs GPU",
        "",
        "Fonte: `reports/*.csv`; nó lido de `reports/metadata-*.txt`.",
        "Mediana de 7 repetições após 1 warm-up.",
        "",
        "## Por nó",
        "",
        "| Nó | N | CPU (ms) | CPU GFLOP/s | GPU1 kernel (ms) | GPU1 GFLOP/s | GPU1 e2e (ms) | Speedup kernel | Speedup e2e | GPU2 kernel (ms) | GPU2 GFLOP/s | Speedup GPU2 | GPU2/GPU1 | Erro abs. máx. |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in out_rows:
        lines.append(
            "| {node} | {n} | {cpu_ms} | {cpu_gf} | {g1_ms} | {g1_gf} | {g1_e2e} | {sk} | {se} | {g2_ms} | {g2_gf} | {s2} | {r} | {err} |".format(
                node=row["node"],
                n=row["n"],
                cpu_ms=fmt(row, "cpu_s", 1e3),
                cpu_gf=fmt(row, "cpu_gflops"),
                g1_ms=fmt(row, "gpu1_kernel_s", 1e3),
                g1_gf=fmt(row, "gpu1_gflops"),
                g1_e2e=fmt(row, "gpu1_e2e_s", 1e3),
                sk=fmt_ratio(row, "speedup_kernel"),
                se=fmt_ratio(row, "speedup_e2e"),
                g2_ms=fmt(row, "gpu2_kernel_s", 1e3),
                g2_gf=fmt(row, "gpu2_gflops"),
                s2=fmt_ratio(row, "speedup_gpu2"),
                r=fmt_ratio(row, "gpu2_over_gpu1"),
                err="—" if "max_abs_error" not in row else f"{float(row['max_abs_error']):.3e}",
            )
        )

    # Comparação nó a nó usando apenas o caminho CPU (mesmo binário e mesmas threads).
    cpu_rows = [row for row in out_rows if "cpu_gflops" in row]
    if len({row["node"] for row in cpu_rows}) > 1:
        lines += [
            "",
            "## CPU: comparação entre nós",
            "",
            "| N | Nó | CPU (ms) | GFLOP/s | Relativo ao melhor |",
            "|---:|---|---:|---:|---:|",
        ]
        for n in sizes:
            same_n = [row for row in cpu_rows if row["n"] == n]
            if not same_n:
                continue
            best = max(float(row["cpu_gflops"]) for row in same_n)
            for row in same_n:
                rel = float(row["cpu_gflops"]) / best
                lines.append(
                    f"| {n} | {row['node']} | {fmt(row, 'cpu_s', 1e3)} | "
                    f"{fmt(row, 'cpu_gflops')} | {rel:.3f}× |"
                )

    lines += [
        "",
        "> Nós compartilhados: números **indicativos**, não uma janela controlada.",
        "> `speedup_kernel` usa apenas o tempo do kernel; `speedup_e2e` inclui H2D + kernel + D2H.",
        "> Speedups são calculados contra a CPU **do mesmo nó**.",
        "",
    ]
    summary = os.path.join(reports, "summary.md")
    with open(summary, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    print(f"gerado: {results}")
    print(f"gerado: {summary}")
    print(f"nós: {', '.join(nodes)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
