# Independent validation of the cost, break-even and executable-price formulas (QPEE Phase 2, 2026-12-10)

Operator requirement 1: review and validate every cost, break-even and executable-price formula, including spread,
entry slippage, stop slippage, commission and swap. **Done before any study outcome was read.**
- Code: `quantum/research/qpee_formulas.py` (pure functions, research only).
- Tests: `tests/test_qpee_formulas.py`, **31 passed**.

## 1. The formulas

All figures are $ per oz; one lot = 100 oz.
- **Levels and spread.** S and T are measured from the **executable fill**, as the operator sets them in MT5. s is the spread.
- **Slippage.** sᵢ is entry slippage; sₛ is stop slippage (the stop fills sₛ beyond its level).
- **Commission.** c = 0.0016% × P per leg. `legs` = 1 if charged on opening only (OBSERVED), 2 if on both sides (PUBLISHED "per side"; see `FUNDEDNEXT_TERMS.md`).
- **Swap.** w over the holding period (negative = a cost).

| # | Quantity | Formula | Where it comes from |
|---|---|---|---|
| F1 | Executable entry | buy E = m + s/2 + sᵢ; sell E = m − s/2 − sᵢ | buy at the ask, sell at the bid; the slippage is against the trade |
| F2 | Where the levels trigger | a buy closes on the **bid**: target when the bid ≥ E + T (the mid has risen T + s + sᵢ); stop when the bid ≤ E − S (the mid has fallen S − s − sᵢ); a sell mirrors this on the ask | MT5: positions close on the opposite side |
| F3 | No-edge target-first rate, mid | p₀ = S / (S + T) | gambler's ruin for a driftless continuous price |
| F4 | No-edge rate, executable | p₀ₑ = (S − s − sᵢ) / (S + T) | F3 with the F2 barriers: the total width is unchanged; both barriers move against the trade by s + sᵢ |
| F5 | Payoff per oz | win = T − legs·c; loss = S + sₛ + legs·c; plus w | targets fill at the level (OBSERVED n = 1); stops sₛ beyond |
| F6 | Break-even rate | p* = (S + sₛ + legs·c) / (S + T + sₛ) | p*·win = (1 − p*)·loss |
| F7 | Expected $ per oz with no edge | −(s + sᵢ + legs·c + sₛ·q₀) + w, with q₀ = 1 − p₀ₑ | F4 × F5; the same as the optional-stopping argument: E[exit mid] = entry mid |
| F8 | Required lift | p* − p₀ₑ = (s + sᵢ + legs·c + sₛ·q₀) / (S + T + sₛ) | the expected cost spread over win + loss |
| F9 | Entry improvement needed (Q3) | Δ* = s + sᵢ + legs·c + sₛ·q₀ − w | a fill Δ better than the immediate executable fill, obtained **without adverse selection**, is worth exactly Δ; break-even needs Δ = the expected round-trip cost |
| F10 | Size (B36's registered $650 rule) | lots = ⌊650 / (100 (S + c + sₛ)) / 0.01⌋ × 0.01, 0.01 to 50 | never risks more than $650 including cost (tested for every stop) |
| F11 | Stop for a given rate | S = (rate·T + s + sᵢ) / (1 − rate) | inverse of F4: 90% at +$15 needs S = $135 before costs |
| F12 | Swap | DOCUMENTED −$1.07 (long) / −$0.47 (short) per oz per rollover; ×3 on the Wednesday rollover (PUBLISHED); applied when the trade spans the broker's rollover | `b36.Sim.swap_oz`, unchanged |

## 2. How they were checked

| Check | Method | Result |
|---|---|---|
| Algebra | F6, F7, F8, F9 and F11 against their definitions on 25 random parameter sets; every cost at zero reduces to F3 | pass |
| Worked numbers | the $13 / +$15 case at $3,814, by hand (§3) | pass |
| **Mechanics** (independent of the formulas) | 4,000 driftless paths per direction. Each path is traded **literally**: buy at the ask plus slippage, close on the bid, the stop filling beyond its level, commission on two legs. The frictionless race runs on the **same** paths, so the cost effect is measured in pairs. Costs are inflated (s 1.0, sᵢ 0.5, sₛ 0.2) so the effect is large enough to see. | frictionless rate = F3 within 3.5 points (step overshoot plus sampling); the cost shift in probability = F4 − F3 within 1.2 points; the paired cost per oz = F7 within $0.35 |
| Break-even | outcomes drawn at p*; mean pnl per oz | zero within 3 standard errors |
| Sizing | F10 at every registered stop | never above $650 |
| **Simulator parity** | `b36.Sim` (used for every executable number in Study A) with all costs at zero against `b32.race` (the BASE-RATES race) at the same levels: more than 400 races on a synthetic walk | identical outcome, exit bar and exit price |

## 3. Worked case: $13 stop, +$15 target, London spread, $3,814

| Item | Value |
|---|---|
| p₀ (mid) | 46.43% |
| p₀ₑ (spread $0.37, entry slip $0.20) | 44.39% |
| p*, commission on opening only | 46.78% |
| p*, commission on both sides | 47.00% |
| Required lift over p₀ₑ | **2.4 points** (opening only) |
| Δ* | about **$0.67 per oz**: spread 0.37 + slip 0.20 + commission 0.061 + stop slip 0.07 × 0.556 |
| Lots at the $650 rule | 0.49 |

## 4. A correction this review makes to an earlier figure

`docs/master_research/03_EVIDENCE_SYNTHESIS.md` §1.2 (and Phase 1 §5) say that +$15 at a $13 stop "needs a lift of +4.2 points" (break-even 50.7% against 46.4%). That figure comes from B36, under two conventions that differ from the operator's trade:
1. **Price scaling.** B36 scaled every level by s = price / 3600. In 2020–2023 gold was $1,500–2,000, so "$13 / $15" was $6–8 of price, while the spread and slippage stayed in dollars. Costs were therefore a far larger share of the geometry. The pooled +4.2 averages over those years.
2. **Levels anchored to the mid.** B36 anchored the levels to the next open's mid, not to the fill. The spread then appears in the break-even rate instead of the no-edge rate.

**For the operator's actual trade** (fixed +$15 against a fixed $13, levels from the fill, today's price), F8 gives about **2.4 points above an executable no-edge rate of about 44.4%**. The no-edge rate is itself 2 points below the 46.4% mid figure.
- The **bar is lower** than the earlier text implied: 46.8% target-first, not 50.7%.
- The **starting point is also lower**: random entries reach 44.4%, not 46.4%.
- Study A measures both, by session and cost scenario, on real paths. The B36 record stays as it is (frozen); it was correct under its own definitions.
