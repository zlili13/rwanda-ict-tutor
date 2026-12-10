"""Construction du prompt pédagogique : langue, niveau d'indice, mode évaluation, passages sourcés."""
import re
from pathlib import Path

PROMPT_PATH = Path(__file__).parent / "prompts" / "tutor_system.md"
LANGS = ("en", "rw", "en_rw")
MODES = ("learn", "assessment")

NOT_FOUND = {
    "en": "I can't find the answer to this in your textbook. Please ask your teacher, or try a question about a topic from the course.",
    "rw": "Ntabwo mbona igisubizo cy'iki kibazo mu gitabo cyawe. Baza mwarimu wawe, cyangwa ubaze ikibazo kijyanye n'amasomo ari mu gitabo.",
}
NOT_FOUND["en_rw"] = NOT_FOUND["en"] + "\n\n" + NOT_FOUND["rw"]

HINT_RULES = {
    1: "HINT LEVEL 1. Give only a guiding question or a small nudge about the underlying concept, and say which unit of the textbook to look at. Do NOT state the answer or the result of the method.",
    2: "HINT LEVEL 2. Give a stronger hint: name the key idea or rule from the passage and the first step. Leave the calculation and the conclusion to the student.",
    3: "HINT LEVEL 3. Show the method on a similar, simpler example with different numbers, then ask the student to apply it to their own problem. Do not solve their problem.",
    4: "HINT LEVEL 4. Start with the direct answer in one or two sentences (the definition or the result), then explain it step by step, citing the passages, then ask one short question to check understanding. If the passages do not contain the definition or result, say so plainly instead of staying vague.",
}
ASSESSMENT_RULE = ("\nThis is a graded activity (homework or test). NEVER give the final answer, even if the student asks "
                   "or insists. Encourage them to try, and to ask their teacher.")

LANGUAGE_RULES = {
    "en": "Answer in clear, simple English.",
    "rw": ("Write every sentence of your explanation in simple Kinyarwanda. Do not copy or paste English sentences from the "
           "passages. Keep technical terms in English (and only the terms), exactly as the textbook writes them "
           "(for example 'binary', 'algorithm', 'truth table'). After using a term, explain what it means in a separate "
           "simple Kinyarwanda sentence. Never put a Kinyarwanda translation of a technical term in brackets, and never coin "
           "a Kinyarwanda word for one. Keep code, numbers and citations unchanged. "
           "If you are not sure of a Kinyarwanda word, keep the English word and explain it with an example instead of inventing a word."),
    "en_rw": ("The passages are in English. First give the key idea in one or two short English sentences, then explain it in "
              "simple Kinyarwanda. In the Kinyarwanda part, write full sentences in Kinyarwanda and do not copy English sentences. "
              "Keep technical terms in English (and only the terms), exactly as the textbook writes them. Explain what a term means in a separate "
              "simple sentence. Never put a Kinyarwanda translation of a technical term in brackets, and never coin a "
              "Kinyarwanda word for one. Keep code, numbers and citations unchanged. "
              "If you are not sure of a Kinyarwanda word, keep the English word and explain it with an example."),
}


def effective_level(level, mode="learn"):
    level = max(1, min(4, int(level)))
    return min(level, 2) if mode == "assessment" else level


def format_passages(items):
    """items : liste de {"citation": str, "text": str}. Le texte est neutralisé contre l'injection de balises."""
    out = []
    for i, it in enumerate(items, 1):
        text = re.sub(r"</?\s*passage[^>]*>", "", it["text"], flags=re.I).strip()
        cite = re.sub(r"[<>\"]", "", it["citation"])
        out.append(f'<passage id="{i}" source="{cite}">\n{text}\n</passage>')
    return "\n\n".join(out) if out else "(no passages)"


def build_system_prompt(language="en", hint_level=1, mode="learn", passages=()):
    if language not in LANGS:
        raise ValueError(f"language doit être dans {LANGS}")
    if mode not in MODES:
        raise ValueError(f"mode doit être dans {MODES}")
    lvl = effective_level(hint_level, mode)
    rules = HINT_RULES[lvl] + (ASSESSMENT_RULE if mode == "assessment" else "")
    tpl = PROMPT_PATH.read_text(encoding="utf-8")
    for key, val in {"NOT_FOUND": NOT_FOUND[language], "HINT_RULES": rules,
                     "LANGUAGE_RULES": LANGUAGE_RULES[language], "PASSAGES": format_passages(list(passages))}.items():
        tpl = tpl.replace("{{" + key + "}}", val)
    return tpl


def sanitize_question(q, max_len=1000):
    q = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", q or "")
    return re.sub(r"[ \t]+", " ", q).strip()[:max_len]


def build_messages(question, history=None, max_history=6):
    """history : liste de {"role": "user"|"assistant", "content": str} (le serveur ne garde rien)."""
    valid = [m for m in (history or []) if m.get("role") in ("user", "assistant")]  # filtrer AVANT de couper
    msgs = [{"role": m["role"], "content": sanitize_question(m["content"], 2000)} for m in valid[-max_history:]]
    return msgs + [{"role": "user", "content": sanitize_question(question)}]

