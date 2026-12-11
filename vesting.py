"""Token vesting schedules in pure Python.

Models the linear-vesting-with-cliff pattern used by token grants
(e.g. OpenZeppelin's ``VestingWallet``): nothing vests before the cliff,
then tokens vest linearly until the end of the schedule. A revocable
schedule can be revoked by the owner, freezing vesting at the revoke time
and returning the unvested remainder.

Times are plain integer timestamps (seconds); amounts are integer token
units, so there is no floating-point rounding in vested amounts.

>>> s = VestingSchedule("alice", total=1000, start=0, cliff=100, duration=1000)
>>> s.vested_amount(50)
0
>>> s.vested_amount(100)
0
>>> s.vested_amount(550)
500
>>> s.vested_amount(1000)
1000
>>> s.vested_amount(2000)
1000

Releasing moves vested-but-unreleased tokens to the beneficiary:

>>> s.release(550)
500
>>> s.released
500
>>> s.releasable(550)
0
>>> s.release(1000)
500

Revoking freezes vesting and returns the unvested remainder:

>>> t = VestingSchedule("bob", total=800, start=0, cliff=0, duration=800)
>>> t.revoke(400)
400
>>> t.vested_amount(800)
400
>>> t.release(800)
400

A vault aggregates several schedules:

>>> v = VestingVault()
>>> v.add(s)
>>> v.add(t)
>>> v.total_releasable(1000)
0
>>> v.total_vested(1000)
1400
"""

__all__ = ["VestingSchedule", "VestingVault"]


class VestingSchedule:
    """One linear vesting schedule with an optional cliff."""

    def __init__(self, beneficiary, total, start, cliff, duration,
                 revocable=True):
        if total < 0:
            raise ValueError("total must be non-negative")
        if duration <= 0:
            raise ValueError("duration must be positive")
        if not 0 <= cliff <= duration:
            raise ValueError("cliff must lie between 0 and duration")
        self.beneficiary = beneficiary
        self.total = total
        self.start = start
        self.cliff = cliff
        self.duration = duration
        self.revocable = revocable
        self.released = 0
        self.revoked = False
        self._revoked_at = None

    def _effective_time(self, at):
        """Time used for vesting math (frozen at revocation)."""
        if self._revoked_at is not None and at > self._revoked_at:
            return self._revoked_at
        return at

    def vested_amount(self, at):
        """Tokens vested by time ``at`` (including already released)."""
        t = self._effective_time(at)
        if t < self.start + self.cliff:
            return 0
        if t >= self.start + self.duration:
            return self.total
        # Linear vesting from the end of the cliff to the end of the
        # schedule: at the cliff nothing has vested yet, then tokens
        # accrue proportionally until start + duration.
        return self.total * (t - self.start - self.cliff) // (self.duration - self.cliff)

    def releasable(self, at):
        """Vested tokens not yet released (0 if already revoked past)."""
        return self.vested_amount(at) - self.released

    def unvested_amount(self, at):
        """Tokens not yet vested at time ``at``.

        Complement of :meth:`vested_amount`: the two always sum to
        ``total``. After revocation this stays frozen at the amount
        that was returned to the owner.

        >>> s = VestingSchedule("alice", total=1000, start=0, cliff=100,
        ...                     duration=1000)
        >>> s.unvested_amount(50)
        1000
        >>> s.unvested_amount(550)
        500
        >>> s.unvested_amount(1000)
        0
        >>> s.revoke(550)
        500
        >>> s.unvested_amount(2000)
        500
        """
        return self.total - self.vested_amount(at)

    def release(self, at):
        """Release all releasable tokens; returns the amount released."""
        amount = self.releasable(at)
        self.released += amount
        return amount

    def revoke(self, at):
        """Revoke the schedule; returns the unvested remainder.

        Only revocable, non-revoked schedules can be revoked. Vesting
        freezes at ``at``; already-vested tokens remain releasable.

        >>> s = VestingSchedule("carol", total=100, start=0, cliff=0,
        ...                     duration=100, revocable=False)
        >>> s.revoke(50)
        Traceback (most recent call last):
        ...
        ValueError: schedule is not revocable
        """
        if not self.revocable:
            raise ValueError("schedule is not revocable")
        if self.revoked:
            raise ValueError("schedule already revoked")
        self.revoked = True
        self._revoked_at = at
        return self.total - self.vested_amount(at)


class VestingVault:
    """A collection of schedules, e.g. one team's whole grant table."""

    def __init__(self):
        self.schedules = []

    def add(self, schedule):
        self.schedules.append(schedule)

    def total_vested(self, at):
        return sum(s.vested_amount(at) for s in self.schedules)

    def total_releasable(self, at):
        return sum(s.releasable(at) for s in self.schedules)

    def total_released(self):
        """Total tokens already released across all schedules.

        >>> v = VestingVault()
        >>> s = VestingSchedule("alice", total=1000, start=0, cliff=0,
        ...                     duration=1000)
        >>> v.add(s)
        >>> v.total_released()
        0
        >>> s.release(500)
        500
        >>> v.total_released()
        500
        """
        return sum(s.released for s in self.schedules)

    def release_all(self, at):
        """Release every schedule; returns {beneficiary: amount}."""
        out = {}
        for s in self.schedules:
            amount = s.release(at)
            if amount:
                out[s.beneficiary] = out.get(s.beneficiary, 0) + amount
        return out


def _demo():
    vault = VestingVault()
    vault.add(VestingSchedule("alice", 1_000_000, start=0,
                              cliff=31_536_000, duration=126_144_000))
    vault.add(VestingSchedule("bob", 500_000, start=0,
                              cliff=0, duration=63_072_000))
    for label, t in [("1 year", 31_536_000), ("2 years", 63_072_000),
                     ("4 years", 126_144_000)]:
        print(f"{label}: vested={vault.total_vested(t):,} "
              f"releasable={vault.total_releasable(t):,}")
    print("released at 4 years:", vault.release_all(126_144_000))


if __name__ == "__main__":
    import sys
    if "--test" in sys.argv:
        import doctest
        sys.exit(doctest.testmod(verbose=False).failed)
    _demo()
