# Testing FETCH Syntax with Current Setup

## Goal

Determine if Oracle FETCH syntax actually works WITHOUT needing to rebuild anything.

## Step 1: Ensure Services Are Running

```powershell
cd C:\KDAPT\WrenAI-main\docker
docker-compose up -d
docker-compose ps
```

All services should show "Up".

## Step 2: Test Through WrenAI UI

1. Open browser: http://localhost:3000
2. Go to your Oracle data source
3. Ask questions that will generate FETCH queries:
   - "Show me the top 10 locations by name"
   - "What are the first 5 revenue centers ordered by ID?"
   - "List the 20 most recent guest checks"

## Step 3: Check Logs for FETCH Usage

```powershell
# Check if FETCH appears in logs
docker-compose logs wren-ai-service | Select-String "FETCH" -Context 2,2

# Check for FETCH errors
docker-compose logs wren-engine | Select-String "FETCH" -Context 5,5

# Check for parsing errors
docker-compose logs wren-engine | Select-String "ParsingException" -Context 10,10
```

## Step 4: Review Results

### ✅ If queries work and you see no errors:

- **FETCH syntax is already supported!**
- The original error may have been a one-time issue
- No changes needed

### ❌ If you see "mismatched input 'FETCH'" errors:

- FETCH syntax is being generated but failing to parse
- This confirms we need the debug logging
- Next: Install Maven and build with debug logging

### 🤷 If queries use LIMIT instead of FETCH:

- LLM is generating LIMIT, not FETCH
- Both work in Oracle 12c+
- No immediate problem to fix

## Step 5: Save Log Output

If you find errors:

```powershell
docker-compose logs wren-engine > C:\KDAPT\LogsSaved\test_fetch_$(Get-Date -Format 'yyyyMMdd_HHmmss').log
```

## Quick Reference

**Services status:**

```powershell
cd C:\KDAPT\WrenAI-main\docker
docker-compose ps
```

**Restart if needed:**

```powershell
docker-compose restart
```

**View live logs:**

```powershell
docker-compose logs -f wren-engine
docker-compose logs -f wren-ai-service
```

## Expected Outcomes

### Scenario 1: FETCH Works ✅

```
# In logs, you see:
Planned SQL: SELECT ... FETCH FIRST 10 ROWS ONLY
# Query executes successfully
# Results returned to UI
```

**Action:** Nothing needed! System already works.

### Scenario 2: FETCH Fails ❌

```
# In logs, you see:
ParsingException: line 1:593: mismatched input 'FETCH'. Expecting: '::', <EOF>
```

**Action:** Need to install Maven and build with debug logging to diagnose.

### Scenario 3: Using LIMIT 🤷

```
# In logs, you see:
Planned SQL: SELECT ... ORDER BY ... LIMIT 10
# No FETCH at all
```

**Action:** LLM is generating LIMIT (which works). Can optionally update prompts to prefer FETCH.

## Summary

This test will tell us if there's actually a problem that needs fixing. Run through the steps and let me know what you find!
