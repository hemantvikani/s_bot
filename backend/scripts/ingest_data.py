#!/usr/bin/env python
"""
Flexible data ingestion script for ChromaDB.
Supports CSV files and database sources (SQLite, PostgreSQL, MySQL).
"""

import argparse
import logging
import sys
from pathlib import Path

# Add parent directory to path to import app modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config.settings import Settings
from app.services.chroma_vector_store import ChromaVectorStore
from app.services.embedding_service import OllamaEmbedding
from app.services.csv_loader import CSVLoader
import pandas as pd

logger = logging.getLogger(__name__)


class DataIngester:
    """Handles ingestion from various data sources to ChromaDB."""

    def __init__(self, settings: Settings = None):
        self.settings = settings or Settings()
        self.vector_store = ChromaVectorStore(self.settings)
        self.embedding_provider = OllamaEmbedding(self.settings)
        self.csv_loader = CSVLoader(
            self.embedding_provider,
            self.vector_store,
            batch_size=self.settings.embedding_batch_size,
        )

    def ingest_from_csv(self, csv_path: str, clear_existing: bool = True) -> int:
        """
        Ingest data from a CSV file.
        
        Args:
            csv_path: Path to CSV file with DETAILED_DESCRIPTION and RESOLUTION columns
            clear_existing: Whether to clear existing data before ingesting
            
        Returns:
            Number of documents ingested
        """
        csv_file = Path(csv_path)
        if not csv_file.exists():
            raise FileNotFoundError(f"CSV file not found: {csv_path}")

        logger.info("Loading CSV from %s", csv_path)
        count = self.csv_loader.load_from_path(csv_file, clear_existing=clear_existing)
        logger.info("Ingested %d records from CSV.", count)
        return count

    def ingest_from_sqlite(
        self,
        db_path: str,
        query: str = None,
        description_col: str = "DETAILED_DESCRIPTION",
        resolution_col: str = "RESOLUTION",
        clear_existing: bool = True,
    ) -> int:
        """
        Ingest data from SQLite database.
        
        Args:
            db_path: Path to SQLite database file
            query: SQL query to fetch data (if None, uses default)
            description_col: Column name for problem/query description
            resolution_col: Column name for solution/resolution
            clear_existing: Whether to clear existing data before ingesting
            
        Returns:
            Number of documents ingested
        """
        import sqlite3

        db_file = Path(db_path)
        if not db_file.exists():
            raise FileNotFoundError(f"SQLite database not found: {db_path}")

        logger.info("Connecting to SQLite: %s", db_path)
        conn = sqlite3.connect(db_path)
        
        if query is None:
            # Auto-detect the first table with both columns
            cursor = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table';"
            )
            tables = cursor.fetchall()
            if not tables:
                raise ValueError("No tables found in SQLite database")
            query = f"SELECT {description_col}, {resolution_col} FROM {tables[0][0]};"
        
        logger.info("Executing SQLite query.")
        df = pd.read_sql_query(query, conn)
        conn.close()

        return self._ingest_from_dataframe(
            df,
            description_col=description_col,
            resolution_col=resolution_col,
            clear_existing=clear_existing,
            source="SQLite",
        )

    def ingest_from_postgres(
        self,
        connection_string: str,
        query: str = None,
        description_col: str = "DETAILED_DESCRIPTION",
        resolution_col: str = "RESOLUTION",
        clear_existing: bool = True,
    ) -> int:
        """
        Ingest data from PostgreSQL database.
        
        Args:
            connection_string: PostgreSQL connection string
                (e.g., "postgresql://user:password@localhost:5432/dbname")
            query: SQL query to fetch data (if None, uses default)
            description_col: Column name for problem/query description
            resolution_col: Column name for solution/resolution
            clear_existing: Whether to clear existing data before ingesting
            
        Returns:
            Number of documents ingested
        """
        import psycopg2

        logger.info("Connecting to PostgreSQL.")
        try:
            conn = psycopg2.connect(connection_string)
        except psycopg2.OperationalError as e:
            raise ConnectionError(f"Failed to connect to PostgreSQL: {e}")

        if query is None:
            # Default: fetch from first table with both columns
            cursor = conn.cursor()
            cursor.execute(
                "SELECT tablename FROM pg_tables WHERE schemaname='public';"
            )
            tables = cursor.fetchall()
            if not tables:
                raise ValueError("No tables found in PostgreSQL")
            query = f"SELECT {description_col}, {resolution_col} FROM {tables[0][0]};"

        logger.info("Executing PostgreSQL query.")
        df = pd.read_sql_query(query, conn)
        conn.close()

        return self._ingest_from_dataframe(
            df,
            description_col=description_col,
            resolution_col=resolution_col,
            clear_existing=clear_existing,
            source="PostgreSQL",
        )

    def ingest_from_mysql(
        self,
        host: str,
        user: str,
        password: str,
        database: str,
        query: str = None,
        description_col: str = "DETAILED_DESCRIPTION",
        resolution_col: str = "RESOLUTION",
        clear_existing: bool = True,
        port: int = 3306,
    ) -> int:
        """
        Ingest data from MySQL/MariaDB database.
        
        Args:
            host: Database host
            user: Database user
            password: Database password
            database: Database name
            query: SQL query to fetch data (if None, uses default)
            description_col: Column name for problem/query description
            resolution_col: Column name for solution/resolution
            clear_existing: Whether to clear existing data before ingesting
            port: Database port (default 3306)
            
        Returns:
            Number of documents ingested
        """
        import mysql.connector

        logger.info("Connecting to MySQL: %s:%s/%s.", host, port, database)
        try:
            conn = mysql.connector.connect(
                host=host,
                user=user,
                password=password,
                database=database,
                port=port,
            )
        except mysql.connector.Error as e:
            raise ConnectionError(f"Failed to connect to MySQL: {e}")

        if query is None:
            # Default: fetch from first table with both columns
            cursor = conn.cursor()
            cursor.execute(
                "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA=%s;",
                (database,),
            )
            tables = cursor.fetchall()
            if not tables:
                raise ValueError("No tables found in MySQL database")
            query = f"SELECT {description_col}, {resolution_col} FROM {tables[0][0]};"

        logger.info("Executing MySQL query.")
        df = pd.read_sql_query(query, conn)
        conn.close()

        return self._ingest_from_dataframe(
            df,
            description_col=description_col,
            resolution_col=resolution_col,
            clear_existing=clear_existing,
            source="MySQL",
        )

    def _ingest_from_dataframe(
        self,
        df: pd.DataFrame,
        description_col: str = "DETAILED_DESCRIPTION",
        resolution_col: str = "RESOLUTION",
        clear_existing: bool = True,
        source: str = "Unknown",
    ) -> int:
        """
        Ingest data from a pandas DataFrame.
        
        Args:
            df: DataFrame with description and resolution columns
            description_col: Column name for descriptions
            resolution_col: Column name for resolutions
            clear_existing: Whether to clear existing data
            source: Source name for logging
            
        Returns:
            Number of documents ingested
        """
        if description_col not in df.columns or resolution_col not in df.columns:
            raise ValueError(
                f"DataFrame must contain '{description_col}' and '{resolution_col}' columns. "
                f"Found: {list(df.columns)}"
            )

        logger.info("Processing %d records from %s.", len(df), source)

        if clear_existing:
            logger.info("Clearing existing data.")
            self.vector_store.clear()

        # Prepare data
        descriptions = df[description_col].astype(str).tolist()
        resolutions = df[resolution_col].astype(str).tolist()
        ids = [f"{i:04d}" for i in range(len(descriptions))]
        metadatas = [{"resolution": res} for res in resolutions]

        # Generate embeddings
        logger.info("Generating embeddings.")
        embeddings = self.embedding_provider.embed_texts(descriptions)

        # Ingest to ChromaDB
        logger.info("Ingesting to ChromaDB.")
        count = self.vector_store.add_documents(
            ids=ids,
            documents=descriptions,
            embeddings=embeddings,
            metadatas=metadatas,
        )

        logger.info("Successfully ingested %d records to ChromaDB.", count)
        return count

    def get_status(self) -> dict:
        """Get current ingestion status."""
        return {
            "collection_name": self.settings.chroma_collection,
            "document_count": self.vector_store.count(),
            "chroma_url": self.vector_store._settings.chroma_url,
        }


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    parser = argparse.ArgumentParser(
        description="Ingest data into ChromaDB from CSV or database sources"
    )

    subparsers = parser.add_subparsers(dest="source", help="Data source type")

    # CSV subcommand
    csv_parser = subparsers.add_parser("csv", help="Ingest from CSV file")
    csv_parser.add_argument("path", help="Path to CSV file")
    csv_parser.add_argument(
        "--no-clear",
        action="store_true",
        help="Don't clear existing data (append instead)",
    )

    # SQLite subcommand
    sqlite_parser = subparsers.add_parser("sqlite", help="Ingest from SQLite")
    sqlite_parser.add_argument("path", help="Path to SQLite database file")
    sqlite_parser.add_argument(
        "--query", help="Custom SQL query (optional)"
    )
    sqlite_parser.add_argument(
        "--description-col",
        default="DETAILED_DESCRIPTION",
        help="Column name for descriptions",
    )
    sqlite_parser.add_argument(
        "--resolution-col",
        default="RESOLUTION",
        help="Column name for resolutions",
    )
    sqlite_parser.add_argument(
        "--no-clear",
        action="store_true",
        help="Don't clear existing data",
    )

    # PostgreSQL subcommand
    postgres_parser = subparsers.add_parser("postgres", help="Ingest from PostgreSQL")
    postgres_parser.add_argument(
        "connection_string",
        help="PostgreSQL connection string (postgresql://user:password@host:port/dbname)",
    )
    postgres_parser.add_argument(
        "--query", help="Custom SQL query (optional)"
    )
    postgres_parser.add_argument(
        "--description-col",
        default="DETAILED_DESCRIPTION",
        help="Column name for descriptions",
    )
    postgres_parser.add_argument(
        "--resolution-col",
        default="RESOLUTION",
        help="Column name for resolutions",
    )
    postgres_parser.add_argument(
        "--no-clear",
        action="store_true",
        help="Don't clear existing data",
    )

    # MySQL subcommand
    mysql_parser = subparsers.add_parser("mysql", help="Ingest from MySQL/MariaDB")
    mysql_parser.add_argument("--host", required=True, help="Database host")
    mysql_parser.add_argument("--user", required=True, help="Database user")
    mysql_parser.add_argument("--password", required=True, help="Database password")
    mysql_parser.add_argument("--database", required=True, help="Database name")
    mysql_parser.add_argument("--port", type=int, default=3306, help="Database port")
    mysql_parser.add_argument(
        "--query", help="Custom SQL query (optional)"
    )
    mysql_parser.add_argument(
        "--description-col",
        default="DETAILED_DESCRIPTION",
        help="Column name for descriptions",
    )
    mysql_parser.add_argument(
        "--resolution-col",
        default="RESOLUTION",
        help="Column name for resolutions",
    )
    mysql_parser.add_argument(
        "--no-clear",
        action="store_true",
        help="Don't clear existing data",
    )

    # Status subcommand
    status_parser = subparsers.add_parser("status", help="Show ingest status")

    args = parser.parse_args()

    if not args.source:
        parser.print_help()
        sys.exit(1)

    try:
        ingester = DataIngester()

        if args.source == "csv":
            ingester.ingest_from_csv(
                args.path,
                clear_existing=not args.no_clear,
            )

        elif args.source == "sqlite":
            ingester.ingest_from_sqlite(
                args.path,
                query=args.query,
                description_col=args.description_col,
                resolution_col=args.resolution_col,
                clear_existing=not args.no_clear,
            )

        elif args.source == "postgres":
            ingester.ingest_from_postgres(
                args.connection_string,
                query=args.query,
                description_col=args.description_col,
                resolution_col=args.resolution_col,
                clear_existing=not args.no_clear,
            )

        elif args.source == "mysql":
            ingester.ingest_from_mysql(
                host=args.host,
                user=args.user,
                password=args.password,
                database=args.database,
                port=args.port,
                query=args.query,
                description_col=args.description_col,
                resolution_col=args.resolution_col,
                clear_existing=not args.no_clear,
            )

        elif args.source == "status":
            status = ingester.get_status()
            logger.info("ChromaDB collection: %s", status["collection_name"])
            logger.info("ChromaDB documents: %d", status["document_count"])
            logger.info("ChromaDB URL: %s", status["chroma_url"])

    except Exception as e:
        logger.exception("Ingestion failed: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()
