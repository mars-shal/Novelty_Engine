import math


class Algorithm:
    """Provides scoring functions for novelty and popularity calculations."""

    def __init__(self) -> None:
        """Initialise the Algorithm utility."""
        pass

    def popularity(self, matched_tags, nth_tags) -> float:
        """Calculate the popularity ratio between matched tags and total tags.

        Args:
            matched_tags: Number of matched tags.
            nth_tags: Total number of tags.

        Returns:
            The popularity ratio, or 0.0 on division by zero.
        """
        try:
            return matched_tags / nth_tags
        except ZeroDivisionError:
            return 0.0

    def tagScore(self, n_tags, n_matches, nth_popularity) -> float:
        """Calculate a tag-level novelty score based on popularity and match count.

        Args:
            n_tags: Number of tags.
            n_matches: Number of matches.
            nth_popularity: Popularity value for the tag.

        Returns:
            The tag novelty score, or 0.0 on invalid input.
        """
        try:
            alpha: float = nth_popularity / n_tags
            epsilon: float = math.log2(alpha)
            novelty: float = epsilon / n_matches
            return novelty
        except (ZeroDivisionError, ValueError):
            return 0.0

    def averageTagScore(
        self,
        set_n_tag: list[tuple[str, int]],
        set_n_matches: list[tuple[str, int]],
        set_nth_popularity: list[tuple[str, float]],
    ) -> float:
        """Compute the average tag novelty score across multiple tag sets.

        Args:
            set_n_tag: List of (tag, count) tuples.
            set_n_matches: List of (tag, match_count) tuples.
            set_nth_popularity: List of (tag, popularity) tuples.

        Returns:
            The average tag score, or 0.0 if no scores are produced.

        Raises:
            RuntimeError: If the calculation fails.
        """
        try:
            scores = []
            for (_, n_tags), (_, n_matches), (_, popularity) in zip(
                set_n_tag, set_n_matches, set_nth_popularity
            ):
                scores.append(self.tagScore(n_tags, n_matches, popularity))
            return sum(scores) / len(scores) if scores else 0.0
        except Exception as e:
            raise RuntimeError(f"Failed to average tag scores: {e}")

    def similarityNovelty(self, similarity: float) -> float:
        """Convert a similarity score into a novelty value.

        Args:
            similarity: The similarity score (0.0 to 1.0).

        Returns:
            The inverse of similarity, or infinity if similarity is 0.

        Raises:
            RuntimeError: If the computation fails.
        """
        try:
            if similarity == 0:
                return float("inf")
            return 1 / similarity
        except Exception as e:
            raise RuntimeError(f"Failed to compute similarity novelty: {e}")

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
