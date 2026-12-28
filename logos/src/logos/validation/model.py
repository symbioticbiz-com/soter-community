from pathlib import Path

from logos.logger import Logger
from logos.pipeline import run_pipeline

def validate_model_in_memory(model_path: str, verbose: bool = False) -> bool:
    """
    Validates SOTER/Logos model file in memory.
    Runs style checks (linter), recursive loading, semantic checks, and graph building.
    Does NOT output any SQLite, Kuzu, SVG, or JSON model files.

    Returns True if model is valid (no errors), False otherwise.
    """
    path = Path(model_path)
    if not path.exists():
        print(f"Error: Model file does not exist: {model_path}")
        return False

    logger = Logger(
        lang="en",
        verbosity="normal" if not verbose else "verbose",
        log_file=None,
    )

    try:
        run_pipeline(
            str(path.resolve()),
            logger=logger,
            dry_run=True,
            save_final=False,
            save_sqlite=False,
            save_kuzu=False,
            save_json=False,
            save_manifest=False,
            save_element_hierarchy=False,
            source_uuid_injection=False,
            source_commit_info=False,
            run_result_info=False,
            source_comment_injection=False,
            source_beautification=False
        )
        return True
    except Exception as e:
        if verbose:
            import traceback
            traceback.print_exc()
        else:
            print(f"Validation Error: {e}")
        return False
