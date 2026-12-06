from __future__ import annotations
import re
import unicodedata
from collections import Counter
from clinical.config import ClinicalSettings
from clinical.corpus import open_index
from clinical.schemas import Case

# Expansión de búsqueda; no clasifica ni diagnostica.
TERMS = {"vomito": "vomiting emesis", "vomitos": "vomiting emesis", "fiebre": "fever pyrexia",
         "diarrea": "diarrhea", "tos": "cough", "dolor": "pain", "renal": "renal kidney",
         "convulsiones": "seizures", "respiratoria": "respiratory", "apetito": "appetite",
         "perdida": "loss", "peso": "weight", "orina": "urine", "sangre": "blood"}
STOP = set("the and for with from this that del los las una uno con por para como sin antecedentes evolucion dog cat".split())

def words(text: str) -> set[str]:
    text = ''.join(c for c in unicodedata.normalize('NFKD', text.lower()) if not unicodedata.combining(c))
    return set(re.findall(r"[a-z]{3,}", text)) - STOP

class Retriever:
    def __init__(self, settings: ClinicalSettings, client, deployment: str):
        self.settings, self.client, self.deployment = settings, client, deployment
        self.manifest, self.collection = open_index(settings.index_dir)
        if self.manifest['embedding_deployment'] != deployment:
            raise ValueError("El deployment de embeddings cambió; reindexar explícitamente")

    @property
    def version(self) -> str:
        return self.manifest['version']

    def nearest(self, case: Case) -> list[dict]:
        """Display-only neighbors; never evidence admitted by the clinical threshold."""
        return self.search(case, min_similarity=-1.0)

    def search(self, case: Case, *, min_similarity: float | None = None) -> list[dict]:
        threshold = self.settings.min_similarity if min_similarity is None else min_similarity
        query = case.query()
        response = self.client.embeddings.create(model=self.deployment, input=[query])
        vector = response.data[0].embedding
        if len(vector) != self.manifest['dimensions']:
            raise ValueError("Dimensión de embeddings incompatible con el índice")
        eligible = {k: v for k, v in self.manifest['chunks'].items() if case.species in v['species']}
        if not eligible:
            return []
        found = self.collection.query(query_embeddings=[vector], n_results=min(30, len(eligible)),
                                      where={case.species: True}, include=['distances'])
        semantic = [(key, 1 - distance) for key, distance in zip(found['ids'][0], found['distances'][0])
                    if key in eligible and 1 - distance >= threshold]
        if not semantic:
            return []
        query_words = words(query)
        query_words |= words(' '.join(TERMS.get(w, '') for w in list(query_words)))
        lexical = sorted(eligible, key=lambda key: len(words(eligible[key]['text']) & query_words), reverse=True)
        lexical = [key for key in lexical if words(eligible[key]['text']) & query_words][:30]
        scores = Counter()
        for ranking in [[key for key, _ in semantic], lexical]:
            for rank, key in enumerate(ranking, 1):
                scores[key] += 1 / (60 + rank)
        selected, per_article = [], Counter()
        for key in sorted({key for key, _ in semantic}, key=lambda key: (-scores[key], key)):
            c = eligible[key]
            if per_article[c['article_id']] >= 2:
                continue
            selected.append(dict(c, source_id=f"S{len(selected) + 1}", similarity=dict(semantic)[key]))
            per_article[c['article_id']] += 1
            if len(selected) == self.settings.top_k:
                break
        return selected

