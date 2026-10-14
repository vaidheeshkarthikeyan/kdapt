# MDL Architecture and Query Flow in Wren AI Service

**Last Updated:** 2025-10-07  
**Purpose:** Technical explanation of how MDL (Model Definition Language) files are processed, how Oracle SQL compatibility is achieved, and how queries flow through the system.

---

## Table of Contents

1. [What is MDL?](#what-is-mdl)
2. [MDL Creation and Ingestion](#mdl-creation-and-ingestion)
3. [Semantics Preparation: The Indexing Pipeline](#semantics-preparation-the-indexing-pipeline)
4. [Oracle SQL Compatibility](#oracle-sql-compatibility)
5. [MDL as Manifest: Query Execution](#mdl-as-manifest-query-execution)
6. [Complete Query Flow Diagram](#complete-query-flow-diagram)
7. [Architecture Insights](#architecture-insights)
8. [Code References](#code-references)

---

## What is MDL?

**MDL (Model Definition Language)** is a JSON-based schema definition language that describes the semantic layer over your database. It provides an abstraction layer that includes:

- **Models**: Logical representations of database tables
- **Views**: Pre-defined queries that can be referenced as tables
- **Relationships**: Foreign key relationships between models
- **Metrics**: Pre-aggregated measures with dimensions (OLAP-like cubes)
- **Calculated Fields**: Virtual columns defined by expressions
- **Column Metadata**: Types, descriptions, aliases, JSON structures

### Example MDL Structure

```json
{
  "schema": "public",
  "dataSource": "bigquery",
  "models": [
    {
      "name": "orders",
      "columns": [
        {
          "name": "order_id",
          "type": "VARCHAR",
          "isCalculated": false
        },
        {
          "name": "total_items",
          "type": "BIGINT",
          "isCalculated": true,
          "expression": "count(order_items.item_id)"
        }
      ],
      "primaryKey": "order_id"
    }
  ],
  "relationships": [...],
  "views": [...],
  "metrics": [...]
}
```

---

## MDL Creation and Ingestion

### Source of MDL Files

**MDL files are NOT created by `wren-ai-service`.** They are:

1. **Created by `wren-ui`** - The frontend/main WrenAI application
2. **Generated from user's data modeling** in the UI
3. **Sent to this service** for indexing and semantic search preparation

### API Endpoint

```
POST /v1/semantics-preparations
```

**Request Body:**

```json
{
  "mdl": "<full_mdl_json_as_string>",
  "mdl_hash": "<unique_identifier>",
  "project_id": "<project_identifier>"
}
```

**Code Location:** `src/web/v1/routers/semantics_preparation.py`

**Processing:**

- Triggers asynchronous background task
- Runs 5 parallel indexing pipelines
- Updates status: `indexing` → `finished` or `failed`

---

## Semantics Preparation: The Indexing Pipeline

When an MDL is received, the `SemanticsPreparationService` triggers **5 parallel indexing pipelines**:

### 1. DB Schema Pipeline (`db_schema`)

**Purpose:** Convert MDL to Oracle-compatible DDL statements and store them for retrieval

**Process:**

1. **MDL Validation** - Ensures JSON is valid and has required keys
2. **DDL Generation** - Transforms MDL into CREATE TABLE statements
3. **Chunking** - Splits large schemas into manageable chunks
4. **Embedding** - Generates vector embeddings for semantic search
5. **Storage** - Saves to Qdrant vector database

**Key Transformation Example:**

MDL Model:

```json
{
  "name": "orders",
  "columns": [
    { "name": "order_id", "type": "VARCHAR" },
    { "name": "customer_id", "type": "VARCHAR" }
  ],
  "properties": {
    "displayName": "Orders Table",
    "description": "Customer orders"
  }
}
```

Generated DDL (stored as document):

```python
{
  "type": "TABLE",
  "comment": "/* {\"alias\":\"Orders Table\", \"description\":\"Customer orders\"} */",
  "name": "orders",
  "columns": [
    {
      "type": "COLUMN",
      "name": "order_id",
      "data_type": "VARCHAR",
      "is_primary_key": true
    }
  ]
}
```

**Special Handling:**

- **Calculated Fields**: Marked with column expression comments
- **Metrics**: Converted to special table structures with dimensions/measures
- **JSON Fields**: Annotated with JSON path and type information

**Code Location:** `src/pipelines/indexing/db_schema.py`

### 2. Table Description Pipeline (`table_description`)

Extracts table-level metadata and stores structured descriptions for retrieval.

**Code Location:** `src/pipelines/indexing/table_description.py`

### 3. Historical Question Pipeline (`historical_question`)

Indexes saved queries from views for query suggestion/reuse.

**Code Location:** `src/pipelines/indexing/historical_question.py`

### 4. SQL Pairs Pipeline (`sql_pairs`)

Stores example SQL question/answer pairs for few-shot learning.

**Code Location:** `src/pipelines/indexing/sql_pairs.py`

### 5. Project Meta Pipeline (`project_meta`)

Stores project-level metadata, especially **data source type** (`bigquery`, `duckdb`, `postgres`, etc.) - used to route queries to appropriate execution engine.

**Code Location:** `src/pipelines/indexing/project_meta.py`

---

## Oracle SQL Compatibility

### Key Insight: No Direct MDL→Oracle Conversion

**The MDL itself is NOT converted via SQLGlot to Oracle.** Instead, the system is designed from the ground up to work with Oracle-compatible SQL:

### 1. DDL Generation is Oracle-Formatted

When MDL is indexed, the DDL statements generated are **already Oracle-compatible**:

- Uses Oracle data types
- Follows Oracle comment syntax
- Includes Oracle-specific structures

**Code:** `src/pipelines/indexing/db_schema.py` (DDLChunker class)

### 2. LLM is Prompted to Generate Oracle SQL

The SQL generation system prompt **explicitly requires Oracle syntax**:

```python
sql_generation_system_prompt = """
You are a helpful assistant that converts natural language queries
into ORACLE SQL queries.

### SQL RULES ###
- ONLY USE SELECT statements
- CAST date/time fields to "TIMESTAMP WITH TIME ZONE"
- For case-insensitive comparison: lower(column) LIKE lower(value)
- For JSON fields: Use JSON_QUERY, LAX_STRING, LAX_INT64, etc.
- For ranking: Use DENSE_RANK() function
- DON'T USE: FILTER(WHERE ...), EXTRACT(EPOCH FROM ...), INTERVAL, TO_CHAR
...
"""
```

**Code Location:** `src/pipelines/generation/utils/sql.py`

### 3. SQLGlot is Used for Post-Processing

SQLGlot is applied **after** the LLM generates SQL, for:

- **Adding quotes** to table and column identifiers
- **Ensuring proper formatting**

```python
def add_quotes(sql: str) -> Tuple[str, str]:
    """Add quotes to identifiers in SQL using SQLGlot"""
    quoted_sql = sqlglot.transpile(
        sql,
        read=None,
        identify=True,  # Add quotes to identifiers
        error_level=sqlglot.ErrorLevel.RAISE,
    )[0]
    return quoted_sql, ""
```

**Code Location:** `src/core/engine.py`

---

## MDL as Manifest: Query Execution

### The Role of MDL During Execution

The **original MDL JSON** plays a critical role during query execution. It is sent as a **"manifest"** to the execution engine.

### Execution Request Structure

```python
# For wren-ibis (BigQuery, Postgres, etc.)
POST /v3/connector/{data_source}/query

Request Body:
{
  "sql": "<oracle_sql_generated_by_llm>",
  "manifestStr": "<base64_encoded_mdl_json>",
  "connectionInfo": {
    // Database credentials
  }
}
```

**Code Example** (`src/providers/engine/wren.py`):

```python
async with session.post(
    f"{self._endpoint}/v3/connector/{self._source}/query",
    json={
        "sql": remove_limit_statement(sql),
        "manifestStr": self._manifest,  # Base64-encoded MDL
        "connectionInfo": self._connection_info,
    },
) as response:
    res = await response.json()
```

### Why Send the Manifest?

The **wren-engine** uses the MDL manifest to:

1. **Resolve Calculated Fields** - Expands virtual columns into their actual expressions
2. **Handle Metrics** - Converts metric queries into proper JOINs and aggregations
3. **Manage Relationships** - Automatically resolves JOINs based on defined relationships
4. **Expand Views** - Substitutes view references with underlying query definitions
5. **Map Logical to Physical** - Translates logical model names to physical table names

### Validation Options

**Option A: dry_plan** (for wren-ibis)

```python
POST /v3/connector/{data_source}/dry-plan
# Validates SQL structure without executing
```

**Option B: dry_run** (for wren-ui)

```python
POST /api/graphql
# Executes with LIMIT 1 to validate
```

---

## Complete Query Flow Diagram

```
┌──────────────────────────────────────────────────────────┐
│         USER SUBMITS QUERY                               │
│   "What is the total revenue this month?"                │
└────────────────────┬─────────────────────────────────────┘
                     │
                     ▼
┌──────────────────────────────────────────────────────────┐
│  STEP 1: Historical Question Check                       │
│  • Search for exact/similar past queries                 │
│  • If found: Return cached SQL immediately               │
│  Pipeline: historical_question                           │
└────────────────────┬─────────────────────────────────────┘
                     │
                     ▼
┌──────────────────────────────────────────────────────────┐
│  STEP 2: Semantic Schema Retrieval                       │
│  • Embed user query into vector                          │
│  • Search Qdrant for relevant DDL schemas                │
│  • Retrieve Oracle-compatible CREATE TABLE statements    │
│  Pipeline: db_schema_retrieval                           │
└────────────────────┬─────────────────────────────────────┘
                     │
                     ▼
┌──────────────────────────────────────────────────────────┐
│  STEP 3: Retrieve Supporting Context (Parallel)          │
│  • SQL Samples: Example question/SQL pairs               │
│  • Instructions: User-defined query rules                │
│  • SQL Functions: Available database functions           │
└────────────────────┬─────────────────────────────────────┘
                     │
                     ▼
┌──────────────────────────────────────────────────────────┐
│  STEP 4: SQL Generation (LLM)                            │
│  INPUT:                                                  │
│    • User query                                          │
│    • DDL schemas (from Step 2)                           │
│    • SQL samples, instructions (from Step 3)             │
│                                                          │
│  SYSTEM PROMPT:                                          │
│    "Generate ORACLE SQL queries..."                      │
│                                                          │
│  OUTPUT: Oracle-compatible SQL                           │
│  Pipeline: sql_generation                                │
└────────────────────┬─────────────────────────────────────┘
                     │
                     ▼
┌──────────────────────────────────────────────────────────┐
│  STEP 5: SQL Post-Processing                             │
│  • Extract SQL from JSON response                        │
│  • Clean up (remove markdown, comments)                  │
│  • SQLGlot: Add quotes to identifiers                    │
│  Function: add_quotes() in src/core/engine.py            │
└────────────────────┬─────────────────────────────────────┘
                     │
                     ▼
┌──────────────────────────────────────────────────────────┐
│  STEP 6: SQL Validation                                  │
│  • dry_plan (wren-ibis): Validates without execution     │
│  • dry_run (wren-ui): Executes with LIMIT 1              │
│                                                          │
│  IF FAILS → SQL Correction (max 3 retries)               │
│  IF SUCCEEDS → Return validated SQL to user              │
└────────────────────┬─────────────────────────────────────┘
                     │
                     ▼
┌──────────────────────────────────────────────────────────┐
│  STEP 7: Execution (Separate Request)                    │
│  POST /v3/connector/{data_source}/query                  │
│  {                                                       │
│    "sql": "<validated_sql>",                             │
│    "manifestStr": "<base64(MDL_JSON)>",                  │
│    "connectionInfo": {...}                               │
│  }                                                       │
│                                                          │
│  WREN-ENGINE PROCESSING:                                 │
│    1. Parse SQL                                          │
│    2. Load MDL manifest                                  │
│    3. Resolve calculated fields                          │
│    4. Expand metrics into JOINs/aggregations             │
│    5. Apply relationships (auto-JOIN)                    │
│    6. Map logical names to physical tables               │
│    7. Execute against actual database                    │
│    8. Return results                                     │
└──────────────────────────────────────────────────────────┘
```

---

## Architecture Insights

### 1. Separation of Concerns

- **wren-ai-service**: NLP, semantic search, SQL generation, validation
- **wren-engine/wren-ibis**: SQL execution, MDL resolution, database connectivity
- **wren-ui**: User interface, MDL creation, result presentation

### 2. Schema Virtualization Layer

The MDL acts as a **semantic layer** between users and databases:

- **Abstraction**: Users query logical models, not physical tables
- **Calculated Fields**: Virtual columns defined by expressions
- **Metrics**: Pre-defined aggregations for common analyses
- **Relationships**: Implicit JOINs based on definitions

### 3. Oracle Compatibility Strategy

**Not a migration tool** - Oracle compatibility is achieved through:

1. **DDL Generation**: Schemas stored in Oracle format from the start
2. **LLM Prompting**: System prompts enforce Oracle syntax rules
3. **Post-Processing**: SQLGlot adds identifier quotes
4. **No Conversion**: No MDL→Oracle transformation step

### 4. Why Vector Database?

**Qdrant** is used for:

- **Semantic schema retrieval**: Find relevant tables/columns based on query meaning
- **Scalability**: Handle large schemas with many tables
- **Flexibility**: Retrieve partial schemas (only relevant parts)
- **Context window management**: LLMs have token limits

### 5. MDL as Runtime Contract

The MDL manifest serves as a **contract** between:

- What the AI service generated (logical SQL)
- What the engine should execute (physical SQL)
- How to interpret abstractions (calculated fields, metrics, relationships)

---

## Code References

### Core Components

| Component             | File Path                                      |
| --------------------- | ---------------------------------------------- |
| **API Entry Point**   | `src/web/v1/routers/semantics_preparation.py`  |
| **Semantics Service** | `src/web/v1/services/semantics_preparation.py` |
| **Ask Service**       | `src/web/v1/services/ask.py`                   |

### Indexing Pipelines

| Pipeline                 | File Path                                       |
| ------------------------ | ----------------------------------------------- |
| **MDL Validation**       | `src/pipelines/indexing/__init__.py`            |
| **DB Schema**            | `src/pipelines/indexing/db_schema.py`           |
| **Table Description**    | `src/pipelines/indexing/table_description.py`   |
| **Historical Questions** | `src/pipelines/indexing/historical_question.py` |
| **SQL Pairs**            | `src/pipelines/indexing/sql_pairs.py`           |
| **Project Meta**         | `src/pipelines/indexing/project_meta.py`        |

### Generation Pipelines

| Pipeline           | File Path                                              |
| ------------------ | ------------------------------------------------------ |
| **SQL Generation** | `src/pipelines/generation/sql_generation.py`           |
| **SQL Reasoning**  | `src/pipelines/generation/sql_generation_reasoning.py` |
| **SQL Correction** | `src/pipelines/generation/sql_correction.py`           |
| **SQL Diagnosis**  | `src/pipelines/generation/sql_diagnosis.py`            |

### Utilities

| Component            | File Path                               |
| -------------------- | --------------------------------------- |
| **SQL Utils**        | `src/pipelines/generation/utils/sql.py` |
| **Engine Interface** | `src/core/engine.py`                    |
| **Engine Providers** | `src/providers/engine/wren.py`          |

### Tools & Examples

| Tool              | File Path             |
| ----------------- | --------------------- |
| **MDL to String** | `tools/mdl_to_str.py` |
| **Run SQL**       | `tools/run_sql.py`    |

---

## Summary

**MDL files are:**

- Created by `wren-ui` (external to this service)
- Sent to this service for indexing via API
- Converted to **Oracle DDL** for storage/retrieval in vector DB
- Used by **LLM to generate Oracle SQL** based on retrieved schemas
- Sent as **manifest** (base64-encoded) to wren-engine for execution

**Oracle compatibility is achieved through:**

- System prompts enforcing Oracle syntax
- DDL schemas pre-formatted as Oracle CREATE statements
- SQLGlot for identifier quoting (post-processing)
- wren-engine handling MDL semantics during execution

**No direct MDL→Oracle conversion exists** — instead, the entire system is **designed to work with Oracle-compatible SQL** from the start.
