# Prosa

Uma plataforma para praticar inglês conversando por voz com uma tutora de IA. Você escolhe uma situação real (entrevista de emprego, aeroporto, restaurante, reunião de trabalho), fala no microfone e a tutora responde em voz alta, no papel da outra pessoa. Cada frase sua volta corrigida no estilo caneta vermelha de professora, com a explicação em português.

**Usar:** https://prosa-69ee.onrender.com

![Prosa](frontend/assets/og.png)

## O que tem

- **Conversa por voz:** a tutora fala com voz neural, diferente em cada cenário. No Chrome e no Edge, a sua fala é reconhecida pelo navegador; no Firefox e nos outros, é gravada e transcrita pelo Gemini, sem corrigir os erros. Também dá para digitar.
- **8 cenários com metas:** cada um tem três metas (por exemplo, "contar sobre um projeto que você fez") que vão sendo marcadas conforme você conversa.
- **Correção de cada frase:** o que estava errado aparece riscado, a frase corrigida em vermelho e o porquê em português. Quando a frase está certa mas soa estranha, aparece um jeito mais natural.
- **Teste de nível (A1 a C1):** 20 questões. A tutora ajusta vocabulário, tamanho das respostas e velocidade da voz ao seu nível.
- **Revisão espaçada:** as frases que você errou e as palavras novas voltam em 1, 3, 7 e 16 dias (caixas de Leitner).
- **Progresso:** dias seguidos, frases sem erro por conversa e os erros mais comuns, com dicas.
- **Conta própria:** cadastro e login, com o progresso salvo no banco.

## Como funciona

```
fala ──► reconhecimento (navegador ou Gemini) ──► texto
                                                 │
                                                 ▼
                         FastAPI ──► Gemini (JSON estruturado)
                                       resposta no papel · tradução
                                       correção com tipo do erro e explicação
                                       palavras novas · sugestões · metas cumpridas
                                                 │
            banco ◄── frase, correção, erros e vocabulário para revisão
                                                 │
resposta ◄── voz neural Kokoro, frase a frase ◄──┘
```

| Parte | Arquivo |
| --- | --- |
| Contas: senha com scrypt, sessão com token aleatório guardado só como hash, cookie HttpOnly | `backend/prosa/auth.py` |
| Banco: SQLite no computador, Postgres (Neon) em produção, mesmo código | `backend/prosa/db.py` |
| Tutora com Gemini e modo de treino com regras (sem chave ou sem cota) | `backend/prosa/tutor.py` |
| Voz neural da tutora: pedido, cache e despertar da função | `backend/prosa/voice.py` |
| Cenários, metas e frases úteis | `backend/prosa/scenarios.py` |
| Teste de nível | `backend/prosa/placement.py` |
| Conversas, revisão espaçada, progresso e limites de uso | `backend/prosa/service.py` |
| API | `backend/prosa/api.py` |
| Interface, voz e telas | `frontend/` |

Algumas decisões:

- **A IA nunca derruba a conversa.** Se o Gemini falhar (cota, rede, resposta fora do formato), aquele turno é respondido pelo modo de treino, que segue o roteiro do cenário e corrige os erros mais comuns de brasileiros com regras ("I have 22 years", "depends of", "she go").
- **A resposta do modelo é validada.** Tipos de erro, tamanhos e metas são normalizados antes de ir para o banco e para a tela.
- **A voz neural vem de outro projeto.** O Kokoro não cabe na memória do plano gratuito, então o servidor pede o áudio à função do [PointRead](https://github.com/samarapalomalr/pointread) na Vercel. A primeira frase toca enquanto a segunda é preparada, e as falas fixas dos cenários já estão gravadas em `frontend/assets/voz/`. Se a função falhar, entra a voz do navegador. `VOZ_URL` troca o endereço ou, vazia, desliga.
- **Limites de uso** por pessoa (mensagens por dia) e por IP (tentativas de login), para proteger a cota gratuita.

## Testes

```bash
cd backend
python -m pytest -q
```

26 testes cobrem senhas e sessões, as regras de correção, a validação das respostas do modelo, uma conversa completa com metas e resumo, a queda para o modo de treino, isolamento entre usuários, limite diário, revisão espaçada, progresso, o teste de nível, a voz e a transcrição.

## Rodar no computador

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # coloque sua GEMINI_API_KEY (sem ela, roda no modo de treino)
python -m prosa           # abra http://localhost:8002
```

Sem `DATABASE_URL`, os dados ficam em `backend/data/prosa.db`.

## Publicar (Vercel + Neon)

1. Crie um banco Postgres gratuito no [Neon](https://neon.tech) e copie o endereço de conexão.
2. Na Vercel, importe este repositório, escolha **Other** em *Application Preset* e defina `GEMINI_API_KEY` e `DATABASE_URL`. As tabelas são criadas sozinhas.

O site sai direto da CDN e a API roda como função (`api/index.py`). O `Dockerfile` e o `render.yaml` também publicam no Render, mas lá o plano gratuito dorme depois de 15 minutos sem visitas e leva cerca de 1 minuto para acordar.

## Créditos

Código e design: Samara Paloma. Fontes Bricolage Grotesque, Atkinson Hyperlegible e Caveat, sob a SIL Open Font License (licenças em `frontend/assets/fonts/`).
