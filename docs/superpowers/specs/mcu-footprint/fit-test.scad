// GDH mcu-stm32h725 — breadboard fit-test plate (not a PCB).
//
// Print it, push real headers through it, and plug it into two standard
// 830-point (MB-102 / BB830 pattern) breadboards that share one power rail
// down the middle (one rail strip, not two). It checks the geometry in
// ../2026-12-05-mcu-footprint-design.md before any copper is drawn.
//
// Coordinates: origin = module center = center of the shared power rail.
//   x runs ACROSS the breadboards (perpendicular to the rail),
//   y runs ALONG the rail.
// All hole positions sit on the 0.1" grid as measured from the rail center,
// which itself falls halfway between the rail's two hole rows.

pitch            = 2.54;          // 0.1"
pins_per_row     = 28;            // per row; four rows
outer_row_x      = 10.5 * pitch;  // 26.67 mm: first column past the channel (male pins down)
inner_row_x      =  9.5 * pitch;  // 24.13 mm: over the channel (female sockets up)
board_width      = 22   * pitch;  // 55.88 mm (2.2")
board_length     = pins_per_row * pitch;  // 71.12 mm; half a pitch past each end pin
board_thickness  = 1.6;           // same as the PCB, so header shoulders sit right

// Printed holes come out undersize. 0.64 mm square pins have a 0.91 mm
// diagonal, and a 1.2 mm hole often prints near 0.9 mm on FDM printers.
// Raise this if the pins will not go in; lower it if they fall out.
hole_diameter    = 1.4;

// Power-rail pins (male, down into the shared rail).
// The rail's two rows sit at x = ±0.05" (±1.27 mm).
rail_pins_per_net = 3;            // VIN row and GND row; must fit inside one 5-hole rail group
// Some boards (Fritzing's MB-102 model) line the rail holes up with the
// terminal columns; others (the owner's board) shift them half a pitch along
// the rail. One groove per net covers both positions, so one print tests
// either kind; the header's plastic spacer keeps the pins at pitch.
rail_slot_travel  = pitch / 2;
rail_pins_first_y = -board_length / 2 + 2 * pitch;  // near the end opposite the USB-C

// Top-side outlines, raised so the layout can be seen and felt.
outline_height   = 0.4;
outline_width    = 0.6;
mcu_size         = 22;            // LQFP144 lead tip to lead tip
usb_c_width      = 9.0;
usb_c_depth      = 7.4;
button_size      = 6.0;

$fn = 24;

function signal_y(index) = (index - (pins_per_row - 1) / 2) * pitch;

module hole_at(x, y) {
    translate([x, y, -1]) cylinder(d = hole_diameter, h = board_thickness + 2);
}

module rail_groove_at(x, first_y) {
    hull() {
        hole_at(x, first_y);
        hole_at(x, first_y + (rail_pins_per_net - 1) * pitch + rail_slot_travel);
    }
}

module outline_rectangle(width, height) {
    difference() {
        square([width, height], center = true);
        square([width - 2 * outline_width, height - 2 * outline_width], center = true);
    }
}

module plate() {
    difference() {
        translate([-board_width / 2, -board_length / 2, 0])
            cube([board_width, board_length, board_thickness]);

        for (index = [0 : pins_per_row - 1], side = [-1, 1]) {
            hole_at(side * outer_row_x, signal_y(index));
            hole_at(side * inner_row_x, signal_y(index));
        }

        for (side = [-1, 1])
            rail_groove_at(side * pitch / 2, rail_pins_first_y);
    }
}

module top_markings() {
    translate([0, 0, board_thickness]) linear_extrude(outline_height) {
        outline_rectangle(mcu_size, mcu_size);
        // Pin 1 dot for the MCU, top-left corner inside the outline.
        translate([-mcu_size / 2 + 2.5, mcu_size / 2 - 2.5]) circle(d = 1.5);

        // USB-C receptacle at the +y end, flush with the board edge.
        translate([0, board_length / 2 - usb_c_depth / 2])
            outline_rectangle(usb_c_width, usb_c_depth);

        // RESET and BOOT0 buttons beside the USB-C.
        for (side = [-1, 1])
            translate([side * 12, board_length / 2 - 6]) outline_rectangle(button_size, button_size);

        // VIN / GND labels next to the rail pins.
        translate([-6.5, rail_pins_first_y + pitch])
            text("VIN", size = 2, halign = "center", valign = "center");
        translate([6.5, rail_pins_first_y + pitch])
            text("GND", size = 2, halign = "center", valign = "center");

        translate([0, -16])
            text("GDH H725 fit test", size = 2.2, halign = "center", valign = "center");

        // Mark row 1 on both sides.
        for (side = [-1, 1])
            translate([side * (inner_row_x - 2.6), signal_y(0)]) circle(d = 1.2);
    }
}

plate();
top_markings();
