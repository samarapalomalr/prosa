# Prosa

Uma plataforma para praticar inglês conversando por voz com uma tutora de IA. Você escolhe uma situação real (entrevista de emprego, aeroporto, restaurante, reunião de trabalho), fala no microfone e a tutora responde em voz alta, no papel da outra pessoa. Cada frase sua volta corrigida no estilo caneta vermelha de professora, com a explicação em português.

**Usar:** https://prosa-69ee.onrender.com

![Prosa](frontend/assets/og.png)

## O que tem

- **Conversa por voz:** reconhecimento de fala e leitura em voz alta do próprio navegador (no Chrome e no Edge dá para falar; em qualquer navegador dá para digitar).
- **8 cenários com metas:** cada um tem três metas (por exemplo, "contar sobre um projeto que você fez") que vão sendo marcadas conforme você conversa.
- **Correção de cada frase:** o que estava errado aparece riscado, a frase corrigida em vermelho e o porquê em português. Quando a frase está certa mas soa estranha, aparece um jeito mais natural.
- **Teste de nível (A1 a C1):** 20 questões. A tutora ajusta vocabulário, tamanho das respostas e velocidade da voz ao seu nível.
- **Revisão espaçada:** as frases que você errou e as palavras novas voltam em 1, 3, 7 e 16 dias (caixas de Leitner).
- **Progresso:** dias seguidos, frases sem erro por conversa e os erros mais comuns, com dicas.
- **Conta própria:** cadastro e login, com o progresso salvo no banco.

## Como funciona

```
fala ──► reconhecimento de voz (navegador) ──► texto
                                                 │
                                                 ▼
                         FastAPI ──► Gemini (JSON estruturado)
                                       resposta no papel · tradução
                                       correção com tipo do erro e explicação
                                       palavras novas · sugestões · metas cumpridas
                                                 │
            banco ◄── frase, correção, erros e vocabulário para revisão
                                                 │
resposta ◄── leitura em voz alta (navegador) ◄───┘
```

| Parte | Arquivo |
| --- | --- |
| Contas: senha com scrypt, sessão com token aleatório guardado só como hash, cookie HttpOnly | `backend/prosa/auth.py` |
| Banco: SQLite no computador, Postgres (Neon) em produção, mesmo código | `backend/prosa/db.py` |
| Tutora com Gemini e modo de treino com regras (sem chave ou sem cota) | `backend/prosa/tutor.py` |
| Cenários, metas e frases úteis | `backend/prosa/scenarios.py` |
| Teste de nível | `backend/prosa/placement.py` |
| Conversas, revisão espaçada, progresso e limites de uso | `backend/prosa/service.py` |
| API | `backend/prosa/api.py` |
| Interface, voz e telas | `frontend/` |

Algumas decisões:

- **A IA nunca derruba a conversa.** Se o Gemini falhar (cota, rede, resposta fora do formato), aquele turno é respondido pelo modo de treino, que segue o roteiro do cenário e corrige os erros mais comuns de brasileiros com regras ("I have 22 years", "depends of", "she go").
- **A resposta do modelo é validada.** Tipos de erro, tamanhos e metas são normalizados antes de ir para o banco e para a tela.
- **Limites de uso** por pessoa (mensagens por dia) e por IP (tentativas de login), para proteger a cota gratuita.

## Testes

```bash
cd backend
python -m pytest -q
```

22 testes cobrem senhas e sessões, as regras de correção, a validação das respostas do modelo, uma conversa completa com metas e resumo, a queda para o modo de treino, isolamento entre usuários, limite diário, revisão espaçada, progresso e o teste de nível.

## Rodar no computador

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # coloque sua GEMINI_API_KEY (sem ela, roda no modo de treino)
python -m prosa           # abra http://localhost:8002
```

Sem `DATABASE_URL`, os dados ficam em `backend/data/prosa.db`.

## Publicar (Render + Neon)

1. Crie um banco Postgres grátis no [Neon](https://neon.tech) e copie a connection string.
2. No Render: **New → Blueprint**, escolha este repositório e preencha `GEMINI_API_KEY` e `DATABASE_URL`.

## Créditos

Código e design: Samara Paloma. Fontes Bricolage Grotesque, Atkinson Hyperlegible e Caveat, sob a SIL Open Font License (licenças em `frontend/assets/fonts/`).
