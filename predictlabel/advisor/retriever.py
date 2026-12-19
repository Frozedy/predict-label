"""Knowledge base loading and BM25 retrieval, with no external service.

Each `## ` section of a markdown file in knowledge/ is one chunk. A `Critères:` line
under the heading tags the chunk with WCAG success criteria, used to boost chunks that
match the criteria of an analysed site.
"""
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

KNOWLEDGE_DIR = Path(__file__).parent / "knowledge"
GUIDE_FILE = Path(__file__).parent / "criteria_guide.json"

STOPWORDS = set("""
a au aux avec ce ces dans de des du elle en et eux il je la le les leur lui ma mais me meme mes moi mon ne nos
notre nous on ou par pas pour qu que qui sa se ses son sur ta te tes toi ton tu un une vos votre vous c d j l m n
s t y est sont etre avoir fait faire comment quoi quel quelle quels quelles est-ce peut peux doit dois site sites
mon ma mes cette cet ces plus tres aussi donc alors comme si ou the of to and is are what how
""".split())
# everyday words -> the criterion they usually mean (stemmed on load, see _KEYWORDS below)
KEYWORD_CRITERIA = {
    "contraste": "1.4.3", "couleur": "1.4.3", "alt": "1.1.1", "alternatif": "1.1.1", "alternative": "1.1.1",
    "image": "1.1.1", "focus": "2.4.7", "contour": "2.4.7", "outline": "2.4.7", "clavier": "2.1.1",
    "keyboard": "2.1.1", "piège": "2.1.2", "titre": "2.4.2", "langue": "3.1.1", "lang": "3.1.1", "arabe": "3.1.2",
    "lien": "2.4.4", "link": "2.4.4", "bouton": "4.1.2", "button": "4.1.2", "iframe": "4.1.2", "aria": "4.1.2",
    "étiquette": "3.3.2", "champ": "3.3.2", "tableau": "1.3.1", "tableaux": "1.3.1", "zoom": "1.4.10",
    "reflow": "1.4.10", "mobile": "1.4.10", "responsive": "1.4.10", "évitement": "2.4.1", "skip": "2.4.1",
    "tabindex": "2.4.3", "dupliqué": "4.1.1", "heading": "2.4.6", "hiérarchie": "2.4.6",
    "vidéo": "1.2.2", "audio": "1.2.1", "podcast": "1.2.1", "transcription": "1.2.1", "audiodescription": "1.2.5",
    "carrousel": "2.2.2", "slider": "2.2.2", "clignote": "2.3.1", "épilepsie": "2.3.1", "session": "2.2.1",
    "erreur": "3.3.1", "autocomplete": "1.3.5", "orientation": "1.3.4", "infobulle": "1.4.13",
    "tooltip": "1.4.13", "espacement": "1.4.12", "daltonien": "1.4.1", "raccourci": "2.1.4",
}
# expressions of several words, checked on the normalised text before tokenising; they replace the
# meaning of their single words (e.g. "sous-titres" is about captions, not page titles)
PHRASE_CRITERIA = {
    "sous-titr": ("1.2.2", {"titr"}), "sous titr": ("1.2.2", {"titr"}), "titre de page": ("2.4.2", set()),
    "lecteur d'ecran": ("4.1.2", set()), "message d'erreur": ("3.3.1", set()), "image de texte": ("1.4.5", {"imag"}),
    "texte en image": ("1.4.5", {"imag"}), "message d'etat": ("4.1.3", set()), "lecture automatique": ("1.4.2", set()),
}
SC_PATTERN = re.compile(r"\b([1-4])\.(\d{1,2})\.(\d{1,2})\b")


def normalise(text):
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def stem(word):
    """Very light French/English stemming: enough to match plural and common suffixes."""
    for suffix in ("ements", "ement", "ations", "ation", "ables", "able", "ites", "ite", "eurs", "eur",
                   "ees", "ee", "es", "s", "e"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    return word


def tokenize(text):
    tokens = re.findall(r"[a-z0-9]+(?:\.[0-9]+)*", normalise(text))
    return [stem(t) for t in tokens if t not in STOPWORDS and len(t) > 1]


def criteria_in(text):
    return {".".join(m.groups()) for m in SC_PATTERN.finditer(text)}


_KEYWORDS = {}


def _keywords():
    if not _KEYWORDS:
        for word, sc in KEYWORD_CRITERIA.items():
            for token in tokenize(word):
                _KEYWORDS[token] = sc
    return _KEYWORDS


@dataclass
class Chunk:
    id: str
    title: str
    document: str
    text: str
    criteria: set = field(default_factory=set)
    tokens: list = field(default_factory=list)


def load_chunks(directory=KNOWLEDGE_DIR):
    chunks = []
    for path in sorted(directory.glob("*.md")):
        content = path.read_text(encoding="utf-8")
        doc_title = content.splitlines()[0].lstrip("# ").strip()
        for i, section in enumerate(re.split(r"^## ", content, flags=re.M)[1:]):
            title, _, body = section.partition("\n")
            tags = set()
            m = re.search(r"^Critères:(.*)$", body, flags=re.M)
            if m:
                tags = criteria_in(m.group(1))
                body = body[: m.start()] + body[m.end():]
            tags |= criteria_in(title)
            body = body.strip()
            chunks.append(Chunk(
                id=f"{path.stem}#{i}", title=title.strip(), document=doc_title, text=body, criteria=tags,
                tokens=tokenize(title + " " + title + " " + body),
            ))
    if GUIDE_FILE.exists() and directory == KNOWLEDGE_DIR:
        import json
        for g in json.loads(GUIDE_FILE.read_text(encoding="utf-8")):
            title = f"{g['id']} {g['title']} (niveau {g['level']})"
            body = (f"Ce que c'est : {g['what']}\nÀ quoi ça sert : {g['why']}\nComment l'assurer : {g['hint']}\n"
                    f"Principe WCAG : {g['principle']}.")
            chunks.append(Chunk(id=f"guide#{g['id']}", title=title, document="Guide des critères WCAG 2.1",
                                text=body, criteria={g["id"]}, tokens=tokenize(title + " " + title + " " + body)))
    return chunks


class BM25:
    def __init__(self, chunks, k1=1.4, b=0.75):
        self.chunks, self.k1, self.b = chunks, k1, b
        self.tf = [Counter(c.tokens) for c in chunks]
        self.len = [len(c.tokens) for c in chunks]
        self.avg = sum(self.len) / max(len(self.len), 1)
        df = Counter(t for tf in self.tf for t in tf)
        n = len(chunks)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def scores(self, query_tokens):
        out = []
        for tf, length in zip(self.tf, self.len):
            s = 0.0
            for t in query_tokens:
                if t in tf:
                    f = tf[t]
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * length / self.avg))
            out.append(s)
        return out


class Retriever:
    def __init__(self, directory=KNOWLEDGE_DIR):
        self.chunks = load_chunks(directory)
        self.bm25 = BM25(self.chunks)

    def search(self, query, k=4, criteria=None, min_score=0.5):
        """Return the k best chunks. Criteria named in the query or passed in boost tagged chunks."""
        tokens = tokenize(query)
        wanted = set(criteria or ()) | criteria_in(query)
        text, muted = normalise(query), set()
        for phrase, (sc, mutes) in PHRASE_CRITERIA.items():
            if phrase in text:
                wanted.add(sc)
                muted |= mutes
        wanted |= {_keywords()[t] for t in tokens if t in _keywords() and t not in muted}
        scores = self.bm25.scores(tokens)
        site = set(criteria or ())
        label_question = "label" in text
        ranked = []
        for chunk, s in zip(self.chunks, scores):
            if site and chunk.criteria == (chunk.criteria & site) and len(chunk.criteria) == 1:
                s += 4.0  # criteria of the analysed site come first for "my site" questions
            if label_question and "label" in normalise(chunk.title):
                s += 5.0  # questions about the label itself go to the labelling sections
            if wanted and chunk.criteria & wanted:
                # an exact criterion match matters more than shared words
                exact = len(chunk.criteria) <= 2 and bool(chunk.criteria & wanted)
                s += (6.0 if len(chunk.criteria) == 1 else 3.0) if exact else 1.5 * len(chunk.criteria & wanted) / len(chunk.criteria)
            ranked.append((s, chunk))
        ranked.sort(key=lambda x: -x[0])
        return [(round(s, 2), c) for s, c in ranked[:k] if s >= min_score]

    def by_criterion(self, sc, include_guide=False):
        """The detailed section for one criterion (one per measured criterion); the short guide entry if asked."""
        for c in self.chunks:
            if c.criteria == {sc} and (include_guide or not c.id.startswith("guide#")):
                return c
        return None
