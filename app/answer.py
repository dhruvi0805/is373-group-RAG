"""Grounded chat answers: retrieve source passages, then ask Groq (#22).

Retrieval runs over the imported source sections (the course material itself),
not over entries, so a student gets an answer even before many entries are
reviewed. The model sees only the top passages and must cite them by number.
If no passage clears the floor, there is no model call at all: the chat says
"No matching entry in the course reference" (E5), so it can't make one up.

The answer is labeled as AI-written and not reviewed. Reviewed entries still
show under it with who checked them (plan, approach B).
"""

import os
import re

from markupsafe import Markup, escape

from app import search

TOP = 3
SECTION_FLOOR = 0.30  # same floor as entry search (#8)
NOT_COVERED = "NOT_COVERED"

PROMPT = f"""You answer IS373 students' questions using ONLY the numbered course
passages you are given. Rules:
- Use only facts, commands and flags that appear in the passages. Never add any.
- Cite the passage after each sentence that uses it, like [1] or [2].
- If the passages don't answer the question, reply with exactly {NOT_COVERED}.
- Plain words, at most 120 words. Put commands in `backticks` or a ``` block."""


def section_text(section):
    return f"{section['heading']}. {section['body']}"


def retrieve(sections, query, mode, index):
    """Top passages for a question: vector by default, keyword in 'words' mode."""
    if mode == "words":
        wanted = set(search.words(query))
        scored = []
        for s in sections:
            head, body = set(search.words(s["heading"])), set(search.words(s["body"]))
            score = 2 * len(wanted & head) + len(wanted & body)
            if score:
                scored.append((score, s))
    else:
        if not search.words(query):
            return []
        q = index.vector(query)
        scored = []
        for s in sections:
            score = sum(a * b for a, b in zip(q, index.vector(section_text(s))))
            if score >= SECTION_FLOOR:
                scored.append((score, s))
    scored.sort(key=lambda pair: -pair[0])
    return [s for _, s in scored[:TOP]]


def build_messages(query, passages):
    numbered = "\n\n".join(
        f"[{n}] {p['source_id']}, {p['heading']}\n{p['body']}"
        for n, p in enumerate(passages, 1)
    )
    return [
        {"role": "system", "content": PROMPT},
        {"role": "user", "content": f"Passages:\n\n{numbered}\n\nQuestion: {query}"},
    ]


def groq_answer(messages):
    import httpx

    response = httpx.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"},
        json={
            "model": os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b"),
            "temperature": 0.1,
            "messages": messages,
        },
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]


def default_answerer():
    """Groq when a key is set; otherwise None and the chat shows entries only."""
    return groq_answer if os.environ.get("GROQ_API_KEY") else None


def render(text, count):
    """Escape the model's text, then allow code and [n] citations to known passages."""
    blocks = re.split(r"```[a-z]*\n?", text.strip())
    parts = []
    for i, block in enumerate(blocks):
        safe = str(escape(block.strip()))
        if not safe:
            continue
        if i % 2:  # inside a ``` block
            parts.append(f"<pre><code>{safe}</code></pre>")
            continue
        safe = re.sub(r"`([^`]+)`", r"<code>\1</code>", safe)
        safe = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", safe)
        for para in re.split(r"\n\s*\n", safe):
            parts.append(f"<p>{para.strip()}</p>")
    html = "".join(parts)

    def cite(match):
        n = int(match.group(1))
        if 1 <= n <= count:
            return (
                f'<button type="button" class="cite-n" data-cite="{n}"'
                f' aria-label="Show source {n}">{n}</button>'
            )
        return ""  # a number with no passage behind it is dropped, not shown

    return Markup(re.sub(r"\[(\d+)\]", cite, html))


def cited(text):
    return sorted({int(n) for n in re.findall(r"\[(\d+)\]", text)})


def answer(query, passages, answerer):
    """Return {"html", "error", "covered"} for one question."""
    if not passages:
        return {"html": None, "error": None, "covered": False}
    try:
        text = answerer(build_messages(query, passages))
    except Exception:  # network, quota or a bad reply: say so, keep the sources
        return {
            "html": None,
            "error": "Couldn't write an answer right now. The sources are below.",
            "covered": True,
        }
    if NOT_COVERED in text or not cited(text):
        # The model found nothing to cite in the passages: treat as not covered.
        return {"html": None, "error": None, "covered": False}
    return {"html": render(text, len(passages)), "error": None, "covered": True}
