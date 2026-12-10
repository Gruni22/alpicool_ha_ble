# Alpicool, BrassMonkey, Ocean Comfort, MAENTUM, ... 12V/24V BLE Fridge Integration for Home Assistant

This is a Home Assistant Custom Component to control Alpicool, BrassMonkey, Ocean Comfort, MAENTUM or other compatible portable fridges via Bluetooth Low Energy (BLE).

This integration creates multiple entities in Home Assistant, allowing you to monitor and control all known aspects of your fridge.

This component was inspired by the prior work done by klightspeed's [BrassMonkeyFridgeMonitor](https://github.com/klightspeed/BrassMonkeyFridgeMonitor).

## Features & Supported Entities

* **Climate:** A central `climate` entity for each cooling zone to:
    * Turn the fridge on and off.
    * Set the target temperature (in 1°C increments).
    * Switch between `Max` and `Eco` preset modes.
    * Display the current temperature.
* **Sensor:** Separate `sensor` entities for diagnostic data:
    * Battery charge percentage.
    * Battery voltage.
    * Raw running-status code (model-specific interpretation; not a power measurement).
* **Switch:** A `switch` entity to enable or disable the fridge's control panel lock.
* **Number:** `number` entities to configure advanced settings directly from the UI:
    * Compressor start delay (in minutes).
    * Temperature hysteresis (return difference).
* **Select:** `select` entities to configure advanced settings directly from the UI:
    * Battery saver

## Dual-Zone Support
This integration supports **both single and dual-zone fridges**. See the model-specific test reports below.

* For **dual-zone** models, it will create two `climate` entities (`... Left` and `... Right`), which will both become available.
* For **single-zone** models, only one `climate` entity is created.
* Single-zone models that still send the long dual-zone status are recognised: either by `-128` as the second zone's temperature (MAENTUM ICECUBE X) or by a second zone that is zero throughout (Alpicool CX, advertised as `AK1-…`).

***
## BODEGA / BODEGACOOLER coolers

| Model | Status |
|---|---|
| 42-quart (40 L) dual-zone 12 V portable refrigerator | One unit tested on 2026-12-08 with integration 3.1.14: status updates, both climate zones, target-temperature writes/readback, and battery voltage confirmed. |

* The tested unit advertises as `A1-…` and works with **Pair on start-up (Bind)** disabled. This report does not establish compatibility with every BODEGA model or hardware revision.
* The **Running Status** diagnostic sensor exposes the existing protocol field as an unchanged integer. On this unit, code `1` coincided with cooling demand and lower reported supply voltage; code `2` appeared after removing cooling demand, with higher reported voltage. This is consistent with running versus idle/waiting, but compressor activity and current were not measured directly.
* Other codes and models are unverified, so the sensor does not translate codes into compressor states or estimate watts. A missing field produces an unknown value rather than an invented status.

***
## MAENTUM cooler boxes (Plug-in Festivals GmbH)

MAENTUM compressor cooler boxes speak the same protocol.

| Model | Status |
|---|---|
| ICECUBE X 50 | Tested on 2026-09-25: advertises service `0x1234` (used for discovery) under the name `A1-…`; status and target temperature confirmed, settings are read correctly. Single zone. |
| Other MAENTUM / Plug-in Festivals boxes | Reported by users to use the same protocol, not tested here. Check your box with the probe script in [docs/maentum](docs/maentum/README.md). |

Notes:

* The box needs a Bluetooth receiver in range that can **connect**: a local adapter or an ESPHome Bluetooth proxy with `active: true`. Receivers that only listen, such as Shelly devices, are not enough.
* Close the MAENTUM app first; the box accepts only one connection at a time.
* The box answers without the "Bind" step, so the "Pair on start-up (Bind)" option can be switched off.

A guide (probe script, research notes, HACS vs. ESPHome comparison) is in [docs/maentum](docs/maentum/README.md).

***
## Brevia cooler boxes

| Model | Status |
|---|---|
| 24240 | Tested on 2026-10-02: advertises service `0xAF30` under the name `A1-…` (used for discovery). The GATT table holds the Alpicool service `0x1234` **twice**, with `0x1235`/`0x1236` in both; the integration uses the first writable/notifying pair. Status is read correctly (single zone). |

Notes:

* The box is dual-mode: it is also visible as a classic Bluetooth device (Serial Port, name `A1-`). If something on the host runs classic discovery (e.g. an open Bluetooth settings panel), BlueZ may try to connect over BR/EDR and fail with `org.bluez.Error.BREDR.ProfileUnavailable`. An LE-only scanner such as Home Assistant or an ESPHome Bluetooth proxy avoids that.

***
## Installation

Easiest install is via [HACS](https://hacs.xyz/):

### Method 1: HACS (Recommended)
1.  [![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Gruni22&repository=alpicool_ha_ble&category=integration)
4.  Search for "Alpicool BLE" and click "Install".
5.  Restart Home Assistant.

### Method 2: Manual Installation
1.  Download the latest release from this repository.
2.  Copy the `alpicool_ble` directory into the `custom_components` directory of your Home Assistant instance.
3.  Restart Home Assistant.

***
## Configuration

Configuration is done via the Home Assistant UI.

1.  Navigate to **Settings > Devices & Services**.
2.  Home Assistant should automatically discover your fridge if it is powered on and nearby. If so, click **Configure** on the discovered device card.
3.  If it's not discovered automatically, click **Add Integration**, search for "Alpicool BLE", and follow the prompts to select your device.
4.  Select "dual_zone_modes" if your freezer has a Freezer or Fridge Mode. This will disable seperate controls, when the device is in fridge mode.
5.  Press the pairing button on the fridge, if "APP" is written on the display.

***
## Technical Details & Protocol Quirks

The development of this integration revealed several quirks in the Alpicool BLE protocol that required specific workarounds in the code.

* **Inconsistent Protocol:** The rules for calculating packet length and checksums are not consistent across all commands.
* **Special Command Handling:** `BIND`, `QUERY`, `SET_LEFT`, and `SET_RIGHT` commands are treated as special cases with a different packet structure than more complex commands like `SET`.
* **Concatenated BLE Responses:** The fridge responds to `SET` commands by sending two packets concatenated into a single BLE notification: first an echo of the sent command, followed by a full status update. The notification handler was specifically rewritten to parse this data stream correctly and ignore the echo.
* **Signed Byte Conversion:** Temperature values are transmitted as signed 8-bit integers. The code correctly converts between negative temperature values (e.g., -20°C) and their unsigned byte representation (e.g., 236) for both sending and receiving data.
