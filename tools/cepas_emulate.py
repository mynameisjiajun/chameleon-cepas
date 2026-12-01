#!/usr/bin/env python3
"""
CEPAS Card Emulator — loads an EZ-Link/NETS FlashPay card's ATQB into
the Chameleon Ultra for ISO14443-B emulation.

Usage:
    # Scan your card first to get the ATQB:
    python3 cepas_emulate.py scan

    # Load a known ATQB and start emulation:
    python3 cepas_emulate.py emulate DC5984D9

    # Or use the full ATQB hex:
    python3 cepas_emulate.py emulate --atqb 50DC5984D91C000011778185
"""
import sys, os, glob, struct

# Locate the ChameleonUltra Python CLI (vendored in tools/_chameleon; no /tmp).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chameleon_path import add_cli_to_path
add_cli_to_path()
from chameleon_com import ChameleonCom
from chameleon_cmd import ChameleonCMD

# Default AppData+ProtInfo tail (7 bytes) used only for the PUPI-only shortcut.
# These are EZ-Link-ish values; for a different card, scan it and emulate with
# the full --atqb instead (the trailing bytes vary per card).
DEFAULT_ATQB_TAIL = '1C000011778185'

DATA_CMD_HF14B_CEPAS = 2315
DATA_CMD_HF14B_EMU_SET_ATQB = 2316
STATUS_SUCCESS = 0x68

def connect():
    ports = glob.glob('/dev/cu.usbmodem*')
    if not ports:
        print("No Chameleon Ultra found!")
        sys.exit(1)
    com = ChameleonCom()
    com.open(ports[0])
    cmd = ChameleonCMD(com)
    return com, cmd

def scan():
    """Scan for an NFC-B card and display its ATQB"""
    com, cmd = connect()
    cmd.set_device_reader_mode(True)
    
    print("Hold your EZ-Link/NETS card to the antenna...")
    resp = com.send_cmd_sync(DATA_CMD_HF14B_CEPAS, timeout=10)
    
    if resp.status != 0 or len(resp.data) < 14:
        print(f"No card found (status 0x{resp.status:04X})")
        cmd.set_device_reader_mode(False)
        com.close()
        return
    
    atqb = resp.data[0:14]
    pupi = atqb[1:5]
    app_data = atqb[5:9]
    proto = atqb[9:12]
    
    print(f"\nCard detected!")
    print(f"  ATQB:        {atqb[:12].hex().upper()}")
    print(f"  PUPI:        {pupi.hex().upper()}")
    print(f"  Application: {app_data.hex().upper()}")
    print(f"  Protocol:    {proto.hex().upper()}")
    print(f"\nTo emulate this card (exact — uses this card's full ATQB):")
    print(f"  python3 cepas_emulate.py emulate --atqb {atqb[:12].hex().upper()}")
    print(f"Or the PUPI-only shortcut (EZ-Link defaults for AppData/ProtInfo):")
    print(f"  python3 cepas_emulate.py emulate {pupi.hex().upper()}")
    
    cmd.set_device_reader_mode(False)
    com.close()

def emulate(pupi_hex=None, atqb_hex=None):
    """Load ATQB and start emulation"""
    if atqb_hex:
        try:
            atqb = bytes.fromhex(atqb_hex)
        except ValueError:
            print(f"Invalid ATQB: {atqb_hex!r} is not valid hex")
            sys.exit(1)
        if len(atqb) != 12:
            print(f"ATQB must be 12 bytes (24 hex chars), got {len(atqb)}")
            sys.exit(1)
    elif pupi_hex:
        try:
            pupi = bytes.fromhex(pupi_hex)
        except ValueError:
            print(f"Invalid PUPI: {pupi_hex!r} is not valid hex")
            sys.exit(1)
        if len(pupi) != 4:
            print(f"PUPI must be 4 bytes (8 hex chars), got {len(pupi)}")
            sys.exit(1)
        # PUPI-only shortcut: real card's AppData/ProtInfo are unknown, so use the
        # defaults. Correct for EZ-Link-like cards; for anything else, scan the
        # card and pass the full --atqb (those 7 trailing bytes vary per card).
        atqb = (bytes([0x50]) + pupi + bytes.fromhex(DEFAULT_ATQB_TAIL))[:12]
        print(f"Note: PUPI-only mode uses default AppData/ProtInfo "
              f"({DEFAULT_ATQB_TAIL[:8]}/{DEFAULT_ATQB_TAIL[8:]}).")
        print(f"      For a non-EZ-Link card, scan it and use --atqb <full ATQB>.")
    else:
        print("Provide PUPI or --atqb")
        sys.exit(1)
    
    com, cmd = connect()
    
    print(f"Loading ATQB: {atqb.hex().upper()}")
    print(f"  PUPI: {atqb[1:5].hex().upper()}")
    
    resp = com.send_cmd_sync(DATA_CMD_HF14B_EMU_SET_ATQB, atqb, timeout=5)
    if resp.status != STATUS_SUCCESS:
        print(f"Failed to load ATQB (status 0x{resp.status:04X})")
        com.close()
        return
    
    # Switch to emulator mode
    cmd.set_device_reader_mode(False)
    
    print(f"\n{'='*50}")
    print(f"  EMULATION ACTIVE")
    print(f"  Card: CEPAS ISO14443-B")
    print(f"  PUPI: {atqb[1:5].hex().upper()}")
    print(f"{'='*50}")
    print(f"\nHold the Chameleon Ultra near a reader to emulate.")
    print(f"The device will respond to REQB with your card's ATQB.")
    
    com.close()

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python3 cepas_emulate.py scan")
        print("  python3 cepas_emulate.py emulate <PUPI_HEX>")
        print("  python3 cepas_emulate.py emulate --atqb <ATQB_HEX>")
        sys.exit(1)
    
    action = sys.argv[1]
    if action == 'scan':
        scan()
    elif action == 'emulate':
        if len(sys.argv) >= 4 and sys.argv[2] == '--atqb':
            emulate(atqb_hex=sys.argv[3])
        elif len(sys.argv) >= 3:
            emulate(pupi_hex=sys.argv[2])
        else:
            print("Provide PUPI hex or --atqb <hex>")
    else:
        print(f"Unknown action: {action}")
