# Task 15 — Price list and order total

Card: `kanban-md show 15` · Date: 12 Dec 2026 · Status: done

## In short

- New file [app/services/estimator.py](../../app/services/estimator.py): the **price list** and the **total** Rina sees **once** on the upload screen (D68, D69).
- The total is exact and **never changes** after the order is made.
- Two **owner helpers** turn a real cost into a price: `estimate_cost()` and `to_credits()`.
- ⚠️ The example prices are **below our real cost** for the production models (see section 4). Real prices come later (D73).

---

## 1. What changed

| File | New? | What it is | Lines |
|---|---|---|---|
| [app/services/estimator.py](../../app/services/estimator.py) | new | `PRICE_LIST`, 3 customer functions, 3 owner helpers. **Read this first.** | 123 |
| [tests/test_estimator.py](../../tests/test_estimator.py) | new | 17 tests | 130 |

---

## 2. The flow, step by step

### 2a. The total on the upload screen

```
order_total([order, ...])
   │
   │ total = director (1)                          ← always, once
   │ for each order in the list:
   │     total += item_price(order)                ← image 10, or "video_<quality>_<length>"
   │     a video? remember it
   │ any video? total += preview (2)               ← once, only if there is a video
   ▼
total
```

| What Rina picks | Sum | Total |
|---|---|---|
| Image (Facebook post) | 1 + 10 | **11** |
| Video, Standard, 10 s | 1 + 2 + 15 | **18** |
| Video, Pro, 8 s | 1 + 2 + 48 | **51** |
| Campaign: Facebook post + Reel Standard 10 s | 1 + 2 + 10 + 15 | **28** |
| Campaign: Facebook post + Meta ad (images only) | 1 + 10 + 10 | **21** (no preview) |
| Campaign: Reel + Story video, both Standard 10 s | 1 + 2 + 15 + 15 | **33** (one preview) |

### 2b. Where those credits are taken (D69)

Rina sees **18** once. Then the 3 buttons take it in parts, with **no numbers on them**:

| Button | Takes | Function | Running total |
|---|---|---|---|
| Next | 1 | `PRICE_LIST["director"]` | 1 |
| See preview | 2 | `PRICE_LIST["preview"]` | 3 |
| Generate | 15 | `rest_after_preview(order)` = 18 − 1 − 2 | **18** |

A preview **change** is extra: `PRICE_LIST["preview_change"]` (2). It shows on its own button.

The API cards (#26, #27) add these numbers to `order.paid_credits`.

---

## 3. The main part explained

### The price list is one flat table

```python
PRICE_LIST = {
    "director": 1,
    "preview": 2,
    "preview_change": 2,
    "image": 10,
    "video_standard_5": 10,
    "video_standard_8": 13,
    "video_standard_10": 15,
    "video_pro_5": 30,
    "video_pro_8": 48,
    "video_pro_10": 60,
}
```

To change a price, change **one number** here. `item_price()` builds the name for a video from its quality and length: `f"video_{order.quality}_{order.length_seconds}"` → `"video_pro_8"`.

### The functions take Order objects

`order_total([order])` takes a **list of orders**, so the same function works for one order and for a Campaign. The orders do not need to be saved yet. The upload route can make them, get the total, then save them (card #26).

---

## 4. The owner helpers, and a warning about the example prices

| Helper | Does |
|---|---|
| `picture_count(order)` | How many AI pictures one order makes (image 1; Standard 10 s: upgrade + preview + 3 scenes = 5) |
| `estimate_cost(order, director_cost, picture_cost, video_cost_per_second)` | Our cost in $, from **measured** costs |
| `to_credits(cost)` | cost × `CREDIT_MARGIN` (3) ÷ `CREDIT_VALUE_USD` ($0.008), rounded **up** |

**The check I ran** with the production models (director ≈ $0.022, Gemini picture $0.034, Grok video $0.032/s):

| Order | Our cost | Price from the formula (margin 3) | Example price list now |
|---|---|---|---|
| Image | $0.056 (≈ ৳7) | 21 credits | 11 |
| Standard 10 s | $0.192 (≈ ৳23) | 72 credits | **18** ⚠️ below cost |
| Pro 10 s | $0.478 (≈ ৳58) | 180 credits | **63** ⚠️ about at cost |

So **before customers pay**, the price list must change. You can make the price lower or higher, but not lower than our cost. This was already decided to happen after the models are chosen (D73). Ideas that lower the cost from our earlier talk: skip the upgrade when the photo is good, and use the approved preview as scene 1.

### The tiny decimal trap

Computers store decimals a tiny bit wrong:

```python
0.2 * 3 / 0.008         # 75.00000000000001, not 75
math.ceil(75.00000000000001)   # 76  ← one credit too many!
```

So `to_credits()` rounds to 6 decimals first, then rounds up: `math.ceil(round(x, 6))` → 75. A test checks $0.2 → 75.

---

## 5. Words you need

**`math.ceil(x)`**
Round **up** to the next whole number. `math.ceil(3.1)` is 4. We round prices up so we never charge less than the cost.

**`round(x, 6)`**
Round to 6 numbers after the dot. `round(75.00000000000001, 6)` is `75.0`.

**Pure function**
Same input → same output, and nothing else changes. `order_total` and `to_credits` are pure, so they are very easy to test.

**f-string as a key**
```python
quality = "pro"
length = 8
f"video_{quality}_{length}"     # "video_pro_8"
```

---

## 6. Try it yourself

```bash
.venv/bin/python -c "
from app.models import Order
from app.services import estimator
post = Order(output_type='image', category='perfume', place='facebook_post')
reel = Order(output_type='video', quality='standard', length_seconds=10, category='perfume', place='reel')
print('image:', estimator.order_total([post]))
print('reel:', estimator.order_total([reel]))
print('campaign:', estimator.order_total([post, reel]))
print('\$0.2 →', estimator.to_credits(0.2), 'credits')
"

.venv/bin/pytest tests/test_estimator.py -v
```

---

## 7. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `.venv/bin/pytest tests/test_estimator.py -q` | import error (expected) |
| All tests pass after | `.venv/bin/pytest -q` | `160 passed` |
| Found the decimal trap | a loop over costs from $0.001 to $0.399 | $0.2 → 76 without the fix, 75 with it |

---

## 8. Different from the plan

1. **The price list is flat** (`"video_pro_8": 48`), not nested (`{"video": {"pro": {8: 48}}}`). One line per price is easier to read and change.
2. **The functions take `Order` objects**, not tuples. The same `order_total` works for one order and for a Campaign.
3. **`estimate_cost` takes measured costs as inputs**, and does not read OpenRouter's price list (card #8). That list has no price per picture.
4. **`to_credits` rounds to 6 decimals first**, because of the decimal trap.
5. **The price check** in section 4: the example prices are below cost for videos.

---

## 9. What you learned

1. A **flat dict** is a clear price table: one place to change prices.
2. Round prices **up**, but watch out for **tiny decimal errors** first.
3. Small pure functions with numbers are easy to test exactly.

## Next card

**#16 — Video engine shape + demo engine.** One shared shape for every video engine, and a free demo engine made with FFmpeg.
