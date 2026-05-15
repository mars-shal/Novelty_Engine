import os
from dotenv import load_dotenv
from supabase import create_client, Client
from postgrest import APIError

load_dotenv()


class Database:
    """Thin wrapper around a Supabase client for CRUD and vector search operations."""

    def __init__(self):
        """Initialise the Database, creating a Supabase client if credentials are set."""
        url = os.environ.get("SUPABASE_URL")
        key = os.environ.get("SUPABASE_KEY")
        self.client: Client | None = None
        if url and key:
            self.client = create_client(url, key)

    def _require_client(self):
        """Ensure the Supabase client is initialised; raise an error otherwise.

        Raises:
            RuntimeError: If the client is not configured.
        """
        if not self.client:
            raise RuntimeError("Supabase client not initialized. Check SUPABASE_URL and SUPABASE_KEY.")

    def insert(self, table: str, data: dict | list[dict]) -> list[dict]:
        """Insert one or more rows into a table.

        Args:
            table: The table name.
            data: A single dict or list of dicts to insert.

        Returns:
            The inserted row data from the database.

        Raises:
            RuntimeError: If the insert fails.
        """
        self._require_client()
        try:
            result = self.client.table(table).insert(data).execute()
            return result.data
        except APIError as e:
            raise RuntimeError(f"Insert failed: {e}")

    def upsert(
        self,
        table: str,
        data: dict | list[dict],
        on_conflict: str | list[str] | None = None,
    ) -> list[dict]:
        """Insert or update rows in a table, with optional conflict target.

        Args:
            table: The table name.
            data: A single dict or list of dicts to upsert.
            on_conflict: Column(s) to use for conflict resolution.

        Returns:
            The upserted row data.

        Raises:
            RuntimeError: If the upsert fails.
        """
        self._require_client()
        try:
            query = self.client.table(table).upsert(data)
            if on_conflict:
                if isinstance(on_conflict, str):
                    on_conflict = [on_conflict]
                query = query.on_conflict(on_conflict)
            result = query.execute()
            return result.data
        except APIError as e:
            raise RuntimeError(f"Upsert failed: {e}")

    def select(
        self,
        table: str,
        columns: str = "*",
        match: dict | None = None,
    ) -> list[dict]:
        """Select rows from a table with optional column and filter constraints.

        Args:
            table: The table name.
            columns: Comma-separated columns to return (default: *).
            match: Optional dict of column-value equality filters.

        Returns:
            The matching row data.

        Raises:
            RuntimeError: If the query fails.
        """
        self._require_client()
        try:
            query = self.client.table(table).select(columns)
            if match:
                for key, value in match.items():
                    query = query.eq(key, value)
            result = query.execute()
            return result.data
        except APIError as e:
            raise RuntimeError(f"Select failed: {e}")

    def update(self, table: str, match: dict, data: dict) -> list[dict]:
        """Update rows in a table matching the given filters.

        Args:
            table: The table name.
            match: Dict of column-value equality filters.
            data: The new values to set.

        Returns:
            The updated row data.

        Raises:
            RuntimeError: If the update fails.
        """
        self._require_client()
        try:
            query = self.client.table(table).update(data)
            for key, value in match.items():
                query = query.eq(key, value)
            result = query.execute()
            return result.data
        except APIError as e:
            raise RuntimeError(f"Update failed: {e}")

    def delete(self, table: str, match: dict) -> list[dict]:
        """Delete rows from a table matching the given filters.

        Args:
            table: The table name.
            match: Dict of column-value equality filters.

        Returns:
            The deleted row data.

        Raises:
            RuntimeError: If the delete fails.
        """
        self._require_client()
        try:
            query = self.client.table(table).delete()
            for key, value in match.items():
                query = query.eq(key, value)
            result = query.execute()
            return result.data
        except APIError as e:
            raise RuntimeError(f"Delete failed: {e}")

    def vector_search(
        self,
        table: str,
        embedding: list[float],
        match_threshold: float = 0.7,
        match_count: int = 10,
    ) -> list[dict]:
        """Perform a vector similarity search using the database's RPC function.

        Args:
            table: The table name (used to resolve the match_<table> RPC).
            embedding: The query embedding vector.
            match_threshold: Minimum similarity threshold (default: 0.7).
            match_count: Maximum number of results (default: 10).

        Returns:
            List of matching records with similarity scores.

        Raises:
            RuntimeError: If the vector search fails.
        """
        self._require_client()
        try:
            result = self.client.rpc(
                f"match_{table}",
                {
                    "query_embedding": embedding,
                    "match_threshold": match_threshold,
                    "match_count": match_count,
                },
            ).execute()
            return result.data
        except APIError as e:
            raise RuntimeError(f"Vector search failed: {e}")

    def insert_project(
        self,
        title: str,
        author: str | None,
        keywords: list[str],
        embedding: list[float],
    ) -> list[dict]:
        """Insert a project record into the projects table.

        Args:
            title: The project title.
            author: Optional author name.
            keywords: List of keywords.
            embedding: The project embedding vector.

        Returns:
            The inserted row data.
        """
        return self.insert("projects", {
            "title": title,
            "author": author,
            "keywords": keywords,
            "embedding": embedding,
        })

    def search_projects_by_keywords(self, keywords: list[str]) -> list[dict]:
        """Search for projects by exact keyword match.

        Args:
            keywords: List of keywords to match.

        Returns:
            Matching project records.
        """
        return self.select("projects", match={"keywords": keywords})

    def search_projects_by_embedding(
        self,
        embedding: list[float],
        threshold: float = 0.7,
        limit: int = 10,
    ) -> list[dict]:
        """Search for projects by embedding vector similarity.

        Args:
            embedding: The query embedding.
            threshold: Minimum similarity threshold (default: 0.7).
            limit: Maximum number of results (default: 10).

        Returns:
            List of matching project records.
        """
        return self.vector_search("projects", embedding, threshold, limit)

    def search_knowledge_base(
        self,
        embedding: list[float],
        threshold: float = 0.0,
        limit: int = 10,
    ) -> list[dict]:
        """Search the project knowledge base by embedding vector similarity.

        Args:
            embedding: The query embedding.
            threshold: Minimum similarity threshold (default: 0.0).
            limit: Maximum number of results (default: 10).

        Returns:
            List of matching knowledge-base records.
        """
        return self.vector_search("project_knowledge_base", embedding, threshold, limit)

    def count(self, table: str) -> int:
        """Count the total number of rows in a table.

        Args:
            table: The table name.

        Returns:
            The row count.

        Raises:
            RuntimeError: If the count query fails.
        """
        self._require_client()
        try:
            result = self.client.table(table).select("*", count="exact").execute()
            return result.count or 0
        except APIError as e:
            raise RuntimeError(f"Count failed: {e}")

    def raw(self) -> Client:
        """Return the underlying Supabase client for direct access.

        Returns:
            The raw Supabase Client instance.

        Raises:
            RuntimeError: If the client is not configured.
        """
        self._require_client()
        return self.client
