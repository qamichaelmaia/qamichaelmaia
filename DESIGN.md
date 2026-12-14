# QA Report: design system do perfil

O perfil é lido como um **relatório de testes**: seções numeradas (`01 — ABOUT`, `02 — TELEMETRY`…), rótulos em fonte mono e um terminal que "roda" a suíte `michael.spec.ts`. A paleta é a mesma da marca @qa.michael (Editorial verde).

## Como editar

| Quero mudar…                     | Arquivo               |
|----------------------------------|-----------------------|
| Textos, stack, projetos, contatos | `profile.json`        |
| Cores, fontes, raios, animação    | `design/tokens.json`  |
| Desenho dos componentes           | `generator/build.py`  |

Depois rode `python generator/build.py` (com `GITHUB_TOKEN` para buscar números novos; sem ele, usa `data/github.json`).
O GitHub Actions roda sozinho todo dia e a cada push nesses arquivos. **Não edite `README.md` nem `assets/` à mão**: eles são gerados.

## Tokens

| Token          | Cor       | Uso |
|----------------|-----------|-----|
| `ink`          | `#14281F` | painéis internos (terminal) |
| `forest`       | `#1E3A2C` | fundo dos cards |
| `forest-raised`| `#24463A` | tags |
| `line`         | `#335A47` | bordas e divisórias |
| `line-strong`  | `#4A7560` | contorno de pílulas |
| `cream`        | `#F2EDE2` | texto principal |
| `cream-soft`   | `#D9D3C4` | texto corrido |
| `sage`         | `#8FA58F` | rótulos, metadados, "passou" |
| `sage-light`   | `#B9CBB5` | citações, tags |
| `peach`        | `#E8A87C` | destaque (um por bloco), números de seção, "daily driver" |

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

Regras: um destaque pêssego por bloco; números sempre em mono ou display, nunca no corpo; todo card traz o próprio fundo, então funciona igual no tema claro e no escuro do GitHub.
