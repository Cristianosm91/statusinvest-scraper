"""
Módulo compartilhado: busca de dados via o endpoint interno de busca avançada
do Status Invest (/category/advancedsearchresultpaginated).

ATENÇÃO: este é um endpoint NÃO OFICIAL (engenharia reversa da Busca Avançada
do site). Pode mudar de formato ou comportamento sem aviso. O formato de
resposta ({"list": [...], "totalResults": N, "hasForecast": bool}) já foi
confirmado via diagnostico_statusinvest.py -- rode-o novamente se o site mudar.
"""

import json
import logging
import time

import requests

logger = logging.getLogger(__name__)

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

# Sessão reutilizada entre requisições (keep-alive + headers centralizados).
SESSION = requests.Session()
SESSION.headers.update(HEADERS)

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


def _montar_filtro_com_forecast(incluir_setor: bool) -> dict:
    """
    Base compartilhada por ações/stocks e REITs/BDRs. A única diferença entre
    os dois esquemas é a presença dos campos Sector/SubSector (só ações/stocks).
    """
    intervalo_livre = {"Item1": None, "Item2": None}
    filtro: dict = {}
    if incluir_setor:
        filtro["Sector"] = ""
        filtro["SubSector"] = ""
    filtro["Segment"] = ""
    # my_range: faixa de upside/downside (%) do consenso de preço-alvo aceita na
    # busca; "-20;100" replica o padrão da Busca Avançada do site para ações.
    filtro["my_range"] = "-20;100"
    filtro["forecast"] = {
        "upsidedownside": intervalo_livre,
        "estimatesnumber": intervalo_livre,
        "revisedup": True,
        "reviseddown": True,
        "consensus": [],
    }
    for campo in (
        "dy", "p_l", "peg_ratio", "p_vp", "p_ativo", "margembruta", "margemebit",
        "margemliquida", "p_ebit", "ev_ebit", "dividaliquidaebit",
        "dividaliquidapatrimonioliquido", "p_sr", "p_capitalgiro",
        "p_ativocirculante", "roe", "roic", "roa", "liquidezcorrente", "pl_ativo",
        "passivo_ativo", "giroativos", "receitas_cagr5", "lucros_cagr5",
        "liquidezmediadiaria", "vpa", "lpa", "valormercado",
    ):
        filtro[campo] = intervalo_livre
    return filtro


def montar_filtro_acoes() -> dict:
    """Filtro de busca para ações/stocks (CategoryType 1 e 12)."""
    return _montar_filtro_com_forecast(incluir_setor=True)


def montar_filtro_fiis() -> dict:
    """Filtro de busca para FIIs (CategoryType 2) -- esquema de campos próprio."""
    intervalo_livre = {"Item1": None, "Item2": None}
    return {
        "Segment": "",
        "Gestao": "",
        # my_range para FIIs: faixa de dividend yield (%) aceita na busca.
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
    return _montar_filtro_com_forecast(incluir_setor=False)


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
            resp = SESSION.get(BASE_URL, params=params, timeout=TIMEOUT)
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

        logger.warning(
            "[retry] tentativa %d/%d falhou (%s); aguardando %ds...",
            tentativa, MAX_TENTATIVAS, ultimo_erro, espera,
        )
        time.sleep(espera)

    raise ultimo_erro or RuntimeError("buscar_pagina falhou sem exceção registrada")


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