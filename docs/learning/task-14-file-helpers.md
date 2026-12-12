# Task 14 — File helpers: save, fingerprint, reuse

Card: `kanban-md show 14` · Date: 12 Dec 2026 · Status: done

## In short

- New file [app/services/files.py](../../app/services/files.py): small helpers that keep **files on disk** and **rows in the `files` table** (card #4) together.
- **Fingerprint:** a 16-letter code of *how* a file was made. Same recipe → same code → **reuse the old file for free**.
- **Reference images:** the exact pictures to send with every new picture of an order: the approved preview first, then her photos (upgraded, or original if she asked).

---

## 1. What changed

| File | New? | What it is | Lines |
|---|---|---|---|
| [app/services/files.py](../../app/services/files.py) | new | 9 small helpers. **Read this first.** | 148 |
| [tests/test_files.py](../../tests/test_files.py) | new | 16 tests | 197 |

---

## 2. The flow, step by step

### 2a. Reuse: Rina asks "make the price bigger" (card #22 will do this)

Version 1 of her video has 3 scene pictures. Each was saved with its fingerprint:

```
scene 1: fingerprint(["Scene 1: the same bottle, warm light", 3.33, "zoom_in", photo_1.png]) = "9f2c41d0a7b3e815"
```

Now she changes only the price. The new plan has the **same** picture prompts (card #10/#11 keep them word for word):

```
for each picture in the new plan:
   │
   │ 1. code = fingerprint([prompt, seconds, effect, reference photos...])
   │                                            → "9f2c41d0a7b3e815"  (the same as before)
   │ 2. old = find_reusable(session, "a1b2c3d4", code)
   │        → finds scene_1.png (same order, same code, file still on disk)
   │
   ├── found  → use scene_1.png again        cost $0
   └── None   → make a new picture, then add_file(..., fingerprint=code, cost_usd=0.014)
```

| Change she asks for | Picture prompts | Fingerprints | Pictures made again | Cost |
|---|---|---|---|---|
| "make the price bigger" | same | same | 0 | $0 |
| "use roses instead" | different | different | all 3 | 3 × $0.014 |

### 2b. Which pictures does the image model look at?

`reference_images(session, order)`:

```
1. approved_preview()     → the preview she said "yes" to?           → first in the list
2. for each of her photos (oldest first):
       upgraded_copy_of() → is there an upgraded copy?
         no, or she tapped "Use my original"  → her original photo
         yes                                   → the upgraded copy
```

**Example** with 2 photos, where she tapped "Use my original" on photo 1 because the upgrade changed the label:

| Row in `files` | kind | Notes |
|---|---|---|
| 1 | `photo` | photo_1.png |
| 2 | `upgraded_photo` | source_id = 1, **use_original = True** |
| 3 | `photo` | photo_2.png |
| 4 | `upgraded_photo` | source_id = 3 |
| 5 | `preview_image` | **approved = True** |

Result: `[preview_1.png, photo_1.png, upgraded_2.png]`

---

## 3. The main part explained

| Helper | Does | Used by |
|---|---|---|
| `order_dir(order_id)` | `storage/orders/<id>/`, made if missing | everyone who saves a file |
| `public_url(path)` | `/files/orders/<id>/<name>` for React | card #25 (order view) |
| `fingerprint(parts)` | 16-letter code of a list of parts | cards #20–#22 |
| `file_content_code(path)` | SHA-256 of what is inside a file | `fingerprint` |
| `add_file(...)` | one row in `files`, returns it with its new `id` | cards #20–#22, #26 |
| `find_reusable(...)` | same order + same code + still on disk | card #22 |
| `photos_for(...)` | her photos, first one first | card #20 |
| `reference_images(...)` | see 2b | cards #20–#22 |
| `approved_preview(...)`, `upgraded_copy_of(...)` | small lookups for `reference_images` | — |

### Why files count by content, not name

```python
fingerprint(["prompt", Path("photo_1.png")])
```
uses a code of the **picture inside** `photo_1.png`. If she uploads a new photo with the same name, the code changes, so we do not wrongly reuse a picture made from her old photo.

---

## 4. Words you need

**SHA-256 (`hashlib.sha256`)**
Turns any text or bytes into a long code. Same input → same code. A tiny change → a totally different code.
```python
hashlib.sha256("hello".encode("utf-8")).hexdigest()    # "2cf24dba5fb0a30e..."
```

**`.encode("utf-8")`**
Turns text into bytes. SHA-256 works on bytes.

**`select(...).where(...).order_by(...)`**
Ask the database for rows. You can add `.where` many times: each one must be true.
```python
query = select(File).where(File.order_id == "a1b2c3d4").where(File.kind == "photo").order_by(File.id)
rows = session.exec(query).all()      # all matching rows
row = session.exec(query).first()     # only the first one, or None
```
Long queries are written over several lines inside `( )`, one `.where` per line, so each rule is easy to read.

**`File.approved == True` (not `is True`)**
Inside a database query, `==` is turned into SQL. `is True` would be checked by Python right away and break the query. The `# noqa: E712` comment tells the style checker this is on purpose.

**`session.refresh(row)`**
Reads the row back from the database after saving, so `row.id` has its new number.

**`Path.relative_to(folder)`**
The part of a path after a folder: `storage/orders/a1/x.png` relative to `storage` is `orders/a1/x.png`.

---

## 5. Try it yourself

```bash
.venv/bin/python -c "
from pathlib import Path
from app.services.files import fingerprint
print(fingerprint(['The same bottle on a gold table', 5, 'zoom_in']))
print(fingerprint(['The same bottle on a gold table', 5, 'zoom_in']))   # the same
print(fingerprint(['The same bottle on roses', 5, 'zoom_in']))          # different
print(fingerprint(['x', Path('static/sample-attar.png')]))
"

.venv/bin/pytest tests/test_files.py -v
```

---

## 6. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `.venv/bin/pytest tests/test_files.py -q` | import error (expected) |
| All tests pass after | `.venv/bin/pytest -q` | `143 passed` |

---

## 7. Different from the plan

1. **`fingerprint(parts)` takes one list**, not `fingerprint(*parts)`. A list is easier to read for a beginner: `fingerprint(["prompt", 5, photo])`.
2. **`find_reusable` skips files missing from disk.** If a file was deleted, it is made again instead of breaking later.
3. **`add_file` has `source_id`**, so an upgraded photo can point to its original (card #4's field).
4. Two small extra helpers, `approved_preview` and `upgraded_copy_of`, so `reference_images` reads like the rule in section 2b.
5. `photos_for` returns Paths (as planned). `reference_images` reads the `photo` rows itself, because it needs their ids.

---

## 8. What you learned

1. A **fingerprint** of the recipe is how the app knows "I made this exact picture before", and saves money.
2. Count a file by **what is inside it**, not its name.
3. Database queries with `select().where().order_by()`, and why `== True` (not `is True`) inside a query.

## Next card

**#15 — Price list and order total.** The fixed credit prices, and the total Rina sees once on the upload screen.
