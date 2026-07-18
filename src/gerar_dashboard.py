"""Generate the dashboard HTML page from local Status Invest data."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUTPUT_FILE = ROOT / "templates" / "dashboard.html"

NOMES_CATEGORIA = {
    "acoes": "Ações",
    "fiis": "FIIs",
    "stocks": "Stocks",
}


def carregar_dados():
    dados = {}
    for categoria in NOMES_CATEGORIA:
        caminho = DATA_DIR / f"{categoria}.json"
        if caminho.exists():
            with open(caminho, encoding="utf-8") as f:
                dados[categoria] = json.load(f)
        else:
            dados[categoria] = []

    metadata_caminho = DATA_DIR / "_metadata.json"
    metadata = {}
    if metadata_caminho.exists():
        with open(metadata_caminho, encoding="utf-8") as f:
            metadata = json.load(f)

    return dados, metadata


def montar_html(dados: dict, metadata: dict) -> str:
    payload = {
        "dados": dados,
        "metadata": metadata,
        "nomes": NOMES_CATEGORIA,
    }
    payload_json = json.dumps(payload, ensure_ascii=False)
    coletado_em = metadata.get("coletado_em", "desconhecido")

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Painel Status Invest</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:ital,wght@0,400;0,500;0,600;0,700;1,400&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="../static/css/style.css">
</head>
<body>
  <header class="topbar">
    <h1>Painel Status Invest</h1>
    <div class="meta">fonte: dados locais · coletado em {coletado_em}</div>
  </header>

  <div class="marquee-wrap"><div class="marquee-track" id="marquee"></div></div>

  <nav class="tabs" id="tabs"></nav>

  <div class="controls">
    <input type="text" id="busca" placeholder="Filtrar por ticker, nome ou segmento...">
    <div class="count" id="contagem"></div>
  </div>

  <div class="table-wrap">
    <table id="tabela">
      <thead><tr id="cabecalho"></tr></thead>
      <tbody id="corpo"></tbody>
    </table>
    <div class="empty-state" id="vazio" style="display:none;">Nenhum ativo encontrado para esse filtro.</div>
  </div>

  <script type="application/json" id="dashboard-data">{payload_json}</script>
  <script src="../static/js/scripts.js"></script>
</body>
</html>
"""


def main():
    dados, metadata = carregar_dados()
    total = sum(len(v) for v in dados.values())
    if total == 0:
        print("[AVISO] Nenhum dado encontrado em ./data/. Rode coletar_dados_statusinvest.py primeiro.")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_FILE.write_text(montar_html(dados, metadata), encoding="utf-8")
    print(f"Dashboard gerado: {OUTPUT_FILE.resolve()}")
    print(f"Total de ativos embutidos: {total}")


if __name__ == "__main__":
    main()
