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
import sys, glob, struct

sys.path.insert(0, '/tmp/ChameleonUltra/software/script')
from chameleon_com import ChameleonCom
from chameleon_cmd import ChameleonCMD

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
    print(f"\nTo emulate this card:")
    print(f"  python3 cepas_emulate.py emulate {pupi.hex().upper()}")
    
    cmd.set_device_reader_mode(False)
    com.close()

def emulate(pupi_hex=None, atqb_hex=None):
    """Load ATQB and start emulation"""
    if atqb_hex:
        atqb = bytes.fromhex(atqb_hex)
        if len(atqb) != 12:
            print(f"ATQB must be 12 bytes, got {len(atqb)}")
            sys.exit(1)
    elif pupi_hex:
        pupi = bytes.fromhex(pupi_hex)
        if len(pupi) != 4:
            print(f"PUPI must be 4 bytes, got {len(pupi)}")
            sys.exit(1)
        # Build ATQB: 0x50 + PUPI + default AppData + default Protocol
        atqb = bytes([0x50]) + pupi + bytes.fromhex('1C000011778185')
        # Pad to 12 bytes
        atqb = atqb[:12]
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
