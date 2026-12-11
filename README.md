# 🎓 Student Academic Assistant — Multi-Agent System (OpenAI Agents SDK)

A modular Python multi-agent academic assistant built with the **official OpenAI Agents SDK (`openai-agents`)**.  
Designed to demonstrate all 12 core concepts of the OpenAI Agents SDK in a clean, production-style project structure.

---

## 🧠 Architecture Overview

```
User Request
   │
   ▼
[Input Guardrail] ──► Academic Input Safety Agent (blocks cheating / unsafe requests)
   │ (if safe)
   ▼
Main Coordinator Agent (dynamic StudentContext instructions)
   ├── Tool (Agent as Tool): quick_topic_lookup ──► Research Agent
   ├── Handoff (with HandoffReason & on_handoff hook) ──► Study Planner Agent
   │        ├── @function_tool: get_student_courses
   │        ├── @function_tool: calculate_study_priority
   │        ├── Agent as Tool: get_topic_research_brief ──► Research Agent
   │        └── @function_tool(needs_approval=True): commit_study_schedule_to_calendar [HITL]
   ├── Handoff (with HandoffReason & on_handoff hook) ──► Research Agent
   │        ├── @function_tool: search_academic_knowledge_base
   │        ├── @function_tool: format_academic_citation
   │        └── @function_tool(failure_error_function=...): fetch_external_paper
   └── Handoff (with HandoffReason & on_handoff hook) ──► Quiz Agent
            ├── Agent as Tool: lookup_quiz_facts ──► Research Agent
            ├── @function_tool: grade_quiz_answers
            ├── @function_tool: get_past_quiz_scores
            └── @function_tool(needs_approval=True): submit_official_progress_report [HITL]
   │
   ▼
[Output Guardrail] ──► Academic Output Safety Agent + PII/Secret check
   │
   ▼
SQLiteSession (Persistent Memory) + LocalAcademicTracingProcessor + OpenAI Traces
```

---

## ✅ OpenAI Agents SDK Concepts Implemented (All 12)

| # | Concept | Where Implemented |
|---|---------|-------------------|
| 1 | **Basic Agents** | `src/agents_system/` (`coordinator_agent`, `study_planner_agent`, `research_agent`, `quiz_agent`, `academic_input_safety_agent`, `academic_output_safety_agent`) |
| 2 | **Agent Handoffs** | `src/agents_system/coordinator.py` (`handoff(...)` with `input_type=HandoffReason` & `on_handoff` hooks) |
| 3 | **Tools (`@function_tool`)** | `src/tools/study_tools.py`, `src/tools/research_tools.py`, `src/tools/quiz_tools.py` |
| 4 | **Agent as a Tool** | `research_agent.as_tool(...)` used in `coordinator.py`, `study_planner.py`, and `quiz_agent.py` |
| 5 | **Guardrails (Input & Output)** | `src/guardrails/academic_guardrails.py` (`@input_guardrail` + `@output_guardrail`) |
| 6 | **Context Management** | `src/context/student_context.py` (`StudentContext` + dynamic instruction functions via `RunContextWrapper`) |
| 7 | **Sessions** | `src/workflows/runner_service.py` (`SQLiteSession` persisted to `data/student_sessions.db`) |
| 8 | **Structured Outputs** | `src/models/schemas.py` (`StudyPlan`, `ResearchSummary`, `QuizResponse`, `SafetyCheckResult`, `HandoffReason`) |
| 9 | **Human-in-the-Loop (HITL)** | `needs_approval=True` on `commit_study_schedule_to_calendar` and `submit_official_progress_report`, handled via `result.interruptions`, `result.to_state()`, `state.approve()`, `state.reject()` |
| 10 | **Error Handling** | `paper_fetch_error_handler` (`failure_error_function`), `on_handoff` defensive logging, and `try/except` for `InputGuardrailTripwireTriggered`, `OutputGuardrailTripwireTriggered`, `MaxTurnsExceeded`, `ModelBehaviorError`, `AgentsException` |
| 11 | **Tracing** | `src/tracing/local_tracer.py` (`LocalAcademicTracingProcessor` + `add_trace_processor`) + `trace()` + `custom_span()` + `gen_trace_id()` |
| 12 | **Async Execution** | `asyncio.run(...)`, `await Runner.run(...)`, and `asyncio.gather(...)` in `main.py`, `runner_service.py`, and `demo_all_concepts.py` |

---

## 📁 Project Structure

```text
student-academic-assistant/
├── .env.example
├── .gitignore
├── README.md
├── requirements.txt
├── main.py                         # Interactive async CLI
├── demo_all_concepts.py            # Automated demo of all 12 SDK concepts
├── src/
│   ├── __init__.py
│   ├── config.py                   # Loads .env and validates OPENAI_API_KEY
│   ├── context/
│   │   ├── __init__.py
│   │   └── student_context.py      # StudentContext + dynamic instructions
│   ├── models/
│   │   ├── __init__.py
│   │   └── schemas.py              # Pydantic models for Structured Outputs
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── study_tools.py          # Course priority & HITL calendar save
│   │   ├── research_tools.py       # Knowledge base, citations & error-handled DOI fetch
│   │   └── quiz_tools.py           # Grading, history & HITL advisor report
│   ├── guardrails/
│   │   ├── __init__.py
│   │   └── academic_guardrails.py  # @input_guardrail & @output_guardrail
│   ├── agents_system/
│   │   ├── __init__.py
│   │   ├── safety_agent.py         # Academic Input & Output Safety Agents
│   │   ├── research_agent.py       # Research Agent
│   │   ├── study_planner.py        # Study Planner Agent
│   │   ├── quiz_agent.py           # Quiz Agent
│   │   └── coordinator.py          # Main Coordinator Agent with handoffs
│   ├── tracing/
│   │   ├── __init__.py
│   │   └── local_tracer.py         # Custom TracingProcessor -> console + logs/traces.json
│   └── workflows/
│       ├── __init__.py
│       └── runner_service.py       # Async Runner.run, HITL loop, session & error handling
└── tests/
    └── test_components.py          # Offline pytest suite verifying all components
```

---

## 💻 Setup & Running in VS Code (Windows)

### 1. Required VS Code Extensions
1. **Python** (`ms-python.python`) — by Microsoft
2. **Pylance** (`ms-python.vscode-pylance`) — auto-installed with Python extension for IntelliSense
3. **Python Debugger** (`ms-python.debugpy`) — for debugging & Run button

### 2. Create Virtual Environment & Install Dependencies
Open the VS Code Terminal (`Ctrl + ~`) inside `student-academic-assistant`:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

> **In VS Code:** Press `Ctrl + Shift + P` -> **Python: Select Interpreter** -> choose `.\.venv\Scripts\python.exe`.

### 3. Configure Your OpenAI API Key
1. Copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Open `.env` and replace `your_openai_api_key_here` with your OpenAI API key.
3. **Never commit `.env`** (it is already listed in `.gitignore`).

### 4. Run Tests & Verification
```powershell
pytest -v
python demo_all_concepts.py --offline-check
```

### 5. Run the Full Multi-Agent Demo & Interactive Assistant
```powershell
# Run the automated walkthrough of all 12 concepts (requires OPENAI_API_KEY in .env)
python demo_all_concepts.py

# Or start the interactive chat assistant
python main.py
```

---

## 🔍 Inspecting Traces (For Screenshots & Demo Recordings)
1. **OpenAI Traces Dashboard**: Every run prints a `trace_id`. Open `https://platform.openai.com/traces` while signed into your OpenAI account to view the visual timeline of Coordinator -> Handoffs -> Tools -> Guardrails.
2. **Local Trace File**: `logs/traces.json` automatically saves every trace and span locally for offline inspection.
