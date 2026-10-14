# Prompt Externalization Migration Guide

## Overview

This guide documents the migration of hardcoded prompt strings to external text files for easier modification without recompilation.

## Changes Made

### 1. Created Prompt Loader Utility

- **File**: `src/utils/prompt_loader.py`
- **Purpose**: Centralized prompt loading with caching and fallback support
- **Key Features**:
  - Singleton pattern for global access
  - Memory caching for performance
  - Fallback to hardcoded defaults if files missing
  - Hot-reload capability

### 2. Created Prompts Directory Structure

```
prompts/
├── README.md                                    # Documentation
├── generation/
│   ├── intent_classification_system.txt
│   ├── misleading_assistance_system.txt
│   ├── question_recommendation_system.txt
│   ├── relationship_recommendation_system.txt
│   ├── semantics_description_system.txt
│   ├── sql_answer_system.txt
│   ├── sql_correction_system.txt
│   ├── sql_diagnosis_system.txt
│   ├── sql_question_system.txt
│   ├── data_assistance_system.txt
│   ├── sql_regeneration_system.txt
│   ├── chart_generation_system.txt
│   ├── chart_adjustment_system.txt
│   ├── user_guide_assistance_system.txt
│   ├── sql/
│   │   ├── sql_generation_system.txt
│   │   ├── sql_generation_reasoning_system.txt
│   │   ├── text_to_sql_rules.txt
│   │   ├── calculated_field_instructions.txt
│   │   ├── metric_instructions.txt
│   │   ├── json_field_instructions.txt
│   │   └── sql_samples_instructions.txt
│   └── chart/
│       └── chart_generation_instructions.txt
```

### 3. Updated Configuration

- **File**: `src/globals.py`
- **Change**: Added prompt loader initialization in `create_service_container()`

## Migration Pattern

### Before (Hardcoded):

```python
system_prompt = """
### TASK ###
You are a helpful assistant...
"""
```

### After (Externalized with Fallback):

```python
from src.utils.prompt_loader import load_prompt

# Define fallback (keeps existing prompt as backup)
_FALLBACK_PROMPT = """
### TASK ###
You are a helpful assistant...
"""

# Load from file with fallback
system_prompt = load_prompt(
    "generation/my_prompt_system.txt",
    fallback=_FALLBACK_PROMPT
)
```

## Files Requiring Migration

### High Priority (Core SQL Generation)

1. ✅ `src/pipelines/generation/utils/sql.py` - PARTIALLY DONE
   - `sql_generation_reasoning_system_prompt` ✅
   - `TEXT_TO_SQL_RULES` - TODO
   - `sql_generation_system_prompt` - TODO
   - `calculated_field_instructions` - TODO
   - `metric_instructions` - TODO
   - `json_field_instructions` - TODO
   - `sql_samples_instructions` - TODO

2. `src/pipelines/generation/utils/chart.py`
   - `chart_generation_instructions` - TODO

### Generation Pipelines (14 files)

3. `src/pipelines/generation/intent_classification.py`
   - `intent_classification_system_prompt` - TODO

4. `src/pipelines/generation/misleading_assistance.py`
   - `misleading_assistance_system_prompt` - TODO

5. `src/pipelines/generation/question_recommendation.py`
   - `system_prompt` - TODO

6. `src/pipelines/generation/relationship_recommendation.py`
   - `system_prompt` - TODO

7. `src/pipelines/generation/semantics_description.py`
   - `system_prompt` - TODO

8. `src/pipelines/generation/sql_answer.py`
   - `sql_to_answer_system_prompt` - TODO

9. `src/pipelines/generation/sql_correction.py`
   - `sql_correction_system_prompt` - TODO

10. `src/pipelines/generation/sql_diagnosis.py`
    - `sql_diagnosis_system_prompt` - TODO

11. `src/pipelines/generation/sql_question.py`
    - `sql_question_system_prompt` - TODO

12. `src/pipelines/generation/data_assistance.py`
    - `data_assistance_system_prompt` - TODO

13. `src/pipelines/generation/sql_regeneration.py`
    - `sql_regeneration_system_prompt` - TODO

14. `src/pipelines/generation/chart_generation.py`
    - `chart_generation_system_prompt` - TODO

15. `src/pipelines/generation/chart_adjustment.py`
    - `chart_adjustment_system_prompt` - TODO

16. `src/pipelines/generation/user_guide_assistance.py`
    - `user_guide_assistance_system_prompt` - TODO

## Docker Integration

### Dockerfile Updates Needed

Add to `docker/Dockerfile`:

```dockerfile
# Copy prompts directory
COPY prompts/ /app/prompts/
```

### Volume Mounting (Optional)

For development/testing with custom prompts:

```yaml
# docker-compose.yml
volumes:
  - ./prompts:/app/prompts:ro
```

## Testing Checklist

After completing migration:

- [ ] All pipeline files import `load_prompt`
- [ ] All hardcoded prompts replaced with `load_prompt()` calls
- [ ] Fallback prompts defined for all loads
- [ ] Docker build includes prompts directory
- [ ] Test all generation pipelines work
- [ ] Test with missing prompt files (should use fallbacks)
- [ ] Test with modified prompt files (should load new content)
- [ ] Verify no import errors
- [ ] Run existing test suites

## Benefits

1. **No Recompilation**: Edit `.txt` files and restart Docker
2. **Version Control**: Track prompt changes separately from code
3. **A/B Testing**: Easy to swap prompt variations
4. **Collaboration**: Non-developers can modify prompts
5. **Backward Compatible**: Fallbacks ensure system works if files missing

## Rollback Plan

If issues arise:

1. Fallback prompts ensure system continues working
2. Can revert code changes to remove `load_prompt()` calls
3. Prompts directory can be safely deleted (fallbacks will be used)

## Next Steps

1. Complete remaining file migrations (see list above)
2. Update Dockerfile to copy prompts directory
3. Test all pipelines
4. Update deployment documentation
5. Train team on prompt modification workflow

## Notes

- Template variables (e.g., `{TEXT_TO_SQL_RULES}`) in prompts need special handling
- Some prompts use f-strings for variable interpolation - these need to be loaded and then formatted
- Chart generation system prompt references `chart_generation_instructions` - needs to be loaded first
