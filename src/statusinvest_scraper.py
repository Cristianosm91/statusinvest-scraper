"""
Módulo compartilhado: busca de dados via o endpoint interno de busca avançada
do Status Invest (/category/advancedsearchresultpaginated).

ATENÇÃO: este é um endpoint NÃO OFICIAL (engenharia reversa da Busca Avançada
do site). Pode mudar de formato ou comportamento sem aviso. Diferente do
scraper do Investidor10, este ainda não foi validado contra uma resposta real
-- rode diagnostico_statusinvest.py primeiro antes de confiar no coletor.
"""

import json
import time

import requests

BASE_URL = "https://statusinvest.com.br/category/advancedsearchresultpaginated"

HEADERS = {
    "accept": "*/*",
    "accept-language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
    "x-requested-with": "XMLHttpRequest",
    "user-agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
}

# CategoryType confirmados: 1 = ações BR, 2 = FIIs, 4 = BDRs, 12 = stocks EUA, 13 = REITs.
# Os demais (ETFs...) ainda não foram descobertos.
CATEGORY_TYPES = {
    "acoes": 1,
    "fiis": 2,
    "bdrs": 4,
    "stocks": 12,
    "reits": 13,
}

TIMEOUT = 15
DELAY_ENTRE_REQUESTS = 2  # segundos, por educação com o servidor

# Política de retry com backoff exponencial para falhas transitórias.
MAX_TENTATIVAS = 3
BACKOFF_BASE = 2  # segundos: espera = BACKOFF_BASE * 2**(tentativa-1)
STATUS_RETENTAVEIS = {429, 500, 502, 503, 504}

# Limite de páginas por categoria -- salvaguarda contra loop infinito caso
# 'totalResults' venha inconsistente e a condição de parada nunca seja atingida.
MAX_PAGINAS = 1000


def montar_filtro_acoes() -> dict:
    """Filtro de busca para ações/stocks (CategoryType 1 e 12)."""
    intervalo_livre = {"Item1": None, "Item2": None}
    return {
        "Sector": "",
        "SubSector": "",
        "Segment": "",
        "my_range": "-20;100",
        "forecast": {
            "upsidedownside": intervalo_livre,
            "estimatesnumber": intervalo_livre,
            "revisedup": True,
            "reviseddown": True,
            "consensus": [],
        },
        "dy": intervalo_livre,
        "p_l": intervalo_livre,
        "peg_ratio": intervalo_livre,
        "p_vp": intervalo_livre,
        "p_ativo": intervalo_livre,
        "margembruta": intervalo_livre,
        "margemebit": intervalo_livre,
        "margemliquida": intervalo_livre,
        "p_ebit": intervalo_livre,
        "ev_ebit": intervalo_livre,
        "dividaliquidaebit": intervalo_livre,
        "dividaliquidapatrimonioliquido": intervalo_livre,
        "p_sr": intervalo_livre,
        "p_capitalgiro": intervalo_livre,
        "p_ativocirculante": intervalo_livre,
        "roe": intervalo_livre,
        "roic": intervalo_livre,
        "roa": intervalo_livre,
        "liquidezcorrente": intervalo_livre,
        "pl_ativo": intervalo_livre,
        "passivo_ativo": intervalo_livre,
        "giroativos": intervalo_livre,
        "receitas_cagr5": intervalo_livre,
        "lucros_cagr5": intervalo_livre,
        "liquidezmediadiaria": intervalo_livre,
        "vpa": intervalo_livre,
        "lpa": intervalo_livre,
        "valormercado": intervalo_livre,
    }


def montar_filtro_fiis() -> dict:
    """Filtro de busca para FIIs (CategoryType 2) -- esquema de campos próprio."""
    intervalo_livre = {"Item1": None, "Item2": None}
    return {
        "Segment": "",
        "Gestao": "",
        "my_range": "0;20",
        "dy": intervalo_livre,
        "p_vp": intervalo_livre,
        "percentualcaixa": intervalo_livre,
        "numerocotistas": intervalo_livre,
        "dividend_cagr": intervalo_livre,
        "cota_cagr": intervalo_livre,
        "liquidezmediadiaria": intervalo_livre,
        "patrimonio": intervalo_livre,
        "valorpatrimonialcota": intervalo_livre,
        "numerocotas": intervalo_livre,
        "lastdividend": intervalo_livre,
    }


def montar_filtro_sem_setor() -> dict:
    """
    Filtro de busca para categorias sem Sector/SubSector, só Segment --
    usado por REITs (CategoryType 13) e BDRs (CategoryType 4). O restante
    dos campos é igual ao de ações/stocks.
    """
    intervalo_livre = {"Item1": None, "Item2": None}
    return {
        "Segment": "",
        "my_range": "-20;100",
        "forecast": {
            "upsidedownside": intervalo_livre,
            "estimatesnumber": intervalo_livre,
            "revisedup": True,
            "reviseddown": True,
            "consensus": [],
        },
        "dy": intervalo_livre,
        "p_l": intervalo_livre,
        "peg_ratio": intervalo_livre,
        "p_vp": intervalo_livre,
        "p_ativo": intervalo_livre,
        "margembruta": intervalo_livre,
        "margemebit": intervalo_livre,
        "margemliquida": intervalo_livre,
        "p_ebit": intervalo_livre,
        "ev_ebit": intervalo_livre,
        "dividaliquidaebit": intervalo_livre,
        "dividaliquidapatrimonioliquido": intervalo_livre,
        "p_sr": intervalo_livre,
        "p_capitalgiro": intervalo_livre,
        "p_ativocirculante": intervalo_livre,
        "roe": intervalo_livre,
        "roic": intervalo_livre,
        "roa": intervalo_livre,
        "liquidezcorrente": intervalo_livre,
        "pl_ativo": intervalo_livre,
        "passivo_ativo": intervalo_livre,
        "giroativos": intervalo_livre,
        "receitas_cagr5": intervalo_livre,
        "lucros_cagr5": intervalo_livre,
        "liquidezmediadiaria": intervalo_livre,
        "vpa": intervalo_livre,
        "lpa": intervalo_livre,
        "valormercado": intervalo_livre,
    }


# mapeia cada CategoryType para o builder de filtro correto
FILTRO_POR_CATEGORY_TYPE = {
    1: montar_filtro_acoes,
    2: montar_filtro_fiis,
    4: montar_filtro_sem_setor,  # BDRs usa o mesmo esquema que REITs
    12: montar_filtro_acoes,
    13: montar_filtro_sem_setor,
}


def montar_filtro_busca(category_type: int = 1) -> dict:
    """Monta o filtro de busca correto de acordo com o CategoryType."""
    builder = FILTRO_POR_CATEGORY_TYPE.get(category_type, montar_filtro_acoes)
    return builder()


def buscar_pagina(category_type: int, page: int = 0, take: int = 50) -> dict:
    """
    Busca uma página de resultados, com retry e backoff exponencial. Retorna o
    JSON bruto -- confirmado como {"list": [...], "totalResults": N,
    "hasForecast": bool} para ações; assume-se o mesmo formato para as demais.

    Retenta em falhas de conexão/timeout e em respostas com status transitório
    (429, 500, 502, 503, 504), respeitando o header ``Retry-After`` quando
    presente. Erros HTTP não-retentáveis (ex: 404) são levantados na hora.
    """
    params = {
        "search": json.dumps(montar_filtro_busca(category_type), separators=(",", ":")),
        "orderColumn": "",
        "isAsc": "",
        "page": page,
        "take": take,
        "CategoryType": category_type,
    }
    ultimo_erro: Exception | None = None

    for tentativa in range(1, MAX_TENTATIVAS + 1):
        espera = BACKOFF_BASE * (2 ** (tentativa - 1))
        try:
            resp = requests.get(BASE_URL, headers=HEADERS, params=params, timeout=TIMEOUT)
        except requests.RequestException as e:
            ultimo_erro = e
        else:
            if resp.status_code in STATUS_RETENTAVEIS:
                ultimo_erro = requests.HTTPError(
                    f"HTTP {resp.status_code} para {resp.url}", response=resp
                )
                retry_after = resp.headers.get("Retry-After")
                if retry_after and retry_after.isdigit():
                    espera = max(espera, int(retry_after))
            else:
                resp.raise_for_status()  # 4xx não-retentável levanta agora
                return resp.json()

        if tentativa == MAX_TENTATIVAS:
            break

        print(
            f"    [retry] tentativa {tentativa}/{MAX_TENTATIVAS} falhou "
            f"({ultimo_erro}); aguardando {espera}s..."
        )
        time.sleep(espera)

    raise ultimo_erro


def extrair_lista_de_ativos(resposta_json):
    """
    Normaliza a resposta bruta para uma lista de dicts (um por ativo).

    Confirmado via diagnóstico: a resposta real vem como
    {"list": [...], "totalResults": N, "hasForecast": bool}
    """
    if isinstance(resposta_json, list):
        return resposta_json

    if isinstance(resposta_json, dict):
        for chave_provavel in ("list", "data", "items", "result", "results"):
            if chave_provavel in resposta_json and isinstance(resposta_json[chave_provavel], list):
                return resposta_json[chave_provavel]

    # formato não reconhecido -- devolve como está para inspeção manual
    return [resposta_json]


def coletar_categoria_completa(category_type: int, take: int = 100) -> list:
    """
    Pagina até coletar todos os ativos de uma categoria, usando o campo
    'totalResults' da resposta como critério de parada.
    """
    todos_ativos = []
    page = 0
    total_esperado = None

    while page < MAX_PAGINAS:
        resposta = buscar_pagina(category_type=category_type, page=page, take=take)
        total_esperado = resposta.get("totalResults", total_esperado)
        itens = extrair_lista_de_ativos(resposta)

        if not itens:
            break

        todos_ativos.extend(itens)

        if total_esperado is not None and len(todos_ativos) >= total_esperado:
            break

        page += 1
        time.sleep(DELAY_ENTRE_REQUESTS)

    return todos_ativos