# Kodi Addon for Eqiva Radiator Thermostats

`script.eqiva` is a Kodi script addon for discovering and controlling Eqiva/CC-RT-BLE
radiator thermostats from the Kodi device.

## Features

- Discover paired thermostats over local Bluetooth.
- Select one or multiple configured thermostats.
- Display and update current target temperature and valve status.
- Set a target temperature.
- Hold a target temperature for 1, 2, 3, 4, 6, 9, 12, or 24 hours.
- Switch between automatic and manual mode.
- Start or stop boost mode.
- Lock or unlock thermostats.
- Configure thermostat names, enabled state, preselection, order, and icon.
- Use English or German user-interface text.
- Show progress and success notifications using selected thermostat names.

## Configuration

Open the addon settings and use **Discover thermostats** to scan for local
Eqiva devices. Discovered thermostats are assigned to available device slots.
For each thermostat, Kodi settings allow:

- Changing the display name.
- Enabling or disabling the thermostat.
- Preselecting it in the device dialog.
- Changing its display order.
- Selecting the addon, living-room, bedroom, kitchen, bathroom, or hall icon.
- Configuring the minimum and maximum temperature range.

## Requirements

- Kodi with Python 3 support.
- A Linux Kodi installation with local access to Bluetooth.
- `bleak` available to the Kodi Python environment.
- The Eqiva/CC-RT-BLE thermostat CLI included in the addon.

## Installation

Install `script.eqiva.3.0.0.zip` through Kodi using
**Add-ons > Install from zip file**.
