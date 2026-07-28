# `makenonstandardlegs.cpp` — four remaining unguarded derivation loops

Working note, untracked. **Do not stage or commit this file** — it must not appear in the upstream
PR diff. See "Repository constraints" below.

Written 2026-07-27. Branch `fix-non-standard-fixed-leg` @ `c247c7243`, based on
`upstream/master` @ `3b62ba248`.

---

## 1. Context — what has already shipped

Two defects in `OREData/ored/portfolio/makenonstandardlegs.cpp` were found by execution (not code
reading) while evaluating ORE's `StrictNotionalDates` flag for CIRM's amortizing fixed legs. Both
are fixed on the branch, each with a regression test that demonstrably fails without it.

| | sha | subject | diff |
|---|---|---|---|
| Commit 1 | `8ea7d5f33` | Reject excess notionals in makeNonStandardFixedLeg | 2 files, +28 |
| Commit 2 | `c247c7243` | Do not drop the final coupon in makeNonStandardFixedLeg | 2 files, +43/−1 |

Tests live in the existing `LegDataTests` suite in `OREData/test/legdata.cpp`
(`testLegDataStrictNotionalDatesFinalCoupon` at :69, `testLegDataStrictNotionalDatesExcessNotionals`
at :111), already registered via `OREData/test/CMakeLists.txt:55`.

**The PR has not been opened.** Matt opens it, from `mattmenefee/Engine:fix-non-standard-fixed-leg`
against `OpenSourceRisk/Engine:master`. Draft text is in section 7.

Both fixed defects were silent — no exception and no log output at any severity. The function has
**zero test coverage anywhere in `OREData/test/`** prior to this branch, which is presumably how
they survived a vendor drop.

---

## 2. The defect pattern

```cpp
if (xDates.empty()) {
    for (Size i = 1; i < xs.size(); ++i)
        xDates.push_back(calcDates[i]);   // loop bounded by xs, indexes calcDates
}
```

The loop is bounded by the size of one vector while indexing a *different* one. When
`xs.size() > calcDates.size()`, it reads past the end of `calcDates` — real undefined behavior.

Empirically (from the already-fixed notionals case): the read is **silent** in an ordinary build,
returning a leg with no error reported. Under macOS guard malloc (`libgmalloc.dylib`,
`MALLOC_PROTECT_AFTER=1`) it segfaults with the fault inside the derivation loop. Without the guard
allocator it reads adjacent heap memory that happened to decode to dates outside the schedule range
and get filtered downstream. That is luck, not safety.

---

## 3. The four remaining sites

Line numbers are **as they stand on this branch** (post-fix). On `upstream/master` the
`makeNonStandardIborLeg` numbers are identical; the `makeNonStandardFixedLeg` rates loop is 4 lines
earlier (261) because commit 1 inserted a 4-line guard above it.

| # | Function | Lines (branch) | Loop bounded by | Indexes |
|---|---|---|---|---|
| 1 | `makeNonStandardFixedLeg` | 265–268 | `rates.size()` | `calcDates` |
| 2 | `makeNonStandardIborLeg` | 96–99 | `notionals.size()` | `calcDates` |
| 3 | `makeNonStandardIborLeg` | 101–104 | `spreads.size()` | `calcDates` |
| 4 | `makeNonStandardIborLeg` | 106–109 | `gearings.size()` | `calcDates` |

### Site 1 — `makeNonStandardFixedLeg`, rates

Sits immediately below the loop commit 1 guarded. The guard is at :257, the guarded notionals loop
at :261–262, and this one follows with nothing in front of it:

```cpp
    if (rateDates.empty()) {
        for (Size i = 1; i < rates.size(); ++i)
            rateDates.push_back(calcDates[i]);
    }
```

### Sites 2–4 — `makeNonStandardIborLeg`, notionals / spreads / gearings

Three consecutive blocks, all the same shape:

```cpp
    if (notionalDates.empty()) {
        for (Size i = 1; i < notionals.size(); ++i)
            notionalDates.push_back(calcDates[i]);
    }

    if (spreadDates.empty()) {
        for (Size i = 1; i < spreads.size(); ++i)
            spreadDates.push_back(calcDates[i]);
    }

    if (gearingDates.empty()) {
        for (Size i = 1; i < gearings.size(); ++i)
            gearingDates.push_back(calcDates[i]);
    }
```

---

## 4. Why the existing `QL_REQUIRE` guards cannot catch these

This is the load-bearing argument, and it is identical at all five sites (four here plus the one
already fixed). The file *does* have size checks:

- `makeNonStandardIborLeg`: :54 (notionals), :57 (spreads), :60 (gearings)
- `makeNonStandardFixedLeg`: :230 (notionals), :233 (rates)

All five take this form:

```cpp
QL_REQUIRE(notionalDatesInput.empty() || notionalDatesInput.size() == notionals.size() - 1, ...);
```

Each one is a no-op unless the corresponding `*DatesInput` vector is **non-empty**. The derivation
loop runs only when the derived `*Dates` vector **is** empty — that is, when no input dates were
supplied. The guard and the loop are therefore reachable on mutually exclusive inputs. The guard is
not weak; it is checking a disjoint case and can never be in force on the path that reads out of
bounds.

The `calcDates.size() >= 2` checks at :51 and :226 do not help either. They constrain `calcDates` in
isolation and say nothing about its size relative to `notionals`, `rates`, `spreads` or `gearings`.

---

## 5. The safe form already exists in the same file

`makeNonStandardIborLeg`, :79–84 — four lines above the first defect:

```cpp
    if (resetDates.empty() && fixingDates.empty()) {
        for (Size i = 0; i < calcDates.size() - 1; ++i) {
            resetDates.push_back(calcDates[i]);
            ...
        }
    }
```

Same derivation, bounded by `calcDates` itself, so it cannot overrun. `payDates` at :73–77 and
:250–254 does the same. This is the counter-example that makes the four sites genuinely defective
rather than an accepted house idiom — the correct bound is used elsewhere in both functions.

---

## 5a. Unrelated pre-existing slip: one mislabeled error message

Not a defect and not part of this work, recorded so nobody has to rediscover it or wonder whether it
was overlooked.

`makeNonStandardFixedLeg` begins at :218. The `QL_REQUIRE` covering its rate dates spans :233–235 and
names the **wrong function** in its message:

```cpp
    QL_REQUIRE(rateDatesInput.empty() || rateDatesInput.size() == rates.size() - 1,
               "makeNonStandardIborLeg(): rate dates (" << rateDatesInput.size() << ") must match rate ("
                                                        << rates.size() << ") minus 1");
```

`makeNonStandardIborLeg` has no rates argument at all, so the message is unambiguously a copy-paste
carry-over from the sibling function above it.

Verified as the **only** instance, in both directions: no other `makeNonStandardIborLeg` string
appears after :218, and no `makeNonStandardFixedLeg` string appears inside `makeNonStandardIborLeg`
(:28–:217).

Consequence is cosmetic but real — a user hitting this check gets pointed at a function they are not
calling, which is a genuinely misleading diagnostic for anyone building fixed legs.

**Leave it alone for now.** It is unrelated to the out-of-bounds defects, and a one-word unrelated
change widens the diff of an outside contributor's PR for no functional gain. It is a reasonable
throw-in *only* if the maintainers come back asking for the sibling loops (option (b) in section 9),
at which point the diff already touches these lines.

---

## 6. Picking this up

### 6.1 Fix shape

Mirror commit 1 exactly. Insert before each loop:

```cpp
    if (rateDates.empty()) {
        QL_REQUIRE(rates.size() <= calcDates.size(),
                   "makeNonStandardFixedLeg(): rates ("
                       << rates.size() << ") must not exceed calc dates (" << calcDates.size()
                       << ") if no rate dates are given, since one rate date is derived per rate");
        for (Size i = 1; i < rates.size(); ++i)
            rateDates.push_back(calcDates[i]);
    }
```

This guard lands directly beneath the mislabeled `QL_REQUIRE` described in section 5a. Resist fixing
that message while you are in the neighborhood unless the scope has already widened — see 5a.

### 6.2 Test approach — non-negotiable, this is what made the first two credible

1. **Write the test first and watch it fail on unmodified source.** Confirm the source is clean
   (`git diff --quiet OREData/ored/portfolio/makenonstandardlegs.cpp`) before building.
2. **Include a positive control in the same test** — an assertion that passes both before and after —
   so a failure isolates the defect rather than failing incidentally.
3. **Never assert on coupon counts.** For the final-coupon defect the count is *unchanged*: a
   mid-period notional split adds a coupon at the front while the bug drops one at the back. Assert
   on `accrualEndDate() == schedule.dates().back()`. This trap is documented in an in-test comment
   at `legdata.cpp` and cost real time to find.
4. **For the out-of-bounds cases use `BOOST_CHECK_THROW`, not a crash.** The read does not crash
   without a guard allocator, so a segfault-based test is non-deterministic.
5. **Each commit must leave the suite green on its own** so a maintainer can take one and discuss
   the other.

### 6.3 Build and run

Upstream's target is **`ored-test-suite`**. There is no `oreap-test-suite` or `ore_plus` here — those
are CIRM-fork-only targets.

Run the suite from `OREData/test`, not from `build/`. Running from `build/` produces ~230 spurious
`Failed to open file ./input/...` errors because the fixtures resolve relative to the working
directory. That happens on unmodified code too.

Baseline to match: `Running 535 test cases... *** No errors detected` (about 55 s).

### 6.4 Reachability caveat for sites 2–4

`makeNonStandardIborLeg` is reached via `makeIborLeg` with `StrictNotionalDates` set. It requires an
**Ibor** index — `makeOISLeg` never consults `StrictNotionalDates` at all, so an OIS index will not
reach this code. Size the test fixture accordingly.

---

## 7. Impact on alice

### 7.1 Direct impact: none today, and that is deliberate

These four defects sit behind ORE's `StrictNotionalDates` flag. **alice does not enable it, and the
settled decision is that it never will** — see the memory file `ore-notional-positional-binding.md`
and Linear **CIRM-597**. The flag was investigated as a candidate remedy for a separate, confirmed
mispricing and was ruled out precisely *because* of the two defects now fixed on this branch.

So the upstream PR is good-citizenship work on a path alice will not take. It is not on the critical
path for any CIRM ticket.

### 7.2 The real alice defect this came out of (CIRM-597, High)

`DerivativesPortfolioGenerator#fixed_leg_node_for` emits the **floating** leg's notionals under a
**fixed**-leg `<ScheduleData>` (`app/valuation_generators/derivatives_portfolio_generator.rb:49`,
borrowing `floating_notionals` from :41). ORE binds `<Notionals>` strictly **positionally** when no
`startDate` attributes are present. Confirmed by execution:

- 3 notionals / 10 coupons → `[100, 90, 80, 80, 80, 80, 80, 80, 80, 80]` (last value repeated)
- 20 notionals / 10 coupons → the first 10 in order, surplus discarded

Silent in both directions — zero log messages at any severity, no throw. Trigger is **variable
notional ∧ unequal leg period counts**. Worked example: a 5Y 100M amortizer with quarterly float
against semi-annual fixed accrues the fixed leg on the first ten *quarterly* balances instead of the
ten semi-annual ones — **+41% on the fixed leg**.

Production incidence, measured: 52 derivatives, all on Inactive projects, only 3 real traded ones.
The argument for fixing is forward risk, not remediation.

Settled remedy: emit `<Notional startDate="…">` on both legs, leave `StrictNotionalDates` at its
default `false`, and add an alice-side guard that notional count never exceeds coupon count. That
guard does double duty — it makes it impossible to feed `makeNonStandardFixedLeg` the out-of-bounds
shape even if the flag were ever enabled.

### 7.3 Relevance of these four sites to alice, ranked

Only useful if the `StrictNotionalDates` decision is ever revisited:

- **Site 1 (fixed rates)** would be the live one. alice sends a per-period rate vector on the fixed
  leg (`fixed_notionals.pluck(:strike_rate_ratio)`), so over-supply is as reachable there as it was
  for notionals.
- **Site 2 (Ibor notionals)** is the exact analogue of the fixed defect, but alice's floating legs are
  OIS, so `makeNonStandardIborLeg` is unreachable from alice regardless of the flag.
- **Sites 3 and 4 (spreads, gearings)** are low risk for alice specifically: the generator emits a
  single spread (`Array(floating_leg.spread_ratio)`) and a single gearing, and a one-element vector
  cannot outrun a schedule that already has at least two dates.

For upstream, all four are the same latent defect regardless of alice's usage.

### 7.4 Adjacent CIRM work

- **CIRM-595** (Medium) — display handling for mismatched leg schedule lengths across seven surfaces,
  plus a genuine correctness bug in `calculate_per_row_totals` (positional-index accumulation puts
  one leg's payments into the other leg's running total in tail periods). Does not block and is not
  blocked by CIRM-597.
- **CIRM-61** (PaymentLag calendar-day / unadjusted-anchor, accepted by LSEG as ACADIAQPR-14080) —
  independent, but both it and CIRM-597 widen `app/schemas/portfolio.xsd` and rewrite
  `fixed_leg_node_for`/`floating_leg_node_for`, so sequence them. CIRM-61 builds the
  `<PaymentSchedule>` emitter alice has never had.

---

## 8. Repository constraints — read before touching this repo

`/Users/matt/code/Engine` is the **upstream** clone (`OpenSourceRisk/Engine`), with a personal fork
at `mattmenefee/Engine` as `origin`. It is not the CIRM fork — that lives at
`/Users/matt/code/open-source-risk-engine-custom`, and PR work must not happen there.

- **Never run `git add -A`, `git add .`, or `git commit -a` here.** There is a persistent uncommitted
  `QuantLib` gitlink modification (`ce3b3bcbf` → `a8f58a405`) in the working tree that will otherwise
  be swept into a commit. Stage explicit paths only. `git status --short` should show exactly
  ` M QuantLib`, unstaged, plus this untracked note.
- **Do not modify, rebase or delete `sabr-calibration-grid-accessors`** — it is pushed with an open
  PR. It currently sits at `20b2cdfa5`, local and origin in sync.
- Amend plus `--force-with-lease` is fine on `fix-non-standard-fixed-leg`. Never on `master`.
- No TTY is available. Use `git commit -F <file>` and `gh pr create --title --body`; anything
  interactive hangs.

---

## 9. Draft PR text

Written as CIRM speaking. Reproduced as approved, with `amortising` → `amortizing` (American English
is the house convention). The final paragraph is the one that mentions the four defects above;
Matt's call was to keep it.

**Title:**

```
Fix two defects in makeNonStandardFixedLeg (StrictNotionalDates)
```

**Description:**

```markdown
We hit these while evaluating `StrictNotionalDates` for amortizing fixed legs. Both are in `makeNonStandardFixedLeg`, and both are silent — no exception, no log output at any level.

**1. The final coupon is dropped.** The coupon loop skips any period whose end date is `>=` the last calculation date. Since the final period always ends exactly there, it is always skipped, and the leg stops one period short of its schedule. The equivalent guard in `makeNonStandardIborLeg` uses `>`, which we took as the intended form. This affects every leg built through this function, not just ones with a mid-period notional step.

It is easy to miss because the coupon count can be unchanged: a notional step inside a calculation period splits that period in two, so a coupon is added at the front while the last is dropped. Only the accrual dates show the missing period. The new test asserts the last coupon's accrual end equals the schedule end rather than checking a count, which would pass on the broken code.

**2. Out-of-bounds read when notionals outnumber calculation dates.** When no notional start dates are given, the function derives one notional date per notional by indexing `calcDates` in a loop bounded by `notionals.size()`. The existing size check only applies when notional dates are given explicitly, so this input reaches the loop unguarded. Supplying more notionals than coupons is accepted on the ordinary leg (the surplus is simply unused), so it is a realistic way to arrive here.

In practice the read is silent and returns a leg with no error. Under macOS guard malloc it segfaults, with the fault in the derivation loop. We have added a size check so the input is rejected with a clear message instead.

Each fix is a separate commit with its own regression test, both added to the existing `LegDataTests` suite in `OREData/test/legdata.cpp`. Each test fails on current master and passes with its commit applied, and each commit leaves the suite green on its own, so the guard can be taken independently if you would rather discuss the other. The full `ored-test-suite` (535 cases) passes.

One thing we did not change: the same `calcDates[i]` derivation pattern appears in the rates loop of `makeNonStandardFixedLeg` and in the notionals, spreads and gearings loops of `makeNonStandardIborLeg`. We left those alone because our tests do not cover them and we did not want to submit untested changes, but they look like the same issue if you would like them addressed the same way.
```

### Open scope decision

If a maintainer replies asking for the sibling paths, the options were:

- **(a)** Ship as-is and let them generalize.
- **(b)** Extend the branch with guards plus matching tests for all five sites — roughly four more
  test cases in the existing style.
- **(c)** Mention them in the PR text without changing them. **This is what was chosen**, and it is
  what the final paragraph above does.

The reasoning for (c): a tight, fully-tested diff is the single biggest factor in an outside
contributor's PR being merged, and the sibling paths are the maintainers' to scope. The risk is they
fix only what is in the diff — mitigated by naming the exact locations, which the paragraph does.

The rates guard was written during the original work and then **deliberately reverted**, because the
tests on the branch do not cover that path and the standard held throughout was that every changed
line has a test which demonstrably fails without it. Preserve that standard if picking option (b).
