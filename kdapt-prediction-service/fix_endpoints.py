#!/usr/bin/env python3
"""
Quick fix script to remove Form dependencies from API endpoints
"""

import re

# Read the server.py file
with open('src/server.py', 'r') as f:
    content = f.read()

# Replace Form imports and usages
content = re.sub(r'from fastapi import.*Form.*',
                lambda m: m.group(0).replace(', Form', '').replace('Form, ', '').replace('Form', ''),
                content)

# Replace Form parameters with JSON body parameters
replacements = [
    # Replace Form parameters with request body
    (r'async def create_prediction_from_question\(\s*question_id: int,\s*periods: int = Form\(30\),\s*frequency: str = Form\("daily"\),\s*models: str = Form\(\'\["sarima", "prophet"\]\'\),\s*custom_parameters: str = Form\("{}")\s*\):',
     '''async def create_prediction_from_question(
        question_id: int,
        request_body: dict = {}
    ):'''),
]

for pattern, replacement in replacements:
    content = re.sub(pattern, replacement, content, flags=re.MULTILINE | re.DOTALL)

# Fix the parameter extraction in the function
content = content.replace(
    '''# Parse input parameters
                    try:
                        selected_models = json.loads(models)
                        custom_params = json.loads(custom_parameters)
                    except json.JSONDecodeError as e:
                        raise HTTPException(status_code=400, detail=f"Invalid JSON in parameters: {str(e)}")''',
    '''# Parse input parameters
                    periods = request_body.get('periods', 30)
                    frequency = request_body.get('frequency', 'daily')
                    models = request_body.get('models', '["sarima", "prophet"]')
                    custom_parameters = request_body.get('custom_parameters', '{}')

                    try:
                        if isinstance(models, str):
                            selected_models = json.loads(models)
                        else:
                            selected_models = models

                        if isinstance(custom_parameters, str):
                            custom_params = json.loads(custom_parameters)
                        else:
                            custom_params = custom_parameters
                    except json.JSONDecodeError as e:
                        raise HTTPException(status_code=400, detail=f"Invalid JSON in parameters: {str(e)}")'''
)

# Write the fixed content
with open('src/server.py', 'w') as f:
    f.write(content)

print("Fixed Form dependencies in server.py")