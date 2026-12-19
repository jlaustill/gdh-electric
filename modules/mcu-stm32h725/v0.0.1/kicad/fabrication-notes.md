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
- **A third supporting file, the TDK catalog [to-do 2, 2026-12-11]:** the ten TDK capacitor rows had ten copies of one TDK
  catalog. Each row's file is now TDK's own sheet for that part (footprint doc §9, to-do 2). One copy of the catalog stays,
  as `TDK-CGA-high-temperature-catalog_20190401.pdf`, because the design documents cite its pages. It describes BOM parts
  and is not a rejected candidate, which is the ground the two J1 files stay on. `check_outputs.py` lists the three files
  in `KEPT_DATASHEETS`. The agent added this file. It is not an owner answer.
- **A fourth supporting file, Coilcraft's 125 °C curve [to-do 1, 2026-12-19]:**
  `XAL5030-222MEC-inductance-125C_Coilcraft.xlsx`, L2's inductance against peak current at 125 °C ambient, as the
  owner exported it from Coilcraft's Power Inductor Finder. Power-path §3.6 cites it for L2's hot saturation current.
  It is a spreadsheet, not a PDF, so `check_outputs.py`'s datasheet check (PDFs only) does not list it.

Said 2026-12-10, on the final review's two open items (GitHub issue #1 lists the choices) and on the routing:

- **SMPS input loop [user, 2026-12-10]:** "c". Choice (c): the MCU's SMPS parts are placed again for a shorter input
  loop, with no BOM change. As built: "As-built figures", "SMPS input loop".
- **In-line rail link [user, 2026-12-10]:** "widen". The 0.10 Ω limit that was proposed for the link as built is not
  taken: the link gets wider copper. As built, with the new limit: "As-built figures", "In-line rail link".
- **Track bends [user, 2026-12-10]:** "all routing should use 45 degree angles max", asked together with whether a DRC
  check can hold it. Two questions followed. On a branch that leaves a track at a right angle: "Allow tees
  (Recommended)". On tracks that run at other angles than 0, 45 and 90 degrees: "Only limit the bends (Recommended)".
  The rule as it is checked: "Track bends" below.

Said 2026-12-10, after the rework, when the owner had seen the reworked board in KiCad's PCB editor:

- **Checkpoint 4 [user, 2026-12-10]:** "Looks great". The layout agent then asked whether to record checkpoint 4 as
  passed with five proposed items accepted. The owner answered "Yes". The owner gave this one answer for the whole
  review and none for a single line of its checklist (GitHub issue #1 holds the checklist). The five items:
  1. The check limits: 2.5 mm for C23, 7.5 mm for C22, and 45 mΩ for each leg of the in-line rail link.
  2. Two details of the bend rule: no two tracks at a junction lie less than 90 degrees apart, and bends closer
     together than one track width count as one bend.
  3. Seven parts moved where choice (c) named four.
  4. `escape-routes.csv` lays the fan-out of 29 more nets as data.
  5. The backup diode D4's 3V3 feed stays under the inductor, as the autorouter laid it.

  Where these notes state one of the five, it carries the tag **[user, 2026-12-10: accepted at checkpoint 4]**.
- **What needs the owner's approval [user, 2026-12-10]:** "the only things that can't be moved are the boards physical
  size, and pin locations and everything else doesn't need my approval if it improves the design, routing, labeling,
  etc". The board's outline and the positions of the module's holes stay as they are. The layout agent reads "pin
  locations" to include the signal on each hole. The layout agent decides every other change that improves the
  design. It records each such choice in these notes with the tag **[layout agent, date]**.

Asked 2026-12-10, after checkpoint 4:

- **The backup diode's 3V3 feed [user, 2026-12-10]:** "what can we do about the 3V3 feed now?" The layout agent
  then laid the feed by hand, under the rule above, and did not ask again. Item 5 of checkpoint 4 no longer
  applies: the feed no longer runs under the inductor. As built: "As-built figures", "Backup diode's 3V3 feed".

Said 2026-12-11, on a recommendation that the layout agent made when it wrote the module README:

- **3V3 output note on the bottom silkscreen [user, 2026-12-11]:** "add it". The recommendation was: 'I recommend
  adding "do not connect another supply" to the bottom silkscreen. It needs a board regeneration and a full
  verification run, so I have not started it.' The reason is power-path doc §3.4. A supply on the 3V3 hole that sits
  below the regulator's 3.322 V set point takes up to the regulator's current limit, 4 to 5.5 A, and only thermal
  shutdown ends that. The full sentence on the board, its place and its size are the layout agent's choices. As
  built: "Silkscreen", "3V3 output note".

Said 2026-12-11, on four questions that the layout agent asked after the parts search:

- **Crystal change [user, 2026-12-11]:** "yes to all". The second of the four questions was: "do you want the crystal
  Y2 changed to the Micro Crystal CM7V-T1A 6 pF part, with C35 and C36 changed to 3 pF, in the schematic, the BOM and
  the records?" Y2 is now the CM7V-T1A-32.768KHZ-6PF-20PPM-TB-QA, and C35 and C36 are the 3 pF CGA3E2NP01H030C080AA.
  The reason is the crystal's drive level (footprint doc §5, and §9 to-do 5). The way the change reached the board,
  with no copper moved, is the layout agent's choice. As built: "As-built figures", "Crystal change".

## Decisions made where the docs are silent

- **J1 unused contacts:** TX1±, TX2±, RX1±, RX2± (A2, A3, B2, B3, A10, A11, B10, B11) and SBU1, SBU2 (A8, B8) connect to nothing.
  The module is a USB 2.0 full-speed device; no doc uses them.
- **Y1 case pads:** ECS-400-8-33B2Q-JVY-TR3 pads 2 and 4 go to GND (`datasheets/ECS-400-8-33B2Q-JVY-TR3.pdf` p. 1, "Pad
  Connections: 2 Gnd, 4 Gnd").

## Section references

Checked 2026-12-06 after component-selection Task 7c (commit b32450d). Every "§" citation in the plan resolves to one heading,
with one correction:
- Task 3 Step 1 cites "USB-C doc §1" for the receptacle. §1 is "Context used"; the receptacle is §2 ("Receptacle", §2.3 and §2.4).

## Fabrication house: what PCBWay publishes (Task 6)

Read in a browser on 2026-12-06. The limits are in `fabrication-rules.csv`, one row per rule, each with its page and the
date.
- [PCB Capabilities](https://www.pcbway.com/capabilities.html). The page has two tables. The "Standard PCB" table gives
  headline minimums: 0.1 mm track and spacing, drill 0.15 mm, and holes under 0.2 mm cost extra. The "Advanced PCB" table
  gives the normal-process figures by copper weight. For 35 µm outer copper these are 5 mil track and 6 mil spacing
  (inner layers: 4 / 5 mil). The rules file uses the normal-process figures, which are the stricter ones.
- **Inner-layer hole to copper, 4 layers: 7 mil (0.18 mm)** in the normal process (Advanced item 13). This is not a row in
  the rules file. Task 9 uses it to recompute the 3V3-hole passage (see "Track widths").
- **Soldermask colour: green assumed.** Green costs nothing extra and allows a 4 mil web; other colours and black need
  4.5 mil. Both are met: the narrowest gap between two pads is 0.20 mm. If the owner wants another colour, say so at the
  pre-order checkpoint (Task 12).
- **The thermal vias sit exactly at three limits.** They have a 0.2 mm drill and a 0.5 mm pad (0.15 mm annular ring). A
  0.2 mm hole is allowed on boards up to 1.6 mm, and 1.6 / 0.2 = 8 is the largest normal-process aspect ratio. So the board
  stays at 1.6 mm (the rules file holds that as a maximum).

## Stack-up (Task 6)

[Multi-layer laminated structure](https://www.pcbway.com/multi-layer-laminated-structure.html), read 2026-12-06. This is
PCBWay's standard 4-layer, 1.6 mm build with 1 oz finished outer copper (0.5 oz base, plated) and 1 oz inner copper. It
comes in three builds, chosen by how much copper the inner layers keep:

| Inner-layer copper kept | L1–L2 and L3–L4 prepreg (7628, RC 46 %, DK 4.74), after lamination | Core (L2–L3), DK 4.6 | Finished thickness |
|---|---|---|---|
| 70 % (more than 60 %) | 0.1855 mm | 1.03 mm (1.1 mm with copper) | 1.61 mm ±10 % |
| 50 % (40–60 %) | 0.1785 mm | same | 1.59 mm ±10 % |
| 30 % (40 % or less) | 0.1715 mm | same | 1.58 mm ±10 % |

L2 is one solid GND plane, and L3 holds the 3V3 pour, the 3V3-hole bus and a few traces (footprint doc §8). So the inner
layers keep well over 60 % of their copper, and **the 70 % build (0.1855 mm prepreg) is the one to expect**. The USB
calculation is printed for all three. No impedance control is ordered: this is the standard stack-up, and full-speed USB
does not need it.

## Assembly (Task 6)

Read 2026-12-06:
- [PCB Assembly Capability](https://www.pcbway.com/assembly-capabilities.html)
- [3 Special Reminders for PCBA](https://www.pcbway.com/assembly-special-remind.html)
- [PCB Assembly FAQ](https://www.pcbway.com/assembly-faq.html)
- [Design Instruction: Panelization, Breakaway Rails, Fiducial Marks, Tooling Holes](https://www.pcbway.com/helpcenter/design_instruction/PCB_Panelization__Breakaway_Rails__Fiducial_Marks__Tooling_Holes.html)
- [What are the requests on PCB for assembly by machine](https://www.pcbway.com/helpcenter/pcb_assembly_ordering/What_are_the_requests_on_pcb_for_assembly_by_machine_.html)
- [Panel Requirements for Assembly](https://www.pcbway.com/pcb_prototype/Panel_Requirements_for_Assembly.html)

What they say:
- **Panel and break-away rails: required.**
  - "If your PCB dimension is smaller than 50mmx100mm ... your boards must be panelized in an array for assembly." At
    55.9 × 71.1 mm this board is shorter than 100 mm.
  - Copper closer than 3.5 mm to the edge needs break-away rails on the two long edges. The outer-row pads are 0.42 mm from
    the edge.
  - PCBWay designs the panel when asked ("we do the panel design according to your request"). Its panels carry about three
    fiducial marks, 1.0 mm with a 1.7 mm mask opening, on the rails, plus mounting holes (Panel Requirements page).
  - The order asks for that panel (Task 10 "Notes for the order").
- **Fiducials on the board itself: wanted.**
  - The design instruction page: "as long as there are surface-mount devices on the PCB, fiducial marks should be placed".
    It asks for three in an L shape, with the diagonal ones not symmetrical about the centre, all the same size (1.0 mm
    recommended), and a clear radius of at least 2R with no copper or silkscreen in it.
  - The same page also says: "Single PCBs within a panel should ideally have fiducial marks. If there is no space for
    fiducial marks on the single PCB, they can be omitted."
  - The assembly-by-machine page: "Please add fiducial marks on panel and single pcb."
  - **Decision: Task 7 adds three, from KiCad's bundled `Fiducial:Fiducial_1mm_Mask2mm`** (1 mm copper, 2 mm mask opening,
    so a clear radius of exactly 2R). Task 8 places them in an asymmetric L on the top, which is the side the parts go on.
    If Task 8 puts any part on the bottom, the bottom needs three of its own (design instruction item 9).
  - The 5 mm edge distance on that page is the conveyor's grip on a board assembled without rails [analysis]. In the panel
    the rails are what is gripped, so it does not bind these marks.
- **Tooling holes:** "generally ... 2mm", non-plated. They go on the panel rails, which PCBWay designs; none go on the
  module.
- **Question 3 (thermal-via drill): TI's 0.2 mm drill is kept.** The Standard PCB table charges extra only for holes
  "smaller than 0.2mm". The vias have no mask opening of their own, so they are covered by soldermask on the bottom; on the
  top they sit inside the exposed pad's opening, as in TI's pattern. Applied in `build_kicad_library.py`, and checked by
  `check_kicad_library.py`.
- **Question 6 (rail label):** the module footprint now prints "RAIL GND". The text is left-justified so the longer word
  grows away from the rail holes, and its inner edge mirrors the VIN label's. `generate_module_footprint.py` checks that
  every silkscreen text stays 0.15 mm off every pad. **Task 8 [user, 2026-12-07]:** printed on two lines, "RAIL" over
  "GND", 1.8 mm tall, and at the +y end moved up and left so it clears the USB-C receptacle's pads. `check_board.py`
  (stage placed) checks every module label against every other footprint's pads on KiCad's drawn strokes.

## Track widths (Task 6)

Widths come from the IPC-2221 formula for 1 oz copper (`docs/superpowers/specs/mcu-calculations/track_temperature_rise.py`)
at a **10 K rise**, for the current the docs give each net:

| Net(s) | Current | Source | Layer | Width for 10 K |
|---|---|---|---|---|
| VIN, VBUS_CONNECTOR, VBUS_PROTECTED, ORED_SUPPLY, RAIL_GND | 0.97 A (1.2 A out, 4.4 V in) | power-path doc §2.3, §2.5 | outer | 0.288 mm |
| 3V3, regulator output | 1.2 A (requirement) | power-path doc §3.7 table | outer | 0.386 mm |
| REGULATOR_SWITCH_NODE | 1.23 A RMS (1.2 A DC plus 0.92 A peak-to-peak ripple) | power-path doc §3.6 | outer | 0.399 mm |
| CORE_SUPPLY, CORE_SUPPLY_SWITCH_NODE | 0.43 A (core current) | circuit blocks doc §3 | outer | 0.094 mm |
| 3V3 neck | 0.27 A | footprint doc §8 "3V3 pour" | L3 | 0.128 mm |
| 3V3-hole bus | 5.5 A continuous | footprint doc §8 "3V3 pour" | L3 | 8.2 mm |

What the design uses (`fabrication-rules.csv`):
- **Supply class: 0.40 mm.** That is the largest normal-operation width above (the switch node), rounded to 0.05 mm. The
  class is sized for the outer layers. The only Supply copper on an inner layer is the neck and the bus, and each has its
  own row.
- **Pad escape, up to 1.0 mm.** A Supply track cannot keep 0.40 mm onto a 0.3 mm LQFP VDD pin, or onto U5's 0.2 mm pins,
  and still clear the neighbouring pins by 0.16 mm. So a segment that ends on a pad narrower than its class width may be as
  narrow as that pad, for at most 1.0 mm. Over that length the heating is negligible next to the pad and the part it
  touches. Task 9's Supply-width check applies this.
- **Core supply class: 0.30 mm,** the LQFP pad width. It is three times the 10 K width, so the MCU's SMPS loop is as wide as
  the pins it joins.
- **3V3 neck: 1.0 mm,** as the doc says. The rise is 0.34 K.
- **3V3-hole bus: 5.5 mm, rise 19.3 K at 5.5 A.**
  - 5 mm gives 22.6 K. The doc's "about 20 °C" for 5 mm was low (component-selection ledger, Task 6 minor).
  - 10 K would take 8.2 mm. That does not fit beside the USB_POWER_GOOD route in the corridor between the pour (x ≈ 13)
    and the R inner row (x ≈ 23).
  - At 5.5 mm (x ≈ 17.0–22.5) the bus keeps about 4 mm from the pour.
- **Inner-layer hole pads are kept** (KiCad's default; the footprint does not remove unused pads). The doc's passage
  estimate assumed 1.4 mm print holes with the inner pads removed. With the real 1.7 mm pads and PCBWay's 0.18 mm inner
  hole-to-copper figure, each gap beside R inner 17 gives about 2.54 − 1.7 − 2 × 0.18 ≈ 0.48 mm of copper, against the
  doc's 0.64 mm. Task 9 recomputes the passage resistance from the built board.
- **Fault currents** are not used for class widths. Each one is short or ends in a thermal shutdown:
  - **A short or a lower supply on the 3V3 hole.** The regulator sources its 4–5.5 A current limit through the switch node,
    the inductor and the output capacitor into the bus. Apart from the bus, that path is pad-to-pad copper a few
    millimetres long, which Task 9's regulator-loop route makes as wide as the pads. IPC-2221 describes long tracks, and the
    bus is the only long run.
  - **USB at the TPS25940A-Q1 fault limit, 1.88–2.29 A** (USB-C doc §5.3 item 4). At 2.29 A a 0.40 mm outer track rises
    about 41 K. The part's auto-retry limits how long that lasts. The VBUS copper between J1, the protection parts and the
    ORing MOSFET should still be as wide as their pads allow; Task 9 prints the widths.
  - **The VIN side has no limit on the module.** A rail supply back-driving the 3V3 hole through the regulator is limited
    by that supply and by the regulator's thermal shutdown.

## USB pair (Task 6)

`docs/superpowers/specs/mcu-calculations/usb_pair_impedance.py` uses the IPC-2141A edge-coupled microstrip formulas
(about ±5–10 % against a field solver). The geometry is **0.25 mm tracks with a 0.20 mm gap**, over the prepreg above
(DK 4.74, 0.035 mm copper):

| Prepreg | Single-ended | Differential |
|---|---|---|
| 0.1855 mm (70 % build, expected) | 54.4 Ω | 90.3 Ω |
| 0.1785 mm | 53.1 Ω | 88.8 Ω |
| 0.1715 mm | 51.7 Ω | 87.2 Ω |

Solder mask over the tracks lowers these by a few ohms. USB 2.0 asks for 90 Ω ±15 % [recall, specification not opened].
A second calculator, BetterSPICE 1.2.0 `bspice tline-calc microstrip --diff` with the same geometry, gives 95.1, 93.8
and 92.4 Ω for the three prepregs in the table's order, about 5 % above these [analysis, 2026-12-19]. Both lie inside
the ±15 %. The installed BetterSPICE manual does not name its method, so it is not a field-solver check.
The field solver atlc 4.6.1 (finite differences; Ubuntu package `atlc`, `create_bmp_for_microstrip_coupler`) gives
95.3, 94.2 and 92.2 Ω in the table's order [analysis, 2026-12-19]. That is 5.5 to 6.1 % above the formulas, inside the
5 to 10 % that the script's header expects, and within 0.5 Ω of BetterSPICE's figures. The model has no solder mask
and no top-layer copper within 2 mm, as the formulas assume, so the rail ground track beside D− ("USB D− beside
RAIL_GND" below) is not in it. A lower or wider box changes nothing; a finer grid (0.0023
against 0.0044 mm cells) gives 95.6 Ω for 0.1785 mm, so the solver's own spread is about 1.5 %. All lie inside the
±15 %.
Full speed tolerates more (footprint doc §8 "USB"). Both widths are above the fab's minimums. The L4 run under the MCU
references the L3 pour through the same prepreg, so it gets the same figures.

## Silkscreen (Task 6)

- PCBWay's legend minimums are 0.8 mm character height and 0.15 mm character width (stroke). Every silkscreen text on the
  board meets both: 1.0 mm text with a 0.15 mm stroke, and the module labels at 2 mm with a 0.3 mm stroke (the two-line RAIL / GND and "half pitch" / "in line" at 1.8 mm, 0.27 mm). The rules file's
  "silkscreen line width" row is that text stroke.
- Footprint outlines are 0.12 mm lines. That is the KiCad library convention, and it holds in the footprints copied
  unchanged from KiCad, which must stay byte-identical. PCBWay publishes no minimum for lines, as opposed to characters.
  The risk is a faint or broken outline, which is cosmetic. Task 10's order notes mention it.
- **3V3 output note [user, 2026-12-11: "add it"].** The bottom's middle block ends with a note on two lines:
  "3V3 is an output:" over "do not connect another supply". The second line is the wording that the owner approved.
  The first line is the layout agent's [layout agent, 2026-12-11]: it names the hole, because the note is not beside
  the hole. The hole is R outer 17. Its name lies 4.0 mm from the note toward the +y end and 6.9 mm to the side. The
  text is 1.0 mm tall with a 0.15 mm stroke, as the USB-only note above it. The note is 23.4 mm wide and 3.1 mm tall
  (x −11.7 to 11.7, y −1.35 to 1.75). It lies 0.5 mm under the USB-only note and more than 6 mm from the hole names
  on each side. `check_board.py` fails a bottom without it.
- **The top does not carry the note [layout agent, 2026-12-11].** The note fits nowhere on the top: no place on a
  0.25 mm grid takes it on two lines or on three, flat or turned 90 degrees. A module that sits in a breadboard or on
  a carrier hides its bottom, so the README's "Power" section gives the same sentence. A mark of two words, "output
  only", fits on the top beside the name of the 3V3 hole. It is not on the board: the owner asked for the bottom
  note, and the mark would read "output only 3V3" from left to right.
- **Only the note changed [layout agent, 2026-12-11].** `finish_board.py` laid the note. The board file differs from
  that of commit 14fb983 in three things: the note, the member list of group `stage:finished` (169 items, was 168),
  and two UUIDs (the group's and that of the order notes' text). In `Gerber.zip` the bottom silkscreen file gained the
  note's strokes and lost none. No other Gerber file changed, and `PickAndPlace.csv`, `Schematic.svg`, `PCB-Top.svg`
  and `Picture.png` have the same bytes as before.
- **A rerun of `finish_board.py` gives the same file [finding, 2026-12-11].** KiCad takes a UUID from the seeded
  generator for each item that it reads. The UUIDs that a stage gives therefore depend on what the board file held.
  A run on a board that still held group `stage:finished` gave 168 items again with other UUIDs, and KiCad saved
  them in another order. `finish_board.py` now saves such a board without the group and starts a new process for the
  stage. A rerun then gives the same bytes (`test_finish_board.py`). The other stages seed the generator in the same
  way. A rerun of one of them alone, on a board that still holds its group, is not tested.
- **L2's start-lead mark [layout agent, 2026-12-19].** Coilcraft's XAL50xx drawing (datasheet page 4) marks the
  start (short) lead with a bar on the part and says "Connect high dv/dt here for lowest EMI". L2's pad 1 takes the
  switch node. KiCad's footprint has no pad 1 mark, so the outline line on the pad 1 side is now 0.30 mm wide instead
  of 0.12 mm, inward from the same outer edge (2.91 mm from the centre): 0.37 mm from pad 1's copper (the fab's
  margin is 0.15 mm). 0.27 mm of it lies outside the nominal 5.28 mm body and 0.17 mm outside the largest
  (5.48 mm), so it stays visible after assembly. KiCad's 3D model is drawn larger and hides it in `Picture.png`. U2's courtyard starts 0.12 mm past the
  line, which leaves no room for a separate mark. `build_kicad_library.py` makes the change (NOTICE.md lists it), the
  board's L2 matches the library (KiCad's DRC library check), and an order note tells the assembler. Only one
  stroke of the top silkscreen Gerber changes.

## Autorouter (Task 7)

Freerouting 2.6.0 routes the nets that Task 9 does not route by hand (Task 10, `route_remaining.py`).

- **Files.** `~/.local/share/freerouting/freerouting-2.6.0.jar`, SHA-256
  `a2929fe37767a71d119f52ac99a1615a9aa2b0538742fa514ddafd72a7785729`. That is the digest GitHub reported for the release asset
  on 2026-12-06.
- **Java 25.** The jar is compiled for Java 25 (class file version 69). The system Java 21 refuses it with
  `UnsupportedClassVersionError`. It runs on Eclipse Temurin 25.0.5.1+2 JRE, unpacked beside the jar in
  `~/.local/share/freerouting/jdk-25.0.5.1+2-jre/`. The archive was
  `OpenJDK25U-jre_x64_linux_hotspot_25.0.5.1_2.tar.gz` from the `adoptium/temurin25-binaries` GitHub release
  `jdk-25.0.5.1+2`, SHA-256 `2edef9e4f81ec5ee426d023336d4cfbd7b4644e99884e7a73a6a867b70b17acf`. That is the digest GitHub
  reports for the asset; it was checked on 2026-12-06.
- **Command.** It runs without a window, with `DISPLAY` and `WAYLAND_DISPLAY` unset:

  ```bash
  ~/.local/share/freerouting/jdk-25.0.5.1+2-jre/bin/java -jar ~/.local/share/freerouting/freerouting-2.6.0.jar \
      -de <board.dsn> -do <board.ses> -mp <passes> --gui.enabled=false
  ```

  `-help` lists `-de`, `-do` and `-mp`, the pass limit. It lists no switch for the window. `--gui.enabled=false` is
  Freerouting's settings override, and the run above opens no window. 2.6.0 logs that `-mp` is deprecated in favour of
  `--router.autorouter.max_passes=<passes>`, but it still honours `-mp`. The DSN comes from `pcbnew.ExportSpecctraDSN(board, path)`,
  and the SES goes back with `pcbnew.ImportSpecctraSES(board, path)`.
- **Smoke test, 2026-12-06.** The scratch board had what the real run will have:
  - four layers, with both inner layers typed power
  - a GND zone on In1.Cu
  - three 0603 resistors
  - two unrouted nets, plus a third net already routed with three locked tracks in group `stage:critical:smoke`

  The run used `-mp 20`. Freerouting routed both nets on the outer layers in 0.34 s. After `ImportSpecctraSES`, all four
  expectations held:
  - no item was left unconnected
  - the three locked tracks were unchanged (same UUIDs, ends, width and layer), still locked and still in their group
  - no track was on either inner layer
  - the zone was still there
- **The power layer type does not keep Freerouting off a layer.** A second scratch board barred tracks from F.Cu and B.Cu
  in a band across the board, so two nets could cross only on an inner layer. Freerouting routed both nets on In2.Cu,
  although In2.Cu is typed power, both in KiCad and as `(type power)` in the DSN. It left In1.Cu alone, probably because
  the GND plane fills it. On this board, L3 (In2.Cu) has room outside the 3V3 pour, so a Freerouting run must switch both
  inner layers off explicitly. Both of these ways worked on the barred board, with no track on either inner layer and the
  two blocked nets left unrouted:
  - **Freerouting's own layer switch**, written into the DSN `structure` after the four `layer` entries, before `boundary`:
    `(autoroute_settings (layer_rule In1.Cu (active off)) (layer_rule In2.Cu (active off)))`. It must come after the
    layers: placed before them, Freerouting reports "layer not found" and exits 1. Freerouting still dropped a via from a
    GND pad to the In1.Cu plane.
  - **A rule area on In1.Cu and In2.Cu** that forbids tracks over the whole board, and allows vias and pours, added to the
    copy that is exported. KiCad writes it as a `wire_keepout` per layer. Freerouting dropped no via to the plane here.
    The rule area cannot stay on the real board, because Task 9 routes some nets on L3 on purpose.

  The power type stays on both inner layers. It is correct for KiCad and the DSN, but it does not keep the autorouter off
  them.
- **Fallbacks.**
  - If an import on the real board drops or changes a locked track or its group, `route_remaining.py` imports the SES into a
    scratch copy of the board. It then copies only the new tracks and vias into the real board.
  - If a later Freerouting or Java setup cannot run without a display, Task 10 Step 3 routes every remaining net with
    explicit functions instead.
- **What is left to Freerouting [user, 2026-12-10: accepted at checkpoint 4].** The widened in-line
  rails take room under the package and through the bottom pad row. On that layout Freerouting no longer brought every
  pin out within the budget of two vias a net. In a first scratch run it gave PG7 three vias. In a second, with PG7's
  old route laid as data, it left PC7 without a route, and the repair's maze search found none either.
  `escape-routes.csv` now also lays the fan-out of the right row from pin 73 to pin 99 and of the bottom row's right
  half, pins 61 to 72: 29 nets.
  - 22 lie as the remaining stage had laid them on the board of commit c7d5ff8, where they still fit. The escape stage
    cuts their corners like any other row's.
  - Five are moved by 0.01 to 0.32 mm: PA9 and PE14 clear of the wider RAIL_GND, and PC7, PG7 and PG8 round PG8's via,
    which lay 0.04 mm inside the lane that `route_critical.py` keeps free of vias for PA10.
  - PE12 and PE13 take the routes of the second scratch run, because their old vias lay where RAIL_GND now runs.

  Each row's Source says which. Freerouting still routes NRST, ~~seven~~ six nets of the power section and the
  backup supply (VIN, ORED_SUPPLY, the two ideal-diode gates, the rail-ground switch gate, ~~REGULATOR_ENABLE~~ and
  BACKUP_SUPPLY_DIODE_OUTPUT), and the GND and 3V3 pads that join their plane through a via. REGULATOR_ENABLE is a
  row set of the table since 2026-12-12 ("Shell legs of the USB-C receptacle" below). On this table the repair
  step finds nothing to repair. The backup diode's 3V3 pad is no longer one of those pads: `route_critical.py` lays
  its feed **[layout agent, 2026-12-10]**.

## Track bends

The owner's rule [user, 2026-12-10; quoted under "Owner answers"]: no track bends by more than 45 degrees, a branch may
leave a track at a right angle, and a track may run in any direction. `track_bends.py` states it in three parts and
checks every track of the board against it:

1. **Bend.** Where two track segments of one net meet on a layer, the track turns by 45 degrees at most.
2. **Junction.** Where three or more meet, or one ends on the middle of another, no two lie less than 90 degrees apart:
   a tee, or a fork with its arms spread. This reading of "allow tees" also bars a branch that leaves a track at
   45 degrees **[user, 2026-12-10: accepted at checkpoint 4]**.
3. **Corner cut.** Bends closer together along the track than one track width count as one bend, so a right angle with
   a 0.07 mm diagonal across it is still a right angle **[user, 2026-12-10: accepted at checkpoint 4]**.

A meeting point under a pad or a via of the net is not judged: that copper covers the bend.

- **The gate.** `check_board.py` runs the check at the critical stage and at the finished stage.
  `track_bends.py --board PATH` lists the places by KiCad group. KiCad 9.0.9 has a rule of its own,
  `(constraint track_angle (min 135))`, which is not used. Measured on a test board, it reports every junction, a tee
  included (a branch always lies less than 135 degrees from one side of the track it joins); it passes a right angle
  that has a short diagonal across it; and it stops reporting at about 200 items of one type.
- **Critical stage.** When every function has laid its copper, `route_critical.py` cuts each corner that is sharper
  than the rule with a diagonal. The diagonal takes 0.5 mm off each leg, or 1.5 track widths where that is more. Where
  the legs or the copper around them leave less, it takes less, down to a diagonal just over one track width long. A
  jog is taken out instead: a run of legs, each shorter than one track width, between two longer legs (an autorouter's
  0.15 mm step into a pin). The two longer legs then run on to the point where their lines meet, if that point lies
  within two track widths of the jog **[layout agent, 2026-12-10]**. Two legs that run the same way on parallel
  lines have no such point (an autorouter's 0.07 mm sidestep): there one link at 45 degrees to both replaces the jog,
  midway along the step, within the same reach **[layout agent, 2026-12-10]**. A cut keeps the board's clearance and
  enters no rule area that its track keeps out of (a crystal's guard area). A corner that takes no cut stops the
  stage. Three places are laid for the rule from the start:
  - the core supply's star under the package: its spokes meet at the centre as a cross, and each pair of pin stubs
    meets its spoke a quarter turn apart;
  - VREF+'s east guard at the hole: it used to stop 0.22 mm short of the VREF+ hole's pad, where only a stub that
    turned 58 degrees could tie its end. It now leaves the trace at 45 degrees and runs into the GND hole above
    (L inner 10), which also saves the via;
  - the in-line rail link's corners (see "As-built figures").
- **Escape stage.** The pieces of `escape-routes.csv` are laid as written and then cut the same way.
- **Remaining stage.** Freerouting 2.6.0 lays its wires at 45 degrees, but it has no setting for how a wire meets
  fixed copper: it joins a fixed track at any point and angle, and it enters a slotted pad only along the slot. After
  the two runs, `route_remaining.py` cuts the corners of its own copper, squares each of its branches that leaves a
  track at 45 degrees (a leg at a right angle to the track, then a knee on the wire's old line), and stops without
  saving the board if a bend is left. The joints that Freerouting could not make within the rule are laid by hand in
  `escape-routes.csv`; each such row's Source says so. A guard trace's open end is tied only by a stub that keeps the
  rule; an end that only a sharper stub could tie is left to the crystal's L1 GND fill, which covers it.
- **Count.** The board of commit c7d5ff8 had 277 places against the rule: 257 bends, 8 junctions and 12 corner cuts.
  This board has none.

## As-built figures (Task 9)

`check_board.py --stage critical` prints these from the routed board (KiCad plan Task 9 Step 4).

- **ORed-node copper: 340 mm² with 12 vias** on L1 and L3, against the 645 mm² (1 in²) of power-path doc §3.7
  constraint 6. Besides the ORing drains' L1 pads and tracks, the node has two L3 zones. One lies under the power group
  (x −7.2 to 7.4, y 4.0 to 19.3) and one along the +y end above the 3V3-hole bus (x −13.3 to 7.4, y 27.4 to 34.0). The
  bus runs between them, so an L4 hop joins them. L2 is the GND plane, and L1 and L4 carry the parts and the remaining
  routes, so L3 outside the bus is all the room there is. Constraint 6 says 645 mm² takes the ORing MOSFETs from about
  145 °C to about 141 °C, so 340 mm² buys part of those 4 K. The doc gives no figure between the two.
- **3V3-hole bus: 7.00 mm along its run, 13.0 K at 5.5 A** (median of 463 cuts; IPC-2221, 1 oz internal). "Track widths"
  planned 5.5 mm and 19.3 K. Six vias of other nets pass through the bus: the USB pair's D− join, CC2, VBUS, SWO and
  two grounds. Each sits on its own line across the bus, so a cut crosses at most one 0.92 mm void and keeps more than
  5.5 mm of copper. The narrowest cut is 5.70 mm (18.3 K by the same formula), in the node beside the inductor.
  There six 0.3 mm vias join the bus to L1: four beside the inductor's 3V3 pad and two at the output capacitor, about
  0.9 A each at 5.5 A. That stretch is about 3 mm long and runs into the 7 mm band, so the long-track formula overstates
  its rise. Its resistance is about 0.26 mΩ, about 8 mW at 5.5 A.
- **Passage into R outer 17: 0.52 mm of copper in each gap** beside R inner 17 (1.70 mm pads, 1.00 mm drill), over
  1.70 mm. The two gaps in parallel are 0.80 mΩ at 20 °C and 1.14 mΩ at 125 °C, so 34 mW at 5.5 A. "Track widths"
  estimated 0.48 mm per gap. The footprint doc estimated 0.8 and 1.1 mΩ, and 33 mW.
- **Supply widths.** Outside the pad escapes, the narrowest Supply track is 0.40 mm on 3V3, ORED_SUPPLY, RAIL_GND,
  VBUS_CONNECTOR, VBUS_PROTECTED and VIN. On the regulator's switch node it is 0.60 mm. (This note gave 0.60 mm for
  VIN until 2026-12-10. That was wrong for the board of commit c7d5ff8, whose in-line link was 0.40 mm VIN track.)
  - On the finished board, VIN's 0.40 mm tracks are the branches to the ideal-diode controller, its capacitors and
    R14: 46 mm, of which 36 mm is the autorouter's run from the third half-pitch VIN hole. On RAIL_GND they are the
    5 mm between the two ground-leg MOSFETs' pads. The in-line link and the supply path are 0.60 mm or wider.
  - The VBUS copper is 0.40 mm, wider than the 0.3 mm J1 contacts and the 0.2 mm U5 pins it joins. At the TPS25940A-Q1's
    2.29 A fault limit that is about 41 K, for as long as the part's auto-retry leaves it on (see "Fault currents" above).
  - The check counts 59 narrower 3V3 segments inside the MCU box apart, at 0.2 to 0.3 mm. Each joins one VDD pin to
    its capacitor or its via to the L3 pour. They carry the MCU's own current, about 0.27 A in all, not the
    regulator's output.
- **In-line rail link [user, 2026-12-10: "widen"].** Each leg runs about 65 mm (RAIL_GND) or 68 mm (VIN) from its
  in-line holes to its half-pitch hole: on L4 under the MCU, with two hops to L1, over NRST and over PB3. The legs were
  0.4 mm wide for most of that length. Now each is as wide as its surroundings leave:
  - 0.6 mm at the narrow places: VIN's neck beside the first RAIL_GND hole, both legs through the seam of the bottom pad
    row (pins 60 to 63), and the 0.8 mm between the two vias of each change of layer;
  - 0.7 mm on the second hop and through the top pad row, between pin 128's ground via and the USB pair;
  - 1.0 to 2.0 mm elsewhere.

  Each change of layer is two vias 0.8 mm apart with the track on both layers between them, so a leg has 8 vias and
  either via of a pair carries the rail alone. `check_board.py`'s in-line rail check works each leg out as a network of
  its tracks and vias, from the in-line hole that lies farthest to the half-pitch holes. A via counts 1.5 mΩ at 20 °C:
  a 0.3 mm hole through 1.6 mm with the 18 µm wall of `fabrication-rules.csv`, the thin end of what PCBWay publishes.
  As built: **VIN 39 mΩ and RAIL_GND 36 mΩ at 20 °C, 55 and 51 mΩ at 125 °C** (before: 87 and 84 mΩ, 123 and 119 mΩ,
  with the vias not counted). At 0.97 A from the in-line end that is about 0.10 V and 0.10 W across both legs hot, and
  the rail-GND pins there sit up to about 0.09 V from module ground: the 37 mV of the ground-leg MOSFETs and about
  50 mV of link. The check fails a leg above 45 mΩ at 20 °C, the limit footprint doc §2 states **[user, 2026-12-10:
  accepted at checkpoint 4]**. The limit is the as-built figures with a little room. It replaces the 0.10 Ω proposed
  on 2026-12-09, which the owner did not take. The half-pitch end feeds the power path directly.
- **SMPS input loop [user, 2026-12-10: choice (c)].** The parts of the MCU's internal buck are placed again, with no
  BOM change (blocks doc §4 B3: "10 µF + 10 µF at the pin"; B6: "shortest loop"). Choice (c) named four parts. Seven
  moved **[user, 2026-12-10: accepted at checkpoint 4]**, because the inductor stood in front of pins 15 to 17
  and kept the 1210 capacitors one column away:
  - L1 moves one column out, so that an input capacitor stands at the pins;
  - C23 takes the first column, its 3V3 pad facing pins 16 and 19;
  - C22, the second 10 µF, stands behind C23, one column out;
  - the snubber C32 stands above the inductor, switch pad over switch pad;
  - C24 and C25 are turned, and C25 moves 1.2 mm out, so that their VCORE pads face the inductor's;
  - C4, the 100 nF of pin 19, moves one row down, below C23.

  What the move bought, as `check_board.py --stage critical` prints it:
  - **C23: 1.6 mm of L1 track from VDDSMPS pin 16** (before: 14.8 mm, in under the package and out through VDD pin 13's
    pad and C3's pad). Its GND pad reaches two GND vias on L1 without passing another pad, and VSSSMPS pin 14 has its
    own GND via. The check holds C23's track to 2.5 mm **[user, 2026-12-10: accepted at checkpoint 4]**.
  - C22: 7.2 mm of L1 track from pin 16 (before: 12.4 mm). It is the bulk capacitor behind C23 and not part of the fast
    loop. The check holds it within 7.5 mm of the pin **[user, 2026-12-10: accepted at checkpoint 4]**. The rule for
    the other at-pin capacitors is 4.0 mm.
  - The loop parts span 14.1 x 8.0 mm (before: 12.9 x 8.3 mm).

  What it cost:
  - **The switch node is longer: 7.7 mm of L1 track.** Pin 15 reaches the inductor's pad through 6.3 mm of 0.3 mm
    track, where the inductor used to stand 0.4 mm off the pin toes. The snubber hangs on 1.4 mm of 0.5 mm track from
    that pad, so it damps the node at the inductor and not at the pin. The node stays on L1 over the L2 ground plane,
    with no via.
  - The snubber's switch pad lies 1.07 mm from the LSE crystal's output trace. The crystal's GND guard track runs
    between the two, 0.72 mm from the pad.
  - C25's GND pad lies 0.54 mm from the pad of PC3_C's hole (L inner 11) and 0.41 mm from the GND hole below it
    (L inner 10). No L1 track fits between the capacitor and the hole row any more, so PC3_C now leaves its hole on L4
    like its neighbours (footprint doc §8, "Left row, M1").
  - The backup diode D4 took its 3V3 from this corner through a track the autorouter laid, under the inductor
    between its pads. The owner accepted that at checkpoint 4 and then asked what could be done about it. The
    diode now has a feed of its own, and nothing lies between the inductor's pads: see "Backup diode's 3V3 feed"
    below.

  To measure on the first boards, as before: VLXSMPS ringing and VDD ripple on a scope with the core running, the ADC
  noise floor, and now also the 32.768 kHz oscillator's start-up and drift with the buck running.
- **Backup diode's 3V3 feed [layout agent, 2026-12-10].** The owner asked "what can we do about the 3V3 feed now?"
  ("Owner answers"). `route_critical.py` now lays the feed, and the autorouter no longer does.
  - **Why the autorouter had it.** The 3V3 pour ends 4.6 mm right of D4's 3V3 pad, so no L3 copper lies under the
    pad. `route_remaining.py` joins such a pad to L3 through a via 0.6 to 3.0 mm from the pad, and it found no
    spot. The pad went to Freerouting's supply run, which fed it from C22's pad: 1.8 mm on L1, 9.1 mm on L4 between
    two vias, and 4.2 mm on L1. Of the last piece, 2.9 mm lay between the SMPS inductor's pads, 0.55 mm from each
    (the board of commit d87ed32). That track was on the buck's input net, which the two 10 µF capacitors hold, and
    it carried only the backup supply's current.
  - **As built.** A via stands midway between D4's 3V3 pad and its unused pad (pin 2), 0.27 mm below the centres of
    the two pads. An L1 track of 0.8 mm joins the pad to the via. An L3 track of 4.2 mm runs from the via straight
    into the pour's left edge. The feed is 5.0 mm long and 0.4 mm wide. It has one via and no L4 copper. The
    copper path from the pad to the pour was 21.4 mm.
  - **Room at the via.** The via lies 0.35 mm from each of the two pads and 0.01 mm outside D4's courtyard. On L4 it
    lies 0.17 mm from PF7's track, where the rule asks 0.16 mm, and 0.38 mm from PF6's track. On L3 the nearest
    copper of another net is a GND via, 0.70 mm from the track. NRST's reset branch climbs left of the via, 1.2 mm
    from it.
  - **Why L3.** L3 is the 3V3 layer, and the L2 ground plane lies between it and the parts. L4 has no room here:
    the fan-out of the left pin row crosses under D4.
  - **Two checks hold it.** `check_board.py` fails if D4's 3V3 pad does not join the pour through one via at the
    pad and an L3 track from that via. It also fails if a track or a via of another net lies between the pads of an
    inductor (the parts L1 and L2), on the layer the inductor stands on. The board of commit d87ed32 fails both.
    Zone fills are not judged: the power area's GND fill on the top layer lies under the regulator's inductor.
  - **What else changed.** The other copper of the critical stage and all copper of the escape stage is the same,
    item for item. Freerouting ran with one pad fewer to join. It laid REGULATOR_ENABLE (29.9 mm, was 30.2 mm),
    USB_IDEAL_DIODE_GATE (16.8 mm, was 15.9 mm) and the last 4 mm of ORED_SUPPLY along other paths, and it moved
    the vias of four GND pads by 0.01 to 0.3 mm. Each net keeps its number of vias. The board has 283 vias (was
    284).
- **Crystal change [layout agent, 2026-12-11].** The owner changed Y2 to the Micro Crystal
  CM7V-T1A-32.768KHZ-6PF-20PPM-TB-QA, and C35 and C36 to 3 pF ("Owner answers"). No copper moved ~~.~~ on
  2026-12-11.
  - **Y2's pads moved on 2026-12-12 [layout agent, 2026-12-12].** They are 1.00 × 1.80 mm at 2.50 mm centres,
    Micro Crystal's recommended solder pad (datasheet p. 1). With the part centred, each 0.75 mm terminal lies on
    its pad with 0.10 mm of pad inside it and 0.15 mm outside, as the maker draws it [analysis, nominal
    dimensions]. The board was laid again through every stage for the copper at the USB-C receptacle ("Shell legs
    of the USB-C receptacle" below), so the move needed no run of its own. The crystal's tracks and its guard
    follow the pads. `NOTICE.md` §2 no longer lists a departure from the maker's drawing.
  - ~~**Y2's pads stay.** They are 1.00 × 1.80 mm at 2.55 mm centres, the land pattern of the Abracon ABS07AIG that
    Y2 was. Micro Crystal recommends the same pads at 2.50 mm centres (datasheet p. 1). So each pad lies 0.025 mm
    further out than the maker draws it. With the part centred, each 0.75 mm terminal lies on its pad with 0.075 mm
    of pad inside it and 0.175 mm outside. The maker's drawing gives 0.10 and 0.15 mm [analysis, nominal
    dimensions].~~ The footprint has a new name for the fitted part,
    `Crystal_SMD_MicroCrystal_CM7V-T1A-2Pin_3.2x1.5mm` (`NOTICE.md` §2).
  - ~~**Why the pads did not move.** A move of 0.025 mm needs every layout stage from `create_board.py` on, with a
    new autorouter run and new zone fills. The gain is 0.025 mm of pad at the inner end of each terminal.~~
  - **How the board took the change.** `mcu-kicad/update_board_parts.py` wrote the new texts into three footprints
    and changed nothing else. For Y2 they are the library name, the description, the keywords and four fields. For
    C35 and C36 they are the value and two fields each. The board file differs from the board of commit 9441284 in
    13 lines. The script takes a footprint under another name only if KiCad finds no difference between the
    board's footprint and the library's, and its tests show that this comparison finds a pad 0.025 mm away. A
    board that `create_board.py` makes from the new schematic has the same names, fields and pads on all 97
    footprints.
  - **Checks.** Before the update, KiCad's design rules check with schematic parity found three parity entries, for
    Y2, C35 and C36. After it, the check finds nothing. `check_board.py --stage finished` passes. A fresh export gives
    the same `PCB-Top.svg` byte for byte, and the same Gerber files apart from their date lines. So `Gerber.zip`,
    `PCB-Top.svg` and `Picture.png` stay as committed. `PickAndPlace.csv`, `Schematic.svg` and `Schematic.pdf`
    changed.
  - **Not run for this change.** The layout stages from `create_board.py` to `finish_board.py` did not run again, and
    their stage checks did not run on new stage boards. The board is the one of commit 9441284 with the 13 changed
    lines.
- **Hole names in the module symbol [layout agent, 2026-12-11].** The library build for the crystal change also wrote
  the module symbol `GDH_MCU_STM32H725_Module` again, and 19 of its pin names changed.
  - **What was wrong.** The hole map of the left rows changed on 2026-12-08 (commit 4fe3f75), and the library was not
    generated again. So the committed symbol named 19 left-row holes after their earlier signals: L inner 9, 11 to
    18, 20 and 21, and L outer 15 to 19 and 21 to 23. The schematic embeds the symbol, so `Schematic.svg` and
    `Schematic.pdf` showed those names inside the M1 symbol. One example is the name VREF+ on L outer 15, beside
    the label PF9.
  - **What was right.** The nets were right. `generate_schematic.py` takes each hole's net from the pin map, by
    hole. The board, the Gerber files, the pin map and the README's pin table did not carry the old names. On the
    board, L inner 9 is on VREF+ and L outer 15 is on PF9, as the pin map says.
  - **The fix.** The library, the schematic and its two drawings are generated again. `check_kicad_library.py`
    now compares the symbol's pin names with the pin map, hole by hole. It fails with 19 problems on the library
    of commit 9441284.
- **Copper under the USB-C receptacle [layout agent, 2026-12-11; analysis].** Issue 1 listed for the first-article
  inspection: "a VBUS track and four vias lie under J1's metal shell and rely on the mask's tenting". Measured on the
  board of commit 786f68e and read from Molex's customer drawing (`../datasheets/2012670005-customer-drawing_RS.pdf`,
  revision J1):
  - **What lies there on L1.** The VBUS track that joins the two contact pairs (0.4 mm wide, at y 30.8, x 9.3 to
    15.22) and three vias: VBUS at (15.22, 30.25), CC2 at (13.30, 30.10) and PA11 at (14.22, 30.00). The board of
    commit c7d5ff8 had a fourth via there, on GND.
  - **The body stands off the board.** The drawing gives 0.35 ± 0.12 mm from the plane of the solder tails to the
    underside of the body (sheet 1, front view). The side view agrees: 2.65 mm of leg below the body and 2.30 mm
    below the tails. So the gap over this copper is 0.23 mm at the least, and the soldermask lies under it. The
    drawing does not show if the underside at y 30.0 to 31.0 is the steel shell or the nylon housing.
  - **The two signal vias belong to this receptacle's pattern.** B5 (CC2) and B7 (PA11) have no way out on L1: the
    A row closes the side away from the body. So each has a via between the B row and the body.
  - ~~**The closest copper to a soldered shell leg** that is not ground is the VBUS run at x 8.7 on L1. It lies
    0.20 mm from the pad of the left rear leg, along the pad's 2.1 mm. The board minimum is 0.16 mm. Three signal
    vias at x 7.9 stand 0.30 mm from the run's other side, so the run has no room to move alone. On L4 the VBUS
    run lies 0.74 mm from the right rear leg.~~
  - ~~**Not changed.** More room at the leg needs the three vias and the run moved about 0.3 mm, and then a new
    autorouter run. It is a change for the next layout session and not one to make alone.~~ Changed on 2026-12-12:
    the next entry.
- **Shell legs of the USB-C receptacle [layout agent, 2026-12-12].** The owner chose this item from a list of
  possible improvements [user, 2026-12-11: "let's start with #2"]. The four shell legs are through-hole joints on
  GND, open in both masks. On the board of commit 786f68e the VBUS run to the input capacitor passed 0.20 mm from
  the pad of the left rear leg, along the pad's 2.1 mm. The clearance rule allows that (0.16 mm). Only the
  soldermask kept the joint's solder off the run.
  - **What moved.** The VBUS run moved from x 8.7 to x 8.4. The column of three signal vias left of it
    (USB_FAULT, USB_CURRENT_MONITOR, USB_LOW_CURRENT_MODE) moved from x 7.9 to x 7.6. On L4, the side the legs are
    soldered on, the lane of USB_LOW_CURRENT_MODE moved from x 7.3 to x 7.0 and the lane of USB_CURRENT_MONITOR
    from x 8.6 to x 8.4. `route_critical.py` holds the run and the column as VBUS_DOWN_X and PROTECTION_COLUMN_X.
  - **As built.** The run lies 0.50 mm from the leg's pad, and 0.30 mm from the vias as before. On L1 and L4 the
    closest copper of another net than GND to a leg is the VBUS track over the contacts, 0.49 mm from the left
    front leg, where it was. On L4 the closest is USB_CURRENT_MONITOR's lane, at 0.61 mm (was 0.41 mm).
  - **The limit is 0.4 mm, and it is provisional** (`check_board.py`, SHELL_LEG_SPACING, a new check at the
    critical and finished stages). It is the sum of three parts, rounded up, and no part is a firm figure. The fab
    may open the mask up to 0.076 mm wider than the pad on each side [the layout agent's reading of the PCBWay
    capabilities page, read 2026-12-12: Advanced PCB table item 23, green solder mask opening, "the maximum is
    3mil". The page does not say that this figure is the growth over the pad]. A bare lead termination at 16 to
    30 V asks 0.25 mm (IPC-2221 table 6-1, column A6) [recalled, not read for this change]. About 0.07 mm is for
    the mask's registration [estimate: PCBWay's page gives no figure]. The board keeps 0.49 mm, so a limit up to
    that figure passes. The check fails on the board of commit 786f68e. It does not judge the inner layers:
    USB_FAULT's L3 track lies 0.18 mm from two legs' barrels, inside the board.
  - **The board was laid again through every stage**, from `create_board.py` to `finish_board.py`. Y2's pads moved
    in the same run ("Crystal change" above). The other copper of the critical stage is the same, item for item.
  - **The regulator's enable net is now laid as data.** On the first new run Freerouting laid REGULATOR_ENABLE
    along another path: 41.8 mm on L1 with no via, where it had 29.9 mm with two vias. For 1.2 mm that path lay
    0.35 mm from L2's switch-node pad. The enable pin reads the 300 kΩ / 100 kΩ divider and stops the regulator
    at 0.82 to 0.88 V. On USB power at 4.4 V it stands at 1.1 V. So the net is one to keep away from the switch
    node [analysis: no coupled voltage was calculated]. `escape-routes.csv` now holds the route of the board of
    commit 786f68e, six rows, and `check_board.py` has a second new check: REGULATOR_ENABLE keeps 1.0 mm from the
    switch node's copper on its layer (ENABLE_SPACING). The closest place is at U2's own pins, 1.23 mm. The check
    fails on the board of the first run.
  - **What Freerouting changed on the last run.** It laid the last part of ORED_SUPPLY (21.6 mm, was 21.2 mm)
    and some GND pad links (59.1 mm in all, was 65.2 mm) along other paths, and it moved one of VIN's two vias by
    0.1 mm. Each of those nets keeps its number of vias. The board has 283 vias, as before. The in-line rail link
    is the same: VIN 39 mΩ and RAIL_GND 36 mΩ at 20 °C.
  - **Checks.** `check_board.py --stage finished` passes, with the two new checks. Its figures for the 3V3 bus,
    the rail link, the SMPS loops and the USB pair are the same as on the board of commit 786f68e. For the ORed
    node it prints 342 mm² with 13 vias (343 mm² on that board). KiCad's rules check has 0 violations.
    `check_outputs.py` passes, and so do the 12 test files of `mcu-kicad` (352 tests).
- **USB D− beside RAIL_GND [layout agent, 2026-12-12; measured, not changed].** Issue 1 lists a bench test with
  the figure "RAIL_GND runs 0.375 mm from PA11 for 17.6 mm". That figure is from before the in-line rails were
  widened. On L4, PA11 at x 4.2 now lies 0.185 mm from RAIL_GND for 7.05 mm (y −5.05 to 2.0, where RAIL_GND is
  0.7 mm wide) and 0.225 mm for 10.5 mm (y 2.24 to 12.75, where it is 1.1 mm wide). The rule asks 0.16 mm.
  - **No room to widen the gap.** Left of RAIL_GND lies VIN, 0.2 mm away. Right of the pair stand the escape vias
    of PD7, PG9 and PG10 and a GND via, from 0.22 mm. More gap means a narrower RAIL_GND, and the owner chose the
    wide one [user, 2026-12-10: "widen"].
  - **What it can cost.** The port is full speed (12 Mbit/s). RAIL_GND is a ground return, tens of millivolts from
    the ground plane at 1 A [analysis: 36 mΩ]. The bench test stays on the list: USB errors under rail load steps.

## Notes for the order

Also on the board's User.Comments layer (written by finish_board.py from this section).

- Board: 4 layers, 1.6 mm thick, 55.88 x 71.12 mm, PCBWay standard process. No impedance control.
- Copper: 1 oz finished on all four layers, the two inner layers included.
- Surface finish: ENIG.
- Vias: covered by soldermask on both sides. On the bottom the only soldermask openings are the plated module holes and
  the four USB-C shell legs.
- Thermal vias under U5 (TPS25940A-Q1): TI's pattern, 0.2 mm drill and 0.5 mm pad, which PCBWay's standard process drills
  without extra charge. They are open on the top inside the exposed pad's opening and covered by soldermask on the bottom.
- Do not fit or solder anything in the hole rows or the rail holes. The builder fits the pins to suit the breadboard.
- USB-C receptacle J1: solder its four shell legs as through-hole legs and trim them flush with the bottom. If the trim
  cannot be done, leave the legs untrimmed and say so; the owner trims them.
- J1 overhangs the +y edge (the USB-C end): keep that edge free of rails and break-off tabs.
- Panel: assemble in a panel PCBWay designs, with break-away rails on the two long edges (the outer hole pads are 0.42 mm
  from those edges). The board has three fiducials on the top.
- Parts on the top only. The bottom has no parts and no paste.
- Inductor L2 (Coilcraft XAL5030): turn the bar on top of the part to the wide silkscreen line, the side toward U2.
  It marks the start lead, which goes on pad 1.
- Keep every inner-layer pad on the plated holes and vias. Do not remove unused pads: the 3V3 passage figures above assume
  them.


## First order: bare boards and a stencil [user, 2026-12-19]

The owner said: "I'm only going to order pcbs and a stencil, I'll be ordering the components separately and baking
them on myself". So the first build is not a PCBWay assembly. From "Notes for the order" above, the board lines
apply (layers, thickness, size, copper, ENIG, tented vias, the 0.2 mm thermal vias, the inner-layer pads). The panel,
the assembler's lines and the L2 line become instructions for the owner's own assembly. A later assembled order
uses that section as written. [analysis, 2026-12-19]:
- The stencil is the top paste layer, `mcu-stm32h725-F_Paste.gtp` in `Gerber.zip`. Top only: the bottom has no
  paste. No plated hole has a paste opening (module holes, J1's four shell legs, U5's thermal vias), so no solder
  gets into the breadboard holes. Openings are the pads 1:1 (paste margin 0); U5's exposed pad has its own split
  paste windows.
- Thickness 0.10 mm. The narrowest openings are U5's 0.2 x 0.6 mm pads: area ratio 0.75 at 0.10 mm and 0.63 at
  0.12 mm, against IPC-7525's 0.66.
- Assembly by hand: L2's bar to the wide silkscreen line; J1's shell legs soldered by hand after reflow and trimmed
  flush with the bottom; nothing in the hole rows or rail holes.
