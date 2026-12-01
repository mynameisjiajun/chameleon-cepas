#!/bin/bash
# CEPAS Card Emulator — one-click
# Usage: ./emulate.sh [PUPI]
# Default: your school card DC5984D9

PUPI="${1:-DC5984D9}"
cd "$(dirname "$0")/tools"
python3 -c "
import sys
sys.path.insert(0, '/tmp/ChameleonUltra/software/script')
from chameleon_com import ChameleonCom
from chameleon_cmd import ChameleonCMD
import glob

ports = glob.glob('/dev/cu.usbmodem*')
if not ports:
    print('❌ No Chameleon Ultra found')
    sys.exit(1)

com = ChameleonCom()
com.open(ports[0])
cmd = ChameleonCMD(com)

atqb = bytes.fromhex('50${PUPI}1C000011778185')
print(f'Loading PUPI: ${PUPI}')

resp = com.send_cmd_sync(2316, atqb, timeout=5)
if resp.status == 0x68:
    cmd.set_device_reader_mode(False)
    print(f'✅ Emulation active! Saved to slot.')
    print(f'   PUPI: ${PUPI}')
    print(f'   Hold Chameleon near reader.')
else:
    print(f'❌ Failed: 0x{resp.status:04X}')

com.close()
"
