# Prompts Directory

This directory contains all externalized prompt templates used by the Wren AI service generation pipelines.

## Purpose

Externalizing prompts to text files allows you to:

- **Modify prompts without recompiling code**
- **Version control prompt changes separately**
- **A/B test different prompt variations**
- **Collaborate on prompt engineering more easily**

## Directory Structure

```
prompts/
├── generation/              # Generation pipeline prompts
│   ├── *.txt               # System prompts for various pipelines
│   ├── sql/                # SQL-related prompts and rules
│   │   ├── sql_generation_system.txt
│   │   ├── sql_generation_reasoning_system.txt
│   │   ├── text_to_sql_rules.txt
│   │   ├── calculated_field_instructions.txt
│   │   ├── metric_instructions.txt
│   │   ├── json_field_instructions.txt
│   │   └── sql_samples_instructions.txt
│   └── chart/              # Chart generation prompts
│       └── chart_generation_instructions.txt
└── README.md               # This file
```

## How to Modify Prompts

1. **Edit the `.txt` file** you want to modify
2. **Save your changes**
3. **Restart the Docker container** to load the new prompts:
   ```bash
   docker-compose down
   docker-compose up -d
   ```

## Important Notes

- **Preserve formatting**: Many prompts use specific formatting (markdown, JSON examples, etc.)
- **Test changes**: After modifying prompts, test the affected pipelines thoroughly
- **Backup originals**: Keep a copy of working prompts before making major changes
- **Template variables**: Some prompts contain Jinja2 template variables like `{{ query }}` - don't remove these
- **Fallback behavior**: If a prompt file is missing, the system will use hardcoded defaults and log a warning

## Prompt Files Reference

### Generation Pipelines

| File                                     | Pipeline                    | Purpose                                             |
| ---------------------------------------- | --------------------------- | --------------------------------------------------- |
| `intent_classification_system.txt`       | Intent Classification       | Classifies user intent (TEXT_TO_SQL, GENERAL, etc.) |
| `misleading_assistance_system.txt`       | Misleading Assistance       | Helps users with misleading queries                 |
| `question_recommendation_system.txt`     | Question Recommendation     | Suggests relevant questions                         |
| `relationship_recommendation_system.txt` | Relationship Recommendation | Recommends database relationships                   |
| `semantics_description_system.txt`       | Semantics Description       | Generates semantic descriptions                     |
| `sql_answer_system.txt`                  | SQL Answer                  | Converts SQL results to natural language            |
| `sql_correction_system.txt`              | SQL Correction              | Fixes invalid SQL queries                           |
| `sql_diagnosis_system.txt`               | SQL Diagnosis               | Diagnoses SQL errors                                |
| `sql_question_system.txt`                | SQL Question                | Generates questions from SQL                        |
| `data_assistance_system.txt`             | Data Assistance             | Provides data analysis help                         |
| `sql_regeneration_system.txt`            | SQL Regeneration            | Regenerates SQL based on reasoning                  |
| `chart_generation_system.txt`            | Chart Generation            | Generates Vega-Lite charts                          |
| `chart_adjustment_system.txt`            | Chart Adjustment            | Adjusts existing charts                             |
| `user_guide_assistance_system.txt`       | User Guide                  | Answers Wren AI usage questions                     |

### SQL-Specific Prompts

| File                                  | Purpose                                    |
| ------------------------------------- | ------------------------------------------ |
| `sql_generation_system.txt`           | Main SQL generation system prompt          |
| `sql_generation_reasoning_system.txt` | SQL reasoning plan generation              |
| `text_to_sql_rules.txt`               | Core SQL generation rules                  |
| `calculated_field_instructions.txt`   | Instructions for calculated fields         |
| `metric_instructions.txt`             | Instructions for metrics/OLAP cubes        |
| `json_field_instructions.txt`         | Instructions for JSON field handling       |
| `sql_samples_instructions.txt`        | Instructions for learning from SQL samples |

### Chart Prompts

| File                                | Purpose                               |
| ----------------------------------- | ------------------------------------- |
| `chart_generation_instructions.txt` | Vega-Lite chart generation guidelines |

## Troubleshooting

### Prompt not loading

- Check file exists at the correct path
- Check file encoding is UTF-8
- Check Docker volume mounting (if using custom prompts directory)
- Check application logs for warnings

### Unexpected behavior after prompt change

- Verify template variables are intact
- Check for syntax errors in JSON examples
- Restore original prompt and test incrementally

## Support

For issues or questions about prompts, refer to the main project documentation or open an issue on GitHub.
