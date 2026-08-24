# Como usar LLM para escrever artigo comentando notícias sem cair em plágio

## 1. Entendendo o problema

O plágio ocorre quando você reproduz texto de outra pessoa sem atribuição adequada. No caso de notícias, há dois tipos de conteúdo envolvidos:

- **Fatos** — informações objetivas como datas, números, decisões judiciais. Fatos não são protegidos por direitos autorais.
- **Expressão** — a forma como o jornalista escreveu, as frases específicas, a estrutura narrativa, as escolhas de palavras. A expressão é protegida.

Seu objetivo ao usar LLM deve ser: **extrair fatos e reescrevê-los com sua própria voz, adicionando análise e comentário original**.

---

## 2. Fluxo de trabalho recomendado

### Etapa 1 — Coleta e preparação do material

- Salve a URL original da notícia.
- Extraia o texto completo ou use o texto que você já tem.
- Identifique os fatos principais: quem, o quê, quando, onde, por quê, como.

### Etapa 2 — Análise com LLM

Use o LLM para:

- Resumir os fatos em tópicos.
- Identificar os pontos jurídicos/técnicos relevantes.
- Sugerir ângulos de análise.
- Gerar perguntas que seu artigo poderia responder.

Exemplo de prompt:

```text
Analise a notícia abaixo e extraia apenas os fatos objetivos.
Não copie frases do texto original. Liste os fatos em tópicos,
com dados, datas, números e decisões.

[texto da notícia]
```

### Etapa 3 — Produção do seu texto

Peça ao LLM para escrever com base nos fatos extraídos, mas com instruções claras:

```text
Com base nos fatos listados abaixo, escreva um artigo opinativo
em primeira pessoa, com linguagem própria, sem reproduzir frases
da notícia original. O tom deve ser analítico e crítico.

Fatos:
[lista de fatos]
```

**Importante:** não cole a notícia inteira no prompt e peça "reescreva". Isso tende a gerar paráfrase colada ao original — o que ainda pode configurar plágio por similaridade estrutural.

---

## 3. Boas práticas para evitar plágio

| Prática | Explicação |
|---------|------------|
| **Trabalhe com fatos, não com frases** | Extraia dados e reconstrua a narrativa com sua própria estrutura. |
| **Nunca copie citações diretas sem aspas e atribuição** | Se usar uma frase exata, coloque entre aspas e cite o autor/veículo. |
| **Adicione valor original** | Comentário, contexto histórico, comparação com outros casos, opinião. |
| **Cite a fonte** | Sempre mencione "segundo o JOTA" ou "conforme noticiado pelo JOTA". |
| **Use o original apenas como referência** | Feche a notícia original antes de escrever, se possível. |
| **Verifique similaridade** | Use ferramentas de detecção de similaridade antes de publicar. |

---

## 4. Exemplo prático com a notícia sobre Brumadinho

### O que NÃO fazer

> ❌ *"A 2ª Seção do STJ decidiu nesta quarta-feira, por unanimidade, equiparar os atingidos pelo desastre da Vale em Brumadinho a consumidores para fins da contagem do prazo de prescrição."*

Isso é cópia quase literal.

### O que fazer

> ✅ *O STJ tomou uma decisão importante para as vítimas do rompimento da barragem de Brumadinho: agora elas serão tratadas como consumidoras, o que amplia o prazo para buscar indenização da Vale de três para cinco anos.*

Aqui os fatos são os mesmos, mas a estrutura e o vocabulário são diferentes.

### Trecho de análise original que você poderia adicionar

> ✅ *A tese da Vale, de que não há relação de consumo porque a mineradora produz insumos e não produtos finais, é tecnicamente interessante, mas ignora a lógica do CDC de proteger o elo mais vulnerável da cadeia. No caso de danos ambientais, a equiparação a consumidor tem sido adotada pelo STJ como forma de garantir acesso à justiça — e Brumadinho, com seus 272 mortos e impactos que se estendem por 18 municípios, dificilmente poderia ser tratado como um caso comum de prescrição civil.*

Isso é 100% seu, não existe no texto original.

---

## 5. Como o LLM pode ajudar na análise original

Você pode pedir ao LLM para:

- Comparar a decisão com outros precedentes que você mencionar.
- Explicar o conceito jurídico de "consumidor por equiparação".
- Sugerir perguntas críticas sobre a decisão.
- Apontar implicações práticas para as vítimas e para a Vale.
- Propor estrutura de artigo: introdução, contexto, análise, conclusão.

Exemplo:

```text
A decisão do STJ equiparou vítimas de Brumadinho a consumidores,
ampliando o prazo de prescrição de 3 para 5 anos.

Quais são as principais implicações práticas dessa decisão?
Quais críticas podem ser feitas à tese da Vale?
Como isso se relaciona com o conceito de "consumidor por equiparação"
do CDC? Me ajude a pensar em ângulos para um artigo opinativo.
```

---

## 6. Checklist antes de publicar

- [ ] O texto usa minhas próprias frases e estrutura?
- [ ] Fatos e dados conferem com a fonte original?
- [ ] A fonte está citada com link?
- [ ] Citações diretas estão entre aspas e atribuídas?
- [ ] Há pelo menos 30-40% de conteúdo original (análise, opinião, contexto)?
- [ ] O texto não segue a mesma ordem narrativa da notícia original?
- [ ] Passei por um verificador de similaridade?

---

## 7. Ferramentas úteis

- **Grammarly Plagiarism Checker** — detecção de similaridade.
- **Copyscape** — verificação de plágio em páginas publicadas.
- **Quetext** — verificação com relatório de similaridade.
- **Diffchecker** — comparação lado a lado entre seu texto e o original.

---

## 8. Sobre direitos autorais e fair use

No Brasil, a Lei de Direitos Autorais (Lei 9.610/98) protege obras intelectuais, mas:

- **Não protege fatos, ideias, notícias em si.**
- Permite citação com finalidade de comentário, crítica ou estudo, desde que com atribuição.
- A reprodução de trechos curtos com fins informativos é geralmente aceita, desde que não substitua o original.

Para um artigo que comenta uma notícia, você está em território relativamente seguro se:

1. Usar fatos e dados.
2. Reescrever com sua própria expressão.
3. Adicionar análise original.
4. Citar e linkar a fonte.

---

## Resumo

| Etapa | Ação |
|-------|------|
| 1 | Leia a notícia e extraia fatos objetivos. |
| 2 | Use o LLM para analisar, não para reescrever. |
| 3 | Escreva com sua própria estrutura e vocabulário. |
| 4 | Adicione opinião, contexto e análise crítica. |
| 5 | Cite a fonte com link. |
| 6 | Verifique similaridade antes de publicar. |

Se quiser, posso aplicar esse método agora e escrever um exemplo completo de artigo baseado nessa notícia do JOTA, com análise original e citação adequada. É só pedir.
