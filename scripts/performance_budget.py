#!/usr/bin/env python3
"""Performance budget medido que reprova (A86/F65, 17/12/2026).

Pipeline batch sem UI pública: o budget é (1) tamanho dos módulos
de produção (determinístico, ratchet +15% sobre o medido) e
(2) runtime das operações quentes de privacidade/frescor
(medido em scripts/performance_budget.json com margem para runner
compartilhado). Estouro de qualquer budget = exit 1 no CI.
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
MODULOS = [
    "analise_dados.py", "coleta_dados.py", "config.py",
    "dashboard_app.py", "fontes_api.py", "lucide_icons.py",
    "metricas.py", "privacidade.py", "processamento_dados.py",
]


def main() -> int:
    with open(os.path.join(ROOT, "scripts", "performance_budget.json"),
              encoding="utf-8") as fh:
        cfg = json.load(fh)
    falhas = []

    total = sum(os.path.getsize(os.path.join(ROOT, m)) for m in MODULOS)
    budget_bytes = cfg["tamanhoModulosBytes"]["budget"]
    print(f"tamanho módulos: {total} bytes (budget {budget_bytes})")
    if total > budget_bytes:
        falhas.append(f"tamanho {total} > budget {budget_bytes} bytes")

    import metricas
    import privacidade

    texto = ("Vaga Python contato teste@exemplo.com.br "
             "CPF 529.982.247-25 tel (11) 98765-4321 ") * 5
    inicio = time.perf_counter()
    for _ in range(500):
        privacidade.desidentificar_texto(texto, usar_presidio=False)
    ms = (time.perf_counter() - inicio) * 1000
    budget = cfg["runtimeMs"]["desidentificar500"]["budget"]
    print(f"desidentificar x500: {ms:.0f} ms (budget {budget} ms)")
    if ms > budget:
        falhas.append(f"desidentificar {ms:.0f} ms > budget {budget} ms")

    inicio = time.perf_counter()
    for i in range(5000):
        metricas.frescor_dados(1_800_000_000 - i, 1_800_000_000)
    ms = (time.perf_counter() - inicio) * 1000
    budget = cfg["runtimeMs"]["frescor5000"]["budget"]
    print(f"frescor x5000: {ms:.0f} ms (budget {budget} ms)")
    if ms > budget:
        falhas.append(f"frescor {ms:.0f} ms > budget {budget} ms")

    if falhas:
        print("PERFORMANCE BUDGET ESTOURADO: " + "; ".join(falhas))
        return 1
    print("OK: dentro do performance budget.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
