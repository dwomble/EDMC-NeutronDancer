<!--img width="125" height="125" align="left" alt="neutrondancer_logo125" src="https://github.com/user-attachments/assets/53f26bf9-4db3-4199-a94e-4cebbe5ed081" -->
<img src="assets/logo_alpha.png" width="125" alt="Neutron Dancer Logo">

# Navl's Neutron Dancer

[![Python](https://img.shields.io/badge/Python-3.x-blue?logo=python)](https://github.com/search?q=repo%3Adwomble%2FEDMC-NeutronDancer++language%3APython&type=code)
[![CodeQL](https://github.com/dwomble/EDMC-NeutronDancer/actions/workflows/github-code-scanning/codeql/badge.svg)](https://github.com/dwomble/EDMC-NeutronDancer/actions/workflows/github-code-scanning/codeql)
[![GitHub Latest Version](https://img.shields.io/github/v/release/dwomble/EDMC-NeutronDancer)](https://github.com/dwomble/EDMC-NeutronDancer/releases/latest)
[![Github All Releases](https://img.shields.io/github/downloads/dwomble/EDMC-NeutronDancer/total.svg)](https://github.com/dwomble/EDMC-NeutronDancer/releases/latest)

Neutron Dancer makes [Spansh's](https://www.spansh.co.uk/plotter) Galaxy Plotter, the most capable route planner around and one few other tools support, quick and easy to use directly from [EDMC](https://github.com/EDCD/EDMarketConnector). It plots with your current ship's build without any exporting, copying or pasting, and supports the new Beam algorithm. It also supports most other Spansh routes, IndyHost's neutron plotter, and almost any route imported from a CSV. It tracks your progress and puts each next waypoint in your clipboard, all in a clean, theme-safe panel that collapses when not in use and that can be reordered among your plugins.

Version 4 adds two more firsts: Safety Dancer, a fast neutron plotter that runs entirely on your own PC from cached Spansh galaxy data, and a per-ship engineering planner. The planner shows each upgrade's effects and material cost against what you're carrying, then plots a Spansh Engineer route through the engineers you've unlocked.

![Route View](https://github.com/user-attachments/assets/fafd8ae6-4fc1-49e2-9afd-707c7a394984)

## Key Features

- Use Spansh's sophisticated **Galaxy Plotter** directly from EDMC *without having to manually export, copy and paste ship builds*.
- Wide range of plotters:
  - **Spansh**: Galaxy Plotter, Neutron Plotter, Road to Riches, Expressway to Exomastery, Trade Planner, Tourist Route, Fleet Carrier Route, and Engineering Router
  - **Indestinate**: IndyHost Neutron Plotter
  - **EDGIS**: EDGIS Neutron Plotter, with fuel checked against your ship's loadout
  - **Local**: Fully Local Neutron Plotter, Boxel Surveyor
- Automatic insertion of the next system to the paste buffer on system arrival, opening galaxy map, both or neither.
- Button to copy system name into your paste buffer.
- Remembers your route, progress, ships, loadouts, engineering plans, and destinations across sessions.
- Refuel locations and Neutron stars are highlighted.
- System name auto-completion.
- CSV import supports almost any route file or route type.
- Route export makes it easy to save a route for later reuse.
- Fleet carrier support includes jump countdown and cooldown tracking and notifications.
- Tracks and reports statistics including jumps and distance per hour.
- Support for:
  - [Modern Overlay](https://github.com/SweetJonnySauce/EDMCModernOverlay) for in game display of routes and countdown timers.
  - Chat commands (`!nd next`, `!nd previous`, `!nd copy`)
  - [Hotkeys](https://github.com/SweetJonnySauce/EDMCHotkeys) for next waypoint, previous waypoint, and copy to clipboard operations.
- EDMC theme compliant.
- Supports plugin reordering
- API for integration with other plugins such as [Route Scoop](https://gitlab.com/inutt/edmc-jump-fuel-plugin).

## Installation

- Download and unzip the latest `EDMC-NeutronDancer.zip` from [GitHub](https://github.com/dwomble/EDMC-NeutronDancer/releases/latest).
- Open your EDMC plugins folder (in EDMC settings, select "Plugins" tab, click the "Open" button).
- Create a folder inside the plugins folder and call it whatever you want, **EDMC-NeutronDancer** for instance.
- Copy the unzipped files into this folder.
- Restart EDMC.

## Route Plotting

![Idle View](https://github.com/user-attachments/assets/32a2034a-06f6-4805-87c6-dab7fbddd57a)

By default Neutron Dancer starts in a minimized mode in order to be as unobtrusive as possible when not in use. To plot a route click **do the neutron dance** to open the route plotting form. You can move Neutron Dancer in your plugin order with the up and down arrows.

Neutron Dancer supports direct route creation for:

1. Safety Dancer - a fast, local Neutron Plotter
1. The sophisticated Spansh Galaxy Plotter
1. The simpler Spansh Neutron Plotter
1. Indestinate's ([IndyHost](https://neutron.indyhost.org/)) Neutron Plotter
1. The [EDGIS](https://edgis.elitedangereuse.fr/) Neutron Plotter
1. Road to Riches
1. Expressway to Exomastery
1. Trade Planner
1. Tourist Route
1. Fleet Carrier Route
1. Engineer Plotter
1. Boxel Surveyor

To plot a route select the route type from the dropdown menu, enter the required details and click `Calculate`.

Input fields have mouseover tooltips with details of their meaning and many have right-click context menus to autofill details. The `?` button links to a detailed [help](./assets/help.md) file.

![Expressway to Exomastery](https://github.com/user-attachments/assets/a577dce7-f8dd-4557-b479-ed68c02ccf00)

### Following the Route

![Route View](https://github.com/user-attachments/assets/3e44b43e-919d-46f9-82ef-fdb0d1a0e19d)

Once your route is plotted, the next waypoint is shown on the **System Name** button — click it to copy that waypoint to your clipboard. In Elite Dangerous bring up the Galaxy Map, paste in the waypoint, and click **Plot route**.

If for some reason your clipboard is empty or contains other stuff that you copied yourself, click the **System Name** button again to re-copy the waypoint.

The progress bar has a Tooltip that provides the number of jumps remaining and distance remaining if those values are known.

### Viewing the Route

![Route Window](https://github.com/user-attachments/assets/37d0080d-30bc-41f1-a992-701474b605ef)

The **Show route** button will open a window showing progress and the details of the plotted route. The current waypoint is hightlighted and progress includes waypoints completed and remaining, distance completed and remaining, jumps and lightyears per hour. For each jump the details include waypoints, distance traveled and remaining, fuel used and remaining, tritium used and remaining, whether to refueld and whether a star is a neutron star or scoopable depending on the type of route being followed.

### CSV Import

Neutron Dancer is very flexible about CSV formats. It requires a column called "System Name" or "system" and will accept any other columns provided. If there are columns for remaining distance or number of jumps it will use those to calculate those values. If there is a column for refueling it will use that too.

### Route Export

The **Export route** button will open a file dialog allowing you to save the current route as a CSV.

### Overlays

This requires the [EDMC Modern Overlay](https://github.com/SweetJonnySauce/EDMCModernOverlay) to be installed, older overlays aren't supported.

Three overlays are available.

1. *Default* displays the next jump in the current route and other details in the ship main window
1. *Galaxy Map* replaces the default frame when in the Galaxy Map and displays just the jump destination
1. *Carrier* displays carrier jump and cooldown timers

Each can be individually enabled and frame size, color, position, background, text alignment etc. are all configurable.

![Route Overlay](https://github.com/user-attachments/assets/bd492595-1cfa-4ac1-aaac-810a42e0cd4a)

The `Default` frame can be further customized with:

- A progress bar showing route progress
- A customizable route details string that can display a wide variety of route information

![Overlay Customization](https://github.com/user-attachments/assets/b86abb00-aba7-44e3-8006-ef32066c53de)

### Chat Commands

This enables management of Neutron Dancer without tabbing out of the game. Simply bring up a chat window and type in `!nd` and a command. Supported commands are:

- `next` – move to the next waypoint
- `previous` (or just `prev`) – move to the previous waypoint
- `copy` – re-copy the next waypoint into the past buffer

### Hotkeys

If you install the [EDMC Hotkeys](https://github.com/SweetJonnySauce/EDMCHotkeys) plugin you can define hotkeys for the `next`, `previous` and `copy` commands.

### Saving State

If you close EDMC, the plugin will save your progress. The next time you run EDMC, it will continue from where you left off and even catch up any progress made while EDMC was inactive.

It also saves ship details and source and destination systems for easy entry.

## Linux Clipboard

This is notoriously variable and problematic. Neutron Dancer tries to find `wl-copy`, `xsel` and `xclip` based on the current session. If it doesn't find anything appropriate it runs _all_ of them that exist. If it can't find any of them it falls back to using the Tk native method.

If you have problems with waypoints not being put into the clipboard you can override all of this by setting an environment variable `EDMC_CLIPBOARD_CLI` to the command you wish to use before running EDMC. e.g.

```shell
export EDMC_CLIPBOARD_CLI="/usr/local/random/xsel --clipboard --input"
/usr/bin/python EDMarketConnector.py
```

If you're using the Flatpak version of EDMC the following are needed to enable the clipboard:

1. Set the environment variable: `EDMC_GALAXYGPS_XCLIP=flatpak-spawn --host --directory=/tmp xclip -selection clipboard`
   `/tmp` can be any suitable working directory
1. Enable a Talk to `org.freedesktop.Flatpak` (under "Session Bus" if using Flatseal)
1. Restart EDMC

## Integrations

Integrates with the [Route Scoop](https://gitlab.com/inutt/edmc-jump-fuel-plugin) plugin so that routes are displayed in it.

## Credits

The biggest thank you must go to [CMDR Spansh](https://www.patreon.com/spansh) for the amazing [Spansh Route Planners](https://spansh.co.uk/plotter).

Also thank you to Indestinate for his superfast [Neutron Plotter](https://neutron.indyhost.org/).

Thank you to [Coriolis](https://coriolis.io) for its [game data](https://github.com/Brighter-Applications/coriolis-data) (originally [EDCD's](https://github.com/EDCD/coriolis-data)), which Neutron Dancer uses for FSD jump range calculations and engineering material costs. Elite Dangerous game data is © Frontier Developments plc.

This code is based on the original [Spansh router](https://github.com/CMDR-Kiel42/EDMC_SpanshRouter) by CMDR Kiel42, [RadarCZ's](https://github.com/RadarCZ/EDMC_SpanshRouter), and [Norohind's](https://github.com/norohind/EDMC_SpanshRouter) forks.

## Suggestions

Please let me know if you have any suggestions or find any bugs by submitting an [issue](https://github.com/dwomble/EDMC-NeutronDancer/issues). I can also be found on the Elite Dangerous Community Developers [edmc-plugins](https://discord.com/channels/164411426939600896/726419472772235306) discord channel.

If you like Neutron Dancer I don't need a coffee, I live in Seattle so I'm plenty caffeinated already, but please give it a ⭐ and consider donating to [CMDR Spansh's patreon](https://www.patreon.com/cw/spansh).

Fly dangerous! o7
