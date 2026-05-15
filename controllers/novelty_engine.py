import math
import re
from dataclasses import dataclass
from typing import Callable

from utils.algorithm import Algorithm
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
    department: str | None
    tags: list[str]
    embedding: list[float]


@dataclass
class SearchResult:
    """A search result returned from vector similarity matching."""

    id: str
    title: str
    department: str | None
    tags: list[str]
    similarity: float


class NoveltyEngine:
    """Evaluates the novelty of a project by comparing it against known projects."""

    def __init__(
        self,
        projects: list[ProjectRecord] | None = None,
        embedding_function: Callable[[str], list[float]] | None = None,
        keyword_generator: Callable[[str, str], list[str]] | None = None,
        database: Database | None = None,
        zeta: float = 0.75,
        beta: float = 0.25,
        top_k: int = 5,
        department_boost: float = 0.05,
    ):
        """Initialise the NoveltyEngine.

        Args:
            projects: Optional list of known ProjectRecords.
            embedding_function: Function to embed text into a vector.
            keyword_generator: Function to generate keywords from title and description.
            database: Optional Database instance for loading projects from Supabase.
            zeta: Weight for semantic novelty (default: 0.75).
            beta: Weight for tag novelty (default: 0.25).
            top_k: Number of top matches to consider (default: 5).
            department_boost: Similarity boost for same-department matches (default: 0.05).
        """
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
        self._database = database
        self._algorithm = Algorithm()
        self.top_k = max(1, top_k)
        self.department_boost = department_boost

    # --- Database sync ---

    def load_projects_from_db(self) -> list[ProjectRecord]:
        """Load all project records from the database knowledge base.

        Returns:
            List of ProjectRecord instances loaded from the database.

        Raises:
            RuntimeError: If no Database instance is configured.
        """
        if not self._database:
            raise RuntimeError("No Database instance configured")

        rows = self._database.select("project_knowledge_base")
        records = []
        for r in rows:
            records.append(ProjectRecord(
                id=str(r.get("id", "")),
                title=r.get("title", ""),
                description=r.get("description", ""),
                department=r.get("department"),
                tags=r.get("keywords") or r.get("tags") or [],
                embedding=r.get("combined_embedding", []),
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
        """Generate keywords for a project, preferring user-supplied tags.

        Args:
            title: The project title.
            description: The project description.
            user_tags: Optional user-supplied tags to use directly.

        Returns:
            A list of keyword strings.
        """
        if user_tags:
            return user_tags

        if self._keyword_generator:
            return self._keyword_generator(title, description)

        return self._simple_keywords(title, description)

    @staticmethod
    def _simple_keywords(title: str, description: str) -> list[str]:
        """Extract a simple keyword list by filtering stop words from title and description.

        Args:
            title: The project title.
            description: The project description.

        Returns:
            A list of up to 10 filtered, unique keywords.
        """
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
        department: str | None = None,
        tags: list[str] | None = None,
    ) -> str:
        """Build a combined text representation of a project for embedding.

        Args:
            title: The project title.
            description: The project description.
            department: Optional department name.
            tags: Optional list of keyword tags.

        Returns:
            A period-joined string combining all provided fields.
        """
        parts = [title, description]
        if department:
            parts.append(f"Department: {department}")
        if tags:
            parts.append(f"Keywords: {', '.join(tags)}")
        return ". ".join(parts)

    # --- Cosine similarity ---

    @staticmethod
    def cosine_similarity(a: list[float], b: list[float]) -> float:
        """Compute the cosine similarity between two vectors.

        Args:
            a: First vector.
            b: Second vector.

        Returns:
            Cosine similarity in [0.0, 1.0]; 0.0 if either vector is zero.

        Raises:
            ValueError: If vectors have different lengths.
        """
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
        department: str | None = None,
    ) -> list[SearchResult]:
        """Search in-memory projects by cosine similarity, optionally filtering by department.

        Args:
            embedding: Query embedding vector.
            department: Optional department to boost same-department matches.

        Returns:
            A list of SearchResult objects sorted by descending similarity, limited to top_k.
        """
        results: list[SearchResult] = []
        for p in self._projects:
            try:
                sim = self.cosine_similarity(embedding, p.embedding)
            except ValueError:
                continue
            if department and p.department and p.department.lower() == department.lower():
                sim = min(1.0, sim + self.department_boost)
            if sim > 0:
                results.append(SearchResult(
                    id=p.id,
                    title=p.title,
                    department=p.department,
                    tags=p.tags,
                    similarity=sim,
                ))
        results.sort(key=lambda r: r.similarity, reverse=True)
        return results[:self.top_k]

    # --- Semantic novelty ---

    def calculate_semantic_novelty(
        self,
        matches: list[SearchResult],
    ) -> tuple[float, float]:
        """Calculate semantic similarity and novelty from a list of search matches.

        Args:
            matches: List of SearchResult objects.

        Returns:
            A tuple of (semantic_similarity, semantic_novelty).
        """
        if not matches:
            return 0.0, 1.0

        scores = [m.similarity for m in matches]
        max_sim = max(scores)
        avg_sim = sum(scores) / len(scores)

        semantic_similarity = 0.65 * max_sim + 0.35 * avg_sim
        semantic_novelty = 1.0 - semantic_similarity
        return semantic_similarity, semantic_novelty

    # --- Tag similarity ---

    def calculate_tag_similarity(
        self,
        input_tags: list[str],
        matches: list[SearchResult],
    ) -> tuple[float, list[str]]:
        """Compute tag-level similarity between input tags and database tags.

        Args:
            input_tags: List of input keyword tags.
            matches: List of matched SearchResult objects.

        Returns:
            A tuple of (tag_similarity, matched_tags_list).
        """
        if not input_tags or not matches:
            return 0.0, []

        all_db_tags = []
        for m in matches:
            all_db_tags.extend(t.lower() for t in m.tags)

        matched: list[str] = []
        best_scores: list[float] = []

        for tag in input_tags:
            t_lower = tag.lower()
            best = 0.0
            for db_tag in all_db_tags:
                t_db_lower = db_tag.lower()
                if t_lower == t_db_lower:
                    best = max(best, 1.0)
                elif t_lower in t_db_lower or t_db_lower in t_lower:
                    best = max(best, 0.7)
                else:
                    shorter, longer = sorted([t_lower, t_db_lower], key=len)
                    if len(shorter) > 2:
                        overlap = len(set(shorter) & set(longer))
                        ratio = overlap / max(len(set(shorter)), 1)
                        best = max(best, ratio * 0.5)
            best_scores.append(best)
            if best > 0:
                matched.append(tag)

        tag_similarity = sum(best_scores) / len(best_scores) if best_scores else 0.0
        return tag_similarity, matched

    # --- Confidence ---

    def _get_db_project_count(self) -> int:
        """Return the number of projects in the database (or in-memory fallback)."""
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
    ) -> float:
        """Calculate a confidence score for the novelty evaluation.

        Args:
            title: The project title.
            description: The project description.
            matches: List of matched SearchResult objects.

        Returns:
            A confidence value between 0.0 and 1.0.
        """
        if not title.strip() and not description.strip():
            return 0.0

        desc_length_factor = min(1.0, len(description) / 300)
        total_projects = self._get_db_project_count()
        db_size_factor = min(1.0, total_projects / 50)
        match_factor = len(matches) / self.top_k if self.top_k > 0 else 0.0

        signal_strength = 0.0
        if len(matches) >= 2:
            scores = [m.similarity for m in matches]
            spread = max(scores) - min(scores)
            signal_strength = spread

        confidence = (
            0.25 * desc_length_factor
            + 0.25 * db_size_factor
            + 0.25 * match_factor
            + 0.25 * signal_strength
        )
        return round(min(1.0, max(0.0, confidence)), 4)

    # --- Novelty level ---

    @staticmethod
    def _get_novelty_level(score: float) -> str:
        """Map a numeric novelty score to a human-readable level.

        Args:
            score: The novelty score (0-100).

        Returns:
            A string label such as "Very low novelty", "High novelty", etc.
        """
        if score <= 20:
            return "Very low novelty"
        if score <= 40:
            return "Low novelty"
        if score <= 60:
            return "Moderate novelty"
        if score <= 80:
            return "High novelty"
        return "Very high novelty"

    # --- Main evaluate ---

    def evaluate(
        self,
        title: str,
        description: str,
        department: str | None = None,
        tags: list[str] | None = None,
    ) -> dict:
        """Run a full novelty evaluation for a project.

        Args:
            title: The project title.
            description: The project description.
            department: Optional department name.
            tags: Optional user-supplied tags.

        Returns:
            A dict containing novelty_score, level, confidence, similarity metrics,
            closest_matches, matched_tags, generated_keywords, and explanation.

        Raises:
            ValueError: If title or description is empty.
        """
        if not title or not title.strip():
            raise ValueError("Title is required")
        if not description or not description.strip():
            raise ValueError("Description is required")

        keywords = self.generate_keywords(title, description, user_tags=tags)
        project_text = self.build_project_text(title, description, department, keywords)
        embedding = self._embed(project_text)

        # Use Supabase vector search when database is configured
        if self._database:
            raw_matches = self._database.search_knowledge_base(
                embedding, threshold=0.0, limit=self.top_k
            )
            matches = [
                SearchResult(
                    id=str(r.get("id", "")),
                    title=r.get("title", ""),
                    department=r.get("department"),
                    tags=r.get("keywords") or r.get("tags") or [],
                    similarity=r.get("similarity", 0.0),
                )
                for r in raw_matches
            ]
        else:
            matches = self.vector_search(embedding, department)

        semantic_similarity, semantic_novelty = self.calculate_semantic_novelty(matches)
        tag_similarity, matched_tags = self.calculate_tag_similarity(keywords, matches)
        tag_novelty = 1.0 - tag_similarity

        final_score = 100.0 * (
            self.zeta * semantic_novelty + self.beta * tag_novelty
        )
        final_score = round(min(100.0, max(0.0, final_score)), 2)
        confidence = self.calculate_confidence(title, description, matches)

        closest_matches = [
            {
                "id": m.id,
                "title": m.title,
                "department": m.department,
                "tags": m.tags,
                "similarity": round(m.similarity, 4),
            }
            for m in matches
        ]

        explanation_parts = []
        if final_score >= 70:
            explanation_parts.append("The project shows high novelty")
        elif final_score >= 40:
            explanation_parts.append("The project shows moderate novelty")
        else:
            explanation_parts.append("The project shows low novelty")

        if matches:
            explanation_parts.append(
                f"with the closest match '{matches[0].title}' "
                f"at {matches[0].similarity:.0%} similarity"
            )
        if matched_tags:
            explanation_parts.append(
                f"and {len(matched_tags)} tag overlap(s): {', '.join(matched_tags)}"
            )
        explanation = ". ".join(explanation_parts) + "."

        return {
            "novelty_score": final_score,
            "level": self._get_novelty_level(final_score),
            "confidence": confidence,
            "semantic_similarity": round(semantic_similarity, 4),
            "semantic_novelty": round(semantic_novelty, 4),
            "tag_similarity": round(tag_similarity, 4),
            "tag_novelty": round(tag_novelty, 4),
            "closest_matches": closest_matches,
            "matched_tags": matched_tags,
            "generated_keywords": keywords,
            "explanation": explanation,
        }


