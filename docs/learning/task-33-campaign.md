# Task 33 — Campaign: several places from one upload

Card: `kanban-md show 33` · Date: 12 Dec 2026 · Status: done

## In short

- **One upload, several places.** `POST /api/orders` with `tool=campaign` and `places=facebook_post,reel` makes **one order per place**. The director asks its questions **once**.
- You decided 2 things (now decision **D75**): the shared questions and the preview live on a **lead order**, and React follows the whole set with **one address**: `GET /api/campaigns/{campaign_id}`.
- The card's "Done when" works on the real server in fake mode: Facebook post + Reel → **1 PNG + 1 MP4**, **paid 28 of 28** credits.

---

## 1. What changed

| File | New? | What changed | Lines |
|---|---|---|---|
| [app/services/campaign.py](../../app/services/campaign.py) | new | small helpers: which place leads, is this the lead, all orders of a Campaign, one status for the set. **Read this first.** | 112 |
| [app/routes/orders.py](../../app/routes/orders.py) | changed | `places` field, `check_campaign_choices`, `create_campaign`, `start_items` | 547 |
| [app/routes/campaigns.py](../../app/routes/campaigns.py) | new | `GET /api/campaigns/{campaign_id}` | 41 |
| [app/schemas.py](../../app/schemas.py) | changed | `campaign_id` on every order; new `CampaignOut` | 166 |
| [app/services/files.py](../../app/services/files.py) | changed | `reference_images`: an item uses the lead's approved preview | — |
| [app/order_flow.py](../../app/order_flow.py) | changed | new status `waiting_campaign` | — |
| [app/main.py](../../app/main.py) | changed | adds the campaigns routes | — |
| [docs/decision-log.md](../decision-log.md) | changed | **D75**: your 2 decisions | — |
| [tests/test_campaign.py](../../tests/test_campaign.py) | new | 21 tests (311 in total) | 250 |

---

## 2. The flow, step by step

### Rina's Campaign: Facebook post + Reel, Standard 10 s (real order `400780f6`, fake mode)

```
 React                                   lead order 400780f6 (reel)   item bc968f02 (facebook_post)   campaign paid
 ─────                                   ──────────────────────────   ─────────────────────────────   ─────────────
 POST /api/orders  tool=campaign    →    asking → waiting_answers      waiting_campaign                 1 of 28
   places=facebook_post,reel             (questions, once)
 POST /api/orders/400780f6/answers  →    making_preview →              waiting_campaign                 3 of 28
                                         waiting_preview_ok
 POST /api/orders/400780f6/preview  →    making_result → done          making_result → done             28 of 28
   {"ok": true}                          result_v1.mp4                 result_v1.png
 GET /api/campaigns/400780f6  (every 1–2 s, the whole time)
```

1. **`create_order`** sees `tool == "campaign"` → `check_campaign_choices` → `create_campaign` (in [orders.py](../../app/routes/orders.py)).
2. **`create_campaign`**:
   - `campaign.lead_place(["facebook_post", "reel"])` → `"reel"` (the first video place).
   - The lead gets `campaign_id = its own id` (`400780f6`). Total 18 = director 1 + preview 2 + video 15. Paid 1.
   - The Facebook post gets `campaign_id = 400780f6`, status `waiting_campaign`, total 10, paid 0.
   - Her photo is saved in **both** orders. Only the lead's questions job is sent.
3. **Answers and preview** go to the lead, with the normal routes. Nothing new there.
4. **`decide_preview`** with `ok: true` → the lead's video job, then **`start_items(session, lead)`**:
   - for each waiting item: copy `questions` and `answers`, status `making_result`, paid = its total (10), send its job.
5. **The item's job** is the normal `make_result_task`. The director writes a plan for the Facebook post. `files.reference_images` puts **the lead's approved preview first**, so the post looks like the video.
6. **`get_campaign`** ([campaigns.py](../../app/routes/campaigns.py)) adds up the totals and asks `campaign.campaign_status` for one status.

### A Campaign with images only (Facebook post + Meta ad)

No video → no Quality, no Length, no preview (D67). The lead is the first place. Total 21 = 1 + 10 + 10. Her **answers** start every item at once (`start_items` is called in `send_answers`).

---

## 3. The main part explained

### How do we know the lead? Its id is the campaign id

| Order | `id` | `campaign_id` | Lead? |
|---|---|---|---|
| Reel | `400780f6` | `400780f6` | yes: `campaign_id == id` |
| Facebook post | `bc968f02` | `400780f6` | no |
| a normal order | `61139444` | `None` | not a Campaign |

**Why this way:** a new `is_lead` column would need a manual change to the existing `ekattor` database (`create_all` only makes **missing tables**, not missing columns). This rule needs no new column.

### The functions in `campaign.py`

| Function | Example | Answer |
|---|---|---|
| `split_places(text)` | `" facebook_post, reel ,"` | `["facebook_post", "reel"]` |
| `kind_for_place(place)` | `"reel"` / `"meta_ad"` | `"video"` / `"image"` |
| `has_a_video(places)` | `["facebook_post", "meta_ad"]` | `False` |
| `lead_place(places)` | `["facebook_post", "reel"]` | `"reel"` |
| `is_lead(order)` | the Reel order above | `True` |
| `orders_of(session, id)` | `"400780f6"` | `[reel, facebook_post]`, the lead first |
| `waiting_items(session, lead)` | before Generate | `[facebook_post]` |
| `campaign_status(orders)` | lead `waiting_preview_ok` | `"waiting_preview_ok"` |

### Credits

| | Lead (Reel) | Item (Facebook post) | Campaign |
|---|---|---|---|
| total | 1 + 2 + 15 = 18 | 10 | **28** |
| Next | +1 | — | 1 |
| See preview | +2 | — | 3 |
| Generate | +15 | +10 | **28** |

Each item keeps **its own** total and paid. So a refund for one failed item (later, D71) is easy: it is that item's numbers.

### New checks (all answer 422 with simple words)

| She sends | Answer |
|---|---|
| no places | `Pick at least one place.` |
| `places=facebook_post,moon` | `"moon" is not a place we know.` |
| `places=reel,reel` | `Pick each place only once.` |
| a video place without quality | `Pick Standard or Pro.` |
| images only, with quality | `Quality and length are only for videos.` |
| `tool=campaign` with `place` | `For a Campaign, send the places in "places", not "place".` |
| `tool=image` with `places` | `"places" is only for a Campaign.` |

---

## 4. Words you need

**Lead order**
The one order of a Campaign that does the shared work (questions, preview). The others follow it.

**`set(...)`**
A collection that keeps each value only once. We use it to find repeats:
```python
places = ["reel", "reel"]
len(set(places)) != len(places)    # True → a place was picked twice
```

**`continue`**
Skip the rest of this round of the loop and go to the next one:
```python
for place in places:
    if place == lead.place:
        continue                   # the lead is already made
```

**`try / except ... pass`**
Catch an error and go on. In `start_items`, if one item cannot be started, the error is already saved on that item, so we go on with the next item.

---

## 5. Try it yourself

```bash
# The Campaign tests ($0)
.venv/bin/pytest tests/test_campaign.py -v

# By hand: ./dev.sh, then in /docs:
#   POST /api/orders   tool=campaign  category=attar  places=facebook_post,reel
#                      quality=standard  length_seconds=10   (+ the photo)
#   GET  /api/campaigns/{the id}      ← watch the 2 items
#   POST /api/orders/{the id}/answers   {"answers": {}}
#   POST /api/orders/{the id}/preview   {"ok": true}
```

---

## 6. How I checked it works

| Check | How | Result |
|---|---|---|
| New tests fail first | `pytest tests/test_campaign.py` | import error (expected) |
| All tests | `pytest -q`, exit code checked | `311 passed`, exit 0 |
| The card's "Done when" | the steps above on the real server, fake mode | campaign `400780f6`: done; `result_v1.mp4` (10.0 s) + `result_v1.png`; paid 28 of 28 |
| No money spent | `openrouter.ai` lines in the log | 0 |
| Same style | test `test_item_uses_the_lead_preview_as_reference` | the lead's preview is the first reference |

**Not tested:**
- A Campaign with the **real AI**. I did not look at whether the post and the video really look like one set.
- A Campaign with **Pro** video (needs ComfyUI).

---

## 7. Different from the plan

1. **`places` is one text field** with commas (`facebook_post,reel`), not a list. It is easy to type in `/docs` and easy to read in the code.
2. **The director writes one plan per item** (at Generate), because each place has its own shape and type. The **questions** are asked only once, as planned. So a Campaign makes 1 more small director call per extra item. The price list counts the director once; with the test models one call costs about $0.001.
3. **The director's questions only know the lead's place.** For Facebook post + Meta ad, the lead is the Facebook post, so the director may not ask for a price, and the Meta ad gets no price text. Improve later by telling the director every place of the set.
4. **No refunds yet** (D73). A failed item shows its `error` and can be retried alone, for free.

---

## 8. What you learned

1. A **simple rule** (`campaign_id == id`) can replace a new column or table.
2. **Reuse the normal flow:** the lead is a normal order; only "start the other items" is new.
3. **Keep money per item**, so the totals add up and later refunds stay simple.

## Next card

**#19 — MANUAL: install ComfyUI** (only for Pro video). It is a manual card: you do it by hand.
