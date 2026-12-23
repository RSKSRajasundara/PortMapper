import streamlit as st
import database as db
st.set_page_config(page_title="PortMapper", layout="wide")
db.initialize()
ports = db.list_ports()
if "selected" not in st.session_state:
    st.session_state.selected = 1
if "revision" not in st.session_state:
    st.session_state.revision = 0
def select_port(n):
    st.session_state.selected = n
    st.session_state.revision += 1
def change(action, *args):
    try:
        action(*args)
    except ValueError as exc:
        st.error(str(exc))
    else:
        st.session_state.revision += 1
        st.session_state.message = "Port record updated."
        st.rerun()
st.title("PortMapper")
st.caption("SW-01 | 24-port laboratory switch | Manual inventory")
if "message" in st.session_state:
    st.success(st.session_state.pop("message"))
connected = sum(p["status"] == "Connected" for p in ports)
available = sum(p["status"] == "Available" for p in ports)
disabled = sum(p["status"] == "Disabled" for p in ports)
a, b, c, d = st.columns(4)
a.metric("Connected", connected)
b.metric("Available", available)
c.metric("Disabled", disabled)
d.metric("Port utilization", f"{connected / len(ports):.1%}")
left, right = st.columns([3, 2])
with left:
    st.subheader("Switch port map")
    st.caption("Green: connected | Gray: available | Red: disabled")
    symbols = {"Connected": "\U0001F7E2",
               "Available": "\u26AA", "Disabled": "\U0001F534"}
    for start in range(0, 24, 8):
        columns = st.columns(8)
        for box, p in zip(columns, ports[start:start+8]):
            n = p["port"]
            box.button(
                f'{n:02} {symbols[p["status"]]}',
                key=f"port_{n}", help=p["status"],
                type="primary" if n == st.session_state.selected
                else "secondary",
                on_click=select_port, args=(n,),
                use_container_width=True
            )
    st.progress(connected / len(ports),
                text="Fraction of physical ports assigned")
    with right:
        n = st.session_state.selected
    p = next(row for row in ports if row["port"] == n)
    st.subheader(f"Port {n:02} | {p['status']}")
    if p["status"] != "Disabled":
        rev = st.session_state.revision
        with st.form(f"assign_{n}_{rev}"):
            device = st.text_input("Device name", p["device"])
            ip = st.text_input("IPv4 address", p["ip"] or "")
            mac = st.text_input("MAC address (optional)", p["mac"] or "")
            vlan = st.number_input("Access VLAN", min_value=1,
                                   max_value=4094, value=p["vlan"] or 10,
                                   step=1)
            save = st.form_submit_button("Assign / Update", type="primary")
        if save:
            change(db.assign, n, device, ip, mac, vlan)
    else:
        st.info("Enable this port before assigning a device.")
    if p["status"] == "Connected":
        if st.button("Release device", key="release"):
            change(db.release, n)
    else:
        label = "Enable port" if p["status"] == "Disabled" else "Disable port"
        if st.button(label, key="toggle"):
            change(db.toggle, n)
st.divider()
st.subheader("Port inventory")
query = st.text_input("Search port, device, IP, MAC or VLAN").strip().lower()
status = st.selectbox("Filter status",
                      ["All", "Connected", "Available", "Disabled"])
filtered = [p for p in ports
            if (status == "All" or p["status"] == status)
            and (not query or any(query in str(v).lower()
                                 for v in p.values() if v is not None))]
st.dataframe(filtered, hide_index=True, use_container_width=True)
st.caption("Local learning prototype. No live network access or switch changes.")