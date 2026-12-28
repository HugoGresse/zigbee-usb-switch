# Enclosure (rev A board)

Two-part snap-fit case for the 46 × 30.5 mm Zigbee USB switch, modelled in
SolidCraft (`zbusb-enclosure.sc`, every key size is a named parameter).

![Assembled enclosure](render.png)

**Not test-printed yet.** The fit is checked in CAD only; if you print it, please open an issue with
the result.

| File | What |
|---|---|
| `zbusb-base.stl` | base, already in print orientation (floor on the bed) |
| `zbusb-lid.stl` | lid, already flipped for printing (top face on the bed) |
| `zbusb-enclosure.step` | both parts in assembled position, for CAD |
| `zbusb-enclosure.sc` | the parametric SolidCraft design |

## Size

| Part | Bounding box (print orientation) | Volume |
|---|---|---|
| Base | 50.1 × 34.6 × 9.7 mm | 5.12 cm³ |
| Lid | 50.1 × 34.6 × 10.2 mm | 4.85 cm³ |
| Assembled | 50.1 × 34.6 × 15.3 mm | 9.96 cm³ |

## Print

- PETG preferred (the button flexure and the snap beads flex better); PLA works.
- 0.4 mm nozzle, 0.2 mm layers, 3 perimeters, 20 % infill.
- **No supports.** Base upright; lid as exported (upside down). Every opening is
  either open at the top in that orientation or a small bridge (USB-C slots,
  snap grooves). The J4 pocket in the lid opens upward when printed.

## Assemble

1. A soldered 2.54 mm header on J4 (any pins of the 2×3, long side up, pins
   up to 8.5 mm above the PCB) fits under the closed lid; see "J4 headroom".
   Flashing still needs the lid off.
2. Drop the board into the base, components up, USB-C input to the left wall.
   It rests on a 1 mm ledge along the edges (no ledge under the antenna notch).
3. Press the lid on (button side over the button). Two half-round beads on the
   lid's long-side lips click into grooves in the base walls; six posts in the
   lid clamp the board edges onto the ledge with 0.1 mm squeeze (no rattle).
4. To open: pry at the seam on a long side with a fingernail or a thin blade.

The button is pressed through a flexure tab in the lid (0.6 mm U-slot, tab
thinned to 1.2 mm) with a 3 mm plunger stopping 0.3 mm above the switch.
The NET and ON LEDs each show through a 1.5 mm hole beside the tab.

## J4 headroom

The lid underside has a 6.58 × 9.12 mm pocket, 0.8 mm deep, over J4. That is the
2×3 header body (5.08 × 7.62 mm) plus 0.75 mm on each side. It leaves 0.8 mm
of lid top (`j4_skin`), so the top is not cut through. To make the pocket
1.8 mm deeper than the first design (`j4_extra`), the whole lid ceiling went up
by `j4_raise` = `j4_extra` − `top_t` + `j4_skin` = 1.0 mm. The case is 1 mm
taller than the first version.

| Height above PCB top | First version | Now |
|---|---|---|
| Lid ceiling (everywhere) | 7.5 mm | 8.5 mm |
| Pocket ceiling over J4 | 7.5 mm | 9.3 mm |

8.5 mm header pins clear the pocket ceiling by 0.8 mm. Their tails (3 mm under
the body, so 1.4 mm below the PCB) clear the base floor by 0.6 mm, so the base
is unchanged. The six clamp posts stay. The nearest one, PostTM, ends 0.5 mm
short of the pocket edge, and the posts simply got 1 mm longer.

## Design notes

- Openings: USB-C slots 9.54 × 3.82 mm (shell 8.94 × 3.22 + 0.3 mm each side),
  centred on the receptacles (J1 at y = 8.5, J2 at y = 22.8 mm from the board's
  bottom edge, axis 1.61 mm above the PCB top). Each has a 12.8 × 7 mm,
  1 mm deep outer recess so cable overmolds reach the receptacle (wall left at
  the port: 0.8 mm). USB-A window 13.76 mm wide, 6.28–12.6 mm above the
  floor's z = 0, i.e. 1.08–7.4 mm above the PCB top.
- Connector heights come from the LCSC/EasyEDA 3D models (USB-C C456012:
  3.22 mm; USB-A C18077687: shell 1.38–7.10 mm above the PCB; ZTU module 3 mm,
  its shield not over the antenna). The USB-A model's height is the least
  certain number: measure a real board and adjust `usba_z0` / `comp_h` if it
  differs.
- Antenna: plastic only; no lip, post or ledge within the notch span
  (x 7.1–28.9 mm along the top edge). The lid top is 1.6 mm PLA/PETG over it.
- The tooling holes are not used. Posts and ledges press only on free board
  edge areas (checked against the footprint boxes in `pcb/out/zbusb.kicad_pcb`).
- Fit parameters: `gap` 0.25 (board to base wall), `fit` 0.2 (lid lip to base
  wall), `snap` 0.25 (bead interference), `squeeze` 0.1 (post clamp),
  `port_clear` 0.3, `btn_gap` 0.3.

## Verified in SolidCraft

- Volumes after each stage matched the hand-computed values (first version
  9567.71 mm³; J4 pocket −48.01 mm³ as computed; now 9964.13 mm³).
- Interference check with a proxy board (PCB with notch, J1/J2/J3, their legs,
  SW1, ZTU + shield): the only overlap is the intended 0.1 mm post squeeze on
  the PCB (7.26 mm³, as computed); base and lid do not overlap. Re-run with a
  full 2×3 header proxy on J4 (body 2.5 mm, 0.64 mm pins from 1.4 mm below
  the PCB to 8.5 mm above it): the header touches neither base nor lid.
- `body_topology`: USB-C slot arcs centred at y 8.5 / 22.8, z 6.81 (PCB top
  5.2 + 1.61); plunger axis at (4.2, 20.9) = SW1; LED holes at
  (4.315, 24.9) / (4.315, 16.9) = LED1 / LED2.
- Rebuilds without errors with `wall` 2.2, `comp_h` 7.6, `under` 2.5, and with
  `j4_extra` 2.5, `top_t` 2.
