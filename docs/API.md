# REST API

Base URL: `http://127.0.0.1:8000` (interactive docs at `/docs`). All bodies are
JSON. Endpoints marked 🔒 need `Authorization: Bearer <token>`.

| Method | Path | Description |
|---|---|---|
| POST | `/api/auth/register` | `{username, password, email?}` → `201 {access_token, token_type, expires_in, user}` |
| POST | `/api/auth/login` | `{username, password}` → `200 {access_token, ...}`; `401` on wrong credentials |
| GET 🔒 | `/api/auth/me` | current user |
| POST 🔒 | `/api/sessions` | upload one session (`SessionDto` with all trials). `201` new, `200` already stored (safe retry), `409` id belongs to another user, `422` invalid data |
| GET 🔒 | `/api/sessions` | history page; filters `task_type`, `difficulty`, `modality`, `include_cancelled`, `limit`, `offset` (newest first) |
| GET 🔒 | `/api/sessions/{id}` | session with all trials and its report |
| DELETE 🔒 | `/api/sessions/{id}` | delete one of your sessions |
| GET 🔒 | `/api/reports/{id}` | report of one session (`404` for cancelled sessions) |
| GET 🔒 | `/api/history/progress?task_type=...` | median RT and accuracy per session, oldest first (progress chart) |
| GET 🔒 | `/api/history/compare?a=...&b=...` | compare two sessions (b relative to a, ordered by time) |
| GET 🔒 | `/api/history/overview` | per task: session count, best/latest median, mean accuracy |
| GET | `/api/tasks` | task types and difficulty levels |
| GET | `/api/health` | `{status: "ok"}` |

## Upload example

```json
POST /api/sessions
{
  "id": "6f1c1f3e-2b7a-4c1e-9d55-8a0c3f2b9e10",
  "task_type": "GO_NO_GO", "modality": "VISUAL", "difficulty": "MEDIUM",
  "started_at": "2026-12-13T21:40:02Z", "ended_at": "2026-12-13T21:41:30Z",
  "status": "FINISHED",
  "trials": [
    {"trial_number": 1, "stimulus": "GREEN_CIRCLE", "stimulus_type": "GO",
     "should_respond": true, "expected_key": "SPACE", "response_key": "SPACE",
     "reaction_time_ms": 287.4, "stimulus_onset_ms": 1204.9,
     "is_correct": true, "outcome": "HIT", "error_type": null},
    {"trial_number": 2, "stimulus": "RED_SQUARE", "stimulus_type": "NO_GO",
     "should_respond": false, "expected_key": null, "response_key": null,
     "reaction_time_ms": null, "stimulus_onset_ms": 3120.0,
     "is_correct": true, "outcome": "CORRECT_REJECTION", "error_type": null}
  ]
}
```

Response:

```json
{"session_id": "6f1c1f3e-...", "created": true,
 "report": {"total_trials": 2, "correct_count": 2, "accuracy": 1.0,
            "median_rt_ms": 287.4, "mean_rt_ms": 287.4, "sd_rt_ms": null,
            "error_count": 0, "miss_count": 0, "false_alarm_count": 0,
            "anticipation_count": 0, ...}}
```

The server re-derives `outcome`, `is_correct` and `error_type` of every trial
from `should_respond`, `expected_key`, `response_key` and `reaction_time_ms`
with the shared `ResponseValidator`; a negative `reaction_time_ms` means the
key was pressed before the stimulus.

### Validation rules

* `status` must be `FINISHED` or `CANCELLED`; a finished session needs ≥ 1 trial.
* `trial_number` values are exactly `1..N`; at most 500 trials.
* A response needs a reaction time and vice versa; `|reaction_time_ms| ≤ 60000`.
* `ended_at ≥ started_at`; the task must support the modality (visual search is visual only).
