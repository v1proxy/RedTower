# TV1: the Samsung TV, from Home Assistant across networks

Red Tower's living room TV, **TV1**, is a Samsung 65" Crystal UHD (UN65DU6900, a 2024 Tizen TV). Its remote was lost,
so Home Assistant is its remote: the Remote tab of the Red Tower dashboard sends every button to the TV over the
network, and its Power button turns the TV on and off.

The TV lives on the trusted network, with the phones, so casting and AirPlay keep working. Home Assistant lives on
the IoT network. This module is how Home Assistant reaches the TV there while opening as little as possible: one
pfSense rule for the TV's control ports, one for the wake packet that turns it on, a fixed address for both to point
at, and a fence that keeps the TV itself away from the router's admin pages and from every other network.

The steps fit any Samsung TV the Samsung Smart TV integration supports, and the pattern (two narrow rules in, a fence
around the device) fits any device that has to stay on a different network than Home Assistant.

## 1. What is here

```
house/tv/
  README.md                 this guide
  ha/
    tv1_wake_on_lan.yaml    the turn-on automation, for automations.yaml
```

The remote itself is the dashboard's `rt-remote-card` ([`../dashboard`](../dashboard/README.md)).

## 2. Which network the TV goes on

Both work, with different costs:

- **On Home Assistant's network (IoT).** The integration finds the TV and turns it on by itself. But the phones stay
  on the trusted network, and AirPlay, like casting a phone's own photos or screen, needs the TV to open connections
  back to the phone, which IoT is not allowed to do.
- **On the trusted network, with the phones.** Casting and AirPlay just work, and Home Assistant reaches the TV through
  the rules below. This guide is that setup.

Red Tower's TV went to IoT in October 2026 and was found back on the trusted Wi-Fi in December (a TV remembers every
network it has joined). It now stays on trusted.

## 3. What Home Assistant needs from the TV

| Port | What for |
|---|---|
| TCP 8001 | the TV's info page (`/api/v2/`) and the remote over plain WebSocket |
| TCP 8002 | the remote over secure WebSocket, with the pairing token (what this TV uses) |
| TCP 9197 | the UPnP renderer, for the volume level (optional, see 8) |
| UDP 9 | the wake packet |

On the TV, turn on **Settings > All Settings > Connection > Expert Settings > Power On with Mobile**, so it keeps its
Wi-Fi up in standby and wakes on the packet.

You also need the TV's **Wi-Fi MAC**. From a computer on the TV's network, open `http://<tv>:8001/api/v2/`: the TV
answers with `wifiMac`, `ip`, `networkType` and `PowerState`. Don't use the `deviceid` it announces for AirPlay: on
Red Tower's TV that is a different address.

## 4. A fixed address for the TV (pfSense)

The rules point at the TV's address, so the address can't move. **Services > DHCP Server >** the TV's network **> Add
Static Mapping**: the Wi-Fi MAC, an address, a hostname (TV1), and tick **Create a static ARP table entry**. The static
ARP entry lets pfSense hand the wake packet to a TV that is asleep and no longer answers ARP.

pfSense refuses an address inside a DHCP pool ("Address must be outside of any defined pools"). Either pick one
outside the pool, and the TV moves there at its next lease renewal (Home Assistant then has to follow it), or keep the
address the TV already has by splitting the pool around it. Red Tower kept 192.168.20.117: the trusted pool,
192.168.20.100 to .200, became .100 to .116 and, under **Additional Pools**, .118 to .200. Save both pools and the
mapping, then **Apply Changes** once. No lease changed.

## 5. Two rules for Home Assistant, and a fence for the TV (pfSense)

**Firewall > Aliases:**

| Alias | Type | Value |
|---|---|---|
| `HomeAssistant` | Host | Home Assistant's address (192.168.10.10 on Red Tower) |
| `SamsungTV` | Host | the TV's fixed address |
| `SamsungTV_Ports` | Port | `8001:8002` and `9197` |

**On Home Assistant's network** (IoT on Red Tower), above the rule that blocks it from the other networks:

| Action | Protocol | Source | Destination | Port |
|---|---|---|---|---|
| Pass | TCP | `HomeAssistant` | `SamsungTV` | `SamsungTV_Ports` |
| Pass | UDP | `HomeAssistant` | `SamsungTV` | 9 |

The TV's replies travel back on the state pfSense keeps for each connection, so nothing opens from the TV's side.

**On the TV's network** (trusted), at the top, in this order. This is the fence:

| Action | Protocol | Source | Destination | Port |
|---|---|---|---|---|
| Pass | TCP/UDP | `SamsungTV` | the interface's address | 53 (DNS) |
| Block | any | `SamsungTV` | This Firewall (self) | |
| Block | any | `SamsungTV` | `_private4_` | |

`_private4_` is pfSense's own alias for the private ranges (10/8, 172.16/12, 192.168/16). With the fence the TV keeps
the internet and DNS, and loses the router's admin pages and every other network. If your DHCP gives pfSense as the
time server, pass UDP 123 to it as well. Then **Apply Changes**.

What the fence can't do: devices on the TV's own network reach it, and it reaches them, without ever crossing pfSense.
Only the access point's client isolation could stop that, and it would stop casting too. Multicast is not touched, so
an mDNS reflector (Avahi, on Red Tower) still announces the TV to Home Assistant.

## 6. Home Assistant

1. **Samsung Smart TV:** **Settings > Devices & services > Add integration > Samsung Smart TV**, with the TV's
   address, and allow Home Assistant on the TV when it asks. If the TV is already set up on another address, open its
   entry's **⋮ > Reconfigure** and type the new one: the pairing is kept, and the TV doesn't ask again. On Red Tower
   the entities are `media_player.tv1_2` and `remote.tv1_2`, the defaults of `rt-remote-card`.
2. **Wake on LAN:** **Add integration > Wake on LAN**, with the TV's Wi-Fi MAC, the **TV's own address as the
   broadcast address**, and port 9. It gives a button that wakes the TV, and makes the
   `wake_on_lan.send_magic_packet` action available to automations.
3. **The automation:** add [`ha/tv1_wake_on_lan.yaml`](ha/tv1_wake_on_lan.yaml) to `automations.yaml` (or paste it in
   the automation editor with **Edit in YAML**), replace `TV_WIFI_MAC` and `TV_IP`, and reload automations.

Why the automation: the integration turns the TV on with a wake broadcast on Home Assistant's own network, and a
broadcast never reaches another network. Once an automation uses the integration's turn-on trigger
(`samsungtv.turn_on`), the integration runs that automation instead, and this one sends the packet straight to the
TV's address, through the router.

## 7. Check

- With the TV on, `media_player.tv1_2` reads on and the remote works.
- While the TV is on, run `media_player.turn_on` on it from **Developer tools > Actions**: the automation shows a new
  *Last triggered*, and the wake rule in pfSense (**Firewall > Rules**, the States column) counts a state. A wake
  packet does nothing to a TV that is already on.
- The fence: **Diagnostics > States**, filtered on the TV's address, still shows its internet connections, and the
  block rules' counters grow when it tries anything internal. On Red Tower the fence stopped its first try within
  minutes.
- Then the real test: with the TV off, press Power on the Remote tab.

## 8. Known limits

- **Volume level.** The integration reads it through the TV's UPnP renderer, whose address it learns from SSDP
  announcements, and SSDP stays on its own network. Reconfigure changes the TV's address but not that one, so after a
  move the entry keeps the old renderer address (`ssdp_rendering_control_location`) and the volume level stays empty.
  Volume up, down and mute still work, as keys. Red Tower's entry still holds the TV's old IoT address; fixing it
  means editing the entry while Home Assistant is stopped.
- **Turn-on from standby** depends on Power On with Mobile and on the TV keeping its Wi-Fi up while asleep. On Red
  Tower the path is checked up to the TV (the automation runs, pfSense passes the packet), but the TV has not yet been
  woken from standby this way.
