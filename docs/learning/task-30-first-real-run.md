# Task 30 — The first real run with OpenRouter

Card: `kanban-md show 30` · Date: 12 Dec 2026 · Status: done

## In short

- The first orders with the **real AI** (the cheap test models from D74). 2 image ads and 2 Standard 10 s videos. **Spent: about $0.09–$0.12** (key limit $0.30).
- The real run found **3 problems** that the fake tests could not find. The AI does not always follow its instructions. All 3 are fixed in code, with 17 new tests.
- After the fixes, a real 10 s video order (`54a42085`) came out right: clean questions, 3 scenes, **10.0 seconds**.

---

## 1. What changed

| File | What changed | Lines |
|---|---|---|
| [app/services/director_shapes.py](../../app/services/director_shapes.py) | new: `clean_questions`, `fill_missing_defaults`, `expected_counts`, `check_plan`, `fix_scene_seconds`. **Read this first.** | 271 |
| [app/services/director.py](../../app/services/director.py) | `ask_questions` cleans the AI's questions; new `ask_for_plan` checks every plan | 214 |
| [prompts/ask_questions.txt](../../prompts/ask_questions.txt) | clearer rules: defaults, no example price, clean options | — |
| [prompts/write_plan.txt](../../prompts/write_plan.txt) | an example for 10 s: 3 pictures of 4, 3 and 3 s | — |
| [tests/test_director.py](../../tests/test_director.py) | 17 new tests (290 in total) | — |
| `.env` | your real key, `DIRECTOR_ENGINE=openrouter`, `IMAGE_ENGINE=openrouter`. **Not in git.** | — |

---

## 2. The 3 problems the real AI showed

| # | What the AI did | What happened | The fix |
|---|---|---|---|
| 1 | Left out the `default` of `choice` and `multi` questions (twice) | `check_questions` said "bad" → she got the **backup questions**, not the AI's | `fill_missing_defaults`: use the first option |
| 2 | Planned **1 picture of 3.3 s** for a 10 s video | The video was **3.3 s long** | `check_plan`: wrong count → ask again; `fix_scene_seconds`: share the length equally |
| 3 | Options like `"default: "` and `"Luxury"` twice; the price default `"e.g., 499 BDT"` | Junk chips; a **made-up price** could go on her ad if she skips | `clean_questions` + clearer prompts |

**The lesson:** the prompt said all of this already. A cheap model does not always obey. **Code must check the AI's answer and fix what it can.**

---

## 3. The flow, step by step

### Questions: `director.ask_questions`

```
AI answer (JSON)
   │ ask_once            wrong shape?            → ask again
   │ clean_questions     drop junk options, "e.g." defaults
   │ fill_missing_defaults   choice → first option, multi → [first option]
   │ check_questions     5–6 questions, defaults... bad? → ask again
   ▼
good questions            (bad twice → the backup questions, as before)
```

Real example, order `9f648117`, question `q1`:

| Step | `options` | `default` |
|---|---|---|
| from the AI | `Luxury, Calm, Refreshing, Traditional, "default: ", Luxury` | `Luxury` |
| after `clean_questions` | `Luxury, Calm, Refreshing, Traditional` | `Luxury` |

### Plans: `director.ask_for_plan` (used by `write_plan` and `apply_changes`)

```
AI answer (JSON)
   │ ask_once            wrong shape?                 → ask again
   │ check_plan          right number of pictures?   → no: ask again
   │ fix_scene_seconds   seconds add up to the length? no: share equally
   ▼
good plan                 (bad twice → DirectorError "Please try again")
```

`expected_counts(order)` gives the right numbers:

| Order | Pictures | Shots |
|---|---|---|
| image, image_ad | 1 | 0 |
| Standard 5 s | 2 | 0 |
| Standard 8 s or 10 s | 3 | 0 |
| Pro 5 s | 1 | 1 |
| Pro 8 s or 10 s | 2 | 2 |

Real example: order `9f648117` got 1 picture → before the fix: a 3.3 s video. Order `54a42085` (after the fix): 3 pictures, 3.33 s each → **10.0 s**.

---

## 4. The real orders

| Order | Type | What happened | Real cost |
|---|---|---|---|
| `31df7b63` | image ad | backup questions (problem 1). Stopped there. | $0.002 |
| `2146c71b` | image ad | after fix 1: good AI questions. Image keeps the real bottle, rose petals, "Rose Attar", "450 Tk" | $0.011 |
| `9f648117` | video, Standard 10 s | junk options (problem 3); preview good; **video only 3.3 s** (problem 2) | $0.055 |
| `54a42085` | video, Standard 10 s | after all fixes: clean questions, 3 scenes, **10.0 s**, name + price drawn | $0.048 |

### Price list vs real cost (test models, ৳122 per $)

| Order | Credits | Our estimate (D74) | Real cost |
|---|---|---|---|
| Image ad | 11 | $0.019 (৳2.3) | **$0.011** (৳1.3) |
| Standard 10 s video | 18 | $0.061 (৳7.4) | **$0.048–$0.055** (৳5.9–6.7) |

With 1 credit = $0.008: 11 credits = $0.088, 18 credits = $0.144. So the real cost is **about 1/8 (image) and 1/3 (video)** of what she pays. The price list (example numbers, D73) is safe with the test models.

---

## 5. Words you need

**Validate (check) the AI's answer**
Never trust it fully. Pydantic checks the **shape** (`Plan.model_validate`); our rules check the **content** (`check_plan`).
```python
plan = Plan.model_validate(answer_dict)   # shape: has pictures, music...
check_plan(plan, order)                   # content: 3 pictures for 10 s?
```

**`isinstance(x, str)`**
True if `x` is a text. Used in `is_example`, because a default can also be a list or True/False.

**`abs(x)`**
The size of a number without its sign: `abs(-0.05)` is `0.05`. Used to allow a tiny difference (`SECONDS_TOLERANCE = 0.1`).

---

## 6. Try it yourself

```bash
# The new rules, with a fake AI ($0)
.venv/bin/pytest tests/test_director.py -q -k "plan or clean or default"

# Which counts does a Pro 8 s order need?
.venv/bin/python -c "from app.models import Order; from app.services.director_shapes import expected_counts; print(expected_counts(Order(output_type='video', quality='pro', length_seconds=8)))"
# (2, 2)
```

A real run costs money. To go back to $0, set `DIRECTOR_ENGINE=fake` and `IMAGE_ENGINE=fake` in `.env`.

---

## 7. How I checked it works

| Check | How | Result |
|---|---|---|
| New tests fail first | `pytest tests/test_director.py` | import error (expected) |
| All tests | `pytest -q`, exit code checked | `290 passed`, exit 0 |
| Problem 1 fixed | real image ad `2146c71b` | AI questions, 1 call |
| Problems 2 + 3 fixed | real video `54a42085` | clean options, empty price default, 3 scenes, `ffprobe`: 10.0 s |
| The images | looked at the result and frames at 1, 5 and 9 s | same bottle (gold cap, hexagon pattern) everywhere |

**Not checked / still open:**
- **The costs do not match exactly.** Our database counts $0.116 for the 4 orders; the OpenRouter key page shows $0.090. OpenRouter may update its number late. Check again on the OpenRouter "Activity" page.
- The AI gave **no effects** (`""`), so all 3 scenes use `zoom_in`. It works, but every scene moves the same way.
- The text "Long-lasting scent" was placed in the **center**, over the bottle.
- The AI asked "Should we include background music?". Music is always on for videos, so this question is useless.
- Only the test models. The production models (D74) are not tried yet.
- No Pro video (needs ComfyUI). No "Change" or "Change with AI" with the real AI.

---

## 8. Different from the plan

1. The card only asked for one real run. The run found 3 problems, so **this card also fixed them** (you said yes).
2. I ran **4** real orders, not 2: 1 stopped early, and 1 more after the fixes.
3. Celery workers **do not reload** new code (only uvicorn has `--reload`). After a code change, stop `./dev.sh` with Ctrl+C and start it again.

---

## 9. What you learned

1. **Fake tests prove the code; a real run proves the AI.** The AI broke rules the prompt clearly gave.
2. **Fix small mistakes in code, ask again for big ones.** Missing defaults → fill in. Wrong picture count → ask again.
3. **Compare the real cost with the price list** after every model change.

## Next card

**#31 — Update the README and the learning guide.**
