# Task 5 — Order steps (state machine)

Card: `kanban-md show 5` · Date: 12 Dec 2026 · Status: done

## In short

- An order is always at **one step** (its `status`). This card writes the rules: **which customer action is allowed at which step**.
- All the rules are in **one small file**, [app/order_flow.py](../../app/order_flow.py). No other file decides this.
- It also says where an order goes after the answers: **video → preview first**, **image → straight to the result**.

---

## 1. What changed

| File | New? | What it is | Lines |
|---|---|---|---|
| [app/order_flow.py](../../app/order_flow.py) | new | The steps and the rules. **Read this first.** | 87 |
| [tests/test_order_flow.py](../../tests/test_order_flow.py) | new | 13 tests | 103 |

---

## 2. The flow, step by step

### 2a. The steps of an order

**Image** (Rina's Facebook post, order `b7c8d9e0`):

```
asking ──▶ waiting_answers ──▶ making_result ──▶ done
```

**Video** (Rina's Reel, order `a1b2c3d4`):

```
asking ──▶ waiting_answers ──▶ making_preview ──▶ waiting_preview_ok ──▶ making_result ──▶ done
                                     ▲                    │
                                     └──── "change" ──────┘
```

| Step (status) | What is happening | Who is working |
|---|---|---|
| `asking` | The director writes the questions | AI (worker) |
| `waiting_answers` | Rina answers the questions | Rina |
| `making_preview` | Video only: upgraded photos, plan and preview image | AI (worker) |
| `waiting_preview_ok` | Video only: Rina checks the preview | Rina |
| `making_result` | The final image or video is made | AI (worker) |
| `done` | The result is ready. Rina can ask for edits. | Rina |

The steps where **Rina** works are the only steps where she can do an action.

### 2b. What happens when Rina taps a button

Example: Rina taps **"See preview"** to send her answers. The order is `a1b2c3d4`, a video.

```
Rina taps "See preview"
   │
   ▼
API route (card #27) calls  order_flow.require(order, "answers")
   │
   ▼
require() calls allowed(order, "answers"), which checks 4 things in order:
   1. Is the worker busy?                      busy = False            ✓
   2. Is "answers" a known action?             yes                     ✓
   3. Is it "preview" on an image order?       no                      ✓
   4. Is the status the one "answers" needs?   waiting_answers = ✓
   │
   ├── all ✓ → allowed: the route saves her answers,
   │           then asks after_answers(order) → "making_preview" (because it is a video)
   │
   └── any ✗ → FlowError("Your order is not ready for this step.")
               the route answers 409 Conflict
```

| Step | File and function |
|---|---|
| The route gets the tap | `app/routes/orders.py` (card #27) |
| Check the rules | [order_flow.require](../../app/order_flow.py#L70) → [order_flow.allowed](../../app/order_flow.py#L51) |
| Choose the next step | [order_flow.after_answers](../../app/order_flow.py#L80) |

### 2c. Double click

Rina taps "See preview" **twice**, very fast.

| Tap | `busy` | Result |
|---|---|---|
| 1st | `False` | Allowed. The work starts and `busy` becomes `True`. |
| 2nd | `True` | Refused: "We are still working on your order. Please wait a moment." |

So the AI runs **once**, and she pays **once**.

---

## 3. The main part explained

### The rules table: `ACTIONS` ([app/order_flow.py:30](../../app/order_flow.py#L30))

```python
ACTIONS = {
    "answers": WAITING_ANSWERS,
    "photos": WAITING_ANSWERS,
    "preview": WAITING_PREVIEW_OK,
    "edits": DONE,
}
```

Read it like this: "the action `answers` needs the status `waiting_answers`".

| Action | What Rina does | Needed status |
|---|---|---|
| `answers` | Sends her answers | `waiting_answers` |
| `photos` | Uploads an angle photo the director asked for | `waiting_answers` |
| `preview` | Says "yes" or asks for a change (video only) | `waiting_preview_ok` |
| `edits` | Asks for a change to the finished result | `done` |

To add a new action later, you add **one line** here.

### The 5 functions

| Function | Returns | Example |
|---|---|---|
| `is_video(order)` | `True` / `False` | `video_ad` → `True` |
| `allowed(order, action)` | `True` / `False` | busy order → `False` |
| `require(order, action)` | nothing, or stops with `FlowError` | wrong step → `FlowError` |
| `after_answers(order)` | the next status | image → `"making_result"` |
| `FlowError` | (an error class) | message in simple words |

---

## 4. Words you need

**State machine**
A thing that is always in one state, with fixed rules for moving between states. A traffic light is one: red → green → yellow → red.

**Constant**
A name for a value that never changes. Written in CAPITALS.
```python
DONE = "done"
order.status == DONE      # safer than typing "done" everywhere (a typo like "dnoe" would fail silently)
```

**Dict as a lookup table**
```python
ACTIONS["edits"]      # "done"
"dance" in ACTIONS    # False
```

**Your own error class**
```python
class FlowError(Exception):
    """..."""

raise FlowError("Your order is not ready for this step.")
```
Other code can catch **only this kind** of error: `except FlowError:`.

**409 Conflict**
The web answer for "your request is fine, but the order is not at the right step for it". Card #27 sends it.

---

## 5. Try it yourself

```bash
.venv/bin/python -c "
from app import order_flow
from app.models import Order
order = Order(output_type='video', category='perfume', place='reel', status='waiting_answers')
print(order_flow.allowed(order, 'answers'))    # True
print(order_flow.allowed(order, 'edits'))      # False
print(order_flow.after_answers(order))         # making_preview
order.busy = True
order_flow.require(order, 'answers')           # FlowError: We are still working on your order...
"

.venv/bin/pytest tests/test_order_flow.py -v
```

---

## 6. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `.venv/bin/pytest tests/test_order_flow.py -q` | import error: no `order_flow` (expected) |
| All tests pass after | `.venv/bin/pytest -q` | `38 passed` |

The tests make `Order` objects in memory only. They do not use the database.

---

## 7. Different from the plan

1. A 4th action, **`photos`**, for the angle photo upload (route 4 in the spec). The plan listed only 3 actions, but the spec says this route is allowed only in `waiting_answers`, so the rule belongs here.
2. `require()` has 2 messages: one for "busy" and one for "wrong step". The plan asked for one simple message.
3. 8 extra tests (13 in total; the plan asked for 5), for example ad orders, unknown actions and the 2 messages.

---

## 8. What you learned

1. Keep all the "what is allowed when" rules in **one file**. Then every route follows the same rules.
2. A **dict** can be a rules table: action → needed status. Adding a rule is one line.
3. The `busy` flag stops **double clicks**, so the AI runs once and she pays once.

## Next card

**#6 — OpenRouter: ask for JSON.** Your first call to a real AI service (in tests, a fake one).
