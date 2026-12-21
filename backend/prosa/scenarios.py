"""Cenários de conversa. Cada um tem um papel para a tutora, três metas e frases úteis."""

SCENARIOS = [
    {
        "id": "entrevista",
        "emoji": "💼",
        "title": "Entrevista de emprego",
        "place": "Uma entrevista por vídeo para uma vaga de estágio em tecnologia.",
        "role": "You are Megan, a friendly tech recruiter interviewing the learner for an internship.",
        "goals": ["Apresentar-se e falar do curso", "Contar sobre um projeto que você fez", "Fazer uma pergunta sobre a vaga"],
        "goal_hints": [["study", "student", "university", "degree", "computer science", "my name"], ["project", "built", "developed", "created", "app", "worked on"], ["?"]],
        "opener": {
            "A": "Hi! I'm Megan. Thank you for coming. Can you tell me your name and what you study?",
            "B": "Hi, I'm Megan, thanks for joining the call! To start, could you tell me a little about yourself and your studies?",
            "C": "Hi there, I'm Megan from the talent team. Great to meet you. Why don't you start by walking me through your background?",
        },
        "script": [
            "Nice to meet you! What is a project you are proud of?",
            "That sounds interesting. What was the hardest part of that project?",
            "Great. Do you have any questions about the internship?",
            "Good question. The team works in a hybrid model, and you would have a mentor from day one. Anything else?",
        ],
        "phrases": [["I'm in my last year of Computer Science.", "Estou no último ano de Ciência da Computação."],
                    ["I built an app that…", "Eu desenvolvi um app que…"],
                    ["What does a typical day look like?", "Como é um dia típico?"]],
    },
    {
        "id": "aeroporto",
        "emoji": "✈️",
        "title": "Check-in no aeroporto",
        "place": "No balcão da companhia aérea, antes de um voo internacional.",
        "role": "You are Daniel, an airline check-in agent at an international airport.",
        "goals": ["Dizer para onde você vai", "Resolver a bagagem", "Escolher o assento"],
        "goal_hints": [["flying to", "going to", "destination", "flight to", "travel to"], ["bag", "luggage", "suitcase", "check in"], ["seat", "window", "aisle"]],
        "opener": {
            "A": "Good morning! Where are you flying today?",
            "B": "Good morning! Can I see your passport, please? Where are you flying to today?",
            "C": "Morning! Passport, please. And what's your final destination today?",
        },
        "script": [
            "Thank you. Do you have any bags to check?",
            "Okay, please put your bag on the scale. Would you like a window or an aisle seat?",
            "All set. Your gate is B12 and boarding starts at 9:40. Anything else I can help with?",
            "You're welcome. Have a great flight!",
        ],
        "phrases": [["I'd like a window seat, please.", "Eu gostaria de um assento na janela, por favor."],
                    ["I have one bag to check.", "Tenho uma mala para despachar."],
                    ["What time does boarding start?", "Que horas começa o embarque?"]],
    },
    {
        "id": "restaurante",
        "emoji": "🍝",
        "title": "No restaurante",
        "place": "Um restaurante em Nova York, na hora do jantar.",
        "role": "You are Olivia, a waitress at a busy restaurant in New York.",
        "goals": ["Pedir uma bebida", "Pedir um prato e perguntar sobre ele", "Pedir a conta"],
        "goal_hints": [["drink", "water", "juice", "soda", "coffee", "wine", "beer"], ["i'll have", "i would like", "i'd like", "can i get", "dish", "pasta", "burger", "salad", "steak"], ["check", "bill"]],
        "opener": {
            "A": "Hi! Welcome. What would you like to drink?",
            "B": "Hi there, welcome in! Can I start you off with something to drink?",
            "C": "Evening! Welcome in. Can I get you started with something to drink while you look at the menu?",
        },
        "script": [
            "Sure! And are you ready to order your food?",
            "Good choice. It comes with a side salad. Anything else?",
            "Here you go. Enjoy your meal! Let me know if you need anything.",
            "Of course, I'll bring the check right away.",
        ],
        "phrases": [["Could I have a glass of water?", "Pode me trazer um copo de água?"],
                    ["What do you recommend?", "O que você recomenda?"],
                    ["Can we get the check, please?", "Pode trazer a conta, por favor?"]],
    },
    {
        "id": "reuniao",
        "emoji": "🧑‍💻",
        "title": "Reunião de equipe",
        "place": "A reunião diária (daily) de um time de software remoto.",
        "role": "You are Raj, the team lead running a short daily stand-up meeting with a remote software team.",
        "goals": ["Dizer o que você fez ontem", "Dizer o que vai fazer hoje", "Contar se há algum bloqueio"],
        "goal_hints": [["yesterday", "i finished", "i worked", "i fixed"], ["today", "i will", "i'm going to", "i'll"], ["blocker", "blocked", "stuck", "problem", "need help", "no blockers"]],
        "opener": {
            "A": "Good morning, everyone! Let's start. What did you do yesterday?",
            "B": "Morning, team! Let's keep it short. You first: what did you work on yesterday?",
            "C": "Morning, folks. Let's go around quickly. Do you want to kick us off with yesterday's progress?",
        },
        "script": [
            "Nice work. What are you planning to do today?",
            "Sounds good. Is anything blocking you?",
            "Thanks for the update. Let's sync after the meeting if you need anything.",
            "Perfect. See you all tomorrow!",
        ],
        "phrases": [["Yesterday I fixed a bug in the login page.", "Ontem eu corrigi um bug na página de login."],
                    ["Today I'm going to write the tests.", "Hoje eu vou escrever os testes."],
                    ["I'm blocked by…", "Estou travada por causa de…"]],
    },
    {
        "id": "hotel",
        "emoji": "🏨",
        "title": "Problema no hotel",
        "place": "Na recepção de um hotel em Londres, com um problema no quarto.",
        "role": "You are Thomas, a polite receptionist at a hotel in London.",
        "goals": ["Explicar o problema do quarto", "Pedir uma solução", "Confirmar o horário do café da manhã"],
        "goal_hints": [["room", "air conditioning", "shower", "noise", "noisy", "broken", "doesn't work", "not working", "dirty"], ["change", "fix", "another room", "could you", "can you"], ["breakfast"]],
        "opener": {
            "A": "Hello! How can I help you?",
            "B": "Good evening! How can I help you today?",
            "C": "Good evening. Is everything all right with your stay so far?",
        },
        "script": [
            "Oh, I'm so sorry about that. What would you like us to do?",
            "Of course. I can move you to room 512 right now. Here's your new key.",
            "Breakfast is served from 7 to 10:30 on the first floor. Anything else?",
            "My pleasure. Have a lovely evening!",
        ],
        "phrases": [["The air conditioning isn't working.", "O ar-condicionado não está funcionando."],
                    ["Could I change rooms, please?", "Posso trocar de quarto, por favor?"],
                    ["What time is breakfast?", "Que horas é o café da manhã?"]],
    },
    {
        "id": "farmacia",
        "emoji": "💊",
        "title": "Na farmácia",
        "place": "Uma farmácia nos Estados Unidos, durante uma viagem.",
        "role": "You are Sarah, a pharmacist at a pharmacy in the United States. Give general, safe information and suggest seeing a doctor for anything serious.",
        "goals": ["Descrever o que você está sentindo", "Dizer há quanto tempo", "Perguntar como usar o remédio"],
        "goal_hints": [["headache", "cold", "fever", "sore throat", "cough", "pain", "feel", "hurts"], ["since", "for two", "for three", "days", "yesterday", "hours"], ["how often", "how many", "take it", "how should", "times a day"]],
        "opener": {
            "A": "Hi! How can I help you today?",
            "B": "Hi there! What can I help you with today?",
            "C": "Hi! What brings you in today?",
        },
        "script": [
            "I'm sorry to hear that. How long have you felt like this?",
            "Okay. This one is good for that. Do you have any allergies?",
            "Please read the label carefully. If you don't feel better in two days, see a doctor. Anything else?",
            "Take care and feel better soon!",
        ],
        "phrases": [["I have a sore throat.", "Estou com dor de garganta."],
                    ["I've felt like this since yesterday.", "Estou assim desde ontem."],
                    ["How many times a day should I take it?", "Quantas vezes por dia eu devo tomar?"]],
    },
    {
        "id": "networking",
        "emoji": "🤝",
        "title": "Conversa num evento",
        "place": "O intervalo de uma conferência de tecnologia, perto da mesa de café.",
        "role": "You are Alex, a friendly software engineer chatting during a coffee break at a tech conference.",
        "goals": ["Apresentar-se", "Contar o que você estuda ou faz", "Trocar contato (LinkedIn ou e-mail)"],
        "goal_hints": [["i'm", "my name", "nice to meet"], ["study", "work", "research", "student", "developer"], ["linkedin", "email", "contact", "connect"]],
        "opener": {
            "A": "Hi! I'm Alex. Is this your first time here?",
            "B": "Hey, I'm Alex! Are you enjoying the conference so far?",
            "C": "Hi, I'm Alex. Great talk this morning, wasn't it? What brings you here?",
        },
        "script": [
            "Cool! So what do you do?",
            "That's really interesting. I'd love to hear more about it. Do you have LinkedIn?",
            "Great, I'll add you. Oh, the next talk is starting. It was nice talking to you!",
            "See you around!",
        ],
        "phrases": [["Nice to meet you! I'm Samara.", "Prazer! Eu sou a Samara."],
                    ["I'm working on a project about…", "Estou trabalhando num projeto sobre…"],
                    ["Let's connect on LinkedIn!", "Vamos nos conectar no LinkedIn!"]],
    },
    {
        "id": "loja",
        "emoji": "🛍️",
        "title": "Devolução na loja",
        "place": "Uma loja de eletrônicos. Você quer devolver fones com defeito.",
        "role": "You are Chris, a customer service employee at an electronics store.",
        "goals": ["Explicar o defeito", "Mostrar que tem o recibo", "Escolher troca ou reembolso"],
        "goal_hints": [["doesn't work", "broken", "defect", "not working", "stopped", "problem"], ["receipt"], ["refund", "exchange", "replace", "money back", "new one"]],
        "opener": {
            "A": "Hi! How can I help you?",
            "B": "Hi, welcome! What can I do for you today?",
            "C": "Hi there! How can I help you today?",
        },
        "script": [
            "I'm sorry about that. Do you have the receipt?",
            "Perfect. Would you prefer an exchange or a refund?",
            "No problem, that's done. Is there anything else I can help you with?",
            "Thanks for coming in. Have a nice day!",
        ],
        "phrases": [["These headphones stopped working.", "Estes fones pararam de funcionar."],
                    ["Here's the receipt.", "Aqui está o recibo."],
                    ["I'd like a refund, please.", "Eu gostaria do reembolso, por favor."]],
    },
]

BY_ID = {s["id"]: s for s in SCENARIOS}


def band(level: str | None) -> str:
    """A1/A2 → A, B1/B2 → B, C1/C2 → C."""
    return (level or "B1")[0] if (level or "B")[0] in "ABC" else "B"


def public(s: dict) -> dict:
    return {k: s[k] for k in ("id", "emoji", "title", "place", "goals", "phrases")}
