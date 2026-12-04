# Asset-pin check reports red-run copies as missing pins

**What.** In a copy with no `.git`, the asset-pin check reports "does not exist in this repo" for each pin. Every red run of `validate.py` shows that noise. It should report unknown, as a shallow clone does.

**Where.** `scripts/shared_blocks.py`, `_check_url`. The branch at `have != 0` prints "pin ... does not exist in this repo". `validate.py` reaches it through `shared_blocks.py --check`. The no-`.git` path is not re-run here.

**Decision.** D117, dashboards may load fixed assets from a pinned repo copy.

**Retire.** The fix reads a copy with no `.git` as unknown, never fail. Its case is in `scripts/test_asset_pins.py`.
