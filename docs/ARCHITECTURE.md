# Architecture: from the design diagrams to the code

This project combines the two design documents. Where they differ, the newer,
more detailed one (*System Design Architectural Diagrams*, Dec 3) decides the
structure, and details only the first one has are kept:

| Topic | Taken from | Result in code |
|---|---|---|
| 3 tiers, server layers, client MVC + task engine | Doc 2, Diagrams 1–3 | `reflex_server/`, `reflex_client/` |
| Shared module with enums + DTOs | Doc 1, Diagram 2 | `reflex_common/` |
| Local `pending/*.json` buffer, idempotent `POST /api/sessions` (201 / 200) | Doc 1, Diagram 3 | `storage/local_store.py`, `services/session_service.py` |
| RT < 100 ms = anticipation, no response = timeout/omission | Doc 1, Diagram 3 | `reflex_common/validation.py` |
| Report: median, mean, **SD**, accuracy, error counts | Doc 1 + Doc 2 | `reflex_common/statistics.py`, `SESSION_REPORT` table |
| 6 tables incl. TASK_TYPE, DIFFICULTY_LEVEL, SESSION_REPORT | Doc 2, Diagram 8 | `reflex_server/models.py` |
| `(session_id, trial_number)` unique | Doc 1, Diagram 4 | `uq_trial_per_session` constraint |
| Session states incl. *Waiting to upload* | Doc 2, Diagram 6 | `engine/session.py` |
| Five design patterns | Doc 2, Diagram 7 | `engine/` (see below) |
| Server calculates the report; client shows its own at once | Doc 2 Diagram 5 + Doc 1 step [4] | both call the same `SessionStatistics` |

## Diagram 1 – System architecture (3 tiers)

* **Tier 1** `reflex_client` – shows stimuli, captures responses, measures RT, buffers session data.
* **Tier 2** `reflex_server` – user accounts, saves sessions + trials, generates reports, compares sessions.
* **Tier 3** database via SQLAlchemy (SQLite / PostgreSQL / MySQL).
* The client only talks to the server over HTTP(S)+JSON; only the server touches the database.

## Diagram 2 – Server layers

Each layer calls only the layer below it.

| Layer | Classes |
|---|---|
| API (controllers + login check) | `AuthController`, `SessionController`, `ReportController`, `HistoryController` (+ `TaskController`) in `controllers/`; `get_current_user` in `dependencies.py` is the JwtFilter |
| Service | `AuthService`, `SessionService`, `ReportService`, `ComparisonService`, `HistoryService`, `TaskService` |
| Data access | `UserRepository`, `SessionRepository`, `TrialRepository`, `ReportRepository`, `TaskRepository` |

Services raise domain errors (`errors.py`) and never import FastAPI; `main.py`
maps them to HTTP status codes. Every user-facing repository query takes the
logged-in `user_id`, so results stay private (FR1).

## Diagram 3 – Client MVC and task engine

| Part | Code |
|---|---|
| View (screens) | `ui/views/`: Login, Home (task selection), Setup, Instructions, Runner (test screen), Report, History & comparison |
| Controller | `ui/controllers/`: one per screen; they start/stop tests, update the model and call the API client on a background thread |
| Model | `model/app_model.py`: user and settings, current session, trials and report as `Observable` properties that views subscribe to (data binding) |
| Task engine | `engine/`: `TaskFactory`, `ReactionTask` (4 types), `StimulusPresenter` (`ui/widgets/stimulus_canvas.py`), `InputHandler`, `HighResClock`, `TrialRecorder` |
| Local buffer | `storage/local_store.py` – saves trials during a test, cleared after upload |
| API client | `storage/api_client.py` – uploads session results, loads history and reports |

The engine is GUI-independent: it draws through the `StimulusPresenter` port and
schedules through the `Scheduler` port (`engine/ports.py`). The real app plugs in
Tk; tests plug in `engine/simulation.py` (virtual clock), which makes the timing
logic testable to the millisecond.

## Diagram 4 – Data flow

Input (account details, test settings, key presses) → client captures each trial
(stimulus time, response time, correct/wrong, error type) → **one upload per
session** → server validates, re-scores, stores every trial and calculates the
report → database → outputs: session report, history, comparison/progress chart.

## Diagram 5 – Sequence of one session

`InstructionsController` creates the task and a `TestSession` → `RunnerController`
starts it → loop per trial in `AbstractReactionTask.run_trial` (show stimulus,
key press, `TrialRecorder` saves the trial) → *trials done* → `ReportController`
calls `SyncService.upload` → `POST /api/sessions` → `SessionService` saves the
trials → `ReportService` calculates and saves the report → report returned and shown.
`SyncService` is paused for the whole trial loop.

## Diagram 6 – Session states (State pattern)

`engine/session.py` has one class per state: `ReadyState`, `PracticeState`,
`RunningState`, `FinishedState`, `UploadingState`, `WaitingToUploadState`,
`SavedState`, `CancelledState`. `TestSession` delegates every action to its
current state; an action that is not allowed raises `InvalidSessionAction`
(e.g. uploading before the last trial). Key presses are scored only in
Running (practice presses get feedback but are never saved). A cancelled
session deletes its buffer file and is not scored.

## Diagram 7 – Design patterns in the task engine

| Pattern | Where |
|---|---|
| Factory Method | `engine/factory.py` – `TaskFactory.create(type, level, modality, ...)` |
| Strategy | `engine/task_base.py` – `ReactionTask` interface; `TestSession` runs any task the same way |
| Template Method | `AbstractReactionTask.run_trial()` (marked `@final`) fixes **wait → present → capture → evaluate**; subclasses implement `build_plan()`, `present()`, `evaluate()` |
| Observer | `TrialListener.on_trial_done(record, practice)`; `TrialRecorder` writes to disk; the runner controller is a `SessionObserver` for progress |
| State | `TestSession` + the state classes above |

Adding a fifth task = one subclass of `AbstractReactionTask` + one line in
`TaskFactory._registry`.

## Diagram 8 – Database

```
users(user_id PK, username UQ, email UQ, password_hash, created_at)
task_types(task_type_id PK, name UQ, description)
difficulty_levels(difficulty_id PK, task_type_id FK, level_name, trial_count,
                  stimulus_duration_ms, response_window_ms, distractor_count,
                  no_go_ratio, choice_count)            UQ(task_type_id, level_name)
sessions(session_id PK = client UUID, user_id FK, difficulty_id FK, stimulus_mode,
         started_at, ended_at, status, uploaded_at, client_version)
trials(trial_id PK, session_id FK, trial_number, stimulus, stimulus_type,
       should_respond, expected_key, response_key, reaction_time_ms,
       stimulus_onset_ms, is_correct, outcome, error_type)   UQ(session_id, trial_number)
session_reports(report_id PK, session_id FK UQ, median_rt_ms, mean_rt_ms, sd_rt_ms,
                min_rt_ms, max_rt_ms, accuracy, total_trials, correct_count,
                error_count, miss_count, false_alarm_count, anticipation_count, calculated_at)
```

A user has many sessions; a task type has several difficulty levels; each
session uses one level, has many trials and at most one report (a cancelled
session has none). Because every trial is stored, `python -m
reflex_server.manage recalc-reports` can re-score all sessions if the rules change.

## Key design decisions (requirements)

| Decision | Requirement | Code |
|---|---|---|
| Timing measured only on the client | FR5 | `AbstractReactionTask`, `HighResClock`; no network during trials (`SyncService.pause`) |
| Each trial written locally as soon as it ends | FR10 | `TrialRecorder` → `LocalSessionStore.append_trial` (atomic replace + fsync) |
| Client session id = primary key = idempotency key | FR10 | `SessionService.upload` (201 new / 200 existing / 409 other user's id) |
| Every server query scoped to the logged-in user | FR1 | `SessionRepository.find_for_user`, `list_for_user` |
| All four tasks share one interface and flow | FR2 | `ReactionTask` / `AbstractReactionTask` |
