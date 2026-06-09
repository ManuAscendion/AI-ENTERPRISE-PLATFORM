"""
backend/agents/debate_crew.py
──────────────────────────────
Three-agent CrewAI debate system for complex / high-risk queries.

Agents:
  1. Advocate  — Claude Sonnet  — builds the strongest case FOR the answer
  2. Critic    — GPT-4o         — challenges every assumption, identifies risks
  3. Judge     — Gemini Pro     — synthesises both, uses tools for accuracy

Tools available to Judge:
  • CalculatorTool      — accurate arithmetic
  • CurrentDateTool     — real-world timing
  • DocumentSearchTool  — additional Weaviate retrieval
"""

from __future__ import annotations

import os
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from backend.core.config import settings
from backend.core.schemas import AgentOutput, CostRecord, DebateResult
from backend.core.cost_calculator import calculate_cost

# ── Ensure env vars set before CrewAI loads ──────────────────────────────────
os.environ["ANTHROPIC_API_KEY"] = settings.anthropic_api_key
os.environ["OPENAI_API_KEY"] = settings.openai_api_key
os.environ["GOOGLE_API_KEY"] = settings.google_api_key

from crewai import Agent, Crew, Process, Task
from crewai_tools import BaseTool

# ── Custom Tools ──────────────────────────────────────────────────────────────

class CalculatorTool(BaseTool):
    name: str = "calculator"
    description: str = (
        "Evaluate a mathematical expression accurately. "
        "Input: a string like '50000000 * 0.25' or '(revenue - cost) / revenue * 100'. "
        "Returns the numeric result."
    )

    def _run(self, expression: str) -> str:
        try:
            # Restrict to safe math operations
            allowed = set("0123456789+-*/().% ")
            if not all(c in allowed for c in expression):
                return "Error: only numeric expressions allowed"
            result = eval(expression, {"__builtins__": {}})  # noqa: S307
            return str(result)
        except Exception as e:
            return f"Calculation error: {e}"


class CurrentDateTool(BaseTool):
    name: str = "current_date"
    description: str = (
        "Returns today's date in ISO format (YYYY-MM-DD). "
        "Use when the recommendation involves timing, deadlines, or fiscal quarters."
    )

    def _run(self, query: str = "") -> str:
        return date.today().isoformat()


class DocumentSearchTool(BaseTool):
    name: str = "document_search"
    description: str = (
        "Search the company's uploaded documents for additional context. "
        "Input: a specific search query string. "
        "Returns the top 3 relevant document excerpts."
    )

    def _run(self, search_query: str) -> str:
        try:
            from backend.core.vector_store import hybrid_search
            chunks = hybrid_search(search_query, limit=3)
            if not chunks:
                return "No relevant documents found."
            parts = []
            for c in chunks:
                parts.append(
                    f"[{c.get('document_name','Unknown')}]\n{c.get('content','')[:400]}"
                )
            return "\n\n---\n\n".join(parts)
        except Exception as e:
            return f"Document search failed: {e}"


# ── Debate Runner ─────────────────────────────────────────────────────────────

def run_debate(
    query: str,
    context_chunks: List[Dict[str, Any]],
    initial_answer: str = "",
) -> Tuple[DebateResult, List[CostRecord]]:
    """
    Run a full three-agent debate.
    Returns DebateResult + list of cost records.
    """
    context_text = "\n\n".join(
        f"[{c.get('document_name','?')}] {c.get('content','')[:500]}"
        for c in context_chunks
    )

    # ── Agent Definitions ─────────────────────────────────────────────────────
    advocate = Agent(
        role="Strategic Advocate",
        goal=(
            "Build the strongest, most compelling evidence-based case supporting "
            "a positive recommendation for the query. Cite document sources."
        ),
        backstory=(
            "You are a senior strategy consultant who specialises in building "
            "airtight business cases from available evidence. You are persuasive, "
            "structured, and data-driven."
        ),
        llm="claude-3-5-sonnet-20241022",
        verbose=True,
        allow_delegation=False,
    )

    critic = Agent(
        role="Devil's Advocate Critic",
        goal=(
            "Challenge every assumption in the advocate's argument. "
            "Identify risks, weaknesses, hidden costs, and counterarguments. "
            "Be rigorous and impartial — your job is to stress-test the case."
        ),
        backstory=(
            "You are a risk analyst and contrarian thinker who has saved companies "
            "from catastrophic decisions by asking the hard questions. You find "
            "the weaknesses others miss."
        ),
        llm="gpt-4o",
        verbose=True,
        allow_delegation=False,
    )

    judge = Agent(
        role="Executive Judge",
        goal=(
            "Synthesise both arguments into a balanced, actionable final recommendation. "
            "Use tools to verify calculations and retrieve additional context. "
            "Assign a confidence score (0-100) and label hallucination risk (low/medium/high)."
        ),
        backstory=(
            "You are a Chief Strategy Officer with deep analytical skill. "
            "You weigh all evidence, run the numbers yourself, and deliver "
            "clear decisive recommendations with explicit confidence levels."
        ),
        llm="gemini/gemini-1.5-pro",
        tools=[CalculatorTool(), CurrentDateTool(), DocumentSearchTool()],
        verbose=True,
        allow_delegation=False,
    )

    # ── Tasks ──────────────────────────────────────────────────────────────────
    advocate_task = Task(
        description=(
            f"QUERY: {query}\n\n"
            f"DOCUMENT CONTEXT:\n{context_text}\n\n"
            f"INITIAL ANSWER (if any): {initial_answer}\n\n"
            "Build the strongest possible case supporting a positive recommendation. "
            "Structure your argument with: Executive Summary, Key Supporting Evidence "
            "(with document citations), Financial/Strategic Upside, and Recommended Next Steps."
        ),
        expected_output=(
            "A structured advocacy argument with clear sections, document citations, "
            "and a positive recommendation with supporting rationale."
        ),
        agent=advocate,
    )

    critic_task = Task(
        description=(
            f"QUERY: {query}\n\n"
            "Read the Advocate's argument (provided as context) and challenge it. "
            "Structure your critique with: Critical Risks Identified, "
            "Assumptions That May Be Wrong, Missing Information, "
            "Scenarios Where This Goes Wrong, and Alternative Approaches."
        ),
        expected_output=(
            "A structured critique identifying at least 3 specific risks or weaknesses "
            "with reasoning, and at least one alternative recommendation."
        ),
        agent=critic,
        context=[advocate_task],
    )

    judge_task = Task(
        description=(
            f"QUERY: {query}\n\n"
            "You have heard both Advocate and Critic arguments. "
            "Use your tools if needed (calculator for numbers, document_search for more context). "
            "Synthesise into a final recommendation with: "
            "1) Final Verdict (proceed / do not proceed / proceed with conditions), "
            "2) Key Conditions or Mitigations, "
            "3) Confidence Score (0-100), "
            "4) Hallucination Risk (low/medium/high), "
            "5) Top 3 Action Items.\n\n"
            "Be decisive. The executive needs a clear answer."
        ),
        expected_output=(
            "A structured final recommendation with verdict, confidence score, "
            "hallucination risk, and 3 action items."
        ),
        agent=judge,
        context=[advocate_task, critic_task],
    )

    # ── Crew Execution ────────────────────────────────────────────────────────
    crew = Crew(
        agents=[advocate, critic, judge],
        tasks=[advocate_task, critic_task, judge_task],
        process=Process.sequential,
        verbose=True,
    )

    crew_output = crew.kickoff()

    # ── Extract outputs ───────────────────────────────────────────────────────
    task_outputs = crew_output.tasks_output if hasattr(crew_output, "tasks_output") else []

    def _get_task_output(idx: int) -> str:
        if idx < len(task_outputs):
            return str(task_outputs[idx].raw) if hasattr(task_outputs[idx], "raw") else str(task_outputs[idx])
        return str(crew_output)

    advocate_output_text = _get_task_output(0)
    critic_output_text = _get_task_output(1)
    judge_output_text = _get_task_output(2)

    # ── Estimate costs (tokens not directly available from CrewAI) ────────────
    def _estimate_cost(text: str, model: str, stage: str) -> CostRecord:
        # rough estimate: 4 chars per token
        est_tokens = len(text) // 4
        cost_usd, cost_inr = calculate_cost(model, est_tokens, est_tokens // 2)
        return CostRecord(
            model=model,
            prompt_tokens=est_tokens,
            completion_tokens=est_tokens // 2,
            total_tokens=est_tokens + est_tokens // 2,
            cost_usd=cost_usd,
            cost_inr=cost_inr,
            stage=stage,
        )

    cost_records = [
        _estimate_cost(advocate_output_text, "claude-3-5-sonnet-20241022", "advocate"),
        _estimate_cost(critic_output_text, "gpt-4o", "critic"),
        _estimate_cost(judge_output_text, "gemini/gemini-1.5-pro", "judge"),
    ]

    total_cost = sum(c.cost_inr for c in cost_records)

    debate_result = DebateResult(
        advocate=AgentOutput(
            agent_role="advocate",
            model_used="claude-3-5-sonnet-20241022",
            output=advocate_output_text,
            tokens_used=cost_records[0].total_tokens,
            cost_inr=cost_records[0].cost_inr,
        ),
        critic=AgentOutput(
            agent_role="critic",
            model_used="gpt-4o",
            output=critic_output_text,
            tokens_used=cost_records[1].total_tokens,
            cost_inr=cost_records[1].cost_inr,
        ),
        judge=AgentOutput(
            agent_role="judge",
            model_used="gemini/gemini-1.5-pro",
            output=judge_output_text,
            tokens_used=cost_records[2].total_tokens,
            cost_inr=cost_records[2].cost_inr,
            tools_called=["calculator", "current_date", "document_search"],
        ),
        final_recommendation=judge_output_text,
        total_tokens=sum(c.total_tokens for c in cost_records),
        total_cost_inr=total_cost,
    )

    return debate_result, cost_records
