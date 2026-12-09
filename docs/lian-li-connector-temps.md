# ⚡ Volt: 12V-2x6 connector temperature (Lian Li Edge Hub, experimental)

Variants of **Volt Sleek Meters Universal** that show the **temperature of the GPU's 12V-2x6 / 12VHPWR connector**,
read by the probe on a **Lian Li Edge Hub Advanced** (the hub L-Connect 3 uses for its connector temperature
protection). They sit next to the CPU and GPU sections, keep the 12V cable voltage, and add the hub's ambient
temperature and the L-Connect shutdown limit.

> **Experimental:** only in **Smoke** at **5120x1440** for now (built and tested on an RTX 5090). Files are in
> [`overlays/volt/sleek-meters-universal-connector/smoke/5120x1440`](../overlays/volt/sleek-meters-universal-connector/smoke/5120x1440).

## The variants

<p align="center"><img src="../previews/volt/sleek-meters-universal-connector.png" alt="The six connector variants of Volt Sleek Meters Universal, Smoke theme"></p>

| Variant | File | Connector section |
| --- | --- | --- |
| **12V-2x6 Ring** | `volt_sleek_meters_universal_12v_conn_ring_smoke.ovl` | Like CPU / GPU: a green ring that fills toward the shutdown limit, the title over the temperature, then Ambient / 12V / Shutdown with meters |
| **12V-2x6 Ring Power** | `volt_sleek_meters_universal_12v_conn_ring_power_smoke.ovl` | The ring shows GPU power against the connector's 600 W rating, with the wattage inside. The GPU's Power stat becomes VRAM Temp |
| **12V-2x6 Thermometer** | `volt_sleek_meters_universal_12v_conn_thermometer_smoke.ovl` | A thermometer instead of the ring: green below the warning limit, yellow up to halfway to shutdown, then red |
| **12V-2x6 Bar** | `volt_sleek_meters_universal_12v_conn_bar_smoke.ovl` | Like FPS: a big temperature with a headroom bar underneath |
| **12V-2x6** | `volt_sleek_meters_universal_12v_conn_smoke.ovl` | Just the title over the temperature, with the stats on the right |
| **CONN** | `volt_sleek_meters_universal_conn_smoke.ovl` | The original layout: a small CONN section after the 12V section, with the hub ambient underneath |

Each `.ovl` has its own atlas next to it (`volt_smu_*_smoke_atlas.png`, or `volt_sleek_meters_universal_conn_smoke_atlas.png`
for CONN). Copy both into RTSS's **Overlays** folder, as for every other overlay.

## Warning colours

The connector temperature turns from white to **amber** at the L-Connect **warning** limit (60 °C by default) and to
**red** halfway to the **shutdown** limit (70 °C by default). The ring, bar and Shutdown meter are full at the
shutdown limit. Change the limits in L-Connect 3 and the overlay follows them.

<p align="center"><img src="../previews/volt/sleek-meters-universal-connector-states.png" alt="Ring and Thermometer variants at 41, 63 and 67 degrees"></p>

Like the 12V monitor, this is **a visual hint, not a safety system**: L-Connect 3 and the hub do the actual
protection.

## Getting the reading into HWiNFO (the workaround)

HWiNFO can't read the Edge Hub, and RTSS reads these overlays' connector values from HWiNFO. A small helper,
[**Edge Hub HWiNFO Bridge**](../tools/edge-hub-hwinfo-bridge/README.md), reads the hub over USB with read-only
commands (it runs alongside L-Connect 3) and publishes the values to HWiNFO as a **custom sensor** named
**Lian Li Edge Hub**: `GPU 1 Connector`, `Hub Ambient`, `GPU 2 Connector`, `Connector Warning Limit` and
`Connector Shutdown Limit`. The overlays match those readings by name.

Short version (the [full setup guide](../tools/edge-hub-hwinfo-bridge/SETUP.md) has every step and a troubleshooting
table):

1. Build the bridge with `tools\edge-hub-hwinfo-bridge\build.cmd` (uses the C# compiler in Windows, no SDK), and check it
   with `bin\EdgeHubBridge.exe --once --no-registry`.
2. Run `install-startup.ps1` so it starts at logon.
3. **Restart HWiNFO once** (it only finds new custom sensors at startup) and make sure **Shared Memory Support** is on,
   as for every Volt overlay ([step 2](overlay-setup.md#hwinfo-setup-shared-memory)).
4. Copy a connector overlay and its atlas into **Overlays** and load it.

## Rebuilding

- [`tools/connector-overlays/build-connector-overlays.ps1`](../tools/connector-overlays/build-connector-overlays.ps1)
  generates the five 12V-2x6 variants and their atlases from an installed Volt Sleek Meters Universal Smoke overlay.
- [`tools/connector-overlays/render-previews.py`](../tools/connector-overlays/render-previews.py) draws the preview
  images above from the `.ovl` files and atlases with sample values (`pip install pillow`, needs the Inter font).
  It approximates RTSS rather than capturing it.
