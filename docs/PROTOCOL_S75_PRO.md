# AULA S75 Pro — USB HID protocol specification

Reverse-engineered byte-for-byte from the official Windows driver
(`S75Pro Driver.exe`, installed payload `C:\Program Files (x86)\S75Pro\DeviceDriver.exe`,
Beta 1.0.0.2, SHA-256 of installer
`3A8DABAFF28604E71B5F500369AAA8A1B96AD13C7EF0CCEA859828FBE9667596`,
`DeviceDriver.exe` SHA-256 `e92e83b8466fa35bf370f8bc1092f2a851ec303c41893e62d96073ba4d620e3e`),
its `config.xml` / `layouts/rgb-keyboard.xml`, the local profile database
`S75Pro_datav1.db`, and live USB-C captures against the connected keyboard.
Community references (cross-checked, never copied blindly):

- `livvaa/AulaToolkit` (`src/shared/protocols/aula04.ts`, `src/main/hid/drivers/aula04Driver.ts`)
- `tahmidxp96/aula-s75-pro-web-driver` (`src/protocol/s75pro/*`)

Evidence labels used below:

- **[LIVE]** verified on the connected keyboard over USB-C in this session.
- **[OFFICIAL]** read from `DeviceDriver.exe` decompilation / shipped config files.
- **[COMMUNITY]** from the two reference repos only; not re-verified here.

Firmware/bootloader endpoints are never touched. This spec covers
configuration, lighting, keymap, macros and the TFT screen only.

---

## 1. Device enumeration

### 1.1 USB-C (wired) — [LIVE]

| Field | Value |
| --- | --- |
| VID / PID | `0x0C45` / `0x800A` (SONiX) |
| Product string | `AULA-S75Pro` |
| bcdDevice | `0x0103` |
| Serial | none reported (`HidD_GetSerialNumberString` fails) |
| Config anchor (official `config.xml`) | mode `0`, `hid_interface="VID_0C45&PID_800A&MI_00"` |

HID interfaces (all report ID `0`, unnumbered) — [LIVE] via `HidP_GetCaps`:

| Interface | UsagePage | Usage | Input | Output | Feature | Role |
| --- | --- | --- | --- | --- | --- | --- |
| MI_00 | `0x0001` | `0x0006` (keyboard) | 9 | 2 | 0 | boot keyboard (kbdclass; cannot be opened RW) |
| MI_01 COL01 | `0x000C` | `0x0001` | 3 | 0 | 0 | consumer control |
| MI_01 COL02 | `0x0080` | `0x0001` | 2 | 0 | 0 | system control |
| MI_01 COL03 | keyboard (kbdclass) | | | | | keyboard |
| MI_01 COL04 | cannot open (access denied) | | | | | |
| MI_01 COL05 | `0x0001` | `0xFFFF` | 4 | 0 | 0 | vendor filler |
| **MI_02** | **`0xFF68`** | **`0x0061`** | **65** | **4097** | **0** | **TFT screen bulk channel** |
| **MI_03** | **`0xFF13`** | **`0x0001`** | **65** | **65** | **65** | **configuration channel** |

`HIDP_CAPS` field order is `Usage`, `UsagePage`, then u16 report lengths
(per `hidpi.h`); the table above already applies that correction.

### 1.2 2.4 GHz receiver — [OFFICIAL] + [COMMUNITY], not live-tested

Official `config.xml` (Beta 1.0.0.2):

```xml
<mode value="2" desc="2.4G TYPE-A" vid="05AC" pid="024F" product_name="2.4G Dongle" hid_interface="VID_05AC&PID_024F&MI_03"/>
```

| Field | Value | Source |
| --- | --- | --- |
| VID / PID | `0x05AC` / `0x024F` | [OFFICIAL] |
| Collection | UsagePage `0xFF60`, Usage `0x0061` | [COMMUNITY] (web driver registry; receiver was not plugged in during this session) |
| Reports | 32-byte input/output reports (33 bytes incl. report ID 0 on Windows) | [OFFICIAL] (33-byte `WriteFile`/`ReadFile` path, §6) |
| Alternate receiver VID/PID | `0x0C45` / `0xFEFE`, MI_03 | [COMMUNITY] AulaToolkit only; **not** in official config 1.0.0.2 — registered in our driver as a second receiver identity, flagged unverified |

Bluetooth exposes no configuration interface [COMMUNITY, both repos; also
absent from official `config.xml` modes].

### 1.3 Official driver transport summary — [OFFICIAL]

`DeviceDriver.exe` loads `hid.dll` dynamically (`FUN_00450a00`) and uses:

- `HidD_SetFeature(handle, buf, 65)` to send one 64-byte body (`FUN_00451350`;
  returns 65 on success, -1 on failure).
- `DeviceIoControl(handle, 0xB0192 /* IOCTL_HID_GET_FEATURE */, buf, len, buf, len)`
  (`FUN_004513f0`) to read the reply **in place**; returns bytes transferred
  (64 for a full 65-byte buffer) or -1. `HidD_GetFeature` is resolved but
  never called; the pointer global is written once and never read elsewhere.
- `WriteFile`/`ReadFile` (overlapped) for the 33-byte receiver reports and
  the 4097-byte screen chunks (`FUN_00451130` / `FUN_00451210`).
- Inter-packet delay `cmd_delaytime = 35` ms from `rgb-keyboard.xml`
  (stored at device-object `+0x30`; constructor default 10 ms, overwritten
  from config). `FUN_0044edb0` sleeps this delay **before** each
  `SetFeature` and again before the read-back `GetFeature`.

---

## 2. USB-C framing (MI_03, feature reports)

### 2.1 Packet layout — [LIVE] + [OFFICIAL]

All configuration traffic is 64-byte bodies inside 65-byte feature reports
(`[0x00 reportID][64-byte body]`). There is **no checksum** on this channel;
integrity is the `0xAA 0x55` trailer on data blocks (§2.3) plus echo acks.

Control command body:

```text
offset  size  meaning
0       1     0x04 (command prefix)
1       1     op (see §2.4)
2       1     b2 / sub-parameter (0, or 1 for settings header, slot for screen/time)
3       1     status in replies: 0x01 = OK, 0xFF = NAK/retry, 0x00 = not-ready/echo
4..7    4     reserved, zero
8..9    2     count, u16le (data packets in block; 1 for single payloads; 3 or 9 for F5 read)
10..63  54    reserved / payload for single-packet commands
```

Reply = host buffer echoed by the device with byte 3 replaced by status.
Observed live:

```text
TX 00 | 04 18 00 00 00 00 00 00 00 00 ...
RX 00 | 04 18 00 01 00 00 00 00 00 00 ...   (byte3 = 01)
TX 00 | 04 02 00 00 ...
RX 00 | 04 02 00 ff 07 02 00 ...           (standalone END with no open session -> FF)
```

Timing matters: reading the reply immediately after `SetFeature` returns
the stale echo with status `0x00`; after the official 35 ms delay the
status is reliably `0x01`. [LIVE] The official `FUN_0044efa0` variant
resends the command **once** when status is `0xFF`; `FUN_0044edb0` (most
flows) does not check status at all. Our driver sleeps 35 ms before
read-back, retries once on `0xFF`, and otherwise proceeds.

### 2.2 Session pattern for stored writes — [OFFICIAL] + [LIVE]

```text
BEGIN   04 18                      (readback)
HEADER  04 <op> <b2> count:u16le@8 (readback)
DATA    n x 64-byte packets        (no readback; raw block slices)
END     04 02                      (readback)
APPLY   04 f0                      (readback; omitted for settings/clock/macros/live)
```

Exceptions:

- Macros: no BEGIN/APPLY. `[04 19] -> [04 15 count] -> data -> [04 02]`,
  with 30 ms sleeps before the stream and before END [OFFICIAL].
- Clock/settings: BEGIN -> HEADER -> 1 data packet -> END (no APPLY).
- Live-light stream: no BEGIN. `[04 20 count] -> data -> [04 02]` and
  `04 02` acks `FF` after a live stream [LIVE].

### 2.3 Data blocks and trailer — [OFFICIAL] + [LIVE]

Streamed blocks are sent as consecutive 64-byte feature reports with no
per-packet header. The final two bytes of the **block** are the trailer
`AA 55` (block sizes are multiples of 64; for 576-byte blocks trailer sits
at bytes 574–575, which is also bytes 62–63 of the last packet).

For single-packet payloads (lighting/settings/clock/side-light) the
official driver places `AA 55` immediately after the payload (bytes 14–15,
see `FUN_0042afd0`, `FUN_00433fd0`). **Live-verified:** the same payloads
with `AA 55` at bytes 62–63 are also accepted (lighting red applied,
settings/clock ack `01`) [LIVE]. Our implementation uses bytes 62–63
uniformly (community form), which is live-verified for lighting, settings
and clock. Multi-packet blocks always use the block-end trailer.

### 2.4 Opcode table (byte 1) — [OFFICIAL]

| Op | Name | Header count meaning | Notes |
| --- | --- | --- | --- |
| `0x02` | END | — | close session |
| `0x11` | KEYMAP base | 9 | 576-byte block |
| `0x13` | LIGHTING | 1 | 14-byte payload (§3.1) |
| `0x15` | MACRO data | n packets | preceded by `0x19` |
| `0x17` | SETTINGS | 1, b2=1 | §3.5 |
| `0x18` | BEGIN | — | open session |
| `0x19` | MACRO begin | — | erase/start macro write |
| `0x20` | LIVE_LIGHT | 8 (512 B) or 3 (192 B) | §3.3, transient |
| `0x23` | USER_LIGHT (per-key) | 9 (576 B) | §3.2 |
| `0x27` | KEYMAP fn layer | 9 | same format as base |
| `0x28` | CLOCK | 1 | §3.6 |
| `0x72` | SCREEN header | 4096-byte chunks, b2=slot | §3.7 |
| `0xF0` | APPLY | — | commit to active profile |
| `0xF5` | READ_COLORS | 3 or 9 | multi-packet read, §2.5 |

### 2.5 Multi-packet read (`04 F5`) — [OFFICIAL] + [LIVE]

Used by the official driver only to read back current LED colours
(`FUN_00442adb0` via `FUN_0044f280`):

1. `SetFeature [04 F5, count@8 = 3|9]`, sleep 5 ms.
2. `GetFeature` with a deliberately undersized buffer (`len = count`
   bytes) — this fails (`ERROR_INVALID_PARAMETER`, bytes=0) [LIVE]; the
   official code retries with the full 65-byte buffer up to 10 times,
   reloading the request body each time, sleeping 5 ms between tries.
3. If header status byte 3 == `0x01`, pull data packets:
   repeatedly `GetFeature(65)` (sleep 3 ms, abort if >360 ms between
   pulls), copying each 64-byte body, at most 9 pulls. [LIVE] The device
   repeats the **last** packet indefinitely after the block ends;
   `bytesTransferred` stays 64, so the count cap (count field) is the
   only reliable terminator.
4. Host sends END `[04 02]` afterwards.

count=3 returns three packets (192 bytes: entries for light indices
0–47); count=9 returns nine (576 bytes: indices 0–143, of which 1–127 are
meaningful). Entry format in both cases: `[lightIndex, R, G, B]` at
`lightIndex*4` [LIVE]. Sending a new `04 F5` while a previous stream is
undrained leaves the old stream queued (header ack `0x00`) [LIVE].

Three captured exchanges (USB-C, live):

```text
TX 04 f5 00 00 00 00 00 00 09 00 ...     RX(hdr) 04 f5 00 01 ...09 00...
RX(pull0) 01 fd 00 15 02 fd 00 15 ...    (spectrum snapshot, moving)
Static-red test: entries decode to (253,0,0) for every lit key [LIVE]
```

---

## 3. Subsystem payloads

### 3.1 Lighting (op `0x13`) — [OFFICIAL] + [LIVE]

14-byte payload in one data packet (trailer per §2.3):

```text
offset  meaning
0       mode: 0 Esc-indicator only (NOT off: firmware lights Esc red at
        any brightness > 0 regardless of RGB; true Off = mode any with
        brightness 0 — live-verified via F5), 1 Static, 2 Single On, 3 Single Off, 4 Glittering,
        5 Fluttering, 6 Colourful, 7 Breath, 8 Spectrum, 9 Outward,
        10 Scrolling, 11 Rolling, 12 Rotating, 13 Explode, 14 Launch,
        15 Ripples, 16 Flowing, 17 Pulsating, 18 Tilt, 19 Shuttle;
        0x80 = per-key mode (§3.2)
1..3    R, G, B
4..7    zero
8       colourful flag (1 = cycle colours ignoring RGB)
9       brightness 0..5
10      speed 0..5
11      direction 0..3 (0 left, 1 right, 2 up, 3 down)
12..13  zero
```

`rgb-keyboard.xml`: `default_mode=11, default_brightness=5, default_speed=3,
brightness_max=5, speed_max=5`. There is **no read-back command** for the
effect (the official driver never reads it); the F5 snapshot (§2.5) shows
the currently displayed frame instead. Side/bottom light bar (separate
zone): same `0x13` session with payload `[0x20]` = on / `[0x24]` = off,
rest zero [OFFICIAL `FUN_00433fd0` sends `*(this+0x808)` as payload[0];
COMMUNITY tested on hardware]. Codes `0x21–0x23` are named
Red/Blue/Neon by AulaToolkit but reported as mere "on" restarts by the web
driver's hardware test — discrepancy flagged; our codec exposes raw codes
`0x20..0x24` and the Desktop UI offers on/off only.

Live verification performed: Static pure red `(255,0,0)`, brightness 5 →
F5 entries `(253,0,0)` (firmware scales 255→253); restored Spectrum
(mode 8, colourful=1) afterwards, confirmed by F5 `(0,68,253)` moving
snapshot [LIVE].

### 3.2 Per-key lighting (op `0x23`) — [LIVE]

First switch the lighting mode to per-key with a `0x13` payload
`[0x80, 0,0,0, 0,0,0,0, 0, brightness, 0,0, 0,0]`, then a `0x23` session
(count 9) with a 576-byte block: entry `[lightIndex, R, G, B]` at
`lightIndex*4`, trailer `AA55` at 574. Missing indices = dark.

**Discrepancy:** the official driver in USB mode (`*(this+0x7ac)==0`)
instead writes a 192-byte count=3 block of 1 byte per index (`0xFF` if the
key colour's first channel > 0) with trailer at 190 [OFFICIAL
`FUN_00434980`]. Live test: that form zeroes the F5 read-back, while the
576-byte form stores RGB correctly on USB-C (test: Esc-only green →
F5 Esc `(0,253,0)`, all other keys dark) [LIVE]. Our implementation always
uses the 576-byte form on both transports.

### 3.3 Live-light stream (op `0x20`) — [OFFICIAL] + [COMMUNITY]

Transient per-frame colour streaming (music rhythm / real-time preview),
nothing stored. Header `[04 20, count@8]`, then packed sequential entries
`[lightIndex, R, G, B]` in layout order (no trailer), then `[04 02]`.
Official cadence ≈47 ms/frame [COMMUNITY capture].

**Discrepancy:** the official binary has two USB-mode variants — count=3
with a 192-byte stream of **1 byte per key** (brightness byte, entries in
key-item order, stride 1; `FUN_00427f60` assembly at `0x428172`) vs
count=8 with the packed 4-byte form when its wireless flag is set.
AulaToolkit's wire capture of the official driver shows count=8 packed
form. Live test here: both count=8/512 B and count=3/192 B headers ack
`01` and accept streams, but an F5 snapshot taken right after shows the
key dark (the F5 command itself appears to cancel the live display;
inconclusive) [LIVE]. Our codec implements the packed 512-byte form
(count=8) for both transports and flags it not-live-verified.

### 3.4 Key mapping (ops `0x11` base, `0x27` Fn) — [OFFICIAL] + [LIVE]

576-byte block, 9 packets, entry at `keyIndex*4` (key indices from
`rgb-keyboard.xml`, §4). Entry types (first byte):

| Type | Meaning | Bytes [1..3] |
| --- | --- | --- |
| `0x00` | default | `00 00 00` |
| `0x01` | mouse button | `[b1, b2, 00]`: Left `(01,01)`, Right `(01,02)`, Middle `(01,04)`, Double `(01,03)`, ScrollUp `(03,01)`, ScrollDown `(03,FF)`, Back `(01,08)`, Forward `(01,10)` [OFFICIAL `FUN_00418550`] |
| `0x02` | keyboard key | `[mods, hidUsage, 00]`; lone modifier: `[modBit, 0, 0]` where `modBit = 1<<(usage-0xE0)` |
| `0x03` | consumer/media key | `[usageLo, usageHi, 00]` (u16le consumer usage) |
| `0x04` | (reserved in official table) | — |
| `0x05` | disabled | `03 00 00` primary; variant `02 xx 00` exists in official for some action types |
| `0x06` | macro | `[macroIndex, playMode, loops]` (playMode: 1 once, 2 repeat-N, 4 toggle-ish; see macro modes in driver UI) |
| `0x07` | shortcut combo (official type 13) | raw `[p1, p2, p3]` — not exposed by our codec v1 |

There is **no keymap read command** (the official driver only writes;
bounded search: every `SetFeature` caller in `DeviceDriver.exe` was
enumerated). Our driver is therefore write-only for keymaps and keeps no
device-side read-back; the Desktop bridge must track desired state.
Live test: Esc→A remap then full-default restore, all acks `01` [LIVE].

### 3.5 Macros (ops `0x19` + `0x15`) — [OFFICIAL] + [LIVE acks]

Image layout (streamed after `04 19` / `04 15 count`, 30 ms sleeps,
trailer `AA55` in final two bytes):

```text
0..399    index: 100 entries x u32le {u16le offset, u16le 0}; empty slots = FF FF FF FF
400..     records: [stepCount u16le][6 zero bytes][steps...]
step      [delayLo, delayHi, code, flags]  (delay = u16le ms, min-clamped to 10 by official builder)
flags     0xB0 key down, 0x30 key up, 0x90 mouse down, 0x10 mouse up, 0x50 delay-only (code=0)
code      HID keyboard usage for key events; mouse button byte 1/2/4 for mouse events
```

Packet count = `floor(len/64) + (len%64 ? 2 : 1)` where
`len = 400 + Σ(8 + 4·steps)` [OFFICIAL `FUN_0042d5d0`, identical in
AulaToolkit]. Official capacity guard is opaque
(`(count+existing)*8 - 0xa8c < 1`); we cap the image at 3584−64 bytes
(the official stack buffer is `0xE00`). Mouse button byte labels follow
the community mapping (1 Left, 2 Right, 4 Middle); the official builder
maps UI values 1/2/3 → bytes 1/4/2, so byte semantics are
Left=1, Right=4, Middle=2 if the UI values are L/R/M — **flagged
uncertain** (no playback test performed). Delay steps clamp to ≥10 ms.
Live test: one-macro write and empty-table restore both ack `01` [LIVE];
playback was not triggered.

### 3.6 Settings (op `0x17`, header b2=1) — [OFFICIAL] + [LIVE]

14-byte payload, no APPLY:

```text
[0]=0x00 [1]=0x01 [2]=disableWinKey [3]=disableAltF4 [4]=disableAltTab
[5]=fnToggle [6]=sleepIndex [7]=0 [8]=keyResponse [9..13]=0
```

sleepIndex: 0 Never, 1 = 1 min, 2 = 5 min, 3 = 30 min [COMMUNITY labels;
OFFICIAL stores the raw index]. keyResponse: 1..5 (debounce/response
level; DB default 2). There is no settings read-back command; writes ack
via session status. Live-verified winLock toggle + restore [LIVE].

### 3.7 Clock sync (op `0x28`) — [OFFICIAL] + [LIVE]

One data packet after BEGIN/HEADER(count=1), then END (no APPLY):

```text
[0]=0x04 [1]=slot+1 [2]=0x5A [3]=year-2000 [4]=month [5]=day
[6]=hour [7]=minute [8]=second [9]=0 [10]=dayOfWeek (Sunday=0)
```

where slot is the 0-based LCD slot index (official driver uses the
selected LCD list item + 1) [OFFICIAL `FUN_00423a80`]. The community form
`[0x00, 0x01, 0x5A, ...]` also acks `01` live [LIVE]; we send the official
form. No 12/24-hour field exists (community hardware-tested).

### 3.8 TFT screen (op `0x72` header + MI_02 bulk) — [OFFICIAL] + [COMMUNITY]

USB-C only (official `menu_wireless screen="0"`; both communities agree).

1. On MI_03: BEGIN `[04 18]`, header `[04 72, b2=slot, count:u16le@8 =
   number of 4096-byte chunks]` (both with readback). Slot = LCD slot+1.
2. On MI_02 (output reports; 4097 bytes incl. report ID 0): write each
   4096-byte chunk, then drain one input report with a 300 ms timeout
   (content ignored; official `FUN_0044f1b0`).
3. On MI_03: END `[04 02]`.

Image format (`rgb-keyboard.xml`: `width=135 height=240 gif_headlength=256
gif_maxframes=141 gif_count=1`):

```text
[0]      frame count (<=141)
[1..n]   per-frame delay byte = round(delayMs/2), clamped 1..255 (2 ms units; max 510 ms)
[255..]  0xFF padding to byte 256
[256..]  frames back-to-back, RGB565 little-endian, 135*240*2 = 64800 bytes each,
         rows top-down, no per-frame delay bytes in the pixel area
tail     0xFF padding to a multiple of 4096
chunks   ceil((256 + 64800*n) / 4096)
```

Not live-verified in this session (would overwrite the screen image;
codec is unit-tested against the official constants and both community
implementations, which agree byte-for-byte).

### 3.9 Battery — [COMMUNITY] + [OFFICIAL framing]

- USB-C: no battery level command exists (device is charging; both
  communities report no level over USB). Our driver reports `null` on USB.
- Receiver: query frame cmd `0x20`, len 1, data `[0x00]` (§6); reply
  frame cmd `0x20`, percent = reply byte 3 (first data byte), clamped
  100. No charging flag is documented for this reply yet.
- The official driver also polls unsolicited input reports every 200 ms
  (`FUN_00435160`) looking for `0x05`-family event packets (charge-state
  codes `0xFF/0x01` and `0xFE/0x02` observed in the parser) — not
  implemented in v1.

### 3.10 Factory reset — [OFFICIAL bounded search] + [COMMUNITY]

No dedicated reset opcode exists among the enumerated `SetFeature`
callers in `DeviceDriver.exe` (the UI strings "Reset Keyboard" /
"Factory Reset" are in the `.lan` language file only). The official
driver resets by rewriting defaults (keymaps, macros, settings, lighting)
through the normal sessions. Our driver implements `resetKeyboard()` /
`factoryReset()` as that composite: clear macros, write default keymaps
(base + Fn), default settings, default lighting (mode 11 Rolling,
white, colourful, brightness 5, speed 3), clear per-key colours, side
light on — mirroring AulaToolkit.

---

## 4. Key layout (80 keys) — [OFFICIAL]

From `layouts/rgb-keyboard.xml`. `key_index` = keymap/per-key slot (entry
offset = index×4 in keymap and per-key blocks; `light_index` equals
`key_index` for every key). The board has no PgUp/PgDn keys (Fn layer).

| Index | Key | HID usage | Index | Key | HID usage |
| --- | --- | --- | --- | --- | --- |
| 1 | Esc | 0x29 | 55 | CapsLock | 0x39 |
| 2–13 | F1–F12 | 0x3A–0x45 | 56–66 | A S D F G H J K L ; ' | 0x04,0x16,0x07,0x09,0x0A,0x0B,0x0D,0x0E,0x0F,0x33,0x34 |
| 19 | `~` | 0x35 | 67 | \| | 0x31 |
| 20–31 | 1 2 3 4 5 6 7 8 9 0 - = | 0x1E…0x2E | 73 | L-Shift | 0xE1 |
| 37 | Tab | 0x2B | 74–83 | Z X C V B N M , . / | 0x1D…0x38 |
| 38–49 | Q W E R T Y U I O P [ ] | 0x14…0x30 | 84 | R-Shift | 0xE5 |
| 85 | Enter | 0x28 | 91–96 | L-Ctrl L-Win L-Alt Space R-Alt Fn | 0xE0,0xE3,0xE2,0x2C,0xE6,Fn |
| 98 | R-Ctrl | 0xE4 | 99–102 | Left Down Right (+Up=101) | 0x50,0x51,0x4F,0x52 |
| 103 | Backspace | 0x2A | 117 | Home | 0x4A |
| 119 | Del | 0x4C | 120 | End | 0x4D |

Full machine-readable table (with row/col/rect) is generated into
`src/aula-s75pro/index.ts` (`AULA_S75_PRO_KEYS`) directly from the XML.

---

## 5. Discrepancies vs community references

1. **Per-key USB width.** Official driver writes 192-byte count=3 blocks
   on USB-C; both communities write 576-byte count=9. Live test proved
   the 576 form stores RGB on USB-C and the 192 form zeroes read-back.
   We use 576 [LIVE].
2. **Live-light USB width.** Official binary: count=3 / 192 B of 1-byte
   entries in USB mode vs count=8 / 512 B packed 4-byte entries otherwise
   [OFFICIAL]. AulaToolkit captured count=8 from the official driver.
   Ours: count=8 packed, not live-verified (§3.3).
3. **Lighting trailer position.** Official single-packet payloads put
   `AA55` at bytes 14–15; communities put it at 62–63. Both accepted
   live for lighting/settings/clock [LIVE]. Ours: 62–63.
4. **Clock first bytes.** Official data packet `[0x04, slot+1, 0x5A, …]`;
   communities `[0x00, 0x01, 0x5A, …]`. Both ack live; ours follows
   official and exposes slot [LIVE].
5. **Ack byte semantics.** Web driver treats byte3≠0x01 as failure for
   BEGIN/HEADER; live captures show `0x00` when read too early (timing),
   `0xFF` for invalid session state (e.g. standalone END), `0x01` when
   processed. The official driver only resends on `0xFF` (one variant)
   or ignores status (other variant). Ours: 35 ms delay + retry-on-FF.
6. **Side-bar codes.** `0x21–0x23` meanings conflict between the two
   community repos (named colours vs plain "on"); only `0x20` on /
   `0x24` off are hardware-confirmed [COMMUNITY].
7. **Receiver alternate PID.** `0x0C45:0xFEFE` receiver appears only in
   AulaToolkit; official config Beta 1.0.0.2 lists only `0x05AC:0x024F`.
8. **Dongle side-light length byte.** Community web driver sends len=1
   with `AA55` at data[14]; official sends len=0x10 [OFFICIAL]. Ours
   follows official (len 16).
9. **Macro index empty slots.** Official builder leaves unused index
   entries zeroed; communities fill `FF FF FF FF`. Ours fills FF
   (live-acked) [LIVE].

---

## 6. 2.4 GHz receiver framing — [OFFICIAL] (44f4d0) + [COMMUNITY]

32-byte frames (WebHID payload; Windows writes 33 bytes with report ID 0):

```text
[0] cmd   [1] len (data bytes used, <=28)   [2] seq
[3..30] data (zero-padded)                  [31] sum8(bytes 0..30)
```

Exchange (`FUN_0044f4d0`, [OFFICIAL]): discard up to two stale input
reports (2 ms timeout each), write frame (retry once after 10 ms),
then read up to 20 times (10 ms apart) accepting the first reply whose
bytes 0–2 echo the sent cmd/len/seq. Between chunk frames the official
driver sleeps 2 ms.

Commands:

| Cmd | Meaning | Data |
| --- | --- | --- |
| `0x05` | lighting / side light | 14-byte lighting payload + `AA55` (len 16); side light: `[code, 0…, AA55@14]` len 16 |
| `0x07` | settings | settings payload + `AA55` (len 16) |
| `0x09` | macro stream | 28-byte chunks of the macro image; chunk count `floor(len/28)+1+(len%28?1:0)`, last frame len = `len%28` |
| `0x0B` | music/custom params (observed, unimplemented) | 28-byte data [OFFICIAL `FUN_00432b00`] |
| `0x0C` | clock | `[slot, 0x5A, year-2000, mo, d, h, mi, s, 0, dow, 0,0,0, AA,55]` len 16 |
| `0x10` | keymap base | 21 frames (seq 0–20, len 28, last len 16) of the 576-byte block |
| `0x12` | keymap Fn | same as base |
| `0x14` | per-key colours | 21 frames as above; preceded by `0x05` frame with mode `0x80` |
| `0x20` | battery query | len 1, data `[0x00]`; reply percent at byte 3 |
| `0x7F` | screen over receiver (observed, gated off by config) | not implemented |

Receiver support in our driver is **statically verified** (official
framing code + community implementations) and **not live-tested** — the
dongle was not plugged in during capture (keyboard was on USB-C).

---

## 7. OpenMouse integration notes

- Codec/driver live in `keyboard-protocol/src/aula-s75pro/` and
  `keyboard-protocol/src/drivers/aula-s75pro/hid.ts`, registered in
  `src/drivers/registry.ts` / `vendors.ts` with filters:
  - USB-C control: `0C45:800A`, collection `FF13:0001`
  - USB-C screen (second device handle): `0C45:800A`, collection `FF68:0061`
  - Receiver: `05AC:024F` and `0C45:FEFE`, collection `FF60:0061`
- Desktop (`gpui/js/keyboard-aula-s75pro.ts`) exposes lighting, side
  light, settings, clock sync, keymap, per-key colours, macros, live
  stream, screen upload and reset through the existing `keyboardOp`
  routing (brand AULA, distinguished by `status.aulaS75Pro`).
- All HID calls go through the standard `HIDDevice` surface
  (`sendFeatureReport` / `receiveFeatureReport` / `sendReport` /
  `inputreport`), so the native `crates/openmouse-hid` transport is used
  unchanged on Windows/Linux/macOS — zero Win32 IOCTLs in the driver.
  One Rust-side routing addition: `(0x0C45, 0x800A)` joins
  `feature_reports_declaring_only` so feature reports only go to the
  MI_03 split that declares them (the group also contains the 4097-byte
  output-only screen split).
- TauriHidDevice groups all collections of `0C45:800A` into one device
  handle and routes by declared report layout, so screen `sendReport`
  chunks land on MI_02 and feature reports on MI_03 without a second
  handle. The driver's screen method therefore works through the same
  `HIDDevice` when the host provides the grouped device; in a plain
  browser each interface is a separate `HIDDevice` and the host must
  pass the screen device as the second constructor argument (probed by
  output-report length 4097 before first use, mirroring AulaToolkit).

## 8. Linux udev rules

See `Desktop/packaging/99-aula-s75-pro.rules` (covers USB-C control,
screen interface PID, and both receiver IDs).

## 9. Flatpak

See `Desktop/packaging/flatpak-aula-s75pro-snippet.yml` — merge the
`finish-args` (`--device=all` already covers hidraw; `hidraw` is not a
standalone Flatpak permission) and the udev rules into the Desktop
manifest. Snap/Flatpak browser-style USB restrictions do not apply to a
native Flatpak build using hidraw with `--device=all`.

## 10. Verification performed in this session

- `HidP_GetCaps` on every `0C45:800A` collection (live).
- Feature-report exchanges on MI_03: BEGIN/END/APPLY acks, settings
  write+restore, clock (both forms), keymap write+restore, macro
  write+empty-restore, lighting Static-red + Spectrum restore with F5
  read-back, per-key 576-vs-192 comparison, F5 multi-read count=3/count=9
  packet dumps, live-light header/stream acceptance checks.
- All writes above were restored to the pre-test state (Spectrum
  colourful mode 8, settings winLock off / response 2 / sleep 0, default
  keymap, empty macros), matching `S75Pro_datav1.db` profile 1.
- `s75pro-test.py` (workspace root) is the minimal standalone check:
  clock sync + Esc-only red per-key + Spectrum restore; all acks `0x01`.
- Not live-verified: receiver (dongle not plugged in), TFT upload
  (would overwrite screen image), macro playback, side-bar visual state,
  live-light visual output.
