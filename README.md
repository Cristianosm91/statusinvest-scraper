# StatusInvest — Extração de Dados e Dashboard

## 1. Visão geral
Este projeto coleta dados de ativos do [StatusInvest](https://statusinvest.com.br)
(ações, FIIs, BDRs, stocks e REITs) através do endpoint interno de **busca
avançada** e salva os resultados localmente em arquivos JSON. Um dashboard HTML
permite filtrar, ordenar e buscar os ativos coletados.

> **Atenção:** o endpoint usado (`/category/advancedsearchresultpaginated`) é
> **não oficial** (engenharia reversa da Busca Avançada do site) e pode mudar de
> formato sem aviso. Rode o `diagnostico_statusinvest.py` antes de confiar na
> coleta completa.

A coleta pagina automaticamente usando o campo `totalResults` da resposta como
critério de parada e aplica retry com backoff exponencial para tolerar
instabilidades de rede e limites de requisição (HTTP 429/5xx).

## 2. Estrutura de pastas
```
statusinvest-scraper/
├── src/
│   ├── statusinvest_scraper.py            # módulo: filtros, busca (com retry) e paginação
│   ├── coletar_dados_statusinvest.py      # coleta e salva os JSON em data/
│   ├── gerar_dashboard_statusinvest.py    # gera o dashboard (HTML + CSS + JS)
│   └── diagnostico_statusinvest.py        # inspeção da resposta da API (uma página)
├── templates/
│   └── dashboard.html                     # painel gerado (não versionado)
├── static/
│   ├── css/style.css                      # gerado pelo script (CSS embutido no .py)
│   └── js/scripts.js                      # gerado pelo script (JS embutido no .py)
├── data/                                  # JSON gerados pela coleta (não versionado)
├── requirements.txt
└── .gitignore
```

- `data/` e `templates/dashboard.html` são criados automaticamente e ficam fora
  do controle de versão (ver `.gitignore`).
- Os arquivos em `static/` são **gerados** por `gerar_dashboard_statusinvest.py`:
  o CSS e o JS ficam embutidos no próprio script e são escritos ao rodá-lo.

## 3. Requisitos e instalação
- Python 3.10 ou superior (o código usa a sintaxe de tipos `int | None`).
- Dependência principal: `requests` (a coleta consome uma API JSON, não faz
  parsing de HTML).

```bash
pip install -r requirements.txt
```

## 4. Coleta de dados
Execute o script principal a partir da raiz do projeto:

```bash
python src/coletar_dados_statusinvest.py
```

O que acontece:
1. Percorre todas as categorias de `CATEGORY_TYPES`
   (`acoes=1`, `fiis=2`, `bdrs=4`, `stocks=12`, `reits=13`).
2. Para cada categoria, monta o filtro de busca correto e pagina até coletar
   todos os ativos.
3. Salva um arquivo por categoria em `data/` (ex.: `data/acoes.json`,
   `data/fiis.json`).
4. Grava também `data/_metadata.json` com data/hora da coleta e o total de
   ativos por categoria (ou o erro, caso alguma categoria falhe).

Parâmetros de comportamento ficam no topo de
`src/statusinvest_scraper.py` e podem ser ajustados:

| Constante | Padrão | Função |
|-----------|--------|--------|
| `TIMEOUT` | `15` | timeout (s) de cada requisição |
| `DELAY_ENTRE_REQUESTS` | `2` | pausa (s) entre páginas/categorias |
| `MAX_TENTATIVAS` | `3` | tentativas por requisição antes de falhar |
| `BACKOFF_BASE` | `2` | base (s) do backoff exponencial |
| `MAX_PAGINAS` | `1000` | teto de páginas por categoria (salvaguarda) |

## 5. Diagnóstico
Antes da coleta completa — ou se a resposta mudar de formato — rode:

```bash
python src/diagnostico_statusinvest.py
```

Ele busca uma página pequena (5 itens) de ações, mostra o tipo/estrutura da
resposta, quais campos cada ativo traz e salva o JSON bruto em
`diagnostico_statusinvest_raw.json` para inspeção.

## 6. Dashboard
Depois da coleta, gere o painel a partir dos JSON de `data/`:

```bash
python src/gerar_dashboard_statusinvest.py
```

O script:
1. Escreve `static/css/style.css` (CSS embutido no próprio `.py`).
2. Escreve `static/js/scripts.js` (JS embutido no próprio `.py`).
3. Lê os JSON de `data/`, infere as colunas de cada categoria e gera
   `templates/dashboard.html` com os dados embutidos num bloco
   `<script type="application/json">`.

Em seguida, abra o painel no navegador:

```bash
# Windows
start templates/dashboard.html
```

O dashboard permite navegar entre categorias em abas, buscar por ticker/nome,
ordenar por qualquer coluna, ajustar o tamanho da página e filtrar por
indicadores no painel lateral. Se rodar sem dados em `data/`, o HTML é gerado
vazio — rode `coletar_dados_statusinvest.py` primeiro.

## 7. Observações
- O endpoint é interno e não oficial; se a coleta parar de funcionar, comece
  pelo `diagnostico_statusinvest.py`.
- Respeite o site: mantenha o `DELAY_ENTRE_REQUESTS` e evite execuções em
  paralelo contra o mesmo alvo.
