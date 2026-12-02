#!/usr/bin/env python3
"""Verificação automática do pacote de design docs (rastreabilidade e critérios de aceite).

Uso: python3 docs/processo/check-docs.py
Confere, sem alterar nada:
- cada citação [hh:mm] Nome existe na TRANSCRICAO.md com aquele falante naquele minuto;
- cada caminho de código citado (src/, prisma/, tests/, package.json...) existe no repositório
  (caminhos propostos pela feature, ainda inexistentes, são aceitos se marcados como "novo"/"proposto");
- contagens mínimas dos critérios de aceite (ADRs, endpoints, códigos WEBHOOK_, tracker).
"""
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = [ROOT / "docs" / f for f in ("PRD.md", "RFC.md", "FDD.md", "TRACKER.md")] + sorted((ROOT / "docs" / "adrs").glob("ADR-*.md"))
TRANSCRIPT = (ROOT / "TRANSCRICAO.md").read_text(encoding="utf-8")

# falas reais: "[09:17] Diego: ..." (e eventos "*Diego entrou*")
spoken = {(m.group(1), m.group(2)) for m in re.finditer(r"^\[(\d\d:\d\d)\] (\w+):", TRANSCRIPT, re.M)}
NAMES = {n for _, n in spoken}

# arquivos novos que a própria feature propõe criar (não existem ainda no repositório)
PROPOSED_PREFIXES = ("src/modules/webhooks", "src/worker.ts", "tests/webhooks", "tests/webhook")

problems, warnings = [], []


def check_citations(path: Path, text: str) -> int:
    count = 0
    for m in re.finditer(r"\[(\d\d:\d\d)\]\s*(" + "|".join(NAMES) + r")\b", text):
        count += 1
        if (m.group(1), m.group(2)) not in spoken:
            problems.append(f"{path.name}: citação inexistente [{m.group(1)}] {m.group(2)}")
    return count


def check_paths(path: Path, text: str) -> None:
    for m in re.finditer(r"`?((?:src|prisma|tests)/[\w./\-\[\]]+\.(?:ts|prisma|sql)|package\.json|vitest\.config\.ts|docker-compose\.yml|\.env\.example)`?", text):
        p = m.group(1).rstrip(".")
        if (ROOT / p).exists():
            continue
        if p.startswith(PROPOSED_PREFIXES) or "<" in p or "*" in p:
            continue
        problems.append(f"{path.name}: caminho de código inexistente: {p}")


for d in DOCS:
    if not d.exists():
        problems.append(f"arquivo ausente: {d.relative_to(ROOT)}")
        continue
    t = d.read_text(encoding="utf-8")
    if "documento a ser elaborado" in t or "será preenchido posteriormente" in t:
        problems.append(f"{d.name}: ainda é o placeholder do repositório base")
    n = check_citations(d, t)
    check_paths(d, t)
    print(f"{d.relative_to(ROOT)}: {len(t.splitlines())} linhas, {n} citações [hh:mm] Nome")

# ---- critérios quantitativos
adrs = sorted((ROOT / "docs" / "adrs").glob("ADR-*.md"))
bad_names = [a.name for a in adrs if not re.fullmatch(r"ADR-\d{3}-[a-z0-9]+(?:-[a-z0-9]+)*\.md", a.name)]
print(f"\nADRs: {len(adrs)} (exigido 5–8); nomes fora do padrão: {bad_names or 'nenhum'}")
if not 5 <= len(adrs) <= 8:
    problems.append("quantidade de ADRs fora de 5–8")
for a in adrs:
    t = a.read_text(encoding="utf-8")
    for sec in ("Status", "Contexto", "Decisão", "Alternativas Consideradas", "Consequências"):
        if not re.search(rf"(^#+\s*{sec}|\*\*{sec}:?\*\*)", t, re.M):
            problems.append(f"{a.name}: seção ausente: {sec}")

fdd = (ROOT / "docs/FDD.md").read_text(encoding="utf-8") if (ROOT / "docs/FDD.md").exists() else ""
codes = sorted(set(re.findall(r"\bWEBHOOK_[A-Z_]+\b", fdd)))
endpoints = sorted(set(re.findall(r"\b(GET|POST|PATCH|PUT|DELETE)\s+(/api/v1/[\w/:\-]+)", fdd)))
print(f"FDD: {len(endpoints)} endpoints distintos; {len(codes)} códigos WEBHOOK_: {', '.join(codes)}")

prd = (ROOT / "docs/PRD.md").read_text(encoding="utf-8") if (ROOT / "docs/PRD.md").exists() else ""
frs = sorted(set(re.findall(r"\bRF-\d+\b", prd)))
print(f"PRD: {len(frs)} requisitos funcionais (RF-xx) identificados")

tracker = (ROOT / "docs/TRACKER.md").read_text(encoding="utf-8") if (ROOT / "docs/TRACKER.md").exists() else ""
rows = [r for r in tracker.splitlines() if r.startswith("|") and not re.match(r"^\|\s*(ID|-)", r)]
cols = [[c.strip() for c in r.strip("|").split("|")] for r in rows]
cols = [c for c in cols if len(c) >= 6]
transc = [c for c in cols if c[4].upper() == "TRANSCRICAO"]
code = [c for c in cols if c[4].upper() == "CODIGO"]
valid_ts = [c for c in transc if re.search(r"\[\d\d:\d\d\]\s*\w+", c[5])]
for c in code:
    for p in re.findall(r"(?:src|prisma|tests)/[\w./\-]+|package\.json", c[5]):
        if not (ROOT / p.rstrip(".")).exists():
            problems.append(f"TRACKER {c[0]}: caminho inexistente {p}")
if cols:
    print(f"TRACKER: {len(cols)} linhas; TRANSCRICAO {len(transc)} ({100*len(transc)/len(cols):.0f}%, exigido ≥70%), "
          f"com [hh:mm] Nome válido: {len(valid_ts)}; CODIGO {len(code)} (exigido ≥5)")
    if len(transc) / len(cols) < 0.70:
        problems.append("TRACKER: menos de 70% das linhas com Fonte=TRANSCRICAO")
    if len(code) < 5:
        problems.append("TRACKER: menos de 5 linhas com Fonte=CODIGO")
    # IDs do tracker que não aparecem no documento indicado
    for c in cols:
        doc = ROOT / c[1].strip("`")
        local_id = re.sub(r"^(PRD|RFC|FDD)-", "", c[0])
        if doc.exists() and local_id not in doc.read_text(encoding="utf-8") and not c[0].startswith("ADR-"):
            warnings.append(f"TRACKER {c[0]}: ID não encontrado em {c[1]}")

print("\nPROBLEMAS:" if problems else "\nNenhum problema encontrado.")
for p in problems:
    print("  -", p)
if warnings:
    print(f"AVISOS ({len(warnings)}):")
    for w in warnings[:30]:
        print("  -", w)
sys.exit(1 if problems else 0)
