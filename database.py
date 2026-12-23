import ipaddress
import re
import sqlite3
from contextlib import closing
from pathlib import Path

DB = Path(__file__).with_name("portmapper.db")


# Connect to the SQLite database
def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con


# Create the database and initialize 24 switch ports
def initialize():
    with closing(connect()) as con, con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS ports (
                port INTEGER PRIMARY KEY CHECK(port BETWEEN 1 AND 24),
                status TEXT NOT NULL CHECK(
                    status IN ('Connected', 'Available', 'Disabled')
                ),
                device TEXT NOT NULL DEFAULT '',
                ip TEXT UNIQUE,
                mac TEXT,
                vlan INTEGER CHECK(vlan BETWEEN 1 AND 4094)
            )
        """)

        for n in range(1, 25):

            status = (
                "Disabled" if n in (6, 12, 19)
                else "Connected" if n <= 15
                else "Available"
            )

            active = status == "Connected"

            con.execute("""
                INSERT OR IGNORE INTO ports
                    (port, status, device, ip, mac, vlan)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                n,
                status,
                f"LAB-PC-{n:02}" if active else "",
                f"192.0.2.{n+10}" if active else None,
                f"02:00:00:00:00:{n:02X}" if active else None,
                10 if active else None
            ))


# Retrieve all switch ports
def list_ports():
    with closing(connect()) as con:
        rows = con.execute(
            "SELECT * FROM ports ORDER BY port"
        )
        return [dict(row) for row in rows]


# Assign or update a device
def assign(port, device, ip, mac, vlan):

    device = device.strip()
    ip = ip.strip()
    mac = mac.strip().upper()

    # Validate device name
    if not device:
        raise ValueError("Enter a device name.")

    # Validate IPv4 address
    try:
        ip = str(ipaddress.IPv4Address(ip))
    except ipaddress.AddressValueError:
        raise ValueError(
            "Enter a valid IPv4 address."
        ) from None

    # Validate MAC address
    if mac and not re.fullmatch(
        r"([0-9A-F]{2}:){5}[0-9A-F]{2}", mac
    ):
        raise ValueError(
            "Use MAC format AA:BB:CC:DD:EE:FF."
        )

    # Validate VLAN
    if not isinstance(vlan, int) or not 1 <= vlan <= 4094:
        raise ValueError(
            "VLAN must be a whole number from 1 to 4094."
        )

    # Update the selected port
    try:
        with closing(connect()) as con, con:
            result = con.execute("""
                UPDATE ports
                SET status = 'Connected',
                    device = ?,
                    ip = ?,
                    mac = ?,
                    vlan = ?
                WHERE port = ?
                AND status != 'Disabled'
            """, (
                device,
                ip,
                mac or None,
                vlan,
                port
            ))

            if result.rowcount != 1:
                raise ValueError(
                    "Select an enabled, valid port."
                )

    except sqlite3.IntegrityError:
        raise ValueError(
            "IP address is already assigned."
        ) from None


# Release a connected device
def release(port):

    with closing(connect()) as con, con:

        result = con.execute("""
            UPDATE ports
            SET status = 'Available',
                device = '',
                ip = NULL,
                mac = NULL,
                vlan = NULL
            WHERE port = ?
            AND status = 'Connected'
        """, (port,))

        if result.rowcount != 1:
            raise ValueError(
                "Only connected ports can be released."
            )


# Enable or disable a port
def toggle(port):

    with closing(connect()) as con, con:

        result = con.execute("""
            UPDATE ports
            SET status = CASE status
                WHEN 'Disabled' THEN 'Available'
                ELSE 'Disabled'
            END
            WHERE port = ?
            AND status IN ('Available', 'Disabled')
        """, (port,))

        if result.rowcount != 1:
            raise ValueError(
                "Release a connected port before disabling it."
            )