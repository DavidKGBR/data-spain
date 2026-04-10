"""
Schema Validator — Validates data schemas for the data-spain pipeline.

Ensures that DataFrames produced by the INE API client or read from
the medallion layers conform to expected column names and types.
"""

import logging
import sys

import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


# ------------------------------------------------------------------
# Expected schemas per layer
# ------------------------------------------------------------------

BRONZE_EPA_SCHEMA = {
    "required_columns": [
        "Nombre",
        "FK_Periodo",
    ],
    "description": "Raw EPA data from INE API (bronze layer)",
}

SILVER_LABOR_SCHEMA = {
    "required_columns": [
        "periodo",
        "comunidad_autonoma",
        "tasa_desempleo",
        "ingestion_timestamp",
        "source_system",
    ],
    "types": {
        "tasa_desempleo": "float64",
    },
    "description": "Cleaned labour data (silver layer)",
}

GOLD_ARAGON_SCHEMA = {
    "required_columns": [
        "periodo",
        "comunidad_autonoma",
        "tasa_desempleo",
        "tasa_empleo",
        "yoy_change",
    ],
    "types": {
        "tasa_desempleo": "float64",
        "tasa_empleo": "float64",
        "yoy_change": "float64",
    },
    "description": "Aragón employment aggregation (gold layer)",
}


class SchemaValidationError(Exception):
    """Raised when a DataFrame does not conform to the expected schema."""


def validate_schema(df: pd.DataFrame, schema: dict, layer: str) -> bool:
    """
    Validate that a DataFrame matches the given schema definition.

    Parameters
    ----------
    df : pd.DataFrame
        The data to validate.
    schema : dict
        Schema definition with 'required_columns' and optional 'types'.
    layer : str
        Human-readable layer name for log messages.

    Returns
    -------
    bool
        True if validation passes.

    Raises
    ------
    SchemaValidationError
        If any check fails.
    """
    logger.info("Validating schema for layer: %s", layer)

    # Check required columns
    required = set(schema.get("required_columns", []))
    actual = set(df.columns)
    missing = required - actual
    if missing:
        raise SchemaValidationError(
            f"[{layer}] Missing columns: {sorted(missing)}"
        )

    # Check types
    for col, expected_type in schema.get("types", {}).items():
        if col in df.columns:
            actual_type = str(df[col].dtype)
            if actual_type != expected_type:
                raise SchemaValidationError(
                    f"[{layer}] Column '{col}' expected type "
                    f"'{expected_type}', got '{actual_type}'"
                )

    # Check non-empty
    if df.empty:
        raise SchemaValidationError(f"[{layer}] DataFrame is empty")

    logger.info(
        "Schema validation passed for %s — %d rows, %d columns",
        layer,
        len(df),
        len(df.columns),
    )
    return True


if __name__ == "__main__":
    # Quick self-test with sample data
    sample = pd.DataFrame(
        {
            "periodo": ["2024Q1", "2024Q2"],
            "comunidad_autonoma": ["Aragón", "Aragón"],
            "tasa_desempleo": [8.5, 8.2],
            "ingestion_timestamp": ["2024-01-01", "2024-04-01"],
            "source_system": ["INE", "INE"],
        }
    )
    try:
        validate_schema(sample, SILVER_LABOR_SCHEMA, "silver")
        print("All schema checks passed.")
    except SchemaValidationError as e:
        print(f"Validation failed: {e}", file=sys.stderr)
        sys.exit(1)
