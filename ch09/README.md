# Chapter 9 — Marketing Agents and Copilots

Companion code for chapter 9. A marketing agent plans and executes multi-step work
against the live martech stack: it builds audiences in a CDP, orders assets from
the copy and visual pipelines, schedules sends, and creates and activates paid
campaigns. These listings build the parts that make that safe to run: tools
classified by the effect they have on the world, a typed plan validated before
anything executes, a run log with idempotency keys, ports and adapters in front of
every vendor, an audience planner that can only use scores the catalog contains,
an action gate that binds a human approval to the exact arguments of a step, and
rollback by compensation.

Each file is named `C{LL}_Menguy_MarketingAISystems.py`, where `LL` is the listing
number in the manuscript. Northpeak and the Cascade spring push are the running
example.

## Files

| File | Listing | What it shows |
|---|---|---|
| `C01_...py` | 9.1 | `Effect` (READ, DRAFT, WRITE, PUBLISH, SPEND), `Tool`, and `ToolRegistry`: the planner sees only granted tools, and an ungranted tool cannot be called. `cascade_tools` is the tool set the other files use. |
| `C02_...py` | 9.2 | The planner: `PLANNER_PROMPT` (granted tools, brand policy, rules, the brief, and corrections on a retry), `PLAN_SCHEMA`, `make_planner(llm, policy)`, and `NeedsInput` for a brief the model cannot plan without asking. `scripted_llm` stands in for the model; the demo prints the exact prompt. |
| `C03_...py` | 9.3 | `Task` / `Plan`, `make_plan` (the planner is injected), `validate_plan` (granted tools, no missing dependencies, no cycle, spend within the budget), `order`, and `plan_until_valid`, which retries with the problems as feedback. `stub_planner` returns the Cascade plan. |
| `C04_...py` | 9.4 | `RunLog` and `run_step`: a record before and after each tool call, keyed by `idem_key(run, task)`, so a resumed or retried run never repeats a completed side effect. Each record names the agent that proposed the step. |
| `C05_...py` | 9.5 | Long-running memory: `Checkpoint` (goal, decisions, open questions, expectations, ids), `resume_context` (priority-ordered rebuild under a token budget), and `compact`. |
| `skills/campaign-launch/` | 9.6 | A real skill: `SKILL.md` (frontmatter + instructions), `scripts/preflight.py` (a deterministic check the planner runs on its own plan), and `reference/send-windows.md` (loaded only when needed). `skills/audience-build/` is a second skill so `skill_loader.py` has a choice to make. |
| `C06_...py` | 9.6 | Runs the skill in listing 9.6: loads `SKILL.md` through `skill_loader.py`, then runs its preflight script on `plan.json` (passes) and `plan_bad.json` (four problems). |
| `plan.json`, `plan_bad.json` | example data | The Cascade plan as JSON, and a broken copy with a $600 daily cap and an activation step that waits on nothing. |
| `C07_...py` | 9.7 | Ports (`CDPPort`, `ExecutionPort`, `AdsPort`) and runnable in-memory adapters with idempotent creates and explicit undo; `VendorEmailAdapter` shows the shape of a real one (the book prints only the ports). |
| `C08_...py` | 9.8 | The data catalog (`FieldCard`, `ScoreCard`, `Catalog`) and `discover`: the scores that can rank customers for a need, exact matches and declared proxies, with age and staleness. |
| `C09_...py` | 9.9 | `AudienceAsk` / `AudiencePlan`, `validate_audience`, `compile_query` (consent filter by purpose), and `check_size`. |
| `C10_...py` | 9.10 | `gate_action`: steps at or above the policy's effect wait for an `Approval` bound to a hash of their exact arguments; spend steps must fit the hard ceilings. |
| `C11_...py` | 9.11 | `rollback`: compensate completed steps newest first, reporting what was undone, what is too late, and the spend that stays spent. |
| `C12_...py` | 9.12 | `reflect` (observations vs expectations) and the ambient classifier `classify` (log / digest / notify / ask): hard rules first (`must_notify`, the incident list, which neither a model nor the interruption budget can override), then the day-one `rule_choice` or a trained model, then the daily budget, then exploration. Returns `(decision, propensity)` and changes no state. |
| `C13_...py` | 9.13 | Training the alert model: `features`, `training_rows` (inverse-propensity weights, weak digest labels), `train` (multinomial logistic regression with per-owner terms), `as_model`, a calibration table, and the replay `gate`. The demo trains on 12 simulated weeks, shows a first candidate failing the gate, the promoted one passing, and a no-exploration model pinging people about events nobody acts on. |
| `delegation.py` | helper | Multi-agent delegation, described but not listed in the text: `AgentCard`, `Delegation` with an effect ceiling and budget slice, `delegate` (remote agents get DRAFT at most), and `accept`, which validates what comes back. A2A-style task states (`input-required`, `completed`, ...). |
| `skill_loader.py` | helper | The skill loader the text describes but does not list: `index_skills` / `advertise` (names and descriptions only), `activate` (body on demand, refused when the skill's `requires-tools` are not granted), `resource` (files inside the skill folder only). |
| `alert_sim.py` | helper | The simulated Northpeak notification history C13 trains on: four live campaigns, six owners with different habits, eleven event kinds, exploration on. Knows each owner's true response rates, so `replay` can score any policy on events it never surfaced. |
| `generate_copy_tool.py` | helper | `make_generate_copy`, described but not listed in the text: asset generation as a tool over the copy pipeline. The agent gets ids, flows, and hold reasons back, never the copy. |
| `publish_step.py` | helper | `publish`, described but not listed in the text: re-checks approvals, the channel ceiling, and the send window, then schedules through the port with the step's idempotency key. |

Listing 9.6 is a markdown file, `skills/campaign-launch/SKILL.md`; `C06_...py` loads and runs it. `skill_loader.py`, `delegation.py`, `generate_copy_tool.py`, and `publish_step.py` are runnable helpers for code the chapter describes in prose without printing it.

## Setup

```bash
python3 --version   # 3.10+ for the modern type hints
```

Standard library only, except C13, which needs `numpy` and
`scikit-learn` (`pip install numpy scikit-learn`). There is no API key: the planner is
an injected callable (`stub_planner` stands in for a call to your strong model
tier through `make_planner`), and every vendor sits behind a port with an in-memory adapter.

## Run

Files import each other by module name, so run them from inside this directory:

```bash
python3 C01_Menguy_MarketingAISystems.py   # granted tools; an ungranted call fails
python3 C02_Menguy_MarketingAISystems.py   # the planner's prompt, its plan, a question
python3 C03_Menguy_MarketingAISystems.py   # the Cascade plan, a rejected one, a retry
python3 C04_Menguy_MarketingAISystems.py   # crash mid-run, resume, no double send
python3 C05_Menguy_MarketingAISystems.py   # resume context on day twelve
python3 C06_Menguy_MarketingAISystems.py   # the launch skill, preflight on both plans
python3 skills/campaign-launch/scripts/preflight.py plan.json      # passes
python3 skills/campaign-launch/scripts/preflight.py plan_bad.json  # lists four problems, exits 1
python3 skill_loader.py                    # skills: advertise, activate, refuse
python3 delegation.py                      # delegation: merge, ask, reject remote
python3 C07_Menguy_MarketingAISystems.py   # idempotent adapters, cancel before/after send
python3 generate_copy_tool.py              # generation as a tool: cleared vs held
python3 publish_step.py                    # publish: blocked, window, idempotent retry
python3 C08_Menguy_MarketingAISystems.py   # discovery: proxy score vs stale exact score
python3 C09_Menguy_MarketingAISystems.py   # five audience plans, four rejected
python3 C10_Menguy_MarketingAISystems.py   # the action gate: run, wait, refuse
python3 C11_Menguy_MarketingAISystems.py   # rollback report after a bad launch
python3 C12_Menguy_MarketingAISystems.py   # reflection + ambient classifier
python3 C13_Menguy_MarketingAISystems.py   # train the alert model, replay gate, shadow diff
```

## Notes

- Tool effects, not tool names, drive the controls. A new tool gets an `Effect`
  when it is registered, and the gate and rollback treat it accordingly.
- The planner proposes and deterministic code disposes: nothing the model returns
  runs until `validate_plan` (C03), for audiences `validate_audience` (C09), and for delegated work `accept` (`delegation.py`)
  have passed it.
- Idempotency is carried twice: the run log skips completed steps (C04), and the
  key goes to the vendor so a request that timed out after taking effect is not
  repeated (C07).
- The vendor endpoint names in `VendorEmailAdapter` are placeholders; real
  adapters follow each platform's current API.
