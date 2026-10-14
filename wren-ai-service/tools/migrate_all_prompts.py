"""
Complete migration script for all remaining pipeline files.
This systematically updates all hardcoded prompts to use load_prompt().
"""

import re
from pathlib import Path

# Base directory
BASE_DIR = Path("c:/KDAPT/WrenAI-main/wren-ai-service/src/pipelines/generation")

# Migration configurations
MIGRATIONS = [
    {
        "file": "utils/chart.py",
        "imports_to_add": "from src.utils.prompt_loader import load_prompt",
        "replacements": [
            {
                "pattern": r'chart_generation_instructions = """[\s\S]*?}}\n"""',
                "fallback_var": "_CHART_GENERATION_INSTRUCTIONS_FALLBACK",
                "var_name": "chart_generation_instructions",
                "prompt_file": "generation/chart/chart_generation_instructions.txt",
            }
        ]
    },
    {
        "file": "intent_classification.py",
        "imports_to_add": "from src.utils.prompt_loader import load_prompt",
        "replacements": [
            {
                "pattern": r'intent_classification_system_prompt = """[\s\S]*?}}\n"""',
                "fallback_var": "_INTENT_CLASSIFICATION_SYSTEM_FALLBACK",
                "var_name": "intent_classification_system_prompt",
                "prompt_file": "generation/intent_classification_system.txt",
            }
        ]
    },
    {
        "file": "misleading_assistance.py",
        "imports_to_add": "from src.utils.prompt_loader import load_prompt",
        "replacements": [
            {
                "pattern": r'misleading_assistance_system_prompt = """[\s\S]*?Please provide your response in proper Markdown format without ```markdown``` tags.\n"""',
                "fallback_var": "_MISLEADING_ASSISTANCE_SYSTEM_FALLBACK",
                "var_name": "misleading_assistance_system_prompt",
                "prompt_file": "generation/misleading_assistance_system.txt",
            }
        ]
    },
    {
        "file": "question_recommendation.py",
        "imports_to_add": "from src.utils.prompt_loader import load_prompt",
        "replacements": [
            {
                "pattern": r'system_prompt = """[\s\S]*?shuffle the list of categories internally before generating questions to ensure varied selection.\n\n\n"""',
                "fallback_var": "_QUESTION_RECOMMENDATION_SYSTEM_FALLBACK",
                "var_name": "system_prompt",
                "prompt_file": "generation/question_recommendation_system.txt",
            }
        ]
    },
    {
        "file": "relationship_recommendation.py",
        "imports_to_add": "from src.utils.prompt_loader import load_prompt",
        "replacements": [
            {
                "pattern": r'system_prompt = """[\s\S]*?"relationships": \[\]\n}\n"""',
                "fallback_var": "_RELATIONSHIP_RECOMMENDATION_SYSTEM_FALLBACK",
                "var_name": "system_prompt",
                "prompt_file": "generation/relationship_recommendation_system.txt",
            }
        ]
    },
    {
        "file": "semantics_description.py",
        "imports_to_add": "from src.utils.prompt_loader import load_prompt",
        "replacements": [
            {
                "pattern": r'system_prompt = """[\s\S]*?Make sure that the descriptions are concise, informative, and contextually appropriate based on the input provided by the user.\n"""',
                "fallback_var": "_SEMANTICS_DESCRIPTION_SYSTEM_FALLBACK",
                "var_name": "system_prompt",
                "prompt_file": "generation/semantics_description_system.txt",
            }
        ]
    },
    {
        "file": "sql_answer.py",
        "imports_to_add": "from src.utils.prompt_loader import load_prompt",
        "replacements": [
            {
                "pattern": r'sql_to_answer_system_prompt = """[\s\S]*?Please provide your response in proper Markdown stringformat.\n"""',
                "fallback_var": "_SQL_TO_ANSWER_SYSTEM_FALLBACK",
                "var_name": "sql_to_answer_system_prompt",
                "prompt_file": "generation/sql_answer_system.txt",
            }
        ]
    },
    {
        "file": "sql_diagnosis.py",
        "imports_to_add": "from src.utils.prompt_loader import load_prompt",
        "replacements": [
            {
                "pattern": r'sql_diagnosis_system_prompt = """[\s\S]*?"reasoning": <REASONING_STRING>\n}\n"""',
                "fallback_var": "_SQL_DIAGNOSIS_SYSTEM_FALLBACK",
                "var_name": "sql_diagnosis_system_prompt",
                "prompt_file": "generation/sql_diagnosis_system.txt",
            }
        ]
    },
    {
        "file": "sql_question.py",
        "imports_to_add": "from src.utils.prompt_loader import load_prompt",
        "replacements": [
            {
                "pattern": r'sql_question_system_prompt = """[\s\S]*?"question": <QUESTION_STRING_IN_USER_LANGUAGE>\n}\n"""',
                "fallback_var": "_SQL_QUESTION_SYSTEM_FALLBACK",
                "var_name": "sql_question_system_prompt",
                "prompt_file": "generation/sql_question_system.txt",
            }
        ]
    },
    {
        "file": "data_assistance.py",
        "imports_to_add": "from src.utils.prompt_loader import load_prompt",
        "replacements": [
            {
                "pattern": r'data_assistance_system_prompt = """[\s\S]*?Please provide your response in proper Markdown format without ```markdown``` tags.\n"""',
                "fallback_var": "_DATA_ASSISTANCE_SYSTEM_FALLBACK",
                "var_name": "data_assistance_system_prompt",
                "prompt_file": "generation/data_assistance_system.txt",
            }
        ]
    },
    {
        "file": "user_guide_assistance.py",
        "imports_to_add": "from src.utils.prompt_loader import load_prompt",
        "replacements": [
            {
                "pattern": r'user_guide_assistance_system_prompt = """[\s\S]*?Please provide your response in proper Markdown format without ```markdown``` tags.\n"""',
                "fallback_var": "_USER_GUIDE_ASSISTANCE_SYSTEM_FALLBACK",
                "var_name": "user_guide_assistance_system_prompt",
                "prompt_file": "generation/user_guide_assistance_system.txt",
            }
        ]
    },
]

# Special cases with formatting
SPECIAL_MIGRATIONS = [
    {
        "file": "sql_correction.py",
        "imports_to_add": "from src.utils.prompt_loader import load_prompt",
        "pattern": r'sql_correction_system_prompt = f"""[\s\S]*?"sql": <CORRECTED_SQL_QUERY_STRING>\n}}\n"""',
        "fallback_var": "_SQL_CORRECTION_SYSTEM_FALLBACK",
        "var_name": "sql_correction_system_prompt",
        "prompt_file": "generation/sql_correction_system.txt",
        "needs_formatting": True,
        "format_vars": ["TEXT_TO_SQL_RULES"],
    },
    {
        "file": "sql_regeneration.py",
        "imports_to_add": "from src.utils.prompt_loader import load_prompt",
        "pattern": r'sql_regeneration_system_prompt = f"""[\s\S]*?"sql": <SQL_QUERY_STRING>\n}}\n"""',
        "fallback_var": "_SQL_REGENERATION_SYSTEM_FALLBACK",
        "var_name": "sql_regeneration_system_prompt",
        "prompt_file": "generation/sql_regeneration_system.txt",
        "needs_formatting": True,
        "format_vars": ["TEXT_TO_SQL_RULES"],
    },
    {
        "file": "chart_generation.py",
        "imports_to_add": "from src.utils.prompt_loader import load_prompt",
        "pattern": r'chart_generation_system_prompt = f"""[\s\S]*?"chart_schema": <VEGA_LITE_JSON_SCHEMA>\n}}\n"""',
        "fallback_var": "_CHART_GENERATION_SYSTEM_FALLBACK",
        "var_name": "chart_generation_system_prompt",
        "prompt_file": "generation/chart_generation_system.txt",
        "needs_formatting": True,
        "format_vars": ["chart_generation_instructions"],
    },
    {
        "file": "chart_adjustment.py",
        "imports_to_add": "from src.utils.prompt_loader import load_prompt",
        "pattern": r'chart_adjustment_system_prompt = f"""[\s\S]*?"chart_schema": <VEGA_LITE_JSON_SCHEMA>\n}}\n"""',
        "fallback_var": "_CHART_ADJUSTMENT_SYSTEM_FALLBACK",
        "var_name": "chart_adjustment_system_prompt",
        "prompt_file": "generation/chart_adjustment_system.txt",
        "needs_formatting": True,
        "format_vars": ["chart_generation_instructions"],
    },
]


def add_import_if_missing(content, import_line):
    """Add import if not already present."""
    if import_line not in content:
        # Find the last import line
        import_lines = [line for line in content.split('\n') if line.startswith('import ') or line.startswith('from ')]
        if import_lines:
            last_import = import_lines[-1]
            content = content.replace(last_import, f"{last_import}\n{import_line}")
    return content


def migrate_simple_prompt(content, config):
    """Migrate a simple prompt (no formatting needed)."""
    for replacement in config["replacements"]:
        pattern = replacement["pattern"]
        match = re.search(pattern, content, re.DOTALL)
        
        if match:
            original_prompt = match.group(0)
            # Extract just the prompt content
            prompt_content = re.search(r'= """([\s\S]*)"""', original_prompt, re.DOTALL).group(1)
            
            new_code = f'''{replacement["fallback_var"]} = """
{prompt_content}"""

{replacement["var_name"]} = load_prompt(
    "{replacement["prompt_file"]}",
    fallback={replacement["fallback_var"]}
)'''
            
            content = content.replace(original_prompt, new_code)
    
    return content


def migrate_formatted_prompt(content, config):
    """Migrate a prompt that needs formatting."""
    pattern = config["pattern"]
    match = re.search(pattern, content, re.DOTALL)
    
    if match:
        original_prompt = match.group(0)
        # Extract prompt content (remove f-string syntax)
        prompt_content = re.search(r'= f"""([\s\S]*)"""', original_prompt, re.DOTALL).group(1)
        
        format_call = ', '.join([f'{v}={v}' for v in config["format_vars"]])
        
        new_code = f'''{config["fallback_var"]} = """
{prompt_content}"""

_{config["var_name"]}_template = load_prompt(
    "{config["prompt_file"]}",
    fallback={config["fallback_var"]}
)

{config["var_name"]} = _{config["var_name"]}_template.format(
    {format_call}
)'''
        
        content = content.replace(original_prompt, new_code)
    
    return content


def migrate_file(file_path, config, is_special=False):
    """Migrate a single file."""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Add import
        content = add_import_if_missing(content, config["imports_to_add"])
        
        # Apply migrations
        if is_special:
            content = migrate_formatted_prompt(content, config)
        else:
            content = migrate_simple_prompt(content, config)
        
        # Write back
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return True, None
    except Exception as e:
        return False, str(e)


def main():
    print("=" * 80)
    print("PROMPT MIGRATION - BATCH PROCESSOR")
    print("=" * 80)
    print()
    
    success_count = 0
    fail_count = 0
    
    # Process simple migrations
    print("Processing simple migrations...")
    for config in MIGRATIONS:
        file_path = BASE_DIR / config["file"]
        print(f"  Migrating {config['file']}...", end=" ")
        
        success, error = migrate_file(file_path, config, is_special=False)
        
        if success:
            print("✅")
            success_count += 1
        else:
            print(f"❌ {error}")
            fail_count += 1
    
    # Process special migrations (with formatting)
    print("\nProcessing formatted migrations...")
    for config in SPECIAL_MIGRATIONS:
        file_path = BASE_DIR / config["file"]
        print(f"  Migrating {config['file']}...", end=" ")
        
        success, error = migrate_file(file_path, config, is_special=True)
        
        if success:
            print("✅")
            success_count += 1
        else:
            print(f"❌ {error}")
            fail_count += 1
    
    print()
    print("=" * 80)
    print(f"SUMMARY: {success_count} succeeded, {fail_count} failed")
    print("=" * 80)


if __name__ == "__main__":
    main()
