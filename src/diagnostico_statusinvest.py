"""
Diagnóstico: busca UMA página pequena (5 itens) do endpoint de busca avançada
do Status Invest e mostra a estrutura real da resposta.

Rode este script ANTES do coletor completo -- ele confirma:
1. Se a resposta é uma lista direta ou um objeto com paginação/total
2. Quais campos cada ativo realmente traz (e se 'Vpa'/'Lpa' vêm preenchidos)
3. Se existe algum indicador de total de páginas/registros pra sabermos
   quando parar de paginar

Uso:
    python diagnostico_statusinvest.py
"""

import json
import sys
from pathlib import Path

# garante que o módulo irmão seja importado independentemente do diretório atual
sys.path.insert(0, str(Path(__file__).resolve().parent))

from statusinvest_scraper import buscar_pagina, extrair_lista_de_ativos

CATEGORY_TYPE_ACOES = 1
ROOT = Path(__file__).resolve().parent.parent
ARQUIVO_SAIDA = ROOT / "diagnostico_statusinvest_raw.json"


def main():
    print("Buscando page=0, take=5, CategoryType=1 (ações)...")
    resposta = buscar_pagina(category_type=CATEGORY_TYPE_ACOES, page=0, take=5)

    with open(ARQUIVO_SAIDA, "w", encoding="utf-8") as f:
        json.dump(resposta, f, ensure_ascii=False, indent=2)
    print(f"Resposta bruta salva em: {ARQUIVO_SAIDA}")

    print(f"\nTipo da resposta: {type(resposta).__name__}")
    if isinstance(resposta, dict):
        print(f"Chaves de nível superior: {list(resposta.keys())}")

    itens = extrair_lista_de_ativos(resposta)
    print(f"\nItens extraídos pela normalização automática: {len(itens)}")

    if itens:
        print("\nPrimeiro item completo:")
        print(json.dumps(itens[0], indent=2, ensure_ascii=False))

        chaves_vpa_lpa = [k for k in itens[0].keys() if "vpa" in k.lower() or "lpa" in k.lower()]
        print(f"\nChaves relacionadas a VPA/LPA encontradas: {chaves_vpa_lpa}")
    else:
        print("\n[AVISO] Nenhum item extraído -- a resposta pode ter um formato")
        print("diferente do esperado. Confira o arquivo diagnostico_statusinvest_raw.json")
        print("e me mande o conteúdo (ou a estrutura de chaves) para eu ajustar o parser.")


if __name__ == "__main__":
    main()
