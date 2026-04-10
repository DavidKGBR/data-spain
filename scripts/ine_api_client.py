"""
INE API Client — Cliente para la API pública del Instituto Nacional de Estadística.

Base URL: https://servicios.ine.es/wstempus/js/ES
No authentication required.
"""

import logging
import os
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

# INE codes
OPERACION_EPA = 30          # Encuesta de Población Activa
OPERACION_AFILIADOS = 35    # Afiliados a la Seguridad Social
CODIGO_ARAGON = "04"        # Comunidad Autónoma de Aragón


class IneApiError(Exception):
    """Custom exception for INE API errors."""


class IneApiClient:
    """Client for the Spanish National Statistics Institute (INE) REST API."""

    def __init__(self, base_url: str | None = None, max_retries: int = 3):
        self.base_url = (
            base_url
            or os.getenv("INE_API_BASE_URL")
            or "https://servicios.ine.es/wstempus/js/ES"
        )
        self.max_retries = max_retries
        self.session = requests.Session()

    # ------------------------------------------------------------------
    # Core HTTP helper with exponential back-off
    # ------------------------------------------------------------------

    def _get(self, endpoint: str) -> list | dict:
        """Execute GET with retry logic (exponential back-off)."""
        url = f"{self.base_url}/{endpoint}"

        for attempt in range(1, self.max_retries + 1):
            try:
                logger.info(
                    "Request attempt %d/%d — GET %s",
                    attempt,
                    self.max_retries,
                    url,
                )
                response = self.session.get(url, timeout=60)
                logger.info(
                    "Response — status=%d, size=%d bytes",
                    response.status_code,
                    len(response.content),
                )
                response.raise_for_status()
                return response.json()

            except requests.exceptions.HTTPError as exc:
                if response.status_code == 429 or response.status_code >= 500:
                    wait = 2**attempt
                    logger.warning(
                        "Retryable error %d — waiting %ds before retry",
                        response.status_code,
                        wait,
                    )
                    time.sleep(wait)
                    continue
                raise IneApiError(
                    f"HTTP {response.status_code} for {url}: {response.text}"
                ) from exc

            except requests.exceptions.RequestException as exc:
                wait = 2**attempt
                logger.warning(
                    "Connection error — waiting %ds before retry: %s",
                    wait,
                    exc,
                )
                time.sleep(wait)

        raise IneApiError(
            f"Failed after {self.max_retries} retries: GET {url}"
        )

    # ------------------------------------------------------------------
    # Public endpoints
    # ------------------------------------------------------------------

    def get_operaciones(self) -> pd.DataFrame:
        """GET /OPERACIONES_DISPONIBLES — list available statistical operations."""
        data = self._get("OPERACIONES_DISPONIBLES")
        return pd.DataFrame(data)

    def get_tablas_operacion(self, operacion_id: int) -> pd.DataFrame:
        """GET /TABLAS_OPERACION/{id} — tables for a given operation."""
        data = self._get(f"TABLAS_OPERACION/{operacion_id}")
        return pd.DataFrame(data)

    def get_datos_tabla(self, tabla_id: int) -> pd.DataFrame:
        """GET /DATOS_TABLA/{id} — raw data for a specific table."""
        data = self._get(f"DATOS_TABLA/{tabla_id}")
        if not data:
            logger.warning("Empty response for tabla %d", tabla_id)
            return pd.DataFrame()
        return pd.json_normalize(data)

    # ------------------------------------------------------------------
    # Domain-specific helpers
    # ------------------------------------------------------------------

    def get_epa_data(self) -> pd.DataFrame:
        """Fetch EPA (labour force survey) tables for operation 30."""
        logger.info("Fetching EPA tables (operación %d)", OPERACION_EPA)
        return self.get_tablas_operacion(OPERACION_EPA)

    def get_afiliados_data(self) -> pd.DataFrame:
        """Fetch Social Security affiliate tables for operation 35."""
        logger.info(
            "Fetching Afiliados tables (operación %d)", OPERACION_AFILIADOS
        )
        return self.get_tablas_operacion(OPERACION_AFILIADOS)

    def get_aragon_labor_data(self) -> pd.DataFrame:
        """
        Fetch EPA table data and filter for Aragón (code 04).

        Returns a DataFrame with labour-market indicators for the
        Aragón autonomous community.
        """
        logger.info("Fetching Aragón labour data (code=%s)", CODIGO_ARAGON)

        # Get available EPA tables first
        tablas = self.get_tablas_operacion(OPERACION_EPA)
        if tablas.empty:
            raise IneApiError("No tables returned for EPA operation")

        # Use the first available table as entry point
        primera_tabla_id = tablas.iloc[0].get("Id") or tablas.iloc[0].get("id")
        if primera_tabla_id is None:
            raise IneApiError("Could not determine table ID from EPA tables")

        logger.info("Downloading data for table %s", primera_tabla_id)
        datos = self.get_datos_tabla(int(primera_tabla_id))

        if datos.empty:
            logger.warning("No data returned for table %s", primera_tabla_id)
            return datos

        # Filter for Aragón — the INE encodes autonomous communities in the
        # dimension values; look for code "04" in any string column.
        text_cols = datos.select_dtypes(include=["object"]).columns
        mask = pd.Series(False, index=datos.index)
        for col in text_cols:
            mask = mask | datos[col].astype(str).str.contains(
                CODIGO_ARAGON, na=False
            )

        aragon_df = datos[mask].copy()
        logger.info(
            "Aragón filter: %d / %d rows retained",
            len(aragon_df),
            len(datos),
        )
        return aragon_df


# ======================================================================
# Demo usage
# ======================================================================

if __name__ == "__main__":
    client = IneApiClient()

    print("=" * 60)
    print("INE API Client — Demo")
    print("=" * 60)

    # 1. List available operations (first 10)
    print("\n--- Operaciones disponibles (primeras 10) ---")
    ops = client.get_operaciones()
    print(ops.head(10).to_string(index=False))

    # 2. Fetch EPA tables
    print("\n--- Tablas EPA (Encuesta de Población Activa) ---")
    epa_tables = client.get_epa_data()
    print(epa_tables.head(5).to_string(index=False))

    # 3. Save sample CSV
    sample_dir = Path(__file__).resolve().parent.parent / "sample_data"
    sample_dir.mkdir(exist_ok=True)

    sample_path = sample_dir / f"epa_tables_{datetime.now():%Y%m%d_%H%M%S}.csv"
    epa_tables.to_csv(sample_path, index=False)
    print(f"\nSample saved to {sample_path}")
