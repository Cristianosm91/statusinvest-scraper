"""
Coleta todos os ativos disponíveis nas categorias conhecidas do Status Invest
(via o endpoint interno de busca avançada) e salva localmente em JSON.

Uso:
    python src/coletar_dados_statusinvest.py
"""

import json
import logging
import sys
import time
from datetime import datetime
from pathlib import Path

# garante que o módulo irmão seja importado independentemente do diretório atual
sys.path.insert(0, str(Path(__file__).resolve().parent))

from statusinvest_scraper import CATEGORY_TYPES, coletar_categoria_completa, DELAY_ENTRE_REQUESTS

logger = logging.getLogger(__name__)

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
        logger.info("Coletando %s (CategoryType=%s)...", categoria, category_type)
        try:
            ativos = coletar_categoria_completa(category_type)
        except Exception as e:
            logger.error("  [ERRO] Falha ao coletar %s: %s", categoria, e)
            metadata["categorias"][categoria] = {"total": 0, "erro": str(e)}
            time.sleep(DELAY_ENTRE_REQUESTS)
            continue

        caminho = PASTA_DADOS / f"{categoria}.json"
        salvar_json(caminho, ativos)

        logger.info("  %d ativos salvos em %s", len(ativos), caminho)
        metadata["categorias"][categoria] = {"total": len(ativos)}

    salvar_json(PASTA_DADOS / "_metadata.json", metadata)
    logger.info("\nColeta concluída em %s.", metadata["coletado_em"])
    logger.info("Metadados salvos em %s", PASTA_DADOS / "_metadata.json")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()
