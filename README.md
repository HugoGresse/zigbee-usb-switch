# zigbee-usb-switch

Zigbee-controlled on/off switch for USB-powered devices: a small inline board
(USB-C in; USB-C and USB-A out) whose output power is switched remotely over
Zigbee, from Zigbee2MQTT or Home Assistant ZHA.

- Solid state: a current-limited load switch (AP22811A), no relay.
- 5 V only, 2 A total, power only (no data, no USB-PD pass-through).
- Zigbee router (always listening, extends the mesh), ~45 mW idle.
- Tuya ZTU module (Telink TLSR8258) running the open
  [tuya-zigbee-switch](https://github.com/romasku/tuya-zigbee-switch) firmware:
  on/off, power-on behaviour (restore last state), OTA, Z2M converter / ZHA quirk.
- Button (toggle, pairing) and two LEDs (network, output on).

| Path | What |
| --- | --- |
| [`pcb/`](pcb/README.md) | board rev A: circuit as code, simulation, layout, JLCPCB fab files, and what was and was not verified |

Firmware: no code lives here yet. The board is wired like the firmware's existing
`BOARD__ZIGBEE_ZTU_2` build, so its prebuilt router image is flashed as is; see
[pcb/README.md, Firmware plan](pcb/README.md#firmware-plan).
