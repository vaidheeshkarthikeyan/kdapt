"""
Helper script to complete the prompt externalization migration.

This script provides the code patterns needed to complete the migration
of all hardcoded prompts to external files.

Run this after reviewing PROMPT_MIGRATION_GUIDE.md
"""

# Mapping of files to their prompt variables and corresponding text files
MIGRATION_MAP = {
    "src/pipelines/generation/utils/sql.py": [
        {
            "variable": "TEXT_TO_SQL_RULES",
            "prompt_file": "generation/sql/text_to_sql_rules.txt",
            "needs_formatting": False,
        },
        {
            "variable": "sql_generation_system_prompt",
            "prompt_file": "generation/sql/sql_generation_system.txt",
            "needs_formatting": True,  # Uses {TEXT_TO_SQL_RULES}
            "format_vars": ["TEXT_TO_SQL_RULES"],
        },
        {
            "variable": "calculated_field_instructions",
            "prompt_file": "generation/sql/calculated_field_instructions.txt",
            "needs_formatting": False,
        },
        {
            "variable": "metric_instructions",
            "prompt_file": "generation/sql/metric_instructions.txt",
            "needs_formatting": False,
        },
        {
            "variable": "json_field_instructions",
            "prompt_file": "generation/sql/json_field_instructions.txt",
            "needs_formatting": False,
        },
        {
            "variable": "sql_samples_instructions",
            "prompt_file": "generation/sql/sql_samples_instructions.txt",
            "needs_formatting": False,
        },
    ],
    "src/pipelines/generation/utils/chart.py": [
        {
            "variable": "chart_generation_instructions",
            "prompt_file": "generation/chart/chart_generation_instructions.txt",
            "needs_formatting": False,
        },
    ],
    "src/pipelines/generation/intent_classification.py": [
        {
            "variable": "intent_classification_system_prompt",
            "prompt_file": "generation/intent_classification_system.txt",
            "needs_formatting": False,
        },
    ],
    "src/pipelines/generation/misleading_assistance.py": [
        {
            "variable": "misleading_assistance_system_prompt",
            "prompt_file": "generation/misleading_assistance_system.txt",
            "needs_formatting": False,
        },
    ],
    "src/pipelines/generation/question_recommendation.py": [
        {
            "variable": "system_prompt",
            "prompt_file": "generation/question_recommendation_system.txt",
            "needs_formatting": False,
        },
    ],
    "src/pipelines/generation/relationship_recommendation.py": [
        {
            "variable": "system_prompt",
            "prompt_file": "generation/relationship_recommendation_system.txt",
            "needs_formatting": False,
        },
    ],
    "src/pipelines/generation/semantics_description.py": [
        {
            "variable": "system_prompt",
            "prompt_file": "generation/semantics_description_system.txt",
            "needs_formatting": False,
        },
    ],
    "src/pipelines/generation/sql_answer.py": [
        {
            "variable": "sql_to_answer_system_prompt",
            "prompt_file": "generation/sql_answer_system.txt",
            "needs_formatting": False,
        },
    ],
    "src/pipelines/generation/sql_correction.py": [
        {
            "variable": "sql_correction_system_prompt",
            "prompt_file": "generation/sql_correction_system.txt",
            "needs_formatting": True,  # Uses {TEXT_TO_SQL_RULES}
            "format_vars": ["TEXT_TO_SQL_RULES"],
        },
    ],
    "src/pipelines/generation/sql_diagnosis.py": [
        {
            "variable": "sql_diagnosis_system_prompt",
            "prompt_file": "generation/sql_diagnosis_system.txt",
            "needs_formatting": False,
        },
    ],
    "src/pipelines/generation/sql_question.py": [
        {
            "variable": "sql_question_system_prompt",
            "prompt_file": "generation/sql_question_system.txt",
            "needs_formatting": False,
        },
    ],
    "src/pipelines/generation/data_assistance.py": [
        {
            "variable": "data_assistance_system_prompt",
            "prompt_file": "generation/data_assistance_system.txt",
            "needs_formatting": False,
        },
    ],
    "src/pipelines/generation/sql_regeneration.py": [
        {
            "variable": "sql_regeneration_system_prompt",
            "prompt_file": "generation/sql_regeneration_system.txt",
            "needs_formatting": True,  # Uses {TEXT_TO_SQL_RULES}
            "format_vars": ["TEXT_TO_SQL_RULES"],
        },
    ],
    "src/pipelines/generation/chart_generation.py": [
        {
            "variable": "chart_generation_system_prompt",
            "prompt_file": "generation/chart_generation_system.txt",
            "needs_formatting": True,  # Uses {chart_generation_instructions}
            "format_vars": ["chart_generation_instructions"],
        },
    ],
    "src/pipelines/generation/chart_adjustment.py": [
        {
            "variable": "chart_adjustment_system_prompt",
            "prompt_file": "generation/chart_adjustment_system.txt",
            "needs_formatting": True,  # Uses {chart_generation_instructions}
            "format_vars": ["chart_generation_instructions"],
        },
    ],
    "src/pipelines/generation/user_guide_assistance.py": [
        {
            "variable": "user_guide_assistance_system_prompt",
            "prompt_file": "generation/user_guide_assistance_system.txt",
            "needs_formatting": False,
        },
    ],
}


def generate_migration_code():
    """Generate code snippets for each file migration."""
    
    print("=" * 80)
    print("PROMPT MIGRATION CODE GENERATOR")
    print("=" * 80)
    print()
    
    for file_path, prompts in MIGRATION_MAP.items():
        print(f"\n{'='*80}")
        print(f"FILE: {file_path}")
        print(f"{'='*80}\n")
        
        # Import statement
        print("1. Add import at top of file:")
        print("-" * 40)
        print("from src.utils.prompt_loader import load_prompt")
        print()
        
        # For each prompt in the file
        for prompt_info in prompts:
            var_name = prompt_info["variable"]
            prompt_file = prompt_info["prompt_file"]
            needs_formatting = prompt_info.get("needs_formatting", False)
            format_vars = prompt_info.get("format_vars", [])
            
            print(f"2. Replace '{var_name}' definition:")
            print("-" * 40)
            
            if not needs_formatting:
                # Simple case - no formatting needed
                print(f"""
# Keep original as fallback
_{var_name.upper()}_FALLBACK = {var_name}

# Load from file
{var_name} = load_prompt(
    "{prompt_file}",
    fallback=_{var_name.upper()}_FALLBACK
)
""")
            else:
                # Complex case - needs formatting with other variables
                print(f"""
# Keep original as fallback (without formatting)
_{var_name.upper()}_FALLBACK = \"\"\"
[COPY ORIGINAL PROMPT CONTENT HERE WITHOUT f-string]
\"\"\"

# Load from file
_{var_name}_template = load_prompt(
    "{prompt_file}",
    fallback=_{var_name.upper()}_FALLBACK
)

# Format with required variables
{var_name} = _{var_name}_template.format(
    {', '.join([f'{v}={v}' for v in format_vars])}
)
""")
            print()
    
    print("\n" + "=" * 80)
    print("NOTES:")
    print("=" * 80)
    print("""
1. For prompts with f-strings (e.g., f"...{variable}..."):
   - Remove the f-string syntax from the fallback
   - Use .format() after loading
   - Ensure dependent variables are loaded first

2. Order matters:
   - TEXT_TO_SQL_RULES must be loaded before sql_generation_system_prompt
   - chart_generation_instructions must be loaded before chart_generation_system_prompt

3. Test after each file migration to catch issues early

4. The fallback ensures backward compatibility if prompt files are missing
""")


if __name__ == "__main__":
    generate_migration_code()
