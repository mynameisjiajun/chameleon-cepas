# Handover Context for Claude Code

## Project
Chameleon Ultra CEPAS — NFC-B ISO 14443-4 reader & emulator for Singapore EZ-Link cards.
Built on ChameleonUnleashed v2.2.0 firmware.

**Repo:** https://github.com/mynameisjiajun/chameleon-cepas

## Hardware
- Chameleon Ultra V3.0 clone with **Ci522** NFC chip (Chinese RC522 clone)
- Ci522 is Type A only in hardware — NFC-B done via **software-defined radio** (IQ sampling)
- Connected at `/dev/cu.usbmodemEFFE0BC849593`
- Card: Singapore EZ-Link school card, PUPI: `DC5984D9`

## What Works ✅
1. **NFC-B detection** (REQB → ATQB) via SDR IQ decoding
2. **ISO 14443-4B ATTRIB** with correct Param2=0x08
3. **S(DESELECT) block exchange** — first ever ISO 14443-4 on Chameleon Ultra!
4. **CEPAS card emulation** (PUPI/ATQB response to readers)
5. **Slot persistence** (survives reboots, stored as ST25TB with CEPAS magic marker)
6. **Web UI integration** (scan, save, enable in Unleashed web app)
7. **GitHub Pages** hosted web app for phone BLE access

## What's Left / Abandoned ❌
**I-block APDU exchange — ROOT CAUSE FOUND (2026-12-02): the card is RF-silent to I-blocks.**
REQB, ATTRIB and S(DESELECT) all work (card enters ISO 14443-4, answers S-blocks), but the
card sends **no response** to any I-block — even a 1-byte PCB-only I-block. This was proven,
not guessed: a temporary firmware diagnostic dumped the raw IQ envelope captured right after
the I-block TX. A side-by-side chain test showed **ATTRIB+S(DESELECT) → clear modulation burst
+ decoded `C2 66 15`**, while **ATTRIB+I-block → flat noise, zero response**. So it is **NOT**
a decoder / frame-size / SOF bug (the earlier theory below was wrong). The card simply refuses
our I-blocks — most likely it expects higher-layer framing or cryptographic auth (CEPAS 3.0 /
Calypso) that we can't satisfy. **Purse/history reading is abandoned.**

### Old (DISPROVEN) theory — kept for the record
~~The IQ BPSK decoder can't find larger I-block responses; signal present but SOF/CRC fails.~~
Disproven: the IQ dump shows there is no response signal at all. Don't re-chase decoder tuning.

### If anyone revisits
- The blocker is at the card/protocol layer, not the radio or decoder. Next step would be to
  sniff a real EZ-Link ↔ terminal tap to learn the exact APDU/auth sequence the card expects.
- Diagnostic scaffolding (temporary DEBUG 2317 IQ-envelope dump, `hf_radio_last_samples()`,
  DESELECT-vs-SELECT comparison) was NOT committed — rebuild it from this note if needed.

## Key Bug Found & Fixed
**ATTRIB Param2 nibble swap:** We had `(FSDI << 4) | 0x00 = 0x80` but correct encoding is `0x00 | FSDI = 0x08`. Upper nibble = bit rate, lower nibble = frame size. The swap sent a RESERVED bit rate value, causing the card to silently reject ATTRIB. Fixed → S(DESELECT) immediately started working.

## Polish (2026-12-02)
- **Ci522 RX gain unlock:** `SOFTWARE_RF_GAIN` in `rc522_raw.c` was `0x48` (33 dB); bumped to `0x78`
  (48 dB, the chip max — the emulation path `STB_RF_GAIN` already uses `0x78`). More reader
  sensitivity/range, no close-range regression (100% flat-on-antenna). Revert to `0x48` if close reads get flaky.
- **`tools/cepas_read.py` reader-mode fix:** it never switched to reader mode, so after any
  emulation the device was in tag mode and the CEPAS read failed with `DEVICE_MODE_ERROR (0x66)`
  before touching the card. Now calls `set_device_reader_mode(True)` on connect.
- **DESELECT probe buffer:** the inline S(DESELECT) test in `nfcb_cepas_read` passed a 10-byte
  reply buffer where `hf_radio_exchange` requires ≥ `NFCV_READER_MAX_FRAME` (24) → always
  returned `PAR_ERR (0x60)`. Bumped to 24 (cosmetic; the read path is abandoned anyway).
- Firmware-only rebuilds: `build.sh` errors at the final `web_update.py --publish` step — ignore
  it, `objects/chameleon-unleashed-app.zip` is already built before that line.

## Known limitation: CEPAS scans over USB, not BLE
NFC-B/CEPAS reading needs a ~8 ms uninterrupted SDR IQ capture. `hf_radio.c` requests the radio
timeslot with priority `!g_is_ble_connected`: HIGH when Bluetooth is idle (USB), NORMAL when a BLE
link is up (so the NFC capture won't starve BLE). With BLE connected, its connection events preempt
the radio mid-capture and the decode fails — so CEPAS scans work over USB but not over Bluetooth.
Single-radio (nRF52) contention, by design, not a bug. Short Type-A reads survive BLE (they fit
between events); long SDR captures (CEPAS/NFC-B, NFC-V) don't. Workaround: scan over USB, then
emulate standalone (no app needed). Partial mitigations if BLE scanning is truly required: request a
long BLE connection interval during the scan and/or retry — better odds, never as good as USB.

## Known limitation: web app core module must ship with the fork
The web UI loads its Rust/WASM core (`nfc_wasm.wasm`) by content hash. This fork's build produces a
different hash than SecLabz publishes, so the default CDN fallback 404s ("Core module unavailable").
Fixed by vendoring `docs/core/<hash>/nfc_wasm.wasm` and adding `<meta name="chameleon-resources"
content="./">` so it loads from our own GitHub Pages. Re-vendor after any web rebuild that changes
the hash (see `.cache/web/cdn/core/` in the build tree). Hardnested tables (~8.5 MB) remain CDN-only.

## GitHub Repos Referenced
| Repo | What it has |
|---|---|
| [smolbun/flipper-cepas](https://github.com/smolbun/flipper-cepas) | CEPAS parser (C), station names, APDU sequences, purse parsing. Code copied to our project. |
| [ttwj/BeepBike](https://github.com/ttwj/BeepBike) | PN532 CEPAS reader (C/Arduino). Shows ISO14443B flow with PN532. |
| [metrodroid/metrodroid](https://github.com/metrodroid/metrodroid) | Most complete CEPAS implementation (Kotlin). CEPASProtocol.kt, CEPASPurse.kt. |
| [SecLabz/ChameleonUnleashed](https://github.com/SecLabz/ChameleonUnleashed) | Base firmware with NFC-B SDR, ST25TB emulation radio layer. |
| [SecLabz/nfc-libs-rs](https://github.com/SecLabz/nfc-libs-rs) | Rust WASM modules for web UI build (needed for firmware compilation). |
| [RfidResearchGroup/ChameleonUltra](https://github.com/RfidResearchGroup/ChameleonUltra) | Official firmware, Python CLI scripts. |
| [RfidResearchGroup/proxmark3](https://github.com/RfidResearchGroup/proxmark3) | Proxmark3 cmdhf14b.c shows working ATTRIB+I-block with Param2=0x08. Issue #2318. |
| [luu176/Metroflip](https://github.com/luu176/Metroflip) | Flipper Zero transit card reader (reference). |

## Specs & Datasheets (on disk)
| File | What it is |
|---|---|
| `~/Downloads/14443-4.pdf` | ISO/IEC 14443-4:2000 — Half-duplex block transmission protocol. I-block PCB format (Figure 15), block numbering rules, chaining, S(DESELECT). |
| `~/Downloads/ISO-IEC-14443-3-2018.pdf` | ISO/IEC 14443-3:2018 — Type B initialization, anticollision, ATTRIB. 15-page preview. |
| `~/Downloads/doc2056.pdf` | **KEY DOCUMENT** — "Understanding ISO 14443 Type B" application note. ATTRIB Param2 encoding (page 23): upper nibble=bit rate, lower nibble=FSDI. This found the nibble swap bug. |
| `~/Downloads/0fc8474ffd69268587bb9bbafcf2c721.pdf` | **Ci522 datasheet** — 50 pages. TxASKReg, Force100ASK, TxControlReg, CWGsCfgReg details. Confirms Type A only in hardware. |
| `~/Downloads/SS 518-2014_Amd1.pdf` | CEPAS 3.0 spec (Singapore Standard SS 518 Amendment 1). Tokenization layer on CEPAS 2.0. |

## Firmware Source Locations
All changes are in `/tmp/ChameleonUnleashed/` as a git diff from v2.2.0.
Patch file: `~/chameleon-cepas/firmware/patches/cepas-emulation.patch`

### Modified Files
| File | Changes |
|---|---|
| `firmware/application/src/data_cmd.h` | Added commands 2315 (CEPAS read), 2316 (set ATQB), 2317 (debug) |
| `firmware/application/src/app_cmd.c` | Registered commands, added st25tb/model.h include, ATQB save-to-slot handler |
| `firmware/application/src/rfid/reader/hf/nfcb_reader.c` | CEPAS read sequence, debug function, ATTRIB+I-block chain, APDU exchange with size retries |
| `firmware/application/src/rfid/reader/hf/nfcb_decode.c` | Opened size range from {3,6,10,14} to 3-70 |
| `firmware/application/src/rfid/reader/hf/nfcb_tx.h` | Max TX frame 16→24 bytes |
| `firmware/application/src/rfid/reader/hf/hf_radio.c` | NFC-B receive_window for sizes 3-80, `hf_radio_chain_exchange` (single-timeslot dual exchange) |
| `firmware/application/src/rfid/reader/hf/hf_radio.h` | Chain exchange declaration |
| `firmware/application/src/rfid/reader/hf/hf_reader.c` | Route CEPAS/debug commands |
| `firmware/application/src/rfid/st25tb/model.c` | REQB/ATTRIB/I-block handling for emulation |
| `firmware/application/src/rfid/st25tb/model.h` | Request max 8→16, Response max 10→16, ATQB functions |
| `firmware/application/src/rfid/st25tb/repair_data.h` | Relaxed static assert for increased sizes |
| `firmware/application/src/rfid/nfctag/hf/nfc_st25tb.c` | CEPAS magic image detection in loadcb/savecb |
| `firmware/application/src/rfid/nfctag/hf/nfc_st25tb_radio.c` | TX bits capacity 160→208 |
| `firmware/application/src/services/slot_image.c` | `st25tb_identity` accepts CEPAS magic (CE AB 14) |
| `software/web/src/documents/hf-image.mjs` | NFC-B cards shown as CEPAS with PUPI |
| `software/web/src/documents/slot-image.mjs` | CEPAS encode/decode for slot save/load |

## Build Instructions
```sh
# Web assets (needs Rust + nfc-libs-rs)
source "$HOME/.cargo/env.fish"
python3 resource/tools/build_web.py --shared-source /tmp/nfc-libs-rs --allow-local-changes

# Firmware (needs Docker with ARM GCC 12.2)
docker run --platform linux/amd64 --rm -v "$(pwd):/workdir" cu-build bash -c "cd firmware && bash build.sh"

# Flash
cd ~/Downloads/ChameleonUnleashed && ./chameleon flash /tmp/ChameleonUnleashed/firmware/objects/chameleon-unleashed-app.zip --yes

# Test (reader mode + debug command)
# Command 2315 = CEPAS read, 2316 = set ATQB for emulation, 2317 = debug
# Use raw serial protocol (SOF=0x11, LRC=sum-based checksum)
```

## CEPAS Protocol (for card reading)
```
REQB:        05 00 00 + CRC_B
ATQB:        50 [PUPI:4] [AppData:4] [Protocol:3] + CRC_B
ATTRIB:      1D [PUPI:4] 00 08 01 00 + CRC_B  ← Param2=0x08 NOT 0x80!
ATTRIB resp: 00 + CRC_B  (MBLI=0, CID=0)
I-block:     02 [APDU] + CRC_B  (PCB=0x02, block 0, no CID/NAD)
SELECT:      02 00 A4 00 00 02 40 00 + CRC_B
READ PURSE:  02 90 32 03 00 00 + CRC_B
S(DESELECT): C2 + CRC_B → response C2 + CRC_B
```

## Key Architecture: Single-Timeslot Chain Exchange
The card has FWT=4.8ms. Between separate `hf_radio_exchange` calls, the BLE SoftDevice timeslot gap + IQ decode time exceeds FWT. Solution: `hf_radio_chain_exchange` sends ATTRIB + I-block within ONE radio timeslot grant (~25ms), avoiding the gap.

Flow in `chain_window` callback:
1. TX ATTRIB + capture 1024 IQ samples (~1ms)
2. TX I-block immediately + capture 8192 IQ samples (~8ms)
3. After timeslot: decode I-block response from captured samples
