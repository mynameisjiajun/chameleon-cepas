# Chameleon Ultra CEPAS — NFC-B Card Reader & Emulator

Custom firmware for the Chameleon Ultra (V3.0 clone with Ci522) that adds **ISO 14443-B CEPAS support** for Singapore EZ-Link and NETS FlashPay cards.

Built on top of [ChameleonUnleashed](https://github.com/SecLabz/ChameleonUnleashed) v2.2.0.

## What it does

| Feature | Status |
|---|---|
| NFC-B card detection (REQB → ATQB) | ✅ Working |
| ISO 14443-4B ATTRIB (session establishment) | ✅ Working |
| CEPAS PUPI/ATQB emulation | ✅ Working |
| ISO 14443-4 S-block (DESELECT) exchange | ✅ Working |
| ISO 14443-4 I-block APDU exchange | ❌ Blocked at the card (see below) |
| Full CEPAS purse/history reading | ❌ Blocked — needs the I-block |

## Hardware Requirements

- **Chameleon Ultra V3.0 clone** — must have a Ci522/FM17522 NFC chip (Chinese clone that supports ISO 14443-B). Genuine NXP MFRC522 does **not** support Type B.
- The firmware uses the ChameleonUnleashed SDR (software-defined radio) approach to handle NFC-B via IQ sampling.

## Quick Start

### 1. Flash the firmware

```sh
# Using the ChameleonUnleashed CLI (download from their releases first)
./chameleon flash firmware/chameleon-unleashed-app.zip --yes
```

### 2. Scan your card

```sh
# Put your EZ-Link card on the antenna
./chameleon hf search
# Output: ISO14443-B · PUPI DC5984D9 · Application-specific
```

### 3. Emulate your card

```sh
cd tools
python3 cepas_emulate.py emulate DC5984D9
# EMULATION ACTIVE — hold Chameleon near a reader
```

## How It Works

### NFC-B via Software-Defined Radio

The Chameleon Ultra's RC522-compatible chip doesn't natively support ISO 14443-B. ChameleonUnleashed bypasses this by:

1. **TX**: Setting `TxModeReg` to Type B mode (10% ASK modulation) — works on Ci522/FM17522 Chinese clones
2. **RX**: Capturing raw IQ samples from the RC522's ADC at 1 MSample/s, then decoding the BPSK subcarrier response in software

### CEPAS Protocol (ISO 14443-4B)

The CEPAS standard (SS 518:2014) is Singapore's contactless e-purse application used by EZ-Link and NETS FlashPay. The communication flow:

```
Reader → Card:  REQB (05 00 00)
Card → Reader:  ATQB (50 [PUPI:4] [AppData:4] [Protocol:3])
Reader → Card:  ATTRIB (1D [PUPI:4] [Params:4])
Card → Reader:  ATTRIB Response (00)
Reader → Card:  I-Block: SELECT (00 A4 00 00 02 40 00)
Card → Reader:  I-Block: FCI + SW 9000
Reader → Card:  I-Block: READ PURSE (90 32 03 00 00)
Card → Reader:  I-Block: Purse data (balance, CAN, expiry, history)
```

### Emulation

The emulator reuses ChameleonUnleashed's ST25TB radio layer (which handles Type B modulation) and adds ISO 14443-3B protocol handling:

- Responds to **REQB** with the stored **ATQB** (containing your card's PUPI)
- Responds to **ATTRIB** with acknowledgment
- Responds to **I-blocks** with SW 9000 (success)

This is sufficient for access control systems that only check the card's PUPI/UID.

## Files

```
firmware/
  chameleon-unleashed-app.zip    — Pre-built DFU package, ready to flash
  patches/
    cepas-emulation.patch        — All firmware changes as a git patch
                                   Apply to ChameleonUnleashed v2.2.0

tools/
  cepas_emulate.py               — Scan cards and start emulation
  cepas_read.py                  — CEPAS card reader (balance/history)
```

## Building from Source

```sh
# Clone ChameleonUnleashed v2.2.0
git clone https://github.com/SecLabz/ChameleonUnleashed.git
cd ChameleonUnleashed
git checkout v2.2.0

# Apply CEPAS patch
git apply path/to/cepas-emulation.patch

# Install build dependencies
pip install platformio
rustup target add wasm32-unknown-unknown
git clone https://github.com/SecLabz/nfc-libs-rs.git ../nfc-libs-rs

# Build web assets
python3 resource/tools/build_web.py --prepare-deps
python3 resource/tools/build_web.py --shared-source ../nfc-libs-rs

# Build firmware (requires Docker for ARM GCC 12.2)
docker build -f firmware/Dockerfile -t cu-build firmware/
docker run --platform linux/amd64 --rm -v "$(pwd):/workdir" cu-build \
    bash -c "cd firmware && bash build.sh"

# Flash
./chameleon flash firmware/objects/chameleon-unleashed-app.zip --yes
```

## References

- [ChameleonUnleashed](https://github.com/SecLabz/ChameleonUnleashed) — base firmware with NFC-B SDR
- [flipper-cepas](https://github.com/smolbun/flipper-cepas) — CEPAS parsing and station names
- [BeepBike](https://github.com/ttwj/BeepBike) — PN532 CEPAS implementation
- [Metrodroid](https://github.com/metrodroid/metrodroid) — CEPAS protocol reference
- SS 518:2014 Amendment 1 — CEPAS 2.0/3.0 specification

## Offline clone button (CEPAS, no computer)

Long-press **Button A** to clone the card on the antenna straight into a slot, with no
computer:

1. It tries a **Type-A** UID clone first; if no Type-A card is there, it reads the
   **Type-B / CEPAS** card and saves it to the **first empty slot**, then switches to it
   so it emulates the new card immediately.
2. Feedback is unmistakable: **3× green flash = cloned**, **3× red flash = nothing read**.

**One rule:** do it on **USB or battery (standalone)** — **not while connected to a phone
over Bluetooth.** The CEPAS read is a ~8 ms software-defined-radio capture that can't run
while a BLE link holds the radio (same reason CEPAS *scanning* needs USB — see below). Off
Bluetooth, it works.

Button config is the stock one and can be changed from the web app's settings (the clone
uses the normal CLONE function, which now also handles Type B):
`Button A: short = next slot, long = CLONE` · `Button B: short = prev slot, long = battery`.

## Known Limitations

- **I-block APDU exchange (blocked at the card, not the decoder)**: REQB, ATTRIB and S(DESELECT) all work — the card enters ISO 14443-4 and answers S-blocks. But it stays **RF-silent** to I-blocks (even a 1-byte PCB-only I-block). Confirmed by dumping the raw IQ envelope after the I-block TX: it's flat noise, i.e. the card never transmits a response, so this is **not** a decoder/frame-size problem. The card simply refuses our I-blocks (likely needs higher-layer framing/keys we don't have). Purse/history reading is abandoned as a result.
- **Emulation scope**: Only emulates PUPI/ATQB level. Full CEPAS card emulation (with balance/purse data) requires working I-block exchange.
- **CEPAS scanning works over USB, not BLE**: NFC-B reading uses a ~8 ms uninterrupted software-defined-radio capture. Over USB (Bluetooth idle) the firmware takes the radio at HIGH priority and the capture is clean. Over BLE the firmware deliberately drops to NORMAL priority (`!g_is_ble_connected` in `hf_radio.c`) so it won't starve the Bluetooth link — so BLE connection events preempt the radio mid-capture and the decode fails. It's a single-radio (nRF52) contention limit, not a bug. Short Type-A (MIFARE) reads usually still work over BLE because they fit between BLE events; the long SDR captures (CEPAS/NFC-B, NFC-V) don't. **Workaround:** scan/capture over USB, then emulate (emulation runs standalone on battery, no app needed). Partial mitigations if BLE scanning is required: request a long BLE connection interval during the scan and/or retry several times — improves odds, never matches USB.
- **Hardware dependent**: Only works on Chameleon Ultra clones with Ci522/FM17522 chip. Genuine MFRC522 cannot do Type B.
- **Stack reduced**: Stack size reduced from 8192 to 7936 bytes to fit firmware in RAM.

## License

Firmware patches are GPL-3.0 (following ChameleonUnleashed). Python tools are MIT.
