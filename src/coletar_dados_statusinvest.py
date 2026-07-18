"""
Coleta todos os ativos disponíveis nas categorias conhecidas do Status Invest
(via o endpoint interno de busca avançada) e salva localmente em JSON.

Uso:
    python src/coletar_dados_statusinvest.py
"""

import json
import time
from datetime import datetime
from pathlib import Path

import requests

from statusinvest_scraper import CATEGORY_TYPES, coletar_categoria_completa, DELAY_ENTRE_REQUESTS

ROOT = Path(__file__).resolve().parent.parent
PASTA_DADOS = ROOT / "data"


def salvar_json(caminho: Path, dados) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)


def main():
    PASTA_DADOS.mkdir(parents=True, exist_ok=True)
    metadata = {
        "coletado_em": datetime.now().isoformat(timespec="seconds"),
        "categorias": {},
    }

    for categoria, category_type in CATEGORY_TYPES.items():
        print(f"Coletando {categoria} (CategoryType={category_type})...")
        try:
            ativos = coletar_categoria_completa(category_type)
        except requests.RequestException as e:
            print(f"  [ERRO] Falha ao coletar {categoria}: {e}")
            metadata["categorias"][categoria] = {"total": 0, "erro": str(e)}
            time.sleep(DELAY_ENTRE_REQUESTS)
            continue

        caminho = PASTA_DADOS / f"{categoria}.json"
        salvar_json(caminho, ativos)

        print(f"  {len(ativos)} ativos salvos em {caminho}")
        metadata["categorias"][categoria] = {"total": len(ativos)}

    salvar_json(PASTA_DADOS / "_metadata.json", metadata)
    print(f"\nColeta concluída em {metadata['coletado_em']}.")
    print(f"Metadados salvos em {PASTA_DADOS / '_metadata.json'}")


if __name__ == "__main__":
    main()
