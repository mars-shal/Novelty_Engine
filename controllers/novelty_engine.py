import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Callable

from utils.algorithm import Algorithm
from utils.keyword_weights import keyword_weight, classify_keyword, average_weight
from utils.vectoriser import Vectoriser
from models.database import Database

STOP_WORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "by", "with", "from", "as", "is", "was", "are", "were", "be",
    "been", "being", "have", "has", "had", "do", "does", "did", "will",
    "would", "can", "could", "shall", "should", "may", "might", "its",
    "it", "this", "that", "these", "those", "using", "based", "system",
    "design", "implementation", "development", "application", "approach",
    "method", "study", "analysis", "new", "novel", "integrated",
}


@dataclass
class ProjectRecord:
    """A project record loaded from the knowledge base."""

    id: str
    title: str
    description: str
    tags: list[str]
    embedding: list[float]
    keyword_embedding: list[float] | None = None


@dataclass
class SearchResult:
    """A search result returned from vector similarity matching."""

    id: str
    title: str
    tags: list[str]
    similarity: float
    keyword_embedding: list[float] | None = None


@dataclass
class GroupedMatch:
    """A grouped match that may represent multiple near-duplicate records."""

    title: str
    tags: list[str]
    similarity: float
    duplicate_count: int


import difflib

MIN_FUZZY_MATCH = 0.5
_DUPLICATE_SIM_THRESHOLD = 0.85
_MAX_GROUPED_MATCHES = 5


def _clean_title_for_dedup(title: str) -> str:
    t = title.strip().lower()
    t = re.sub(r"[-–—]", " ", t)
    t = re.sub(r"[^a-z0-9\s]", "", t)
    t = re.sub(r"\s+", " ", t)
    t = t.strip()
    return t


class NoveltyEngine:
    """Evaluates the novelty of a project by comparing it against known projects."""

    def __init__(
        self,
        projects: list[ProjectRecord] | None = None,
        embedding_function: Callable[[str], list[float]] | None = None,
        keyword_generator: Callable[[str, str], list[str]] | None = None,
        title_suggestion_generator: Callable[[str, str, list[str]], list[str]] | None = None,
        database: Database | None = None,
        zeta: float = 0.50,
        beta: float = 0.50,
        top_k: int = 5,
    ):
        total = zeta + beta
        if total == 0:
            self.zeta = 0.75
            self.beta = 0.25
        elif abs(total - 1.0) > 1e-6:
            self.zeta = zeta / total
            self.beta = beta / total
        else:
            self.zeta = zeta
            self.beta = beta

        self._projects = projects or []
        self._embed = embedding_function or Vectoriser().embed
        self._keyword_generator = keyword_generator
        self._title_suggestion_generator = title_suggestion_generator
        self._database = database
        self._algorithm = Algorithm()
        self.top_k = max(1, top_k)

    # --- Database sync ---

    def load_projects_from_db(self) -> list[ProjectRecord]:
        if not self._database:
            raise RuntimeError("No Database instance configured")

        rows = self._database.select("project_knowledge_base")
        records = []
        for r in rows:
            records.append(ProjectRecord(
                id=str(r.get("id", "")),
                title=r.get("title", ""),
                description=r.get("description", ""),
                tags=r.get("keywords") or r.get("tags") or [],
                embedding=r.get("combined_embedding", []),
                keyword_embedding=r.get("keyword_embedding"),
            ))
        self._projects = records
        return records

    # --- Keyword generation ---

    def generate_keywords(
        self,
        title: str,
        description: str,
        user_tags: list[str] | None = None,
    ) -> list[str]:
        if user_tags:
            return user_tags

        if self._keyword_generator:
            return self._keyword_generator(title, description)

        return self._simple_keywords(title, description)

    @staticmethod
    def _filter_keywords_by_faithfulness(
        keywords: list[str],
        title: str,
        description: str,
    ) -> list[str]:
        source_text = f"{title} {description}".lower()
        source_words = set(re.findall(r"[a-z0-9-]+", source_text))
        skip = {"the", "a", "an", "for", "of", "in", "to", "and", "or", "by",
                "with", "on", "at", "from", "as", "based"}
        filtered = []
        for kw in keywords:
            kw_words = set(re.findall(r"[a-z0-9-]+", kw.lower())) - skip
            if not kw_words:
                filtered.append(kw)
            elif kw_words.issubset(source_words):
                filtered.append(kw)
            elif len(kw_words & source_words) / len(kw_words) >= 0.6:
                filtered.append(kw)
        return filtered if filtered else keywords

    @staticmethod
    def _simple_keywords(title: str, description: str) -> list[str]:
        text = f"{title} {description}".lower()
        words = re.split(r"[^a-zA-Z0-9-]+", text)
        filtered = []
        for w in words:
            w = w.strip("-")
            if len(w) > 2 and w not in STOP_WORDS:
                filtered.append(w)
        seen = set()
        unique = []
        for w in filtered:
            if w not in seen:
                seen.add(w)
                unique.append(w)
        return unique[:10]

    # --- Project text ---

    @staticmethod
    def build_project_text(
        title: str,
        description: str,
        tags: list[str] | None = None,
    ) -> str:
        parts = [title, description]
        if tags:
            parts.append(f"Keywords: {', '.join(tags)}")
        return ". ".join(parts)

    # --- Cosine similarity ---

    @staticmethod
    def cosine_similarity(a: list[float], b: list[float]) -> float:
        if len(a) != len(b):
            raise ValueError(f"Vector dimension mismatch: {len(a)} vs {len(b)}")
        dot = sum(ax * bx for ax, bx in zip(a, b))
        norm_a = math.sqrt(sum(ax * ax for ax in a))
        norm_b = math.sqrt(sum(bx * bx for bx in b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)

    # --- Vector search ---

    def vector_search(
        self,
        embedding: list[float],
    ) -> list[SearchResult]:
        results: list[SearchResult] = []
        for p in self._projects:
            try:
                sim = self.cosine_similarity(embedding, p.embedding)
            except ValueError:
                continue
            if sim > 0:
                results.append(SearchResult(
                    id=p.id,
                    title=p.title,
                    tags=p.tags,
                    similarity=sim,
                    keyword_embedding=p.keyword_embedding,
                ))
        results.sort(key=lambda r: r.similarity, reverse=True)
        return results[:self.top_k]

    # --- Group near-duplicate matches ---

    @staticmethod
    def _group_matches(matches: list[SearchResult]) -> list[GroupedMatch]:
        if not matches:
            return []

        grouped: list[GroupedMatch] = []
        used = [False] * len(matches)

        for i, m in enumerate(matches):
            if used[i]:
                continue
            norm_i = _clean_title_for_dedup(m.title)
            cluster = [m]
            used[i] = True
            for j in range(i + 1, len(matches)):
                if used[j]:
                    continue
                norm_j = _clean_title_for_dedup(matches[j].title)
                if NoveltyEngine._titles_are_duplicates(norm_i, norm_j):
                    cluster.append(matches[j])
                    used[j] = True

            best = max(cluster, key=lambda x: x.similarity)
            grouped.append(GroupedMatch(
                title=best.title,
                tags=best.tags,
                similarity=best.similarity,
                duplicate_count=len(cluster),
            ))

        grouped.sort(key=lambda g: g.similarity, reverse=True)
        return grouped

    @staticmethod
    def _titles_are_duplicates(norm_a: str, norm_b: str) -> bool:
        if norm_a == norm_b:
            return True
        ratio = difflib.SequenceMatcher(None, norm_a, norm_b).ratio()
        return ratio >= _DUPLICATE_SIM_THRESHOLD

    # --- Semantic novelty ---

    def calculate_semantic_novelty(
        self,
        matches: list[SearchResult],
    ) -> tuple[float, float]:
        if not matches:
            return 0.0, 1.0

        scores = [m.similarity for m in matches]
        max_sim = max(scores)
        avg_sim = sum(scores) / len(scores)

        semantic_similarity = 0.65 * max_sim + 0.35 * avg_sim
        semantic_novelty = self._algorithm.similarityNovelty(semantic_similarity)
        return semantic_similarity, semantic_novelty

    # --- Vector tag similarity ---

    def _vector_tag_match(
        self,
        input_tags: list[str],
        matches: list[SearchResult],
    ) -> dict[str, float]:
        tag_vector_scores: dict[str, float] = {}
        for tag in input_tags:
            t = tag.strip().lower()
            if not t:
                tag_vector_scores[tag] = 0.0
                continue
            try:
                tag_emb = self._embed(t)
            except Exception:
                tag_vector_scores[tag] = 0.0
                continue

            best_sim = 0.0
            for m in matches:
                kw_emb = m.keyword_embedding
                if not kw_emb:
                    continue
                try:
                    sim = self.cosine_similarity(tag_emb, kw_emb)
                except Exception:
                    sim = 0.0
                if sim > best_sim:
                    best_sim = sim
            tag_vector_scores[tag] = round(best_sim, 4)
        return tag_vector_scores

    # --- Weighted tag similarity ---

    @staticmethod
    def _fuzzy_tag_match(input_tag: str, db_tag: str) -> float:
        i = input_tag.lower().strip()
        d = db_tag.lower().strip()
        #Add repeting tags checks with for loops
        
        if i == d:
            return 1.0
        if i in d or d in i:
            return 0.7
        i_words = set(i.split())
        d_words = set(d.split())
        if i_words and d_words:
            common = i_words & d_words
            if common:
                return 0.5 * (len(common) / max(len(i_words), len(d_words)))
        return 0.0

    def calculate_tag_similarity(
        self,
        input_tags: list[str],
        matches: list[SearchResult],
    ) -> tuple[float, list[dict], list[dict], float]:
        if not input_tags or not matches:
            return 0.0, [], [], 0.0

        total_in_db = self._get_db_project_count()
        if total_in_db <= 0:
            total_in_db = len(matches)

        all_db_tags: list[str] = []
        for m in matches:
            all_db_tags.extend(t.lower() for t in m.tags)

        tag_vector_scores = self._vector_tag_match(input_tags, matches)

        per_tag_results: list[dict] = []
        matched_tag_details: list[dict] = []
        
        for tag in input_tags:
            t_lower = tag.strip().lower()
            if not t_lower:
                continue

            best_score = 0.0
            best_db_tag: str | None = None
            
            for db_tag in all_db_tags:
                score = self._fuzzy_tag_match(t_lower, db_tag)
                if score > best_score or (
                    score == best_score
                    and len(db_tag) > len(best_db_tag or "")
                ):
                    best_score = score
                    best_db_tag = db_tag

            if best_score < MIN_FUZZY_MATCH:
                best_score = 0.0
                best_db_tag = None

            weight = keyword_weight(tag)
            category = classify_keyword(tag)
            n_matches = int(round(best_score * total_in_db)) if total_in_db > 0 else 0

            tag_freq_popularity = self._algorithm.popularity(n_matches, total_in_db)

            input_tokens = len(t_lower.strip().split())
            matched_tokens = len(best_db_tag.strip().split()) if best_db_tag else 0
            if input_tokens > 1:
                specificity_score = min(1.0, matched_tokens / input_tokens)
            else:
                specificity_score = 1.0

            match_quality = best_score
            fuzzy_similarity = round(
                tag_freq_popularity * match_quality * specificity_score, 4
            )

            vector_score = tag_vector_scores.get(tag, 0.0)
            combined_similarity = round(0.5 * fuzzy_similarity + 0.5 * vector_score, 4)
            
            tag_novelty = round(1.0 - combined_similarity, 4)

            per_tag_results.append({
                "keyword": tag,
                "category": category,
                "weight": weight,
                "tag_frequency_popularity": round(tag_freq_popularity, 4),
                "match_quality": round(match_quality, 4),
                "match_count": n_matches,
                "specificity_score": round(specificity_score, 4),
                "fuzzy_score": round(best_score, 4),
                "vector_score": vector_score,
                "combined_similarity": combined_similarity,
                "matched_tag": best_db_tag,
                "matched_tag_similarity": round(best_score, 4),
                "novelty": tag_novelty,
                "similarity": fuzzy_similarity,
            })

            if best_score > 0:
                matched_tag_details.append({
                    "generated_keyword": tag,
                    "matched_tag": best_db_tag,
                    "similarity": round(best_score, 4),
                })

        tag_similarity = self._algorithm.averageTagScore(
            [r["combined_similarity"] for r in per_tag_results]
        )
        vector_similarity = self._algorithm.averageTagScore(
            [r["vector_score"] for r in per_tag_results]
        )
        tag_novelty = 1.0 - tag_similarity

        return round(tag_similarity, 4), matched_tag_details, per_tag_results, round(vector_similarity, 4)

    # --- Confidence ---

    def _get_db_project_count(self) -> int:
        if self._database:
            try:
                return self._database.count("project_knowledge_base")
            except Exception:
                pass
        return len(self._projects)

    def calculate_confidence(
        self,
        title: str,
        description: str,
        matches: list[SearchResult],
        input_tags: list[str] | None = None,
        matched_tag_details: list[dict] | None = None,
    ) -> float:
        if not title.strip() and not description.strip():
            return 0.0

        desc_length_factor = min(1.0, len(description) / 300)
        total_projects = self._get_db_project_count()
        db_size_factor = min(1.0, total_projects / 20)
        match_factor = len(matches) / self.top_k if self.top_k > 0 else 0.0

        signal_strength = 0.0
        if len(matches) >= 2:
            scores = [m.similarity for m in matches]
            spread = max(scores) - min(scores)
            signal_strength = spread

        tag_coverage = 0.0
        if input_tags and matched_tag_details is not None:
            matched_count = len(matched_tag_details)
            tag_coverage = min(1.0, matched_count / max(len(input_tags), 1))

        confidence = (
            0.20 * desc_length_factor
            + 0.15 * db_size_factor
            + 0.30 * match_factor
            + 0.25 * signal_strength
            + 0.10 * tag_coverage
        )
        return round(min(1.0, max(0.0, confidence)), 4)

    # --- Novelty level ---

    @staticmethod
    def _get_novelty_level(score: float) -> str:
        if score >= 76:
            return "Transformative"
        if score >= 51:
            return "Disruptive"
        if score >= 26:
            return "Incremental"
        return "Derivative"

    def _calculate_dimension_scores(
        self,
        semantic_novelty: float,
        tag_similarity: float,
        keywords: list[str],
        description: str,
    ) -> dict[str, int]:
        if not keywords:
            tech_kw_ratio = 0.0
            avg_kw_weight = 1.0
        else:
            tech_count = sum(1 for kw in keywords if classify_keyword(kw) in ("technical", "core"))
            tech_kw_ratio = tech_count / len(keywords)
            avg_kw_weight = average_weight(keywords)

        desc_detail = min(1.0, len(description) / 500)

        technical_originality = round(semantic_novelty * 20 + tech_kw_ratio * 10)
        problem_solution_fit = round((1.0 - tag_similarity) * 20 + avg_kw_weight * 10)
        user_operational_impact = round(desc_detail * 10 + tech_kw_ratio * 10)
        scalability_future_proofing = round(semantic_novelty * 10 + desc_detail * 10)

        return {
            "technical_originality": min(30, max(0, technical_originality)),
            "problem_solution_fit": min(30, max(0, problem_solution_fit)),
            "user_operational_impact": min(20, max(0, user_operational_impact)),
            "scalability_future_proofing": min(20, max(0, scalability_future_proofing)),
        }

    # --- Recommendations ---

    @staticmethod
    def _generate_recommendations(
        title: str,
        keywords: list[str],
        matched_tag_details: list[dict],
        final_score: float,
    ) -> list[str]:
        recs: list[str] = []

        if final_score >= 75:
            recs.append("Your project shows high novelty. Consider adding a clear technical method or implementation plan to strengthen the proposal.")
            return recs

        if final_score < 30:
            recs.append("Make the project more specific by choosing a target environment such as campus hostels, laboratories, or markets.")
            recs.append("Add a unique technical method such as edge AI, low-cost sensors, or offline processing to differentiate from existing projects.")
            recs.append("Focus on a specific sub-problem or niche user group rather than a broad domain.")

        if 30 <= final_score < 75:
            recs.append("Consider narrowing the scope to a specific location, user group, or technical constraint.")
            recs.append("Add a distinguishing method or technology not commonly used in this problem area.")

        low_weight_keywords = [
            kw for kw in keywords if keyword_weight(kw) < 0.5
        ]
        if low_weight_keywords:
            recs.append(
                f"Replace broad terms like '{', '.join(low_weight_keywords[:3])}' "
                f"with more specific ones that describe your unique approach."
            )

        if matched_tag_details:
            overlapping_tags = [d["matched_tag"] for d in matched_tag_details[:3] if d.get("matched_tag")]
            if overlapping_tags:
                recs.append(
                    f"Your keywords overlap with existing projects on: "
                    f"{', '.join(overlapping_tags)}. Try using more distinct terminology."
                )

        return recs

    @staticmethod
    def _generate_why_score_is_low(
        matches: list[SearchResult],
        grouped: list[GroupedMatch],
        matched_tag_details: list[dict],
        per_tag_results: list[dict],
        semantic_similarity: float,
        tag_similarity: float,
        final_score: float,
    ) -> list[str]:
        reasons: list[str] = []

        if matches:
            top_sim = f"{max(m.similarity for m in matches):.2%}"
            reasons.append(f"Top semantic match is {top_sim}")

        if grouped and grouped[0].duplicate_count > 1:
            reasons.append(
                f"{grouped[0].duplicate_count} near-duplicate projects were found "
                f"on similar topics"
            )

        if matched_tag_details:
            themes = list(dict.fromkeys(
                d["matched_tag"] for d in matched_tag_details if d.get("matched_tag")
            ))
            if themes:
                reasons.append(f"The title uses common terms ({', '.join(themes[:4])})")

        low_specificity = [
            r for r in per_tag_results
            if r["specificity_score"] < 0.5 and r["match_quality"] > 0
        ]
        if low_specificity:
            reasons.append(
                f"Some keywords matched only partial or generic DB tags "
                f"(e.g., '{low_specificity[0]['keyword']}' matched '{low_specificity[0]['matched_tag']}')"
            )

        if semantic_similarity > 0.5 and tag_similarity < 0.3:
            reasons.append("The project domain is broad and not tied to a specific technical novelty")

        return reasons

    # --- Suggested titles ---

    def _generate_suggested_titles(
        self,
        title: str,
        description: str,
        keywords: list[str],
        matched_tag_details: list[dict],
        matches: list[SearchResult],
        final_score: float,
    ) -> list[str]:
        if final_score >= 80 or not self._title_suggestion_generator:
            return []
        existing_themes = list(dict.fromkeys(
            d["matched_tag"] for d in matched_tag_details if d.get("matched_tag")
        ))
        matched_titles = [m.title for m in matches[:3]]
        try:
            return self._title_suggestion_generator(title, description, keywords, existing_themes, matched_titles)
        except Exception:
            return []

    # --- Domain inference ---

    @staticmethod
    def _infer_domain_from_tags(tags: list[str]) -> str:
        counts = {"generic": 0, "context": 0, "technical": 0, "core": 0}
        for t in tags:
            cat = classify_keyword(t)
            counts[cat] = counts.get(cat, 0) + 1
        if counts["technical"] >= 2 or counts["core"] >= 1:
            return "technical"
        if counts["context"] >= 2:
            return "context"
        return "general"

    @staticmethod
    def _get_domain_label(domain: str) -> str:
        labels = {
            "technical": "a technical/scientific",
            "context": "an applied/domain-specific",
            "general": "a broad/general",
        }
        return labels.get(domain, "a general")

    # --- Explanation ---

    def _build_explanation(
        self,
        final_score: float,
        level: str,
        matches: list[GroupedMatch],
        matched_tag_details: list[dict],
        per_tag_results: list[dict],
        semantic_similarity: float,
        tag_similarity: float,
        keywords: list[str],
        title: str,
        dimension_scores: dict | None = None,
    ) -> str:
        sentences: list[str] = []

        input_domain = self._infer_domain_from_tags(keywords)
        sentences.append(
            f"The project is classified as {level} with a score of {final_score}/100 "
            f"and falls into {self._get_domain_label(input_domain)} domain."
        )

        if matches:
            top = matches[0]
            sim_pct = f"{top.similarity:.0%}"
            matched_domain = self._infer_domain_from_tags(top.tags)
            if top.duplicate_count > 1:
                sentences.append(
                    f"The closest match is \"{top.title}\" at {sim_pct} similarity "
                    f"({self._get_domain_label(matched_domain)} domain), "
                    f"appearing in {top.duplicate_count} near-duplicate records."
                )
            else:
                sentences.append(
                    f"The closest match is \"{top.title}\" at {sim_pct} similarity "
                    f"({self._get_domain_label(matched_domain)} domain)."
                )
            if matched_domain != input_domain:
                sentences.append(
                    f"The matched project is in a different domain than your input — "
                    f"consider making your domain distinction clearer."
                )
        else:
            sentences.append("No close matches were found in the knowledge base.")

        theme_parts = []
        if matched_tag_details:
            related = list(dict.fromkeys(
                d["matched_tag"] for d in matched_tag_details if d.get("matched_tag")
            ))
            if related:
                categories = []
                for t in related:
                    cat = classify_keyword(t)
                    categories.append(f"{t} ({cat})")
                themes = ", ".join(categories[:4])
                if len(related) > 4:
                    themes += f", and {len(related) - 4} more"
                theme_parts.append(f"overlapping terms: {themes}")
                generic_overlaps = [
                    t for t in related if classify_keyword(t) == "generic"
                ]
                if generic_overlaps:
                    theme_parts.append(
                        "some are generic terms — replacing them with domain-specific "
                        "language would improve novelty"
                    )

        low_spec = [
            r for r in per_tag_results
            if r.get("specificity_score", 1) < 0.5 and r.get("match_quality", 0) > 0
        ]
        if low_spec:
            theme_parts.append(
                f"keyword '{low_spec[0]['keyword']}' matched only partially "
                f"to '{low_spec[0]['matched_tag']}', reducing specificity"
            )

        if semantic_similarity > 0.5 and tag_similarity < 0.3:
            theme_parts.append("semantic overlap is the main driver — the title is broad and not tied to a specific technical method")
        elif tag_similarity > 0.5 and semantic_similarity < 0.3:
            theme_parts.append("tag overlap is the main driver — the title uses terms common across many projects")
        elif semantic_similarity > 0.5 and tag_similarity > 0.3:
            theme_parts.append("both semantic and tag overlap contribute to the low score")

        if theme_parts:
            sentences.append("; ".join(theme_parts).capitalize() + ".")

        if dimension_scores:
            dims = [
                ("Technical Originality", dimension_scores.get("technical_originality", 0), 30),
                ("Problem-Solution Fit", dimension_scores.get("problem_solution_fit", 0), 30),
                ("User & Operational Impact", dimension_scores.get("user_operational_impact", 0), 20),
                ("Scalability & Future-Proofing", dimension_scores.get("scalability_future_proofing", 0), 20),
            ]
            weakest = min(dims, key=lambda d: d[1] / max(d[2], 1))
            dim_suggestions = {
                "Technical Originality": "Add a specific or novel technical method to stand out.",
                "Problem-Solution Fit": "Target a more significant or underserved problem.",
                "User & Operational Impact": "Define target users and their interaction with the system.",
                "Scalability & Future-Proofing": "Consider how the approach could scale across contexts.",
            }
            score_pct = f"{weakest[1]}/{weakest[2]}"
            sentences.append(
                f"The weakest dimension is {weakest[0]} ({score_pct}). "
                f"{dim_suggestions[weakest[0]]}"
            )

        sentences.append("To improve, narrow the scope to a specific user group, location, technical method, or sub-problem within the same domain.")

        return " ".join(sentences)

    # --- Main evaluate ---

    def evaluate(
        self,
        title: str,
        description: str,
        tags: list[str] | None = None,
    ) -> dict:
        if not title or not title.strip():
            raise ValueError("Title is required")
        if not description or not description.strip():
            raise ValueError("Description is required")

        keywords = self.generate_keywords(title, description, user_tags=tags)
        keywords = self._filter_keywords_by_faithfulness(keywords, title, description)
        project_text = self.build_project_text(title, description, keywords)
        embedding = self._embed(project_text)

        if self._database:
            search_limit = max(self.top_k * 3, 15)
            raw_matches = self._database.search_knowledge_base(
                embedding, threshold=0.0, limit=search_limit
            )
            matches = [
                SearchResult(
                    id=str(r.get("id", "")),
                    title=r.get("title", ""),
                    tags=r.get("keywords") or r.get("tags") or [],
                    similarity=r.get("similarity", 0.0),
                    keyword_embedding=r.get("keyword_embedding") or r.get("keyword_embedding"),
                )
                for r in raw_matches
            ]
        else:
            matches = self.vector_search(embedding)

        display_matches = matches[:self.top_k]

        semantic_similarity, semantic_novelty = self.calculate_semantic_novelty(display_matches)
        tag_similarity, matched_tag_details, per_tag_results, tag_vector_similarity = self.calculate_tag_similarity(
            keywords, display_matches
        )
        tag_novelty = 1.0 - tag_similarity

        final_score = round(max(0.0, min(100.0,
            self.zeta * semantic_novelty * 100
            + self.beta * tag_novelty * 100
        )), 2)
        confidence = self.calculate_confidence(
            title, description, display_matches,
            input_tags=keywords,
            matched_tag_details=matched_tag_details,
        )

        grouped = self._group_matches(matches)

        recommendations = self._generate_recommendations(
            title, keywords, matched_tag_details, final_score
        )

        suggested_titles = self._generate_suggested_titles(
            title, description, keywords, matched_tag_details, display_matches, final_score
        )

        level = self._get_novelty_level(final_score)
        dimension_scores = self._calculate_dimension_scores(
            semantic_novelty, tag_similarity, keywords, description
        )

        why_score_is_low = self._generate_why_score_is_low(
            display_matches,
            grouped,
            matched_tag_details,
            per_tag_results,
            semantic_similarity,
            tag_similarity,
            final_score,
        )

        explanation = self._build_explanation(
            final_score,
            level,
            grouped,
            matched_tag_details,
            per_tag_results,
            semantic_similarity,
            tag_similarity,
            keywords,
            title,
            dimension_scores=dimension_scores,
        )

        avg_kw_weight = average_weight(keywords)

        matched_tags_simple = [d["generated_keyword"] for d in matched_tag_details]

        return {
            "novelty_score": final_score,
            "level": level,
            "dimension_scores": dimension_scores,
            "confidence": confidence,
            "semantic_similarity": round(semantic_similarity, 4),
            "semantic_novelty": round(semantic_novelty, 4),
            "tag_similarity": round(tag_similarity, 4),
            "tag_vector_similarity": tag_vector_similarity,
            "tag_novelty": round(tag_novelty, 4),
            "closest_matches": [
                {
                    "id": m.id,
                    "title": m.title,
                    "tags": m.tags,
                    "similarity": round(m.similarity, 4),
                }
                for m in display_matches
            ],
            "grouped_matches": [
                {
                    "title": g.title,
                    "tags": g.tags,
                    "similarity": round(g.similarity, 4),
                    "duplicate_count": g.duplicate_count,
                }
                for g in grouped[:_MAX_GROUPED_MATCHES]
            ],
            "matched_tags": matched_tag_details,
            "matched_tags_simple": matched_tags_simple,
            "generated_keywords": keywords,
            "keyword_breakdown": per_tag_results,
            "average_keyword_weight": round(avg_kw_weight, 4),
            "recommendations": recommendations,
            "suggested_titles": suggested_titles,
            "why_score_is_low": why_score_is_low,
            "explanation": explanation,
        }
