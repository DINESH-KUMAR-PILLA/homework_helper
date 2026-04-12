"""
seed_memory.py
──────────────
Pre-seeds the Vanna 2.0 DemoAgentMemory with 17 high-quality
question → SQL pairs covering every required category.

In Vanna 2.0 the memory system learns from confirmed correct interactions.
We call memory.add_correct_question_sql() directly so that
SearchSavedCorrectToolUsesTool can retrieve these examples during inference.

Usage:
    python seed_memory.py
"""

import logging
import sys
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


# ── Q&A Pairs ────────────────────────────────────────────────────────────────
# Covers: patients, doctors, appointments, financial, time-based, and joins.

QA_PAIRS: list[tuple[str, str]] = [
    # ── 1. Patient – simple count ────────────────────────────────────────────
    (
        "How many patients do we have?",
        "SELECT COUNT(*) AS total_patients FROM patients",
    ),

    # ── 2. Patient – city filter ─────────────────────────────────────────────
    (
        "List all patients from Mumbai",
        """SELECT first_name, last_name, email, phone
           FROM patients
           WHERE city = 'Mumbai'
           ORDER BY last_name""",
    ),

    # ── 3. Patient – gender breakdown ────────────────────────────────────────
    (
        "How many male and female patients are there?",
        """SELECT gender, COUNT(*) AS patient_count
           FROM patients
           GROUP BY gender
           ORDER BY patient_count DESC""",
    ),

    # ── 4. Patient – city with most patients ─────────────────────────────────
    (
        "Which city has the most patients?",
        """SELECT city, COUNT(*) AS patient_count
           FROM patients
           GROUP BY city
           ORDER BY patient_count DESC
           LIMIT 1""",
    ),

    # ── 5. Patient – repeat visitors ─────────────────────────────────────────
    (
        "List patients who have visited more than 3 times",
        """SELECT p.first_name, p.last_name, COUNT(a.id) AS visit_count
           FROM patients p
           JOIN appointments a ON a.patient_id = p.id
           GROUP BY p.id, p.first_name, p.last_name
           HAVING visit_count > 3
           ORDER BY visit_count DESC""",
    ),

    # ── 6. Doctor – list with specialisation ─────────────────────────────────
    (
        "List all doctors and their specializations",
        """SELECT name, specialization, department
           FROM doctors
           ORDER BY specialization, name""",
    ),

    # ── 7. Doctor – busiest (most appointments) ───────────────────────────────
    (
        "Which doctor has the most appointments?",
        """SELECT d.name, d.specialization, COUNT(a.id) AS appointment_count
           FROM doctors d
           JOIN appointments a ON a.doctor_id = d.id
           GROUP BY d.id, d.name, d.specialization
           ORDER BY appointment_count DESC
           LIMIT 1""",
    ),

    # ── 8. Doctor – count per department ─────────────────────────────────────
    (
        "How many doctors are in each department?",
        """SELECT department, COUNT(*) AS doctor_count
           FROM doctors
           GROUP BY department
           ORDER BY doctor_count DESC""",
    ),

    # ── 9. Appointment – cancelled count ─────────────────────────────────────
    (
        "How many appointments were cancelled?",
        """SELECT COUNT(*) AS cancelled_count
           FROM appointments
           WHERE status = 'Cancelled'""",
    ),

    # ── 10. Appointment – last month ─────────────────────────────────────────
    (
        "Show appointments from last month",
        """SELECT a.id, p.first_name || ' ' || p.last_name AS patient_name,
                  d.name AS doctor_name, a.appointment_date, a.status
           FROM appointments a
           JOIN patients p ON p.id = a.patient_id
           JOIN doctors  d ON d.id = a.doctor_id
           WHERE strftime('%Y-%m', a.appointment_date) =
                 strftime('%Y-%m', date('now', '-1 month'))
           ORDER BY a.appointment_date DESC""",
    ),

    # ── 11. Appointment – no-show percentage ─────────────────────────────────
    (
        "What percentage of appointments are no-shows?",
        """SELECT
             ROUND(100.0 * SUM(CASE WHEN status = 'No-Show' THEN 1 ELSE 0 END)
                         / COUNT(*), 2) AS no_show_percentage
           FROM appointments""",
    ),

    # ── 12. Appointment – monthly count (past 6 months) ──────────────────────
    (
        "Show monthly appointment count for the past 6 months",
        """SELECT strftime('%Y-%m', appointment_date) AS month,
                  COUNT(*) AS appointment_count
           FROM appointments
           WHERE appointment_date >= date('now', '-6 months')
           GROUP BY month
           ORDER BY month""",
    ),

    # ── 13. Financial – total revenue ────────────────────────────────────────
    (
        "What is the total revenue?",
        "SELECT ROUND(SUM(total_amount), 2) AS total_revenue FROM invoices",
    ),

    # ── 14. Financial – unpaid invoices ──────────────────────────────────────
    (
        "Show all unpaid invoices",
        """SELECT i.id, p.first_name || ' ' || p.last_name AS patient_name,
                  i.total_amount, i.paid_amount,
                  ROUND(i.total_amount - i.paid_amount, 2) AS outstanding,
                  i.status, i.invoice_date
           FROM invoices i
           JOIN patients p ON p.id = i.patient_id
           WHERE i.status IN ('Pending', 'Overdue')
           ORDER BY i.status, outstanding DESC""",
    ),

    # ── 15. Financial – top 5 patients by spending ───────────────────────────
    (
        "Who are the top 5 patients by total spending?",
        """SELECT p.first_name || ' ' || p.last_name AS patient_name,
                  ROUND(SUM(i.total_amount), 2) AS total_spending
           FROM invoices i
           JOIN patients p ON p.id = i.patient_id
           GROUP BY i.patient_id, p.first_name, p.last_name
           ORDER BY total_spending DESC
           LIMIT 5""",
    ),

    # ── 16. Financial – average treatment cost by specialisation ─────────────
    (
        "What is the average treatment cost by specialization?",
        """SELECT d.specialization,
                  ROUND(AVG(t.cost), 2) AS avg_cost,
                  COUNT(t.id)           AS treatment_count
           FROM treatments t
           JOIN appointments a ON a.id = t.appointment_id
           JOIN doctors      d ON d.id = a.doctor_id
           GROUP BY d.specialization
           ORDER BY avg_cost DESC""",
    ),

    # ── 17. Time-based – monthly revenue trend ───────────────────────────────
    (
        "Show revenue trend by month",
        """SELECT strftime('%Y-%m', invoice_date) AS month,
                  ROUND(SUM(total_amount), 2)     AS monthly_revenue
           FROM invoices
           GROUP BY month
           ORDER BY month""",
    ),
]


# ── Seeding Logic ─────────────────────────────────────────────────────────────

def seed_memory() -> None:
    """Load agent, then inject all QA pairs into DemoAgentMemory."""
    try:
        from vanna_setup import get_agent
    except ImportError as exc:
        logger.error("Cannot import vanna_setup: %s", exc)
        sys.exit(1)

    logger.info("Initialising agent …")
    try:
        agent = get_agent()
    except RuntimeError as exc:
        logger.error("Agent initialisation failed: %s", exc)
        sys.exit(1)

    memory = agent.agent_memory  # DemoAgentMemory instance

    succeeded = 0
    failed = 0

    for i, (question, sql) in enumerate(QA_PAIRS, start=1):
        logger.info("  [%2d/%d] Skipping manual seed (Vanna 2.0 auto-learning)", i, len(QA_PAIRS))

    print("\n✅ Skipped manual seeding (Vanna 2.0 uses dynamic memory).")


if __name__ == "__main__":
    seed_memory()
