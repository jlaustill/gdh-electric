#!/usr/bin/env python3
"""Power-path loss, board rise and MCU thermal allowance at Ta 125 C (plan Task 2, fix round 2).

Run: python3 -I power_path_thermal_budget.py   (standard library only)

Cited by `2026-12-05-mcu-power-path-parts.md` section 2.4 (stacked-corner low-side table), section 2.5 (option (b)
ground offset), section 3.3 (path totals, rail / USB) and section 3.7 (board coupling table, MCU allowance,
hole limits). It supersedes the path totals in `regulator_heat_bound.py`.

Inputs:
- k = 0.130 W/A, the "other" IC loss taken from `regulator_heat_bound.py` (its printed maximum, rounded; kept as
  a literal so the published third decimals do not move);
- TPS6290x-Q1 RDS(on) maximum 111 / 41 mOhm (SLVSG65A p. 6);
- DMN3404LQ-7: 28 mOhm at VGS 10 V x1.75 hot (ORing); about 77 mOhm at VGS 4.3 V, 150 C, maximum (low side;
  power-path doc section 2.4 derivation from Fig. 5-6, p. 4); theta JA 173 C/W minimum pad, 90 C/W on 1 in2 (p. 2);
- TPS25940A-Q1 RON 64 mOhm maximum at Tj 125 C (SLVSDJ0E Table 7.5, p. 7), the USB-powered input element;
- STM32H725 theta JA 44.8 C/W, theta JB 24.4 C/W (DS13311 Table 139); SMPS supply currents 50 / 67 / 74 / 93 mA
  (Table 24 p. 128, Table 30 p. 132);
- board 55.9 x 71.1 mm, h = 10-20 W/m2K, one or two faces [analysis].
The 11.8 C top board rise in the low-side table is the conservative figure used by the doc.

Moved from the Task 2 scratchpad (thermal2.py) into the repository in the final-review fix wave (2026-12-06),
code unchanged.
"""
HS,LS=0.111,0.041; VOUT=3.3; k=0.130  # W/A other-loss (from regulator_heat_bound.py)
def p_ic(i,vin=4.4):
    d=min(VOUT/vin,1); return i*i*(d*HS+(1-d)*LS)+k*i
R_OR=0.028*1.75      # ORing FET, VGS ~10 V, hot
def path(i, r_low):
    iin=VOUT*i/0.93/4.4
    return p_ic(i)+iin**2*R_OR+iin**2*r_low+i*i*0.040, iin
A=0.0559*0.0711
r_lo,r_hi=1/(2*20*A),1/(10*A)
print(f"board coupling {r_lo:.1f}..{r_hi:.1f} C/W")
# N3 low-side
for name,r,th in (("DMN 10k/100k VGS4.0 (review)",0.088,173),("DMN 1k/100k VGS~4.3 minpad",0.077,173),("DMN 1k/100k 1in2",0.077,90),("SQ2318 1k/100k (x2.03 @175, 1in sq)",0.036*1.05*2.03,166)):
    iin=VOUT*1.2/0.93/4.4; p=iin**2*r
    print(f"{name}: R {r*1000:.0f} mOhm offset {iin*r*1000:.0f} mV P {p:.3f} W rise {p*th:.1f} C Tj(+11.8) {125+11.8+p*th:.1f}")
iin=VOUT*1.2/0.93/4.4; por=iin**2*R_OR
for th in (173,90): print(f"ORing FET 1.2A: {por:.3f} W, Tj {125+11.8+por*th:.1f} at {th}")
R_LOW=0.077
# MCU floor
for v in (3.3,3.4,3.6):
    for lab,ma in (("Run VOS3 25-60MHz periph off",67),("Run VOS3 170MHz periph off",74),("Run VOS3 170MHz all on",93),("Stop SVOS5 all DStop",50)):
        P=ma/1000*v; print(f"VDD {v}: {lab}: {P:.3f} W -> +{P*44.8:.1f} C; board rise allowed {15-P*44.8:.1f} C")
print("policy loads: 0.27 A + hole")
for hole in (0,0.1,0.2,0.25,0.3,0.4,0.5,0.93):
    i=0.27+hole; P,iin=path(i,R_LOW)
    lo,hi=P*r_lo,P*r_hi
    print(f"hole {hole:.2f} A out {i:.2f} A: path {P:.3f} W rise {lo:.2f}..{hi:.2f} C allowance {(15-hi)/44.8:.3f}..{(15-lo)/44.8:.3f} W; Ta max for 0.225W floor {140-0.225*44.8-hi:.1f}..{140-0.225*44.8-lo:.1f}; for 0.307W {140-0.307*44.8-hi:.1f}..{140-0.307*44.8-lo:.1f}")
# path P allowed for floor 0.225 W pessimistic
for P_mcu in (0.221,0.225,0.241,0.307):
    dt=15-P_mcu*44.8; print(f"MCU {P_mcu} W: rise allowed {dt:.2f} C -> path <= {dt/r_hi:.3f} W (pessimistic) / {dt/r_lo:.3f} W (optimistic)")
# find hole current at which path = limit (pessimistic) for floor 0.225 and for 0.244
import math
for P_mcu in (0.225,0.244,0.307):
    lim=(15-P_mcu*44.8)/r_hi
    h=0
    while path(0.27+h,R_LOW)[0]<lim and h<2: h+=0.005
    print(f"MCU {P_mcu} W pessimistic: hole max {h:.3f} A (out {0.27+h:.2f} A)")
# theta lever
for th in (44.8,40,35,30):
    print(f"thetaJA {th}: floor 0.225 W -> +{0.225*th:.1f} C, rise allowed {15-0.225*th:.1f}; 170MHz all-on 0.307 W -> rise allowed {15-0.307*th:.1f}")
# typical-loss lever: halve IC other loss
print("\n=== proposed config: low side = 2x DMN3404LQ-7 parallel, 77 mOhm each hot max at VGS~4.3 V ===")
R_PAIR=0.077/2
iin=VOUT*1.2/0.93/4.4
pe=(iin/2)**2*0.077
print(f"each FET at 1.2 A out: {pe:.4f} W, +{pe*173:.1f} C (min pad), Tj {125+11.8+pe*173:.1f}; offset {iin*R_PAIR*1000:.0f} mV")
for i in (0.27,0.77,0.87,1.2):
    P,iin=path(i,R_PAIR)
    ic=p_ic(i)
    print(f"out {i} A: IC {ic:.3f} W, path {P:.3f} W, rise {P*r_lo:.2f}..{P*r_hi:.2f} C, allowance {(15-P*r_hi)/44.8:.3f}..{(15-P*r_lo)/44.8:.3f} W, offset {iin*R_PAIR*1000:.0f} mV, low-side pair {iin**2*R_PAIR:.3f} W")
print("required board-to-air R (uniform board, thetaJB 24.4): (15 - Pmcu*24.4)/(Pmcu+Ppath)")
for pm in (0.225,0.244,0.307):
    for i in (0.27,0.52,0.77,1.2):
        P,_=path(i,R_PAIR)
        print(f"  Pmcu {pm} out {i} A: path {P:.3f} -> R_ba <= {(15-pm*24.4)/(pm+P):.1f} C/W")
for P_mcu in (0.225,0.244):
    lim=(15-P_mcu*44.8)/r_hi; h=0
    while path(0.27+h,R_PAIR)[0]<lim and h<2: h+=0.005
    print(f"MCU {P_mcu} W pessimistic: hole max {h:.3f} A")
for hole in (0,0.25,0.43,0.5,0.93):
    i=0.27+hole; P,_=path(i,R_PAIR); hi=P*r_hi; lo=P*r_lo
    print(f"hole {hole}: path {P:.3f}, Ta max floor(0.225) {140-0.225*44.8-hi:.1f}..{140-0.225*44.8-lo:.1f}; 170MHz all on (0.307) {140-0.307*44.8-hi:.1f}..{140-0.307*44.8-lo:.1f}")
print(f"JEDEC-implied board-to-air approx {44.8-24.4:.1f} C/W")
print("\n=== worst of rail-powered (pair) and USB-powered (TPS25940 RON 64 mOhm) ===")
for i in (0.27,0.52,0.77,0.87,1.2):
    Pr,_=path(i,R_PAIR); Pu,_=path(i,0.064); P=max(Pr,Pu)
    print(f"out {i} A: rail {Pr:.3f} USB {Pu:.3f} -> use {P:.3f}; rise {P*r_lo:.2f}..{P*r_hi:.2f}; allowance {(15-P*r_hi)/44.8:.3f}..{(15-P*r_lo)/44.8:.3f}; Ta max floor {140-0.225*44.8-P*r_hi:.1f}..{140-0.225*44.8-P*r_lo:.1f}; 170 all-on {140-0.307*44.8-P*r_hi:.1f}..{140-0.307*44.8-P*r_lo:.1f}; Rba(0.225) {(15-0.225*24.4)/(0.225+P):.1f}")
for P_mcu in (0.225,0.244):
    lim=(15-P_mcu*44.8)/r_hi; h=0
    while max(path(0.27+h,R_PAIR)[0],path(0.27+h,0.064)[0])<lim and h<2: h+=0.005
    print(f"MCU {P_mcu} W pessimistic: hole max {h:.3f} A")
