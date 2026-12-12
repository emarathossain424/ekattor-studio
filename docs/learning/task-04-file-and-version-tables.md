# Task 4 — File and VersionFile tables

Card: `kanban-md show 4` · Date: 12 Dec 2026 · Status: done

## In short

- New table **`files`**: one row for every file of an order (her photo, upgraded photo, preview, scene, shot, result). The file itself stays on disk. The row says where it is and how it was made.
- New table **`version_files`**: says which files each result version uses. One file can be used by many versions, so we never pay twice for the same file.
- You learn **foreign keys** (a field that points to a row in another table) and a **link table**.

---

## 1. What changed

| File | New? | What changed | Lines |
|---|---|---|---|
| [app/models.py](../../app/models.py) | changed | `File` (line 87) and `VersionFile` (line 127). **Read this first.** | 142 |
| [tests/test_models.py](../../tests/test_models.py) | changed | 5 new tests | 257 |

---

## 2. The flow, step by step: the files of one video order

Rina makes a Standard video (order `a1b2c3d4`). Then she edits the price. Here is every row the two tables get.

```
her photo ──upgrade──▶ upgraded photo ──▶ preview image ──▶ scene 2, scene 3
  (file 1)              (file 2)            (file 3)          (files 4, 5)
                                                  │
                         version 1 = files 3, 4, 5 + result 6
                         version 2 = files 3, 4, 5 + result 7   ← only the text changed
```

| Step | What happens | Row added to `files` | Rows added to `version_files` |
|---|---|---|---|
| 1 | She uploads her photo | id **1**, kind `photo` | — |
| 2 | The AI upgrades it | id **2**, kind `upgraded_photo`, `source_id = 1` | — |
| 3 | The preview image is made. She approves it. | id **3**, kind `preview_image`, `approved = True` | — |
| 4 | 2 more scene pictures are made | ids **4**, **5**, kind `scene_image` | — |
| 5 | The first video is finished | id **6**, kind `result` | `(a1b2c3d4, 1, 3)`, `(a1b2c3d4, 1, 4)`, `(a1b2c3d4, 1, 5)`, `(a1b2c3d4, 1, 6)` |
| 6 | She edits: "make the price bigger". Only the text layer changes, so the pictures are **reused**. | id **7**, kind `result` | `(a1b2c3d4, 2, 3)`, `(a1b2c3d4, 2, 4)`, `(a1b2c3d4, 2, 5)`, `(a1b2c3d4, 2, 7)` |

**What to notice:**
- Files 3, 4 and 5 are saved **once** but linked to **2 versions**. We did not pay the AI again for them.
- File 2 points back to file 1 with `source_id`. So when she taps "Use my original", we know which photo to use instead.

**Who does each step (future cards):**

| Step | Card | Function |
|---|---|---|
| 1 | #26 | the upload route saves the `photo` row |
| 2–3 | #20 | `result_maker.make_preview` |
| 4–6 | #21, #22 | `result_maker.make_result` |
| Reuse check in step 6 | #14 | `files.find_reusable` (finds a file with the same `fingerprint`) |

This card only makes the **tables**. The cards above fill them.

---

## 3. The main part explained

### `File` ([app/models.py:87](../../app/models.py#L87))

| Field | Example | Meaning |
|---|---|---|
| `id` | `3` | A number the database gives (1, 2, 3...) |
| `order_id` | `"a1b2c3d4"` | **Foreign key** to `orders.id` |
| `kind` | `"preview_image"` | One of 7 kinds (listed in the code comment) |
| `path` | `"storage/orders/a1b2c3d4/preview_1.png"` | Where the file is on disk |
| `approved` | `True` | She said "yes" to this preview |
| `use_original` | `False` | She tapped "Use my original" for this upgraded photo |
| `source_id` | `1` | **Foreign key** to another row in `files` (the photo it came from) |
| `note` | `"make the price bigger"` | The change text that made this file |
| `fingerprint` | `"a1b2c3d4e5f6a7b8"` | Short code of how it was made. Same code = reuse it (card #14). |
| `cost_usd` | `0.014` | What it really cost |

### `VersionFile` ([app/models.py:127](../../app/models.py#L127))

Only 3 fields: `order_id`, `version`, `file_id`. All 3 **together** are the primary key. So the same link (same order, same version, same file) cannot be saved twice.

---

## 4. Words you need

**Foreign key**
A field whose value must be the id of a row in another table. The database checks it.
```python
order_id: str = Field(foreign_key="orders.id")
# File(order_id="nope1234", ...)  → saving fails: there is no order "nope1234"
```

**Primary key**
The field (or fields) that make each row unique. No two rows can have the same value.

**Composite primary key**
A primary key made of several fields together.
```python
order_id: str = Field(primary_key=True)
version: int = Field(primary_key=True)
file_id: int = Field(primary_key=True)
```

**Link table ("many to many")**
A table that only connects two other things. One version uses many files, and one file can be in many versions. `version_files` holds those connections.

**Index**
A sorted list the database keeps, so searching by that field is fast. We index `order_id` ("all files of this order") and `fingerprint` ("is there a file made the same way?").

**`select(...).where(...)`**
How you ask the database for rows. Used in the test:
```python
query = select(VersionFile).where(VersionFile.file_id == 7).order_by(VersionFile.version)
rows = session.exec(query).all()
```

---

## 5. Try it yourself

```bash
# 1. Run the tests
.venv/bin/pytest tests/test_models.py -v

# 2. Look at the real tables in PostgreSQL (after the tests)
/opt/homebrew/opt/postgresql@17/bin/psql -d ekattor_test -c '\d files'
/opt/homebrew/opt/postgresql@17/bin/psql -d ekattor_test -c '\d version_files'
# Look for "Foreign-key constraints" and "PRIMARY KEY, btree (order_id, version, file_id)"
```

---

## 6. How I checked it works

| Check | Command | Result |
|---|---|---|
| Tests fail before the code | `.venv/bin/pytest tests/test_models.py -q` | import error: `File` does not exist (expected) |
| All tests pass after | `.venv/bin/pytest -q` | `25 passed` |
| One shot linked to 2 versions | `test_one_file_in_two_versions` | versions `[1, 2]` |
| Same link twice is refused | `test_same_file_twice_in_one_version_is_refused` | `IntegrityError` |
| A file with a fake order is refused | `test_file_needs_a_real_order` | `IntegrityError` |
| Real tables have the keys | `psql -d ekattor_test -c '\d files'` | 2 foreign keys, 2 indexes |

---

## 7. Different from the plan

1. Two extra tests, to show the database rules in action: `test_same_file_twice_in_one_version_is_refused` and `test_file_needs_a_real_order`.
2. No `created_at` on `File` (the plan does not ask for it). The `id` already grows in the order files are made, so "first photo first" can sort by `id`.

---

## 8. What you learned

1. A **foreign key** makes the database refuse a row that points to nothing.
2. A **link table** lets one file belong to many versions. This is how edits reuse files and save money.
3. `id: int | None = Field(default=None, primary_key=True)` means "the database fills in the number when I save". Read `photo.id` only **after** `session.commit()`.

## Next card

**#5 — Order steps (state machine).** You will write the rules for which customer action is allowed in which order status.
