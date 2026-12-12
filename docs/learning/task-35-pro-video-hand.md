# Task 35 — Pro video: no hands touching the product

Card: `kanban-md show 35` · Date: 12 Dec 2026 · Status: done

## In short

- The first real Pro video (order `17e5a75e`, card #19) showed **a hand lifting the bottle cap**.
- Fixed in 3 places: the workflow's **"no" list**, a **fixed sentence** at the end of every shot prompt, and the **director's rules** for shot prompts.
- I ran the **same shot again** (same start picture, same seed) and one more seed: **no hand in either**. But the bottle now **turns a little and its glass pattern changes**. That is the next problem.

![Before and after](task-35-hand-before-after.png)

Top row: before (a hand). Middle: the same seed after the fix. Bottom: seed 7 after the fix. Frames at 0.5, 1.5, 2.5, 3.5 and 4.7 s.

---

## 1. What changed

| File | What changed |
|---|---|
| [app/services/result_maker.py](../../app/services/result_maker.py) | new `STILL_PRODUCT` sentence; `make_pro_video` adds it to every shot prompt. **Read this first.** |
| [workflows/ltx_image_to_video.json](../../workflows/ltx_image_to_video.json) | node 4 (the "no" list): hand, fingers, person, opening the cap, pouring... |
| [prompts/write_plan.txt](../../prompts/write_plan.txt) | shot prompts say ONLY how the camera and light move; never people, hands, opening |
| [app/services/fake_ai.py](../../app/services/fake_ai.py) | the fake shot prompt: "Slow push in, soft light moves across the glass." |
| [tests/test_result_maker.py](../../tests/test_result_maker.py) | 1 new test (313 in total) |

---

## 2. The flow, step by step

What the video model gets for one shot of order `17e5a75e`:

```
director's shot prompt         "Slow push in, soft light moves across the glass."
 + STILL_PRODUCT (our code)    "The product stands alone, closed and completely still
                                in the center. Only the camera and the light move."
 = the prompt  (node 3)
 + the "no" list (node 4)      "..., hand, hands, fingers, arm, person, people, holding the product,
                                touching the product, opening the cap, removing the cap, ..."
```

`make_pro_video` in [result_maker.py](../../app/services/result_maker.py) joins the two parts just before `engine.make_shot(...)`.

---

## 3. The main part explained

### Why "hands" is only in the "no" list

| Where | Text | Why |
|---|---|---|
| prompt (what we want) | "stands alone, closed, completely still" | says only what we want |
| "no" list | "hand, fingers, opening the cap" | the model pushes AWAY from these |

A video model's text reader often misses the word "no". "No hands" in the normal prompt can make it draw hands, because the word "hands" is there. So "hands" goes only into the "no" list.

### Why the code adds the sentence (not only the director)

The director is an AI too, and card #30 showed it does not always obey. The fixed sentence is added by our code, so **every** shot has it, whatever the director writes.

---

## 4. Words you need

**Negative prompt (the "no" list)**
Text that tells the model what NOT to make. In our workflow it is node 4.

**Same seed, fair test**
The seed sets the random start. Same picture + same seed + new prompt = we see only what the prompt change did.

---

## 5. Try it yourself

```bash
.venv/bin/pytest tests/test_result_maker.py -v -k still     # $0

# A real shot needs ComfyUI (see README.md, "Pro video with ComfyUI"), about 4 minutes
```

---

## 6. How I checked it works

| Check | How | Result |
|---|---|---|
| New test fails first | `pytest tests/test_result_maker.py` | 1 failed (expected) |
| All tests | `pytest -q`, exit code checked | `313 passed`, exit 0 |
| Same shot as before | start picture of `17e5a75e`, seed 926558, 5 s, ComfyUI | **no hand**, 220 s |
| Another seed | seed 7 | **no hand**, 206 s |

**Not fixed / still open:**
- **The bottle turns a little and the pattern on the glass changes** (hexagons become other shapes, red marks appear) in both new shots. Ideas to try next: "rotating, spinning, turning, changing pattern" in the "no" list; a smaller camera move; a lower `strength`; or a bigger LTX model.
- Only 2 seeds and 1 product were tested. A hand may still appear sometimes.
- Not tested with the real director's shot prompts (only the fake one).

---

## 7. Different from the plan

There was no card for this. I made card #35 for it.

---

## 8. What you learned

1. **Say what you want in the prompt; put what you do not want in the "no" list.**
2. **Our code adds a safety sentence**, so it does not depend on the AI director.
3. **Test the fix with the same seed**, so you see only what your change did.

## Next card

Fix the turning bottle and changing pattern (not on the board yet).
