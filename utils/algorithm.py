import math

from utils.keyword_weights import keyword_weight


class Algorithm:
    """Provides scoring functions for novelty and popularity calculations."""

    def __init__(self) -> None:
        """Initialise the Algorithm utility."""
        pass

    def popularity(self, matched_tags: int, total_tags: int) -> float:
        """Calculate the popularity ratio between matched tags and total tags.

        Args:
            matched_tags: Number of matched tags.
            total_tags: Total number of tags.

        Returns:
            The popularity ratio, or 0.0 on division by zero.
        """
        try:
            return matched_tags / total_tags
        except ZeroDivisionError:
            return 0.0

    def tagScore(self, n_matches: int, total_in_db: int) -> float:
        if total_in_db <= 0 or n_matches <= 0:
            return 1.0
        if n_matches >= total_in_db:
            return 0.0
        adj_n = max(0, n_matches - 1)
        adj_total = max(1, total_in_db - 1)
        rarity = 1.0 - (adj_n / adj_total)
        return round(rarity, 4)

    def weighted_tagScore(
        self,
        n_matches: int,
        total_in_db: int,
        tag: str = "",
    ) -> float:
        """Calculate a weighted tag novelty score incorporating keyword importance.

        Args:
            n_matches: Number of DB projects containing this tag.
            total_in_db: Total number of projects in the DB.
            tag: The tag string used to look up its weight tier.

        Returns:
            Weighted novelty score in [0.0, 1.0].
        """
        rarity = self.tagScore(n_matches, total_in_db)
        weight = keyword_weight(tag) if tag else 1.0
        return round(rarity * weight, 4)

    def averageTagScore(
        self,
        scores: list[float],
    ) -> float:
        """Compute the average of tag-level scores.

        Args:
            scores: List of individual tag scores.

        Returns:
            The average score, or 0.0 if the list is empty.
        """
        return sum(scores) / len(scores) if scores else 0.0

    def similarityNovelty(self, similarity: float) -> float:
        """Convert a similarity score into a novelty value.

        Args:
            similarity: The similarity score (0.0 to 1.0).

        Returns:
            Novelty as 1 - similarity, clamped to [0, 1].
        """
        s = max(0.0, min(1.0, similarity))
        return round(1.0 - s, 4)

    def noveltyScore(self, *scores: float) -> float:
        """Compute the average novelty score from one or more score values.

        Args:
            *scores: Variable-length novelty score arguments.

        Returns:
            The rounded average score, or 0.0 if no scores are provided.

        Raises:
            RuntimeError: If the computation fails.
        """
        try:
            if not scores:
                return 0.0
            return round(sum(scores) / len(scores), 2)
        except Exception as e:
            raise RuntimeError(f"Failed to compute novelty score: {e}")
