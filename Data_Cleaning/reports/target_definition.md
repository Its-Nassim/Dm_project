# Target definition


Every number below is a setting in `src/config.py`; the fitted values are written to
`data/processed/target_params.json` and summarised in `docs/generated/data_audit_report.md`.

## 1. The question and why it is a classification task

The application answers: *is this asking price low, fair or high compared with similar houses?*
That is naturally an **ordered category**, not a number, and the course page offers classification or
clustering for this track, so converting a price into a price category is the accepted route.
The target is derived from `price`, so this choice must be justified in the report; this document is that justification.

## 2. Definition (4 steps, all learned from training rows only)

1. **Peer group.** Two houses are peers if they share the same `zipcode` **and** the same living-area band
   (`sqft_living` cut into 3 bands at the training terciles).
2. **Peer median.** The median `price` of the peer group, computed on the training rows.
   - A peer group needs at least **10** training rows. Smaller groups fall back to the **zipcode** median, then to the **global** median.
   - A house from a zipcode never seen in training also gets the global median. The column `peer_level` (in the diagnostics files) records which level was used.
3. **Ratio.** `price_ratio = price / peer_median`.
4. **Class.** The ratio is cut into 4 ordered classes at three cut points. Default (`THRESHOLD_MODE = "quantile"`): the 25 %, 50 % and 75 % quantiles of the **training** ratios, which gives balanced classes by construction.

| id | Default label | Meaning |
|---|---|---|
| 0 | Well below comparable | price far below the peer median |
| 1 | Below comparable | below the peer median |
| 2 | Above comparable | above the peer median |
| 3 | Well above comparable | price far above the peer median |

Alternative already implemented: `THRESHOLD_MODE = "fixed"` with `FIXED_THRESHOLDS = [0.85, 1.00, 1.15]` (cut points readable as "15 % below / at / 15 % above the peer median"). Classes are then not balanced.

## 3. Leakage reasoning (written down, as the checklist requires)

The risk: the target is built from a median of prices. If that median or the cut points were computed on **all** rows, information from the test houses would shape the labels the model is trained and judged on.

What the pipeline does about it, in this order:

1. **Data errors** (impossible values, duplicate rows) are removed before the split. They depend on no statistic, so this cannot leak.
2. **The split comes before anything is learned.** It is a `StratifiedGroupKFold` (1 fold of 5 held out = 20 % test), `random_state = 42`.
3. **Rows with the same `id` always stay together** (a house sold twice has two rows). A random row split would put the same house on both sides.
4. **Outlier fences, peer medians, size bands and class cut points are fitted on the training rows only**, saved in `target_params.json`, and then **applied unchanged** to the test rows. `tests/test_data_prep.py` checks that applying the parameters never changes them.
5. The split is stratified on **price quantile bins**, not on the class, because the class does not exist until step 4 has run on the training rows.
6. **Target-defining columns are physically separated:** `peer_median`, `price_ratio` and `peer_level` are written to `*_diagnostics.csv`, never to `train.csv` / `test.csv`, so a notebook cannot pick them up by accident.
7. `verify_integrity()` runs on every execution and stops the script if train and test share an id, if a leakage column is present, if a class is missing from a split, or if the row counts do not add up.

What remains for **other students** (not solvable here):
- Imputation, encoding and scaling must be fitted **inside each CV training fold** (Student 3).
- Cross-validation on the training set must group by `id` (`StratifiedGroupKFold(groups=id)`), otherwise the same house can sit in the training and validation parts of one fold.
- The test set is used **once**, for the final report.

Small known effect, accepted: a training house is part of its own peer group, so its own price slightly influences its peer median. With at least 10 houses per group this is small, and the test houses are not affected by it at all.

## 4. Why `price` is an input, and the limitation to state honestly

**Why it is an input.** The question is about *the asking price the user types in*; without it there is nothing to judge.

**The limitation.** The class is a deterministic function of the price and of the peer median, and the peer median is itself determined by two model inputs (`zipcode`, `sqft_living`). A flexible model (a deep tree, K-NN) can therefore partly **rediscover the lookup rule** instead of learning anything about the market, and a high accuracy would flatter it. The report should therefore:

- show the **Zero-R baseline** next to every model (with balanced classes it is about 25 %);
- report how often errors fall in an **adjacent** class versus a far class (the classes are ordered);
- say plainly that the model approximates the peer-median rule and does not discover new pricing knowledge.

A model that only had `zipcode` and `sqft_living` plus the price could in principle match the rule almost exactly; that is expected behaviour, not a bug.

## 5. Decisions to confirm with the team before freezing

| # | Decision | Default | Who to confirm with |
|---|---|---|---|
| 1 | Class labels shown to users | the four labels above | Student 6 (must equal what the UI displays, M6doc) |
| 2 | Peer definition | zipcode x 3 size bands | everyone; changing it changes every label |
| 3 | Quantile or fixed cut points | quantile (balanced) | Students 4 and 6 (class balance vs readable thresholds) |
| 4 | Outlier strictness | k = 3 on log scale (only extreme values) | Student 1 (EDA must use the same rule) |

After agreement: edit `src/config.py` if anything changed, run `python src/data_prep.py`, commit the regenerated `data/processed/` and `docs/`, and tell Students 1, 3, 4, 5 and 6 that the freeze is done. **After the freeze, nobody changes the split or the target without telling everyone**, because every metric, figure and example in the report depends on them.

## 6. Reuse by the application (Students 5 and 6)

`data/processed/target_params.json` is enough to show, next to a prediction, the **comparable median price** that the class is measured against: `data_prep.lookup_peer_median(df, params)` returns it for any house from the frozen parameters. That is a useful, honest explanation for the UI ("houses like this in this ZIP typically sold for ...").
