#!/usr/bin/env python3
"""TPS6290x-Q1 regulator heat bound at Ta 125 C, plus the first power-path totals (plan Task 2).

Run: python3 -I regulator_heat_bound.py   (standard library only)

Cited by `2026-12-05-mcu-power-path-parts.md` section 3.2 (2.5 MHz case) and section 3.3 (the heat table and its
1.52 A / 1.82 A limits). The rail and USB path totals in this script are superseded by
`power_path_thermal_budget.py` (Task 2 fix round 2).

Method: IC loss upper bound = conduction at the datasheet MAXIMUM RDS(on) (111 / 41 mOhm, TPS62903-Q1
SLVSG65A p. 6) at the real input voltage, plus the "other" loss read from the 25 C efficiency curve
(Fig. 9-58/9-59, Vin 6 V, 2.2 uH, 1 MHz, p. 38) minus the curve's own typical conduction loss (62 / 22 mOhm).
"Other" includes the EVM inductor's loss, so this over-attributes heat to the IC (conservative). It is scaled
linearly with current. The efficiency readings are taken by eye from the graph, good to about +-0.5 %.

Other inputs, each from a committed datasheet in modules/mcu-stm32h725/v0.0.1/datasheets/:
- theta JA 97.2 C/W (JEDEC) and 73.5 C/W (TI EVM), TPS62903-Q1 p. 5;
- SQ2318CES RDS(on) 63 mOhm at Tj 175 C (first FET candidate, p. 2); DMN3404LQ-7 28 / 42 mOhm maximum at
  VGS 10 / 4.5 V, x1.75 at 150 C (Fig. 5, p. 4); LM74700-Q1 IQ 130 uA and theta JA 189.8 C/W;
- STM32H725 theta JA 44.8 C/W and theta JB 24.4 C/W (DS13311 Table 139); board 55.9 x 71.1 mm.
The 40 mOhm inductor DCR is the requirement set for the passives task, not a part value.

Moved from the Task 2 scratchpad (thermal.py) into the repository in the final-review fix wave (2026-12-06),
code unchanged.
"""
import math
HS_MAX, LS_MAX, HS_TYP, LS_TYP = 0.111, 0.041, 0.062, 0.022
VOUT = 3.3
eff_6v = {1.0: 0.95, 1.2: 0.95, 1.5: 0.945, 2.0: 0.94}   # read from graph, +-0.5 %
def cond(i, vin, hs, ls):
    d = min(VOUT / vin, 1.0)
    return i * i * (d * hs + (1 - d) * ls)
other_per_amp = []
for i, e in eff_6v.items():
    total = VOUT * i * (1 / e - 1)
    other = total - cond(i, 6.0, HS_TYP, LS_TYP)
    other_per_amp.append(other / i)
    print(f"curve I={i} A eff={e} total={total:.3f} W other={other:.3f} W ({other/i:.3f} W/A)")
k = max(other_per_amp)
print(f"use other = {k:.3f} W/A (max of the readings)")
for vin in (4.4, 5.0):
    for i in (1.0, 1.2, 1.5, 2.0):
        p = cond(i, vin, HS_MAX, LS_MAX) + k * i
        print(f"Vin={vin} I={i} A  P_IC<={p:.3f} W  Tj JEDEC(97.2)={125+p*97.2:.1f}  EVM(73.5)={125+p*73.5:.1f}")
    r = (VOUT / vin) * HS_MAX + (1 - VOUT / vin) * LS_MAX
    for name, th in (("JEDEC", 97.2), ("EVM", 73.5)):
        pmax = (165 - 125) / th
        imax = (-k + math.sqrt(k * k + 4 * r * pmax)) / (2 * r)
        print(f"  Vin={vin} {name}: P limit {pmax:.3f} W -> I at Tj=165 C: {imax:.2f} A")
# power-path totals at 1.2 A, Vin 4.4 V
i_in = VOUT * 1.2 / 0.93 / 4.4
fet = i_in ** 2 * 0.063   # SQ2318CES RDS(on) max at Tj 175 C, VGS 10 V (p2) - conservative
ind = 1.2 ** 2 * 0.040    # assumed inductor DCR at 125 C (requirement for Task 4)
p_ic = cond(1.2, 4.4, HS_MAX, LS_MAX) + k * 1.2
print(f"input current {i_in:.2f} A; FET {fet:.3f} W (Tj rise {fet*166:.0f} C at 166 C/W); inductor {ind:.3f} W; IC {p_ic:.3f} W; total {fet+ind+p_ic:.3f} W")
print(f"body diode case: {0.8*i_in:.2f} W in FET -> +{0.8*i_in*166:.0f} C")
print(f"LDO comparison: {(5-3.3)*1.2:.2f} W")
# 2.5 MHz case at 1.2 A, Vin 4.4 V: curve Fig 9-52 (Vin 6 V, 1 uH) reads about 92 % at 1.2 A
other25 = VOUT * 1.2 * (1 / 0.92 - 1) - cond(1.2, 6.0, HS_TYP, LS_TYP)
p25 = cond(1.2, 4.4, HS_MAX, LS_MAX) + other25
print(f"2.5 MHz, 1.2 A, Vin 4.4: P_IC<={p25:.3f} W  Tj JEDEC={125+p25*97.2:.1f}  EVM={125+p25*73.5:.1f}")
print(f"P at Tj 150: JEDEC {25/97.2:.3f} W, EVM {25/73.5:.3f} W")
# LMR33620-Q1 rough: typ RDS 75/50 mOhm x1.5 hot, switching loss unknown
r = (3.3/4.4)*0.075*1.5 + (1-3.3/4.4)*0.050*1.5
print(f"LMR33620 conduction at 1.2 A: {1.44*r:.3f} W; to Tj 150 at 72.5 C/W limit {25/72.5:.3f} W; conduction-only current {math.sqrt(25/72.5/r):.2f} A")
# --- fix round 1 ---
print("hot operating points (Vin 4.4 V):")
for i in (0.27, 0.77, 0.87, 1.2):
    p = cond(i, 4.4, HS_MAX, LS_MAX) + k * i
    iin = VOUT * i / 0.93 / 4.4
    fet_or = iin**2 * 0.028 * 1.75          # DMN3404LQ ORing, 28 mOhm max @10 V x1.75 at 150 C (Fig 5)
    fet_low = iin**2 * 0.042 * 1.75         # DMN3404LQ low side, 42 mOhm max @4.5 V x1.75
    ind = i**2 * 0.040
    print(f"  I={i} A: IC {p:.3f} W (Tj {125+p*97.2:.0f}/{125+p*73.5:.0f}); Iin {iin:.2f} A; ORing FET {fet_or:.3f}; low-side FET {fet_low:.3f}; inductor {ind:.3f}; rail path total {p+fet_or+fet_low+ind:.3f} W; offset {iin*0.042*1.75*1000:.0f} mV")
A = 0.0559 * 0.0711
for h in (10, 20):
    print(f"h={h}: one side {1/(h*A):.1f} C/W, two sides {1/(2*h*A):.1f} C/W")
for P in (0.20, 0.47):
    lo, hi = P / (2*20*A), P / (10*A)
    print(f"path {P} W: board rise {lo:.1f}..{hi:.1f} C; MCU allowance {(15-hi)/44.8:.2f}..{(15-lo)/44.8:.2f} W")
for psi in (24.7, 28):
    print(f"PsiJB {psi}: Tboard max for 165 C {165-psi*0.29:.1f}, for 150 C {150-psi*0.29:.1f}")
print(f"LM74700 self-heating {0.13e-3*5*189.8:.2f} C")
