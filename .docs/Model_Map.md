# Model Map: Per-Agent-Role Router & Specialist AI Narrative
**Freight-Room · Partner Prize Strategy (AI/ML API & Featherless)**

This document details the model routing structure used by Freight-Room agents and our specialized event-severity classifier. By mapping different models to specific roles, we demonstrate a load-bearing, multi-provider agentic architecture that qualifies for the **AI/ML API** and **Featherless** partner prizes.

---

## The Model Mapping

| Agent Role | Model ID | Provider | Framework | Rationale for Selection |
|---|---|---|---|---|
| **Logistics Agent** | `gpt-4o` | AI/ML API | LangGraph | Requires high-quality planning, complex reasoning, and structured output parsing to manage vessel schedules. |
| **Finance Agent** | `mistral-nemo` | AI/ML API | PydanticAI | Highly cost-effective, modern 12B model optimized for structured text tasks and basic numeric logic needed for demurrage and tariff estimates. |
| **Carrier Agent** | `claude-sonnet-4-6` | AI/ML API | PydanticAI | State-of-the-art conversational capabilities and negotiation logic required to resolve dispute resolutions with port operators. |
| **Dissent / Adversary Agent** | `google/gemma-3-4b-it` | AI/ML API | PydanticAI | A distinct, lightweight open-weights model serving as a genuine adversary to challenge logistics assumptions and simulate edge cases. |
| **Procurement Agent** | `gpt-4o` | AI/ML API | **CrewAI** | Requires strong multi-step reasoning to evaluate alternative supplier networks, cargo substitutions, and partial-release logistics plans. CrewAI's task-role structure is a natural fit for a specialist sourcing role. |
| **Customer-Impact Agent** | `gpt-4o-mini` | AI/ML API | PydanticAI | Fast, cost-efficient model for generating structured SLA impact assessments and concise stakeholder comms drafts — tasks that don't need frontier capability. |
| **Event-Severity Classifier** | `Qwen2.5-1.5B-Instruct` | Featherless | Standalone | Specialist OSS agent deployed on low-latency serverless infrastructure to parse raw logs and return event severity (0.0 - 1.0) and entities. |

---

## Partner Prize Narratives

### 1. Best Use of AI/ML API (Per-Agent-Role Model Router)
Rather than using a single model for all agents, we leverage **AI/ML API**'s multi-model endpoint as a dynamic **per-agent-role router** (`client_for(role)`). 
- Every agent pulls its LLM configuration programmatically.
- It allows us to match the frontier model capability (e.g. `claude-sonnet-4-6` for negotiation vs `gpt-4o` for logistics planning) to the specific agent domain.
- If a provider goes down or becomes slow, the router can immediately point the role to an alternative model with zero code changes.

### 2. Best Use of Featherless (Specialist OSS Classifier)
Our event-severity classifier runs on **Featherless**, loading lightweight open-source models (`Qwen2.5-1.5B-Instruct`) on demand.
- This represents our "specialist open-source model as an agent" design pattern.
- Rather than overloading frontier LLMs with basic classification tasks, the specialized OSS model performs fast, single-purpose classification to calculate `DisruptionEvent.severity` with low overhead.
