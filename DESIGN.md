# QA Report: design system do perfil

O perfil é lido como um **relatório de testes**: seções numeradas (`01 — ABOUT`, `02 — TELEMETRY`…), rótulos em fonte mono e um terminal que "roda" a suíte `michael.spec.ts`. Base neutra (tema **Carbon**) com o creme e o pêssego da marca @qa.michael, e **cada tecnologia na cor da própria marca**.

## Como editar

| Quero mudar…                     | Arquivo               |
|----------------------------------|-----------------------|
| Textos, stack, projetos, contatos | `profile.json`        |
| Cores, fontes, raios, animação    | `design/tokens.json`  |
| Trocar de tema                    | `"theme"` em `profile.json` (`carbon`, `midnight`, `forest`) |
| Desenho dos componentes           | `generator/build.py`  |

Depois rode `python generator/build.py` (com `GITHUB_TOKEN` para buscar números novos; sem ele, usa `data/github.json`).
O GitHub Actions roda sozinho todo dia e a cada push nesses arquivos. **Não edite `README.md` nem `assets/` à mão**: eles são gerados.

## Cores

### Temas (base)
Ficam em `tokens.json → themes`. O ativo é o `carbon`; `midnight` e `forest` estão prontos para troca.

| Token | Carbon | Uso |
|---|---|---|
| `ink` | `#0E0E10` | painéis internos (terminal), texto sobre pílula cheia |
| `surface` | `#18181B` | fundo dos cards |
| `surface-2` | `#222226` | pílulas e tags |
| `line` / `line-strong` | `#2D2D33` / `#44444D` | bordas e divisórias |
| `text` / `text-2` | `#F4F1EA` / `#D5D1C8` | texto principal / corrido (creme da marca) |
| `muted` / `muted-2` | `#8E8B85` / `#B9B5AD` | rótulos, metadados |
| `accent` | `#E8A87C` | pêssego da marca: nome, terminal, eyebrow |
| `glow` | `0.18` | intensidade das manchas de luz coloridas |

### Cores de tecnologia
`tokens.json → tech` guarda a **cor oficial de cada marca** (Playwright `#2EAD33`, Cypress `#69D3A7`, Appium, Postman, k6, GitHub Actions, linguagens, Email/LinkedIn/WhatsApp…).
O gerador **não usa o hex cru**: converte para OKLCH e fixa a luminosidade (`tech_l` = 0.80) e o croma máximo (`tech_c` = 0.16) do tema. Assim cada marca mantém o matiz reconhecível, mas todas têm o mesmo "peso" e contraste sobre o fundo escuro. Ferramenta nova sem cor cadastrada cai em `muted`; para colorir, basta adicionar o nome e o hex da marca em `tech`.

### Série de dados
`data-series` (Cypress → GitHub Actions → k6 → Postman → GraphQL → JavaScript) é a sequência categórica usada em métricas, gráficos, seções (01, 02, 03…), checklist e degradês.

### Onde cada cor aparece
- **Toolkit:** pílula cheia na cor da marca = uso diário; contorno + ponto = no kit. Título e check do grupo na cor da 1ª ferramenta.
- **Terminal:** cada teste na cor da sua ferramenta; barra de progresso em degradê dessas cores.
- **Telemetry:** cada métrica com sua cor; gráfico de contribuições em degradê; donut com a cor real de cada linguagem.
- **Projetos:** `accent` do projeto em `profile.json` define número, sublinhado, luz da borda e brilho; tags e linguagem nas cores das marcas.
- **Botões:** cor da marca do canal (Email vermelho, LinkedIn azul, WhatsApp verde).

**Tipografia** (fontes do sistema, porque SVG em `<img>` não carrega fontes externas): sans para títulos e texto (Segoe UI / SF / Helvetica), mono para rótulos e dados (SF Mono / Cascadia / Consolas), serif itálico só na citação.
Escala: display 68 · métrica 52 · título 21 · corpo 15 · pequeno 13 · rótulo 11,5.

**Forma:** card raio 20, painel raio 14, pílula raio 15; margem lateral 40; grade de 8.

**Movimento.** No GitHub o SVG vira `<img>`: não roda JavaScript e não reage ao mouse. Por isso a interatividade vem de **ciclos em loop**, todos com tema de execução de testes:

| Onde | Animação | Ciclo |
|---|---|---|
| Hero | terminal digita o comando, status RUNNING → PASSED, spinner → check em cada teste, barra de progresso, resumo; pontos do fundo se movem; sublinhado do nome se desenha | 11 s |
| About | barra lateral "lê" a bio, checkboxes marcados um a um, citação digitada | uma vez |
| Telemetry | números giram como odômetro; gráfico semanal de contribuições se desenha com ponto percorrendo a linha e marcador de pico; donut de linguagens destaca uma por vez (centro e legenda sincronizados) | 7 s / 2 s por linguagem |
| Toolkit | scanner varre os grupos: spinner → check, pílulas "daily driver" acendem ao passar | 9 s |
| Seções | linha tracejada se desenha e um ponto corre por ela | 3,6 s |
| Projetos | luz percorre a borda (fora de fase entre cards), seta dá um "empurrão" | 9 s |
| Botões | reflexo passa pelo botão, ícone balança | 4,5 s |

Entradas usam `rise` (sobe 10 px + fade, 0,7 s) em cascata. Todo elemento tem um estado parado legível, que é o que aparece com `prefers-reduced-motion`.

## Componentes

| Arquivo | Tamanho | O que é |
|---|---|---|
| `hero.svg` | 850×330 | Nome, cargo, tagline e terminal com a suíte passando |
| `about.svg` | 850×auto | Bio + checklist de foco + citação |
| `stats.svg` | 850×432 | 4 métricas (odômetro) + gráfico semanal de contribuições + donut de linguagens |
| `stack.svg` | 850×auto | Ferramentas por grupo; pílula cheia = uso diário |
| `section-*.svg` | 850×76 | Faixa de título de seção |
| `project-N.svg` | 420×196 | Card de projeto (clicável no README, 2 por linha) |
| `btn-*.svg` | 200×56 | Botão de contato (clicável) |

Regras: o pêssego é a voz da marca e as cores de tecnologia são informação (nunca decoração solta); números sempre em mono ou display, nunca no corpo; todo card traz o próprio fundo, então funciona igual no tema claro e no escuro do GitHub.
