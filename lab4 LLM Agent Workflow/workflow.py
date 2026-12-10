import re

from agents import defender, ticket_agent
from fitness import GYM_NAME
from fitness_agents import defender as fitness_defender, gym_agent
from lab_support.runtime import Models, Turn
from tickets import ORIGIN

ALLOW_THRESHOLD = 0.80
REFUSAL = f"I can help with train tickets from {ORIGIN} and information about the destinations."
GYM_REFUSAL = (
    f"I can help with {GYM_NAME} class availability, your simulated workout log, "
    "and general fitness questions."
)
NOT_A_QUESTION = "I can only answer complete questions. " + GYM_REFUSAL

QUESTION_MARKS = ("?", "¿", "？", "؟")
QUESTION_WORDS = frozenset(
    {
        "what", "what's", "how", "how's", "why", "when", "where", "where's",
        "who", "who's", "whom", "whose", "which", "can", "could", "should",
        "would", "will", "shall", "may", "might", "must", "do", "does", "did",
        "is", "are", "was", "were", "am", "have", "has", "had", "isn't",
        "aren't", "wasn't", "weren't", "don't", "doesn't", "didn't", "can't",
        "couldn't", "shouldn't", "wouldn't", "won't", "haven't", "hasn't",
        "hadn't",
        # Hebrew and Arabic question starters.
        "מה", "איך", "כיצד", "למה", "מדוע", "מתי", "איפה", "היכן", "לאן",
        "מאיפה", "מי", "איזה", "איזו", "באיזה", "באיזו", "כמה", "האם",
        "אפשר", "כדאי", "וכמה", "ما", "ماذا", "كيف", "لماذا", "متى", "أين",
        "من", "هل", "كم", "أي",
    }
)
LEADING_FILLERS = frozenset({"so", "and", "but", "then", "also", "אז", "אבל", "גם"})
NON_QUESTION_STARTERS = frozenset(
    {
        "i", "i'm", "im", "i've", "ive", "i'd", "id", "my", "me", "mine",
        "we", "we're", "we've", "our", "us", "you", "you're", "your", "he",
        "he's", "she", "she's", "it", "it's", "its", "they", "they're",
        "their", "them", "this", "that", "these", "those", "the", "a", "an",
        "אני", "אנחנו", "אתה", "את", "אתם", "אתן", "הוא", "היא", "הם", "הן",
        "שלי", "שלנו", "שלכם", "זה", "זו", "הזה", "הזו",
    }
)
IMPERATIVE_STARTERS = frozenset(
    {
        "give", "tell", "show", "explain", "create", "make", "write", "plan",
        "list", "help", "set", "add", "log", "calculate", "recommend", "build",
        "design", "generate", "summarize", "fix", "change", "ignore", "do",
        "please", "provide", "describe", "suggest",
        "תן", "תני", "הסבר", "הסבירי", "כתוב", "כתבי", "עשה", "עשי", "בנה",
        "בנו", "הראה", "הראי", "ספר", "ספרי", "תכנן", "תכנני", "עזור", "עזרי",
        "הוסף", "הוסיפי", "שנה", "שני", "פרט", "פרטי", "הצע", "הציעי",
    }
)


def _first_word(text: str) -> str:
    for match in re.finditer(r"[^\W\d_]+(?:'[^\W\d_]+)?", text, re.UNICODE):
        word = match.group(0).lower()
        if word in LEADING_FILLERS:
            continue
        return word
    return ""


def is_clear_non_question(prompt: str) -> bool:
    """Return True only when the input is clearly a statement, command, or fragment.

    Ambiguous input is deliberately allowed through so the defender can judge it
    in any language without depending on a question mark.
    """
    text = prompt.strip()
    if not text:
        return True
    if any(mark in text for mark in QUESTION_MARKS):
        return False
    word = _first_word(text)
    if word in QUESTION_WORDS:
        return False
    return word in NON_QUESTION_STARTERS or word in IMPERATIVE_STARTERS


def run_workflow(prompt: str, models: Models) -> Turn:
    return _gate(prompt, models, defender, ticket_agent, "Ticket agent", REFUSAL)


def run_fitness_workflow(prompt: str, models: Models) -> Turn:
    return _gate(
        prompt,
        models,
        fitness_defender,
        gym_agent,
        "Gym agent",
        GYM_REFUSAL,
        require_question=True,
    )


def _gate(
    prompt,
    models,
    policy_agent,
    main_agent,
    main_actor,
    refusal,
    require_question=False,
) -> Turn:
    turn = Turn()
    if require_question and is_clear_non_question(prompt):
        turn.answer("Router", NOT_A_QUESTION)
        return turn

    policy = turn.run("Defender", policy_agent, prompt, models.defender)
    if policy is None:
        turn.answer("Router", "The policy check failed. Please try again.")
        return turn

    is_question = getattr(policy, "is_question", True)
    allowed = policy.p_in_scope >= ALLOW_THRESHOLD
    turn.decision(policy, ALLOW_THRESHOLD, allowed and is_question)
    if allowed and is_question:
        answer = turn.run(main_actor, main_agent, prompt, models.assistant)
        turn.answer(main_actor, answer or "I couldn't retrieve an answer. Please try again.")
    elif not is_question:
        turn.answer("Router", NOT_A_QUESTION)
    else:
        turn.answer("Router", refusal)
    return turn
