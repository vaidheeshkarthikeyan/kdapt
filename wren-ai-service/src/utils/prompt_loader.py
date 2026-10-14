"""
Prompt Loader Utility

This module provides functionality to load prompt templates from external text files.
Prompts are cached in memory after first load for performance.

Usage:
    from src.utils.prompt_loader import PromptLoader

    loader = PromptLoader()
    prompt = loader.get_prompt("generation/intent_classification_system.txt")
"""

import logging
import os
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger("wren-ai-service")


class PromptLoader:
    """
    Loads and caches prompt templates from text files.

    Prompts are loaded from the prompts/ directory at the project root.
    If a prompt file is not found, a warning is logged and None is returned.
    """

    _instance: Optional["PromptLoader"] = None
    _prompts_cache: Dict[str, str] = {}
    _prompts_dir: Optional[Path] = None

    def __new__(cls, prompts_dir: Optional[str] = None):
        """Singleton pattern to ensure only one instance exists."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialize(prompts_dir)
        return cls._instance

    def _initialize(self, prompts_dir: Optional[str] = None):
        """Initialize the prompt loader with the prompts directory."""
        # Priority: explicit argument > PROMPTS_DIR env var > default project_root/prompts
        source = "default"
        chosen_dir: Optional[str] = None
        if prompts_dir:
            chosen_dir = prompts_dir
            source = "argument"
        else:
            env_dir = os.getenv("PROMPTS_DIR")
            if env_dir:
                chosen_dir = env_dir
                source = "env:PROMPTS_DIR"
            else:
                # Default to prompts/ directory at project root
                # Assuming src/utils/prompt_loader.py, go up 2 levels to project root
                project_root = Path(__file__).parent.parent.parent
                service_prompts_dir = project_root / "prompts"
                workspace_prompts_dir = project_root.parent / "prompts"

                if service_prompts_dir.exists():
                    chosen_dir = str(service_prompts_dir)
                    source = "default:service_root"
                elif workspace_prompts_dir.exists():
                    chosen_dir = str(workspace_prompts_dir)
                    source = "default:workspace_root"
                else:
                    chosen_dir = str(service_prompts_dir)
                    source = "default"

        self._prompts_dir = Path(chosen_dir)

        if not self._prompts_dir.exists():
            logger.warning(
                f"Prompts directory not found at {self._prompts_dir} (source={source}). "
                "Prompts will need to use fallback defaults."
            )
        else:
            logger.info(f"Prompts directory initialized at {self._prompts_dir} (source={source})")

    def get_prompt(
        self,
        prompt_path: str,
        fallback: Optional[str] = None,
        cache: bool = True
    ) -> str:
        """
        Load a prompt from a text file.

        Args:
            prompt_path: Relative path to the prompt file (e.g., "generation/sql/text_to_sql_rules.txt")
            fallback: Optional fallback prompt string if file not found
            cache: Whether to cache the loaded prompt (default: True)

        Returns:
            The prompt text content, or fallback if file not found

        Raises:
            FileNotFoundError: If prompt file not found and no fallback provided
        """
        # Allow runtime override to bypass cache entirely
        reload_always = os.getenv("PROMPT_RELOAD_ALWAYS", "false").lower() in {"1", "true", "yes"}

        # Check cache first
        if cache and not reload_always and prompt_path in self._prompts_cache:
            logger.debug(f"Using cached prompt: {prompt_path}")
            return self._prompts_cache[prompt_path]

        # Construct full path
        full_path = self._prompts_dir / prompt_path

        # Try to load from file
        if full_path.exists():
            try:
                with open(full_path, "r", encoding="utf-8") as f:
                    content = f.read()

                # Cache the content
                if cache and not reload_always:
                    self._prompts_cache[prompt_path] = content

                logger.info(f"✓ Successfully loaded prompt from file: {prompt_path} ({len(content)} chars, reload_always={reload_always})")
                return content
            except Exception as e:
                logger.error(f"❌ Error reading prompt file {full_path}: {e}")
                if fallback is not None:
                    logger.warning(f"⚠ USING FALLBACK PROMPT for {prompt_path} due to read error")
                    return fallback
                raise
        else:
            # File not found
            if fallback is not None:
                logger.warning(
                    f"⚠ USING FALLBACK PROMPT for {prompt_path} - File not found: {full_path}"
                )
                # Cache the fallback
                if cache:
                    self._prompts_cache[prompt_path] = fallback
                return fallback
            else:
                error_msg = f"Prompt file not found: {full_path} and no fallback provided"
                logger.error(error_msg)
                raise FileNotFoundError(error_msg)

    def reload_prompt(self, prompt_path: str) -> str:
        """
        Reload a prompt from disk, bypassing the cache.

        Args:
            prompt_path: Relative path to the prompt file

        Returns:
            The reloaded prompt text content
        """
        # Remove from cache if exists
        if prompt_path in self._prompts_cache:
            del self._prompts_cache[prompt_path]

        # Load fresh from disk
        return self.get_prompt(prompt_path, cache=True)

    def clear_cache(self):
        """Clear all cached prompts."""
        self._prompts_cache.clear()
        logger.info("Prompt cache cleared")

    def get_prompts_dir(self) -> Path:
        """Get the prompts directory path."""
        return self._prompts_dir

    @classmethod
    def reset_instance(cls):
        """Reset the singleton instance (useful for testing)."""
        cls._instance = None
        cls._prompts_cache.clear()


# Global instance for convenience
_global_loader: Optional[PromptLoader] = None


def initialize_prompt_loader(prompts_dir: Optional[str] = None) -> PromptLoader:
    """
    Initialize the global prompt loader instance.

    Args:
        prompts_dir: Optional custom prompts directory path

    Returns:
        The initialized PromptLoader instance
    """
    global _global_loader
    _global_loader = PromptLoader(prompts_dir)
    return _global_loader


def get_prompt_loader() -> PromptLoader:
    """
    Get the global prompt loader instance.

    Returns:
        The PromptLoader instance

    Raises:
        RuntimeError: If loader not initialized
    """
    global _global_loader
    if _global_loader is None:
        # Auto-initialize with defaults
        _global_loader = PromptLoader()
    return _global_loader


def load_prompt(prompt_path: str, fallback: Optional[str] = None) -> str:
    """
    Convenience function to load a prompt using the global loader.

    Args:
        prompt_path: Relative path to the prompt file
        fallback: Optional fallback prompt string if file not found

    Returns:
        The prompt text content
    """
    loader = get_prompt_loader()
    return loader.get_prompt(prompt_path, fallback=fallback)
