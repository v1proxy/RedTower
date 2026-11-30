# Mars: the cat feeder, local in Home Assistant

Red Tower's cat feeder is a Frienhund ACF180W-A: one hopper, two bowls, two cameras, Wi-Fi on 2.4 and 5 GHz, sold
for the Smart Life app. In Home Assistant it is called **Mars**, because Phobos and Deimos, the two cats, orbit it.
It runs on the local network through [Tuya Local](https://github.com/make-all/tuya-local), is fed with a tap on the
dashboard or by voice, and shows its last meal and its status on the Red Tower dashboard.

Home Assistant's own Tuya integration finds this feeder but gives it no controls: Tuya's cloud answers for its
category (`kscwwsq`, a feeder with a camera) with an empty list of functions, so the device comes in as
"Pet Feeder 2 Camera (unsupported)" with nothing on it. Tuya Local talks to the feeder itself and has a ready-made
profile for this model. The Tuya cloud is used once, at setup, to fetch the feeder's local key.

The steps fit any Wi-Fi feeder Tuya Local has a profile for (its `DEVICES.md` lists them under Pet care); only the
names change.

## 1. What is here

```
house/cat-feeder/
  README.md                 this guide
  ha/
    feed_the_cats.yaml      the Feed the cats script, for scripts.yaml
    dashboard-cards.yaml    the Mars row on Home and the Mars tile on the Digital Twin
```

## 2. What you get

Tuya Local's profile `frienhund_acf180wa_dualfeeder` (product id `zamvomvycqa48ovw`) gives 23 entities. The ones that
matter, named after a device called Mars:

| Entity | What it does |
|---|---|
| `number.mars_manual_feed` | set it to 1 to 12 and the feeder drops that many portions (about 15 g each) |
| `sensor.mars_last_feed` | portions in the last meal the feeder reported |
| `binary_sensor.mars_problem` | the feeder's fault code: off when it reports none (see 8) |
| `switch.mars_slow_feed` | the feeder's slow feed mode |
| `number.mars_volume` | the speaker's volume |
| `select.mars_feed_voice_record` | records the meal call the feeder plays |

The rest are the cameras' settings (privacy, motion detection and its sensitivity, night vision, recording and its
mode, flip, watermark), the indicator light, the SD card's status and format, the battery and a notification event.
`camera.mars` and `text.mars_meal_plan` start disabled: the first holds controls only, the second the feeding
schedule in Tuya's encoded form.

There is no video: the feeder has no RTSP or ONVIF stream, so its cameras stay in Smart Life.

## 3. Put the feeder on Home Assistant's network

Tuya Local finds a device by the broadcasts it sends on its own network and then talks to it on TCP port 6668. On a
network split into VLANs, the simplest setup is the feeder on the same one as Home Assistant: on Red Tower that is
the IoT Wi-Fi, RedTower-IoT. Red Tower's feeder had been paired on the trusted Wi-Fi, so it was moved:

1. In Smart Life, open the feeder, tap ✎ (top right), and at the bottom **Remove Device > Disconnect**.
2. On the feeder, hold the **Wi-Fi reset** button on its side panel for 5 seconds, until it beeps. The light blinks
   blue: it waits 15 minutes for the app, and only while plugged in.
3. In Smart Life, **+ > Add Device**, with Bluetooth and location on. Tap **Pet Feeder 2 Camera** when it shows up,
   then pick the IoT Wi-Fi and type its password. If it never shows up: **Add Device > Small Home Appliances >
   Pet > Pet Feeder With Camera (2.4GHz&5GHz)**, and hold the code on the phone 15 to 20 cm from one of the cameras.
4. Check the feeding schedule in the app afterwards.

Re-pairing gives the feeder a new local key (and here a new Tuya device id), so do this before section 5.

Give the feeder a DHCP reservation on the router. Tuya Local 2026.11.1 does not follow a device to a new address
(its rediscovery sweep is switched off, issue #5713), so a lease that moves leaves the feeder unavailable until its
address is updated.

## 4. Install Tuya Local

Tuya Local is not in the default list of Home Assistant 2026.11's Marketplace (formerly HACS), so it goes in from
its link: **Marketplace > Add from link > `https://github.com/make-all/tuya-local` > Install**. Red Tower runs
2026.11.1. Home Assistant 2026.11 loads it without a restart; with HACS on an older Home Assistant, restart once.

## 5. Add the feeder

1. **Settings > Devices & services > Add integration > Tuya Local**, then **SmartLife cloud-assisted device setup**.
2. Type the **User code** from Smart Life: **Me > ⚙ > Account and Security > User Code**.
3. Scan the QR code Home Assistant shows with Smart Life (**Home tab, + at top right, Scan**) and confirm the login
   in the app, then continue. The code is good for about 3 minutes, and it has to be on another screen: a phone
   cannot scan its own screen. A laptop works best.
4. Choose the feeder and the gateway **None**. The search finds its address on the network (up to 20 seconds).
5. Keep what the next form fills in: the address, the device id, the local key and the protocol (3.4 here).
6. The type comes up as **Frienhund ACF180W-A**. Name the device; the entities take the name (here Mars).
7. Put the device in the room it stands in (on Red Tower, Kitchen).

From here on the feeder talks only to Home Assistant on the local network; the Smart Life app keeps working beside it.

## 6. Feed with a tap and by voice

`ha/feed_the_cats.yaml` is a script, **Feed the cats**: one portion, or the number given, from 1 to 12. Add it to
`scripts.yaml` (or paste it as YAML in a new script) and change `number.mars_manual_feed` if your feeder has another
name.

For voice, expose to Assist (**Settings > Voice assistants > Expose**) the script, `sensor.mars_last_feed` and
`binary_sensor.mars_problem`, and give them the names people use. On Red Tower: the script also answers to Mars,
Cat feeder and Feed Phobos and Deimos; the last feed to Cats last meal; the problem sensor to Mars status. Red Tower's
voice agent is Claude, and its instructions carry one line about the feeder, under the house's names:

```
- Mars is the cat feeder in the kitchen; Phobos and Deimos are the cats. "Feed the cats" means the Feed the cats tool with 1 portion unless a number is said; ask before giving more than 2 portions.
```

"Hey Red, feed the cats" then drops one portion, and "how much did the cats eat?" reads the last meal.

## 7. On the dashboard

`ha/dashboard-cards.yaml` has the cards, in the dashboard's own templates (`house/dashboard/README.md`):

- **Home:** a Mars row after Robotics. **Feed the cats** (a tap asks "Give Phobos and Deimos 1 portion?" first, so a
  stray tap feeds no one), **Last meal** ("1 portion", "None yet" before the first report) and **Status** (OK or
  Problem).
- **Digital Twin:** a Mars tile with the second floor's tiles, the last meal, hidden with the floor like the others.

Mars counts toward the house on Home like any device in the Kitchen: the kitchen turns red only when the feeder stops
answering altogether.

## 8. Quirks

- **Problem reads on until the feeder sends its fault code.** The profile treats "no code yet" as a problem. The
  feeder sent its code with its first report (here a few seconds after the first feed: code 0, OK), and it may read
  on again after Home Assistant restarts, until the feeder's next report. Home's house card and RedSec's alarm do
  not count it.
- **Status stays unknown on this unit.** The feeder never sends the feeding state the profile has a sensor for;
  the last meal is what reports a feed.
- **Home Assistant's own Tuya integration** can stay installed, but the feeder there has no entities; on Red Tower
  it is disabled.
