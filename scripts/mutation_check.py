#!/usr/bin/env python3
"""Mutação dirigida real (A83/F62, 17/12/2026).

Mutantes nomeados em cópias temporárias dos módulos puros
(metricas, privacidade, config); a suíte alvo tem que matar cada
um. Score = mortos/total; thresholds break = 100 (ratchet: nenhum
mutante vivo). Mutante vivo = teste fraco = exit 1, e vira teste
novo na mesma passada. O repo não é tocado.

Invocação agendada: job "mutacao" em .github/workflows/fuzz.yml
(semanal + push/PR + manual).
"""
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THRESHOLDS = {"break": 100}
COPIAR = [
    "analise_dados.py", "coleta_dados.py", "config.py",
    "dashboard_app.py", "fontes_api.py", "lucide_icons.py",
    "metricas.py", "privacidade.py", "processamento_dados.py",
    "tests", "dags", "pyproject.toml",
]
TEST_CMD = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
            "tests/test_metricas.py", "tests/test_privacidade.py",
            "tests/test_elevacao_2026_12_16.py"]
MUTANTES = [
    ("metricas.py", '"fresco" if idade <= LIMIAR_FRESCOR_HORAS else "velho"',
     '"fresco" if idade < LIMIAR_FRESCOR_HORAS else "velho"',
     "fronteira de 48h do frescor vira velho"),
    ("metricas.py", "if not math.isfinite(mtime) or mtime <= 0",
     "if not math.isfinite(mtime) or mtime < 0",
     "mtime zero aceito como dado velho em vez de inválido"),
    ("privacidade.py", "if len(digitos) != 11 or len(set(digitos)) == 1:",
     "if len(digitos) != 11:",
     "CPF de dígitos repetidos aceito como válido"),
    ("privacidade.py", "resto = (soma * 10) % 11",
     "resto = (soma * 10) % 10",
     "dígito verificador do CPF calculado errado"),
    ("config.py", "if (minimo is not None and numero < minimo) or (",
     "if (minimo is not None and numero <= minimo) or (",
     "valor exatamente no mínimo recusado"),
    ("config.py", 'return valor.strip().lower() in ("1", "true", "sim", "yes")',
     'return valor.strip().lower() in ("1", "true", "sim")',
     '"yes" deixa de ser verdadeiro'),
]


def main() -> int:
    vivos = 0
    for arquivo, original, mutado, descricao in MUTANTES:
        with tempfile.TemporaryDirectory(prefix="talent-mut-") as tmp:
            for nome in COPIAR:
                origem = os.path.join(ROOT, nome)
                if not os.path.exists(origem):
                    continue
                destino = os.path.join(tmp, nome)
                if os.path.isdir(origem):
                    shutil.copytree(
                        origem, destino,
                        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
                else:
                    shutil.copy2(origem, destino)
            alvo = os.path.join(tmp, arquivo)
            fonte = open(alvo, encoding="utf-8").read()
            if original not in fonte:
                print(f"ERRO: trecho do mutante não encontrado em {arquivo}: {original}")
                return 2
            with open(alvo, "w", encoding="utf-8") as fh:
                fh.write(fonte.replace(original, mutado, 1))
            proc = subprocess.run(
                TEST_CMD, cwd=tmp, capture_output=True, text=True, timeout=600)
            morto = proc.returncode != 0
            print(f"{'MORTO' if morto else 'VIVO '} — {descricao}")
            if not morto:
                vivos += 1
    score = round((len(MUTANTES) - vivos) / len(MUTANTES) * 100)
    print(f"mutation score {score}% (break {THRESHOLDS['break']}%)")
    if score < THRESHOLDS["break"]:
        print(f"FALHA: {vivos} mutante(s) vivo(s) — viram teste novo.")
        return 1
    print(f"OK: {len(MUTANTES)}/{len(MUTANTES)} mutantes mortos.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
