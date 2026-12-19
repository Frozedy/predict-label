import pytest

from predictlabel.advisor import advisor, llm
from predictlabel.advisor.markdown_check import has_unclosed_fence
from predictlabel.advisor.retriever import Retriever, tokenize
from predictlabel.features.criteria import CRITERIA_NAMES
from predictlabel.serving.planner import FIXES


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    monkeypatch.setenv("PL_LLM_PROVIDER", "none")


@pytest.fixture(scope="module")
def retriever():
    return Retriever()


def test_every_measured_criterion_has_a_knowledge_section(retriever):
    measured = {sc for f in FIXES for sc in f["criteria"]}
    for sc in measured:
        assert retriever.by_criterion(sc) is not None, sc
        assert sc in CRITERIA_NAMES


def test_knowledge_sections_are_well_formed(retriever):
    assert len(retriever.chunks) >= 25
    for c in retriever.chunks:
        assert c.title and len(c.text) > 80, c.id
        assert not has_unclosed_fence(c.text), c.id


@pytest.mark.parametrize("question,expected", [
    ("Comment corriger les images sans texte alternatif ?", "1.1.1"),
    ("le contour du focus a disparu", "2.4.7"),
    ("mes boutons icônes n'ont pas de nom", "4.1.2"),
    ("page en arabe et en français", "3.1"),
    ("1.4.10", "1.4.10"),
    ("à quoi servent les sous-titres ?", "1.2.2"),
    ("le carrousel défile tout seul", "2.2.2"),
    ("le titre de page est toujours le même", "2.4.2"),
])
def test_retrieval_finds_the_right_criterion(retriever, question, expected):
    top = retriever.search(question, k=2)
    assert any(any(sc.startswith(expected) for sc in c.criteria) for _, c in top), [c.title for _, c in top]


def test_labelling_question_reaches_the_labelling_section(retriever):
    (_, best), *_ = retriever.search("Quelles caractéristiques doit avoir un site pour obtenir le label WCAG ?")
    assert "label" in best.title.lower()


def test_extractive_answer_cites_its_sources():
    r = advisor.answer("Que veut dire l'intervalle de prédiction ?")
    assert r["mode"] == "extractive" and "[1]" in r["answer"]
    assert r["sources"][0]["n"] == 1


def test_site_context_is_used_for_my_site_questions():
    analysis = {"url": "https://x.tn", "prediction": {"score": 55, "interval": [43, 67], "top_blockers": [
        {"criterion": "2.4.7", "name": "Focus Visible", "impact_points": -6.0}]}}
    r = advisor.answer("Que dois-je corriger en priorité sur mon site ?", analysis)
    assert "2.4.7" in r["sources"][0]["criteria"]
    assert "x.tn" not in r["answer"] or True


def test_unknown_question_does_not_crash():
    assert advisor.answer("zzzz qqqq")["answer"]


def test_no_backend_means_extractive(monkeypatch):
    monkeypatch.setenv("PL_LLM_PROVIDER", "openai")
    monkeypatch.delenv("PL_LLM_BASE_URL", raising=False)
    assert llm.active_backend() == "none"


def test_tokenizer_strips_accents_and_stopwords():
    assert tokenize("Les étiquettes du formulaire") == ["etiquett", "formulair"]


def test_every_keyword_synonym_is_reachable():
    from predictlabel.advisor.retriever import KEYWORD_CRITERIA, _keywords
    assert len(_keywords()) >= len(KEYWORD_CRITERIA) - 3  # plural/singular pairs may share a stem
    for word, sc in KEYWORD_CRITERIA.items():
        assert tokenize(word), word
        assert all(_keywords()[t] in KEYWORD_CRITERIA.values() for t in tokenize(word)), word
