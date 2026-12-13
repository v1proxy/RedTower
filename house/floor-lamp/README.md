# Arco: the floor lamp on a smart plug, local in Home Assistant

Red Tower's living room lamp is a Flos Arco, switched by a GHome Smart mini plug: model WP3, round, US, 10 A and
1200 W at most, Wi-Fi on 2.4 GHz only, and Tuya inside (the GHome, Smart Life and Tuya apps all run it). In Home
Assistant the lamp is called **Arco**. It runs on the local network through
[Tuya Local](https://github.com/make-all/tuya-local), it is a light rather than a switch, it answers to the voice
agent, and on the Digital Twin it has a tile and the lamp itself: the Arco's shade in the 3D model glows while it is
on.

The steps fit any Tuya Wi-Fi plug; only the names change. A plug is the simple case for Tuya Local: one switch, and
the Tuya cloud is used once, at setup, to fetch the plug's local key.

## 1. What is here

```
house/floor-lamp/
  README.md                 this guide
  ha/
    dashboard-cards.yaml    the Arco tile on the Digital Twin, and the 3D card's binding for the Arco's shade
```

## 2. Put the plug on Home Assistant's network

Tuya Local finds a device by the broadcasts it sends on its own network and then talks to it on TCP port 6668. On a
network split into VLANs, the simplest setup is the plug on the same one as Home Assistant: on Red Tower that is the
IoT Wi-Fi, RedTower-IoT.

1. Plug it in near the lamp and pair it in Smart Life (**+ > Add Device**, Bluetooth and location on), on the IoT
   Wi-Fi. It pairs on 2.4 GHz only.
2. It shows up on the network as `lwip0`, the name its Wi-Fi module gives itself.

## 3. Give it a fixed address

Tuya Local 2026.11.1 does not follow a device to a new address (its rediscovery sweep is switched off, issue #5713),
so a lease that moves leaves the lamp unavailable until its address is updated. Give the plug a DHCP reservation.

pfSense with Kea refuses a static mapping inside a DHCP pool, so there are two ways:

- **Keep the address it already has:** split the pool around it and map that address to the plug's MAC. Nothing
  restarts and nothing in Home Assistant changes. Red Tower's lamp kept 192.168.10.134: the IoT pool is now
  192.168.10.100 to .133 (**Services > DHCP Server > IOT**, Address Pool Range) plus an additional pool from .135 to
  .200, and a static mapping **Arco** for the plug's MAC at .134. The trusted network's pool is split the same way
  around the TV (`house/tv/README.md`).
- **Move it out of the pool,** next to the other reserved devices (Red Tower's cat feeder is at .15), then unplug the
  plug and plug it back in, and change the address in Tuya Local's options (**Configure** on its entry).

The plug's MAC is on **Status > DHCP Leases**, next to its address and the name `lwip0`.

## 4. Add it with Tuya Local

Tuya Local installs from the Marketplace by link (`house/cat-feeder/README.md`, section 4).

1. **Settings > Devices & services > Tuya Local.** Once the plug is on Home Assistant's network it is listed under
   **Discovered** by its address. **Add** it.
2. Pick **SmartLife cloud-assisted device setup**. If an earlier login is gone (after a restart, Tuya Local asks
   again), type the **User code** from Smart Life (**Me > ⚙ > Account and Security > User Code**) and scan the QR
   code Home Assistant shows with Smart Life, from another screen: a phone cannot scan its own screen.
3. Choose the plug, gateway **None**, and keep what the next form fills in: the address, the device id, the local key
   and the protocol.
4. Name the device (here Arco) and put it in its room (Living Room). The plug's switch comes in as
   `switch.living_room_arco`.

From here on the plug talks only to Home Assistant on the local network; the Smart Life app keeps working beside it.

## 5. Make it a light

Open the switch, **⚙ > Show as > Light > Update**, and confirm. Home Assistant hides the switch and adds
`light.living_room_arco` in its place (the Switch as X helper); anything already using the switch keeps working. As a
light it counts in light commands for its room ("turn off the living room lights") and shows on lights cards.

## 6. By voice

Expose the light to Assist (**Settings > Voice assistants > Expose**) and leave the hidden switch out. On Red Tower
the light came in exposed, carried over from the switch, which was left unexposed. Red Tower's voice agent needs no
new line for it: the name and the room are enough. "Hey Red, turn on Arco" switches it; asked "is Arco on", Red
answered "Yes, Arco is on in the Living Room."

## 7. On the dashboard

`ha/dashboard-cards.yaml` has both pieces:

- **The tile:** an Arco tile with the Digital Twin's second floor (`rt_floor: 1`), after Mars, in the dashboard's own
  `rt_metric` template (`house/dashboard/README.md`). It hides with the floor like the others.
- **The lamp in 3D:** a binding on the Digital Twin's 3D card for `light_living_arco`, the Arco's shade in the model
  (`house/floorplan/blender/furnish_living.py`). The shade turns warm, `#FFC477` (the colour of the house's lit
  windows), while the lamp is on, goes back to its own steel, `#7B8187`, while it is off, and grey while the plug is
  unavailable. Double-click it for the lamp's controls. The card gives the shade its own copy of the material, so
  the arc, which shares it, keeps its colour. With the roof and the third floor turned off, the glow sits over the
  sofa next to the bookcase.

The shade is coloured rather than lit. The card's `light` type adds a point light at the anchor, but its colour
comes from the light's colour attributes, so an on/off plug lights the room white, and with the card's own ambient
and directional lights at full strength a point light washes the room out. A coloured shade reads as "on" at any
zoom. `house/floorplan/README.md`, section 11.3, has the card's options.

## 8. Notes

- **2.4 GHz only:** pair it with the phone on a network that has 2.4 GHz.
- **Load:** 10 A and 1200 W at most. Right for a lamp, not for a heater.
- **Home Assistant's own Tuya integration** is not needed. On Red Tower it stays disabled.
