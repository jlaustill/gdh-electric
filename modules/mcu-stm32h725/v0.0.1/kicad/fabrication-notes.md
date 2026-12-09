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
Full speed tolerates more (footprint doc §8 "USB"). Both widths are above the fab's minimums. The L4 run under the MCU
references the L3 pour through the same prepreg, so it gets the same figures.

## Silkscreen (Task 6)

- PCBWay's legend minimums are 0.8 mm character height and 0.15 mm character width (stroke). Every silkscreen text on the
  board meets both: 1.0 mm text with a 0.15 mm stroke, and the module labels at 2 mm with a 0.3 mm stroke (the two-line RAIL / GND and "half pitch" / "in line" at 1.8 mm, 0.27 mm). The rules file's
  "silkscreen line width" row is that text stroke.
- Footprint outlines are 0.12 mm lines. That is the KiCad library convention, and it holds in the footprints copied
  unchanged from KiCad, which must stay byte-identical. PCBWay publishes no minimum for lines, as opposed to characters.
  The risk is a faint or broken outline, which is cosmetic. Task 10's order notes mention it.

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
  VBUS_CONNECTOR and VBUS_PROTECTED. On VIN and the switch node it is 0.60 mm.
  - The VBUS copper is 0.40 mm, wider than the 0.3 mm J1 contacts and the 0.2 mm U5 pins it joins. At the TPS25940A-Q1's
    2.29 A fault limit that is about 41 K, for as long as the part's auto-retry leaves it on (see "Fault currents" above).
  - The check counts 66 narrower 3V3 segments inside the MCU box apart, at 0.25 and 0.3 mm. Each joins one VDD pin to
    its capacitor or its via to the L3 pour. They carry the MCU's own current, about 0.27 A in all, not the
    regulator's output.
- **In-line rail link [final review, 2026-12-09].** `check_board.py`'s in-line rail check sums the link between the
  in-line and half-pitch rail holes: VIN 87 mΩ and RAIL_GND 84 mΩ at 20 °C, 123 and 119 mΩ at 125 °C (about 65 mm,
  mostly 0.4 mm on L4 under the MCU; vias not counted). At 0.97 A from the in-line end that is about 0.23 V and
  0.23 W across both legs hot, and the rail-GND pins there sit up to about 0.15 V from module ground. The check fails
  a leg above 0.10 Ω at 20 °C, the limit footprint doc §2 states [proposed: set just above the as-built figure; the
  owner agrees it or asks for a wider run]. The half-pitch end feeds the power path
  directly. Widening the run would take each leg to about 40 mΩ at 1.0 mm, at the cost of rerouting the critical,
  escape and remaining stages.
- **SMPS input loop [final review, 2026-12-09; owner decision open].** C22 and C23, the only input capacitors of the
  MCU's internal buck (blocks doc §4 B3: "10 µF + 10 µF at the pin"; B6: "shortest loop"), sit 5.6 mm from VDDSMPS
  pin 16, but their copper is 12.4 mm (C22) and 14.8 mm (C23) of 0.25-0.3 mm L1 track: in under the package and out
  through VDD pin 13's pad and C3's pad. The snubber C32 hangs on about 6.7 mm of 0.25 mm track from the switch node,
  and the loop parts span 12.9 x 8.3 mm. The inductor L1 stands in front of pins 15-17, about 0.4 mm off the pin
  toes, so the 1210 capacitors cannot come nearer than the first column as placed. Expected effect as built: more
  ripple and ringing on VDDSMPS/VDD and VLXSMPS, not a dead board. Three ways on, the owner's choice: (a) order as
  built and measure on the first boards: VLXSMPS ringing and VDD ripple on a scope with the core running, and the ADC
  noise floor; (b) one more 100 nF (the 0603 GCJ part already on the BOM) across pins 16 and 14, with L1 moved out
  about 1 mm: a BOM quantity change; (c) re-place L1, C22, C23 and C32 for a shorter loop with no BOM change. (c) was
  not attempted in the final review's single fix pass: it reruns the critical, escape and remaining stages on the
  board's most crowded corner, and nothing shows that 1210 capacitors fit nearer than the first column.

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
- Keep every inner-layer pad on the plated holes and vias. Do not remove unused pads: the 3V3 passage figures above assume
  them.
