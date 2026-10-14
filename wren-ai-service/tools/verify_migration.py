"""
Verification script to ensure all migrations were successful.
Checks for:
1. All files have the import statement
2. All files use load_prompt()
3. No syntax errors in Python files
"""

import ast
from pathlib import Path

BASE_DIR = Path("c:/KDAPT/WrenAI-main/wren-ai-service/src/pipelines/generation")

FILES_TO_CHECK = [
    "utils/sql.py",
    "utils/chart.py",
    "intent_classification.py",
    "misleading_assistance.py",
    "question_recommendation.py",
    "relationship_recommendation.py",
    "semantics_description.py",
    "sql_answer.py",
    "sql_correction.py",
    "sql_diagnosis.py",
    "sql_question.py",
    "data_assistance.py",
    "sql_regeneration.py",
    "chart_generation.py",
    "chart_adjustment.py",
    "user_guide_assistance.py",
]


def check_file(file_path):
    """Check a single file for migration compliance."""
    issues = []
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Check 1: Has import statement
        if "from src.utils.prompt_loader import load_prompt" not in content:
            issues.append("Missing import statement")
        
        # Check 2: Uses load_prompt()
        if "load_prompt(" not in content:
            issues.append("No load_prompt() calls found")
        
        # Check 3: Valid Python syntax
        try:
            ast.parse(content)
        except SyntaxError as e:
            issues.append(f"Syntax error: {e}")
        
        # Check 4: Has fallback variables
        if "_FALLBACK" not in content:
            issues.append("No fallback variables found")
        
        return True, issues
        
    except Exception as e:
        return False, [f"Error reading file: {e}"]


def main():
    print("=" * 80)
    print("MIGRATION VERIFICATION")
    print("=" * 80)
    print()
    
    all_passed = True
    results = []
    
    for file_name in FILES_TO_CHECK:
        file_path = BASE_DIR / file_name
        print(f"Checking {file_name}...", end=" ")
        
        success, issues = check_file(file_path)
        
        if success and not issues:
            print("✅ PASS")
            results.append((file_name, "PASS", []))
        else:
            print("❌ ISSUES FOUND")
            all_passed = False
            results.append((file_name, "FAIL", issues))
    
    print()
    print("=" * 80)
    print("DETAILED RESULTS")
    print("=" * 80)
    
    for file_name, status, issues in results:
        if status == "FAIL":
            print(f"\n❌ {file_name}:")
            for issue in issues:
                print(f"   - {issue}")
    
    print()
    print("=" * 80)
    if all_passed:
        print("✅ ALL CHECKS PASSED!")
        print("=" * 80)
        print("\nNext steps:")
        print("1. Test Docker build: docker build -f docker/Dockerfile -t wren-ai-service:latest .")
        print("2. Run tests: pytest tests/")
        print("3. Test with modified prompts")
    else:
        print("❌ SOME CHECKS FAILED")
        print("=" * 80)
        print("\nPlease review the issues above and fix them.")
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    exit(main())
