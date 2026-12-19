"""Advisor: question answering and site-specific advice grounded in the knowledge base."""
import json
import re
from functools import lru_cache
from pathlib import Path

from predictlabel.advisor import llm
from predictlabel.advisor.retriever import Retriever
from predictlabel.features.criteria import CRITERIA_NAMES

SUGGESTIONS = [
    "Quelles caractéristiques doit avoir un site pour obtenir le label WCAG ?",
    "Comment corriger les images sans texte alternatif ?",
    "Quels sont les problèmes les plus courants sur les portails publics tunisiens ?",
    "Comment gérer une page en arabe et en français ?",
    "Comment rendre un formulaire de démarche en ligne accessible ?",
    "Que veut dire l'intervalle de prédiction ?",
    "Que ne vérifie pas l'outil automatique ?",
    "Comment rendre une application Angular accessible ?",
]


@lru_cache(maxsize=1)
def retriever():
    return Retriever()


@lru_cache(maxsize=1)
def criteria_guide():
    """The 50 WCAG 2.1 A/AA criteria in plain French, flagged when Predict-Label measures them."""
    from predictlabel.features.criteria import load_map
    from predictlabel.serving.planner import FIXES
    measured = {sc for targets in load_map().values() for sc in targets if not sc.startswith("axe:")}
    measured |= {sc for f in FIXES for sc in f["criteria"]}
    guide = json.loads((Path(__file__).parent / "criteria_guide.json").read_text(encoding="utf-8"))
    for g in guide:
        g["measured"] = g["id"] in measured
        g["has_details"] = retriever().by_criterion(g["id"]) is not None
    return guide


def _source(i, score, chunk):
    return {"n": i, "id": chunk.id, "title": chunk.title, "document": chunk.document,
            "criteria": sorted(chunk.criteria), "score": score, "text": chunk.text}


def _site_context(analysis):
    if not analysis:
        return "", []
    p = analysis.get("prediction") or {}
    blockers = p.get("top_blockers") or []
    crits = [b["criterion"] for b in blockers]
    lines = [f"Site analysé : {analysis.get('url', '?')}",
             f"Score prédit : {p.get('score')}/100, intervalle {p.get('interval')}",
             "Critères bloquants : " + ", ".join(f"{b['criterion']} {b['name']} ({b['impact_points']} pts)" for b in blockers)]
    return "\n".join(lines), crits


def _extractive(question, sources, site_text):
    """Answer built from the best sections when no language model is configured."""
    if not sources:
        return ("Je n'ai pas trouvé de réponse dans la base de connaissances. Essayez de reformuler, "
                "ou citez un critère WCAG (par exemple 1.1.1 ou 2.4.7).")
    best = sources[0]
    parts = []
    if site_text:
        parts.append("**Pour le site analysé** — " + site_text.splitlines()[-1].replace("Critères bloquants : ", "critères bloquants : ") + "\n")
    parts.append(f"### {best['title']} [1]\n\n{best['text']}")
    others = [s for s in sources[1:] if s["score"] >= 0.6 * best["score"]][:2]
    if others:
        parts.append("**Voir aussi :** " + " · ".join(f"{s['title']} [{s['n']}]" for s in others))
    return "\n\n".join(parts)


def answer(question, analysis=None, k=4):
    question = (question or "").strip()
    site_text, site_criteria = _site_context(analysis)
    hits = retriever().search(question, k=k, criteria=site_criteria if re.search(r"\b(mon|ce|notre) site\b|\bcorrig|\bprior", question.lower()) else None)
    if hits:  # keep only sources reasonably close to the best one
        hits = [h for h in hits if h[0] >= 0.4 * hits[0][0]]
    sources = [_source(i + 1, s, c) for i, (s, c) in enumerate(hits)]
    mode = "extractive"
    text = None
    if sources and llm.active_backend() != "none":
        context = "\n\n".join(f"[{s['n']}] {s['title']}\n{s['text']}" for s in sources)
        prompt = (f"Sources :\n{context}\n\n" + (f"Contexte de l'analyse :\n{site_text}\n\n" if site_text else "")
                  + f"Question : {question}")
        text = llm.generate(prompt)
        if text:
            mode = f"llm:{llm.active_backend()}"
    if not text:
        text = _extractive(question, sources, site_text)
    return {"question": question, "answer": text, "mode": mode,
            "sources": [{k: v for k, v in s.items() if k != "text"} for s in sources]}


def _section(text, name):
    m = re.search(rf"{name}\s*:\s*\n?(.*?)(?=\n[A-ZÉ][\w' -]+ ?:|\Z)", text, flags=re.S)
    return m.group(1).strip() if m else ""


def criterion_advice(sc):
    """Structured advice for one WCAG criterion, used next to each blocker in the UI and report."""
    chunk = retriever().by_criterion(sc)
    if not chunk:
        return {"criterion": sc, "name": CRITERIA_NAMES.get(sc, ""), "available": False}
    text = chunk.text
    return {
        "criterion": sc,
        "name": CRITERIA_NAMES.get(sc, ""),
        "title": chunk.title,
        "available": True,
        "requirement": _section(text, "Exigence"),
        "common_problems": _section(text, "Problèmes fréquents[^:]*"),
        "how_to_test": _section(text, "Comment tester"),
        "fix": _section(text, "Correction"),
        "effort": _section(text, "Effort typique"),
        "markdown": text,
    }


def _history_messages(history, limit=6):
    msgs = []
    for m in (history or [])[-limit:]:
        role = "assistant" if m.get("role") == "assistant" else "user"
        content = str(m.get("content", ""))[:3000]
        if content:
            msgs.append({"role": role, "content": content})
    return msgs


def chat_stream(question, history=None, analysis=None, k=4):
    """Interactive answer: yields events {"type": "meta"|"token"|"done"|"error", ...} for streaming."""
    question = (question or "").strip()
    site_text, site_criteria = _site_context(analysis)
    # follow-up questions ("et pour les boutons ?") are searched with the previous question for context
    previous = next((m["content"] for m in reversed(history or []) if m.get("role") == "user"), "")
    use_site = bool(site_criteria) and bool(re.search(r"\b(mon|ce|notre) site\b|\bcorrig|\bprior|\blabel", question.lower()))
    hits = retriever().search(question, k=k, criteria=site_criteria if use_site else None)
    if previous and (not hits or hits[0][0] < 5):
        # vague follow-up ("et ensuite ?"): search with the previous question for context
        hits = retriever().search(f"{previous} {question}", k=k, criteria=site_criteria if use_site else None)
    if hits:
        hits = [h for h in hits if h[0] >= 0.4 * hits[0][0]]
    sources = [_source(i + 1, s, c) for i, (s, c) in enumerate(hits)]
    backend = llm.active_backend()
    mode = f"llm:{backend}" if backend != "none" else "extractive"
    yield {"type": "meta", "mode": mode, "model": llm.model_name(),
           "sources": [{k: v for k, v in s.items() if k != "text"} for s in sources]}
    if backend != "none":
        context = "\n\n".join(f"[{s['n']}] {s['title']}\n{s['text']}" for s in sources) or "(aucune source trouvée)"
        prompt = (f"Sources :\n{context}\n\n" + (f"Contexte de l'analyse du site :\n{site_text}\n\n" if site_text else "")
                  + f"Question : {question}")
        produced = False
        try:
            for piece in llm.stream_chat(_history_messages(history) + [{"role": "user", "content": prompt}]):
                produced = True
                yield {"type": "token", "text": piece}
        except Exception as e:  # model stopped or unreachable: fall back to the knowledge base
            if produced:
                yield {"type": "token", "text": "\n\n_(réponse interrompue)_"}
                yield {"type": "done"}
                return
            yield {"type": "error", "message": f"Le modèle local ne répond pas ({type(e).__name__}) : réponse tirée de la base de connaissances."}
        else:
            if produced:
                yield {"type": "done"}
                return
    yield {"type": "token", "text": _extractive(question, sources, site_text)}
    yield {"type": "done"}


def status():
    return {"backend": llm.active_backend(), "model": llm.model_name(), "provider_setting": llm.provider(),
            "chunks": len(retriever().chunks), "suggestions": SUGGESTIONS}
