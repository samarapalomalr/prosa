"""Teste de nível: 20 questões de múltipla escolha, 4 por nível (A1 a C1)."""

QUESTIONS = [
    # A1
    {"level": "A1", "q": "She ___ a student.", "options": ["is", "are", "am", "be"], "answer": 0},
    {"level": "A1", "q": "I ___ coffee every morning.", "options": ["drinks", "drink", "drinking", "am drink"], "answer": 1},
    {"level": "A1", "q": "___ you like pizza?", "options": ["Are", "Does", "Do", "Is"], "answer": 2},
    {"level": "A1", "q": "There are two ___ on the table.", "options": ["book", "books", "a book", "bookes"], "answer": 1},
    # A2
    {"level": "A2", "q": "Yesterday we ___ to the cinema.", "options": ["go", "goes", "went", "gone"], "answer": 2},
    {"level": "A2", "q": "This phone is ___ than my old one.", "options": ["more cheap", "cheaper", "cheapest", "the cheaper"], "answer": 1},
    {"level": "A2", "q": "I'm ___ to visit my parents next weekend.", "options": ["go", "going", "went", "goes"], "answer": 1},
    {"level": "A2", "q": "She doesn't have ___ money.", "options": ["many", "much", "a lot", "few"], "answer": 1},
    # B1
    {"level": "B1", "q": "I've lived in Ouro Preto ___ 2022.", "options": ["for", "since", "during", "from"], "answer": 1},
    {"level": "B1", "q": "If it rains tomorrow, we ___ at home.", "options": ["stay", "would stay", "will stay", "stayed"], "answer": 2},
    {"level": "B1", "q": "The app ___ by three students.", "options": ["developed", "was developed", "has develop", "is developing"], "answer": 1},
    {"level": "B1", "q": "I'm not used to ___ up so early.", "options": ["wake", "waking", "woke", "be waking"], "answer": 1},
    # B2
    {"level": "B2", "q": "If I ___ more time, I would learn Japanese.", "options": ["have", "had", "would have", "will have"], "answer": 1},
    {"level": "B2", "q": "By the time we arrived, the movie ___.", "options": ["already started", "has already started", "had already started", "was already start"], "answer": 2},
    {"level": "B2", "q": "She suggested ___ the meeting to Friday.", "options": ["to move", "moving", "move", "that move"], "answer": 1},
    {"level": "B2", "q": "I wish I ___ that email yesterday.", "options": ["didn't send", "hadn't sent", "wouldn't send", "haven't sent"], "answer": 1},
    # C1
    {"level": "C1", "q": "Not only ___ the deadline, but she also improved the design.", "options": ["she met", "did she meet", "she did meet", "met she"], "answer": 1},
    {"level": "C1", "q": "___ the bad weather, the conference went ahead.", "options": ["Despite of", "Although", "Notwithstanding", "Even"], "answer": 2},
    {"level": "C1", "q": "Hardly ___ the room when the lights went out.", "options": ["I had entered", "had I entered", "I entered", "did I entered"], "answer": 1},
    {"level": "C1", "q": "The results were inconclusive, ___ further research.", "options": ["hence the need for", "so needing", "therefore need", "thus needs of"], "answer": 0},
]

LEVELS = ["A1", "A2", "B1", "B2", "C1"]


def public_questions() -> list[dict]:
    return [{"i": i, "level": q["level"], "q": q["q"], "options": q["options"]} for i, q in enumerate(QUESTIONS)]


def score(answers: dict) -> dict:
    """answers: {índice da questão: índice da opção}. O nível é o mais alto em que a pessoa
    acerta pelo menos 3 de 4 questões, sem pular nenhum nível abaixo dele."""
    def chosen(i):
        v = answers.get(i, answers.get(str(i)))
        try:
            return int(v)
        except (TypeError, ValueError):
            return None

    per = {lv: 0 for lv in LEVELS}
    total = 0
    review = []
    for i, q in enumerate(QUESTIONS):
        if chosen(i) == q["answer"]:
            per[q["level"]] += 1
            total += 1
        else:
            review.append({"q": q["q"], "right": q["options"][q["answer"]], "level": q["level"]})
    level = "A1"
    for lv in LEVELS:
        if per[lv] >= 3:
            level = lv
        else:
            break
    return {"level": level, "score": total, "per_level": per, "review": review}
