# token-vesting-sim

Token vesting schedules in pure Python — no dependencies.

Models the linear-vesting-with-cliff pattern used by token grants
(e.g. OpenZeppelin's `VestingWallet`): nothing vests before the cliff,
then tokens vest linearly until the end of the schedule. A revocable
schedule can be revoked by the owner, freezing vesting at the revoke
time and returning the unvested remainder.

Times are integer timestamps (seconds); amounts are integer token
units, so vested amounts never suffer floating-point rounding.

## API

- `VestingSchedule(beneficiary, total, start, cliff, duration, revocable=True)`
  - `vested_amount(at)` — tokens vested by time `at` (released included)
  - `releasable(at)` — vested but not yet released
  - `release(at)` — release all releasable tokens, returns the amount
  - `revoke(at)` — freeze vesting, returns the unvested remainder
- `VestingVault` — aggregates schedules: `total_vested(at)`,
  `total_releasable(at)`, `release_all(at)`

## Example

```python
from vesting import VestingSchedule

s = VestingSchedule("alice", total=1000, start=0, cliff=100, duration=1000)
s.vested_amount(550)   # 500
s.release(550)         # 500
s.release(1000)        # 500
```

## Run

```sh
python3 vesting.py            # demo: 1yr / 2yr / 4yr vesting table
python3 vesting.py --test     # doctests
```
