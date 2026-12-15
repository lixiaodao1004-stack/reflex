# Reflex — Reaction-Time Training Platform (Python)

INFO 5100 Course Project · Team: Bingjie Li, Zixuan Xu, Yi Qing, Yiyu Xue

Reflex is a 3-tier reaction-training platform: a **desktop client** that shows
stimuli and measures reaction time, an **application server** with a REST API,
and a **relational database**. It has four tasks (simple reaction, choice
reaction, visual search, go/no-go), visual and audio stimuli, three difficulty
levels, post-session reports and session history with comparison.

This is a Python implementation of the two design documents
(*Reflex System Architecture Diagrams* and *Reflex – System Design
Architectural Diagrams*). The original design names Java technologies; each
one is mapped to its Python equivalent while keeping the same architecture,
class names and design patterns (see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)).

| Design (Java)            | This project (Python)                                   |
|--------------------------|---------------------------------------------------------|
| JavaFX desktop client    | Tkinter desktop client (`reflex_client`)                |
| Spring Boot REST server  | FastAPI server (`reflex_server`)                        |
| Spring Data JPA / JDBC   | SQLAlchemy 2.0 ORM                                      |
| MySQL / PostgreSQL       | SQLite by default; MySQL / PostgreSQL via one URL       |
| JWT filter               | PyJWT + FastAPI dependency (`get_current_user`)         |
| `System.nanoTime()`      | `time.perf_counter_ns()`                                |
| `reflex-common` module   | `reflex_common` package (enums, DTOs, shared scoring)   |

---

## 中文快速开始

```bash
# 1. 安装依赖（建议 Python 3.10+，先建虚拟环境）
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. 启动服务器（默认 http://127.0.0.1:8000，数据库为 ./reflex.db）
python -m reflex_server

# 3. （可选）生成演示账号 demo / demo123 和两周的模拟训练数据
python -m reflex_server.manage seed-demo

# 4. 另开一个终端，启动桌面客户端
python -m reflex_client
```

- 客户端用 Tkinter（Python 自带）。Linux 如果提示没有 tkinter：`sudo apt install python3-tk`。
- 浏览器打开 `http://127.0.0.1:8000/docs` 可以看到自动生成的 API 文档并直接调试。
- 运行测试：`pytest`（共 48 个测试，覆盖评分规则、服务器 API、任务引擎、离线缓存与同步、界面全流程）。
- 断网也能训练：结果先存在本机 `~/.reflex/users/<用户名>/pending/`，恢复连接后自动上传，不会重复。

---

## Quick start

```bash
pip install -r requirements.txt      # or: pip install -e ".[server,client,dev]"
python -m reflex_server              # API on http://127.0.0.1:8000 (docs at /docs)
python -m reflex_server.manage seed-demo   # optional: user demo / demo123 with sample history
python -m reflex_client              # desktop app
pytest                               # 48 tests
```

Optional low-latency audio: `pip install sounddevice numpy`. Without it the
client falls back to `winsound` (Windows), `afplay` (macOS) or `paplay`/`aplay`
(Linux), and finally the system bell.

### Configuration

| Variable | Default | Meaning |
|---|---|---|
| `REFLEX_DATABASE_URL` | `sqlite:///./reflex.db` | e.g. `postgresql+psycopg://user:pw@host/reflex` or `mysql+pymysql://user:pw@host/reflex` |
| `REFLEX_JWT_SECRET` | random per start | **Set this in production** (otherwise logins end when the server restarts) |
| `REFLEX_JWT_EXPIRE_MINUTES` | `1440` | Token lifetime |
| `REFLEX_SERVER_URL` | `http://127.0.0.1:8000` | Client: default server address |
| `REFLEX_HOME` | `~/.reflex` | Client: local data (buffer, saved login) |
| `REFLEX_CA_BUNDLE` | – | Client: CA file for a self-signed HTTPS server |
| `REFLEX_SYNC_INTERVAL` | `30` | Client: seconds between upload retries |

**HTTPS:** `python -m reflex_server --host 0.0.0.0 --ssl-certfile cert.pem --ssl-keyfile key.pem`,
then use `https://host:8000` as the server address in the client.

Client options: `python -m reflex_client --server URL --no-audio --feedback --data-dir DIR`.

---

## How it works

```
Desktop client (Tkinter)  --HTTPS + JSON-->  Application server (FastAPI)  --SQL-->  Database
 shows stimuli                                 user accounts                          users, task settings
 captures responses                            saves sessions + trials                sessions, trials
 measures reaction time                        generates reports                      session reports
 buffers session data                          compares sessions
```

1. **Login/Register → Home (choose task) → Setup (difficulty, stimulus) →
   Instructions → Practice → Session → Report → History** (train again loops back).
2. During the trial loop the client never contacts the server. Each trial is
   timed with `perf_counter_ns`, scored by `ResponseValidator`
   (RT < 100 ms or a press before the stimulus = anticipation, no response =
   miss, response to no-go = false alarm, wrong key), and appended to
   `pending/<session-id>.json` immediately (atomic write + fsync).
3. After the last trial the client shows the report at once (computed locally
   with the *same* `reflex_common.statistics` code the server uses) and
   uploads the whole session once: `POST /api/sessions`.
4. The server checks the client-generated session id: new → validate, re-score
   every trial, store trials, calculate the report, `201 Created`; already
   stored → `200 OK` with the stored report (no duplicate). The client then
   deletes the pending file.
5. If the network is down the session waits in the buffer
   (state *Waiting to upload*) and is retried automatically — never while a
   test is running.

### Screens

| Home | Go/No-Go trial | Report | Progress |
|---|---|---|---|
| ![](docs/screenshots/home.png) | ![](docs/screenshots/trial.png) | ![](docs/screenshots/report.png) | ![](docs/screenshots/progress.png) |

---

## Project structure

```
reflex/
├── reflex_common/            shared module (reflex-common)
│   ├── enums.py              TaskType, Modality, Difficulty, TrialOutcome, SessionStatus
│   ├── dtos.py               SessionDto, TrialDto, SessionSummaryDto, AuthRequest, ReportDto, ...
│   ├── difficulty.py         DifficultyConfig for 4 tasks x 3 levels
│   ├── validation.py         ResponseValidator
│   └── statistics.py         SessionStatistics (median, mean, SD, accuracy, error counts)
├── reflex_server/            Tier 2 - layered monolith
│   ├── controllers/          API layer: Auth, Session, Report, History, Task controllers
│   ├── services/             AuthService, SessionService, ReportService, ComparisonService, HistoryService
│   ├── repositories/         UserRepository, SessionRepository, TrialRepository, ReportRepository, TaskRepository
│   ├── security/             passwords (scrypt), JWT (JwtFilter -> dependencies.get_current_user)
│   ├── models.py             6 entities: USER, TASK_TYPE, DIFFICULTY_LEVEL, SESSION, TRIAL, SESSION_REPORT
│   ├── main.py / __main__.py app factory / run with uvicorn
│   └── manage.py             init-db, recalc-reports, seed-demo
├── reflex_client/            Tier 1 - MVC desktop client
│   ├── engine/               task engine: TaskFactory, ReactionTask, AbstractReactionTask,
│   │                         4 tasks, TrialListener, TrialRecorder, TestSession (State),
│   │                         HighResClock/ReactionTimer, InputHandler, ToneGenerator
│   ├── storage/              LocalSessionStore (pending/*.json), ApiClient, SyncService, AuthStore
│   ├── model/                AppModel with observable properties (data binding)
│   └── ui/                   views/ (screens), controllers/, widgets/ (stimulus canvas, charts)
├── tests/                    pytest suite (common, server, client, UI smoke test)
└── docs/                     ARCHITECTURE.md, API.md, screenshots
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for how every diagram maps to
code and [docs/API.md](docs/API.md) for the REST endpoints.

## Timing accuracy notes

- Reaction time is measured only on the client, so network delay never enters it.
- The visual onset is timestamped right after the drawing is flushed to the
  window system (`update_idletasks`). Tk cannot wait for the monitor's vertical
  refresh, so onsets carry up to one frame (~16 ms at 60 Hz) of display
  latency — the same for every trial, which keeps comparisons fair.
- Audio onsets are timestamped when playback is started; the sound device adds
  a small constant delay (lowest with `sounddevice`).
- The design accepts that results depend on an honest client; the server still
  re-scores every trial from its raw fields.
