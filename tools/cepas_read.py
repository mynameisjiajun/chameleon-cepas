#!/usr/bin/env python3
"""
CEPAS Reader — sends DATA_CMD_HF14B_CEPAS (2315) to ChameleonUnleashed
and parses the response (ATQB + purse + history).
"""
import sys, os, struct, time

# Locate the ChameleonUltra Python CLI (vendored in tools/_chameleon; no /tmp).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chameleon_path import add_cli_to_path
add_cli_to_path()
from chameleon_com import ChameleonCom, Response
from chameleon_enum import Command, Status

DATA_CMD_HF14B_CEPAS = 2315
CEPAS_EPOCH = 788918400  # 1995-01-01 00:00 SGT as UTC

def read_s24(data, offset):
    v = (data[offset] << 16) | (data[offset+1] << 8) | data[offset+2]
    if v & 0x800000:
        v -= 0x1000000
    return v

def format_can(can):
    return ' '.join(f'{can[i]:02X}{can[i+1]:02X}' for i in range(0, 8, 2))

TXN_TYPES = {
    48: 'MRT', 49: 'Bus', 117: 'Top-up', 3: 'Top-up',
    118: 'Bus refund', 0xF0: 'Card created', 5: 'Card created',
    4: 'Service', 1: 'Retail',
}

def main():
    # Find the Chameleon Ultra serial port
    import glob
    ports = glob.glob('/dev/cu.usbmodem*')
    if not ports:
        print("No Chameleon Ultra found!")
        return
    port = ports[0]
    print(f"Connecting to {port}...")

    com = ChameleonCom()
    com.open(port)

    # Reader commands require reader mode; the device may be left in tag/emulation
    # mode after emulating, which makes the CEPAS command fail with
    # DEVICE_MODE_ERROR (0x66) before it ever reaches the card.
    from chameleon_cmd import ChameleonCMD
    ChameleonCMD(com).set_device_reader_mode(True)

    # Send the CEPAS read command
    print("Hold your EZ-Link/NETS card to the antenna...")
    print("Sending CEPAS read command...")

    try:
        resp = com.send_cmd_sync(DATA_CMD_HF14B_CEPAS, timeout=10)
    except Exception as e:
        print(f"Error: {e}")
        com.close()
        return

    if resp.status != Status.HF_TAG_OK:
        print(f"Command failed with status: {resp.status} (0x{resp.status:04X})")
        if resp.status == Status.HF_TAG_NO:
            print("No card detected — make sure card is on the antenna!")
        com.close()
        return

    data = resp.data
    print(f"\nReceived {len(data)} bytes")

    if len(data) < 16:
        print("Response too short")
        com.close()
        return

    # Parse ATQB (14 bytes)
    atqb = data[0:14]
    pupi = atqb[1:5]
    print(f"\n{'='*50}")
    print(f"ATQB: {atqb.hex().upper()}")
    print(f"PUPI: {pupi.hex().upper()}")

    pos = 14

    # Parse purse
    purse_len = data[pos]
    pos += 1
    print(f"\nPurse data: {purse_len} bytes")

    if purse_len == 0 and pos < len(data):
        # Check for debug markers
        remaining = data[pos:]
        if len(remaining) >= 3:
            marker = remaining[0]
            status_hi = remaining[1] if len(remaining) > 1 else 0
            status_lo = remaining[2] if len(remaining) > 2 else 0
            fw_status = (status_hi << 8) | status_lo
            markers = {0xA0: 'ATTRIB', 0xB0: 'SELECT', 0xC0: 'READ PURSE'}
            stage = markers.get(marker, f'Unknown (0x{marker:02X})')
            print(f"\n  DEBUG: Failed at {stage}, firmware status=0x{fw_status:04X}")
            print(f"  Raw debug bytes: {remaining.hex().upper()}")

    if purse_len >= 46:
        purse = data[pos:pos+purse_len]
        pos += purse_len
        version = purse[0]
        status_byte = purse[1]
        balance = read_s24(purse, 2)
        autoload = read_s24(purse, 5)
        can = purse[8:16]
        csn = purse[16:24]
        expiry_days = (purse[24] << 8) | purse[25]
        creation_days = (purse[26] << 8) | purse[27]
        log_count = purse[40] if purse_len > 40 else 0

        # Determine issuer
        d0 = can[0]
        d1 = can[1] >> 4
        if (d0 == 0x10 or d0 == 0x80) and d1 == 0:
            issuer = "EZ-Link"
        elif d0 == 0x11 and d1 == 1:
            issuer = "NETS FlashPay"
        else:
            issuer = "CEPAS card"

        # Format balance
        mag = abs(balance)
        sign = '-' if balance < 0 else ''
        bal_str = f"{sign}${mag // 100}.{mag % 100:02d}"

        # Expiry date
        exp_ts = CEPAS_EPOCH + expiry_days * 86400
        exp_time = time.gmtime(exp_ts)
        months = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
        exp_str = f"{months[exp_time.tm_mon-1]} {exp_time.tm_year}"

        print(f"\n{'='*50}")
        print(f"  Card:     {issuer}")
        print(f"  Balance:  {bal_str}")
        print(f"  CAN:      {format_can(can)}")
        print(f"  Expiry:   {exp_str}")
        print(f"  Version:  {version}")
        print(f"  Autoload: ${autoload // 100}.{abs(autoload) % 100:02d}")
        print(f"  Log count: {log_count}")
        print(f"{'='*50}")
    else:
        pos += purse_len
        print("  Purse read failed or too short")

    # Parse history
    if pos < len(data):
        hist_count = data[pos]
        pos += 1
        print(f"\nTransaction History ({hist_count} records):")
        print(f"{'─'*50}")

        for i in range(hist_count):
            if pos + 16 > len(data):
                break
            rec = data[pos:pos+16]
            pos += 16

            txn_type = rec[0]
            amount = read_s24(rec, 1)
            txn_time = (rec[4] << 24) | (rec[5] << 16) | (rec[6] << 8) | rec[7]
            user_data = bytes(c if 0x20 <= c < 0x7F else 0x20 for c in rec[8:16]).decode().strip()

            # Format
            type_name = TXN_TYPES.get(txn_type, f'Type {txn_type:02X}')
            mag = abs(amount)
            sign = '-' if amount < 0 else '+'
            amt_str = f"{sign}${mag // 100}.{mag % 100:02d}"

            wc = CEPAS_EPOCH + txn_time
            dt = time.gmtime(wc)
            date_str = f"{dt.tm_mday} {months[dt.tm_mon-1]} {dt.tm_hour:02d}:{dt.tm_min:02d}"

            print(f"  {type_name:<12} {amt_str:>8}  {user_data:<10} {date_str}")

        print(f"{'─'*50}")

    com.close()
    print("\nDone!")

if __name__ == '__main__':
    main()
