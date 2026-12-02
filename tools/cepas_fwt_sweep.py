#!/usr/bin/env python3
"""
CEPAS I-block FWT delay sweep — diagnostic.

WHY: the Ci522 reader gets REQB + ATTRIB + S(DESELECT) working, but the card went
"silent" to I-blocks. We decoded the card's own ATQB and found FWI=8 => the card's
Frame Waiting Time is ~77 ms, but our capture window after the I-block is only ~8 ms.
Hypothesis: the card DOES answer the I-block, just later than 8 ms, so we miss it.

WHAT THIS DOES: the DEBUG command (2317) now sweeps the capture delay (0..40 ms) after
the I-block TX and reports, per delay: the signal peak in that window + any decoded
bytes. The delay where the peak JUMPS UP = when the card actually answers.

HOW TO RUN: card flat on the antenna, device on USB (NOT Bluetooth), then:
    python3 tools/cepas_fwt_sweep.py

READ THE RESULT:
- If a peak jumps up at some delay (e.g. 10-20 ms) => CONFIRMED: the response is late.
  Fix = capture at/after that delay (see HANDOVER.md "FWT fix plan").
- If every peak stays at the noise floor => response is even later than 40 ms, or the
  card truly ignores our I-block (then compare our I-block bytes with Proxmark3).
Requires the FWT-sweep firmware (DEBUG 2317 = sweep). Clone button unaffected (delay 0).
"""
import sys, glob
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from chameleon_path import add_cli_to_path
add_cli_to_path()
from chameleon_com import ChameleonCom
from chameleon_cmd import ChameleonCMD

def main():
    ports = glob.glob('/dev/cu.usbmodem*')
    if not ports:
        print("No Chameleon on USB."); return
    com = ChameleonCom()
    try:
        com.open(ports[0]); cmd = ChameleonCMD(com)
        cmd.set_device_reader_mode(True)
        r = com.send_cmd_sync(2317, timeout=15)
        d = r.data or b''
        print(f"status=0x{r.status:04X} len={len(d)}")
        print("raw:", d.hex().upper())
        if len(d) < 3 or d[0] != 1:
            print("unexpected"); return
        st = (d[1] << 8) | d[2]
        if st != 0:
            print(f"REQB FAILED (0x{st:04X}) — card not on the antenna."); return
        print(f"REQB OK  PUPI={d[4:8].hex().upper()}")
        i = 17; base = None
        print("\n delay(ms)  peak  decoded")
        while i + 2 < len(d):
            dly, peak, got = d[i], d[i+1], d[i+2]; i += 3
            if base is None: base = peak
            flag = "   <== RESPONSE!" if (peak >= base + 6 and peak >= 8) else ""
            print(f"   {dly:3d}      {peak:3d}    {got:3d}{flag}")
        print("\nIf a RESPONSE appears, note the delay — that's when the card answers.")
    finally:
        try:
            cmd.set_device_reader_mode(False)
        except Exception:
            pass
        com.close()

if __name__ == '__main__':
    main()
