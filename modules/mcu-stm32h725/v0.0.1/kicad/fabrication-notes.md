# mcu-stm32h725 v0.0.1: fabrication notes

Dedicated to the public domain under CC0 1.0 Universal. Written by the KiCad schematic and layout plan
(`docs/superpowers/plans/2026-12-06-mcu-kicad-schematic-layout.md`). Later tasks add the stack-up, the as-built figures and the
notes for the order.

## Owner answers

Asked 2026-12-06, one at a time, before any schematic or layout work. The owner's words are quoted.

- **USB-C shell termination [user, 2026-12-06]:** "Straight to GND (Recommended)". The receptacle shell (SHIELD) goes straight to
  module ground. No part is added, so this plan continues without a component-selection add-on. Recorded in
  `docs/superpowers/specs/2026-12-05-mcu-usb-c-parts.md` §0.
- **Fab house and its rule set [user, 2026-12-06]:** "PCBWay, ENIG (Recommended)". PCBWay standard 4-layer process, 1.6 mm, 1 oz
  copper on all four layers (inner layers included), ENIG finish.
- **Thermal vias under the VBUS protection IC [user, 2026-12-06]:** "TI's pattern, fall back (Recommended)". Keep TI's via drill if
  PCBWay's standard process drills it without extra charge; otherwise use PCBWay's standard minimum drill. Either way the vias are
  covered by soldermask on the bottom.
- **How the USB-C shell legs are soldered [user, 2026-12-06]:** "Assembler, you as fallback (Recommended)". PCBWay solders the four
  shell legs as through-hole legs and trims them flush with the bottom. If PCBWay declines to trim, the owner solders and trims them.
- **The two ground-leg MOSFETs [user, 2026-12-06]:** "Separate copper (Recommended)". Each MOSFET gets its own copper and vias. A
  single MOSFET that fails open is not detected; that is accepted. Recorded in
  `docs/superpowers/specs/2026-12-05-mcu-footprint-design.md` §9.
- **Silkscreen word beside the rail holes [user, 2026-12-06]:** "RAIL GND (Recommended)". Applied in
  `generate_module_footprint.py`. Recorded in the footprint doc §9.
- **Pin names on the board [user, 2026-12-06]:** first "can we do both sides?", then, after the limits were explained, "Bottom all +
  top where fits (Recommended)". Every signal name goes on the bottom silkscreen beside its hole. On the top, a name goes beside a
  hole wherever room remains after placement (inboard of the inner rows; the outer and inner rows are 2.54 mm apart and the outer
  row is 1.27 mm from the edge, so nothing fits between them). The placement review reports which holes have a top label.
- **Datasheet folder convention [user, 2026-12-06]:** "One copy per part, delete rejects". Every BOM row's `Datasheet` names a file
  for that orderable part: `<Manufacturer Part>_<Supplier Part>.pdf`, or `<Manufacturer Part>.pdf` when the BOM row has no supplier
  code (as `ECS-400-8-33B2Q-JVY-TR3.pdf` already was). A family sheet that covers several parts is stored once per part; git
  stores identical files once. PDFs of rejected candidates were deleted; they remain in git history at commit b32450d, and each doc
  line that cites one says so. Two supporting files for J1 stay, because they describe a BOM part and are not rejected candidates:
  `2012670005-customer-drawing_RS.pdf` (committed by owner decision) and `Molex-USB-Type-C-family_987651-4081.pdf` (cited for
  J1's board thickness). No `spec/README.md` edit: the existing naming rule in `CLAUDE.md` already describes this.

## Decisions made where the docs are silent

- **J1 unused contacts:** TX1±, TX2±, RX1±, RX2± (A2, A3, B2, B3, A10, A11, B10, B11) and SBU1, SBU2 (A8, B8) connect to nothing.
  The module is a USB 2.0 full-speed device; no doc uses them.
- **Y1 case pads:** ECS-400-8-33B2Q-JVY-TR3 pads 2 and 4 go to GND (`datasheets/ECS-400-8-33B2Q-JVY-TR3.pdf` p. 1, "Pad
  Connections: 2 Gnd, 4 Gnd").

## Section references

Checked 2026-12-06 after component-selection Task 7c (commit b32450d). Every "§" citation in the plan resolves to one heading,
with one correction:
- Task 3 Step 1 cites "USB-C doc §1" for the receptacle. §1 is "Context used"; the receptacle is §2 ("Receptacle", §2.3 and §2.4).
