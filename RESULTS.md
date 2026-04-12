# RESULTS.md — NL2SQL Test Results

> **Instructions:** After starting the server (`uvicorn main:app --port 8000`), test each question
> below via `curl` or the Swagger UI at `http://localhost:8000/docs`. Fill in the SQL, result,
> and pass/fail columns.

---

## Summary

| Metric | Value |
|--------|-------|
| Total questions tested | 20 |
| ✅ Passed | ___ / 20 |
| ❌ Failed | ___ / 20 |
| ⚠️ Partial (wrong SQL but useful result) | ___ / 20 |

---

## Test Results

### Quick-test script

```bash
BASE="http://localhost:8000"

ask() {
  echo "=== Q: $1 ==="
  curl -s -X POST "$BASE/chat" \
    -H "Content-Type: application/json" \
    -d "{\"question\": \"$1\"}" | python3 -m json.tool
  echo
}

ask "How many patients do we have?"
ask "List all doctors and their specializations"
ask "Show me appointments for last month"
ask "Which doctor has the most appointments?"
ask "What is the total revenue?"
ask "Show revenue by doctor"
ask "How many cancelled appointments last quarter?"
ask "Top 5 patients by spending"
ask "Average treatment cost by specialization"
ask "Show monthly appointment count for the past 6 months"
ask "Which city has the most patients?"
ask "List patients who visited more than 3 times"
ask "Show unpaid invoices"
ask "What percentage of appointments are no-shows?"
ask "Show the busiest day of the week for appointments"
ask "Revenue trend by month"
ask "Average appointment duration by doctor"
ask "List patients with overdue invoices"
ask "Compare revenue between departments"
ask "Show patient registration trend by month"
```

---

### Q1 — How many patients do we have?

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | `SELECT COUNT(*) AS total_patients FROM patients` |
| **Result** | 200 patients |
| **Notes** | |

---

### Q2 — List all doctors and their specializations

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | *(fill after run)* |
| **Result** | *(fill after run)* |
| **Notes** | |

---

### Q3 — Show me appointments for last month

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | *(fill after run)* |
| **Result** | *(fill after run)* |
| **Notes** | |

---

### Q4 — Which doctor has the most appointments?

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | *(fill after run)* |
| **Result** | *(fill after run)* |
| **Notes** | |

---

### Q5 — What is the total revenue?

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | `SELECT ROUND(SUM(total_amount), 2) AS total_revenue FROM invoices` |
| **Result** | *(fill after run)* |
| **Notes** | |

---

### Q6 — Show revenue by doctor

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | *(fill after run)* |
| **Result** | *(fill after run)* |
| **Notes** | Expected: JOIN invoices → appointments → doctors, GROUP BY doctor |

---

### Q7 — How many cancelled appointments last quarter?

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | *(fill after run)* |
| **Result** | *(fill after run)* |
| **Notes** | Tests status filter + date arithmetic |

---

### Q8 — Top 5 patients by spending

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | *(fill after run)* |
| **Result** | *(fill after run)* |
| **Notes** | Expected: JOIN + ORDER BY + LIMIT |

---

### Q9 — Average treatment cost by specialization

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | *(fill after run)* |
| **Result** | *(fill after run)* |
| **Notes** | Multi-table JOIN: treatments → appointments → doctors |

---

### Q10 — Show monthly appointment count for the past 6 months

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | *(fill after run)* |
| **Result** | *(fill after run)* |
| **Notes** | Tests strftime / date grouping |

---

### Q11 — Which city has the most patients?

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | `SELECT city, COUNT(*) AS patient_count FROM patients GROUP BY city ORDER BY patient_count DESC LIMIT 1` |
| **Result** | *(fill after run — expect Mumbai or Delhi)* |
| **Notes** | |

---

### Q12 — List patients who visited more than 3 times

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | *(fill after run)* |
| **Result** | *(fill after run)* |
| **Notes** | Tests HAVING clause |

---

### Q13 — Show unpaid invoices

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | *(fill after run)* |
| **Result** | *(fill after run)* |
| **Notes** | Status filter: Pending + Overdue |

---

### Q14 — What percentage of appointments are no-shows?

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | *(fill after run)* |
| **Result** | *(fill after run — expect ~10%)* |
| **Notes** | Tests CASE WHEN + ROUND percentage |

---

### Q15 — Show the busiest day of the week for appointments

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | *(fill after run)* |
| **Result** | *(fill after run)* |
| **Notes** | Tests strftime('%w', ...) or similar date function |

---

### Q16 — Revenue trend by month

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | *(fill after run)* |
| **Result** | *(fill after run)* |
| **Notes** | Expected: line chart returned |

---

### Q17 — Average appointment duration by doctor

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | *(fill after run)* |
| **Result** | *(fill after run)* |
| **Notes** | AVG(treatments.duration_minutes) JOIN doctors |

---

### Q18 — List patients with overdue invoices

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | *(fill after run)* |
| **Result** | *(fill after run)* |
| **Notes** | JOIN invoices → patients WHERE status = 'Overdue' |

---

### Q19 — Compare revenue between departments

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | *(fill after run)* |
| **Result** | *(fill after run)* |
| **Notes** | Multi-table JOIN: invoices → appointments → doctors GROUP BY department |

---

### Q20 — Show patient registration trend by month

| Field  | Value |
|--------|-------|
| **Status** | ✅ / ❌ / ⚠️ |
| **Generated SQL** | *(fill after run)* |
| **Result** | *(fill after run)* |
| **Notes** | strftime on patients.registered_date |

---

## Failure Analysis

> Document any questions that produced incorrect SQL or no results.

| Q# | Question | Root Cause | Fix Applied |
|----|----------|------------|-------------|
| _  | _        | _          | _           |

---

## Observations

- **Best performing category:** *(e.g., simple aggregations)*  
- **Weakest category:** *(e.g., multi-table time queries)*  
- **LLM hallucination cases:** *(list any if applicable)*  
- **SQL validation blocks:** *(list any if the validator blocked a query it shouldn't have)*

---

*Last updated: April 2026*
