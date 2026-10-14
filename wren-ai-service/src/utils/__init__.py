"""
Utilities package for wren-ai-service.

This package contains utility modules for the application.
"""

# Import everything from parent utils.py module using importlib to avoid circular import
import importlib.util
import sys
from pathlib import Path

# Load utils.py from parent directory
utils_path = Path(__file__).parent.parent / "utils.py"
spec = importlib.util.spec_from_file_location("src.utils_module", utils_path)
utils_module = importlib.util.module_from_spec(spec)
sys.modules["src.utils_module"] = utils_module  # Register in sys.modules
spec.loader.exec_module(utils_module)

# Re-export everything from utils.py
CustomFormatter = utils_module.CustomFormatter
setup_custom_logger = utils_module.setup_custom_logger
load_env_vars = utils_module.load_env_vars
remove_trailing_slash = utils_module.remove_trailing_slash
init_langfuse = utils_module.init_langfuse
trace_metadata = utils_module.trace_metadata
trace_cost = utils_module.trace_cost
fetch_wren_ai_docs = utils_module.fetch_wren_ai_docs
extract_braces_content = utils_module.extract_braces_content

# Ensure all exported functions have proper __module__ attribute
for name in ["CustomFormatter", "setup_custom_logger", "load_env_vars", 
             "remove_trailing_slash", "init_langfuse", "trace_metadata", 
             "trace_cost", "fetch_wren_ai_docs", "extract_braces_content"]:
    obj = globals()[name]
    if hasattr(obj, "__module__"):
        obj.__module__ = "src.utils"

# Import from prompt_loader submodule
from .prompt_loader import (
    PromptLoader,
    initialize_prompt_loader,
    get_prompt_loader,
    load_prompt,
)

__all__ = [
    # From utils.py
    "CustomFormatter",
    "setup_custom_logger",
    "load_env_vars",
    "remove_trailing_slash",
    "init_langfuse",
    "trace_metadata",
    "trace_cost",
    "fetch_wren_ai_docs",
    "extract_braces_content",
    # From prompt_loader
    "PromptLoader",
    "initialize_prompt_loader",
    "get_prompt_loader",
    "load_prompt",
]
