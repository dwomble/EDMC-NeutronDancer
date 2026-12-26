# EDMC-NeutronDancer Changelog

## v4.1.0 2026-12-30

### New Features

* The [EDGIS Neutron Plotter](https://edgis.elitedangereuse.fr/?tool=route), that supports coordinates as well as stars and that#@ has an optional fuel check which adds the scoop stops a route needs and refuses a route that would strand the ship (thanks [aymeric45](https://github.com/aymeric45))
* Added some optimizations to the Safety Dancer
  * Refuels at a neutron star with a scoopable star beside it, rather than detouring to a scoopable star and back
  * Non-neutron jumps now also use the ship's range for the fuel it's carrying, which grows as the tank empties
* Plugin setting to personalize your list of routers (there are 15 in total)
* The progress display shows the estimated time of arrival as `{et}` for custom layouts

### Changes

* All plotters now just use ship to determine required parameters instead of a mix of manual entry and calculated values
* The two clipboard copy checkboxes are now one setting (the default is Both):
  * Never
  * After an FSD jump
  * On opening the Galaxy Map
  * Both
* Route following, clipboard and plotting improvements (thanks [aymeric45](https://github.com/aymeric45))
  * Plotters' source system is filled in with your current system, or the carrier's for the Fleet Carrier plotter
  * Copies to the clipboard are always the next system to jump to, so on body and trade routes it's the next system rather than the one you're in
  * The `!nd next` and `!nd prev` commands and hotkeys copy the new waypoint, when copying after a jump is enabled
  * Opening the Galaxy Map copies once, so a system copied while in the map isn't overwritten
  * Overlay alerts follow the system you're in, and the refuel alert clears as soon as the tanks are full
  * Routes are exported as UTF-8, as they're imported
  * A plot that's cancelled or replaced by a newer one no longer shows its route or error
* Jump metrics (jumps per hour, distance per hour etc.) now ignore slow outlier jumps
* Neutron routes now show a notification if the ship has no fuel scoop
* Loading the help page is now threaded for better performance

### Bug Fixes

* Route and save fixes (thanks [aymeric45](https://github.com/aymeric45))
  * Fixed route progress being lost on jumps to systems between waypoints, and on every jump of a body route
  * Fixed routes that visit a system twice jumping back to the first visit
  * Fixed a refitted ship's new loadout being overwritten by the old one on a ship swap or exit
  * Fixed a misleading "no response" error when a route server returns an error page instead of its usual reply
  * Fixed a save that fails part way leaving a cut-short route or ship file
  * Preload busy animation images to prevent delay on first plot
* Notices colors now honor the theme colors
* Fixed safety dancer data download error scenario
* Ships with the same name or ident are listed separately in the ship menus, with their type and if necessary their id added to tell them apart

## v4.0.0 2026-12-04

### New Features

* An entirely new, local plotter (`Safety Dancer`) that uses cached Spansh galaxy data to plot routes (must be enabled in preferences)
* Support for the new *Beam* algorithm of the Spansh Galaxy Plotter
* The new Spansh Engineer router. Implementation includes a per-ship plan stored across restarts; material cost and effects; and  unlocked engineers

### Changes

* Remembers which ship you're plotting for over restarts and between plot types
* Route type and ship name are included in the suggested filename when exporting a route
* Fuel reserve is validated against ship fuel capacity
* Improved CSV loading and saving to better identify and handle various route types
* Trigger update check when enabling pre-release downloads

### Bug Fixes

* Stopped duplicate entries and placeholders from appearing in dropdown menus
* Fixed a route cancelation timing bug
* FIxed a small theme issue with the Neutron Plotter's "via" rows

## v3.0.0 2026-11-09

### New Features

* Added Indestinate's [IndyHost Neutron Plotter](https://neutron.indyhost.org/), superfast and easy to use
* Copying of next jump to clipboard after FSD Jump to workaround delayed updates on Linux (thanks [dmarcuse](https://github.com/dmarcuse))
* Options to enable/disable copying to clipboard on FSD Jump and/or on Galaxy Map (thanks [dmarcuse](https://github.com/dmarcuse))
* Option to automatically install pre-release versions (disabled by default)
* Plugin reordering from `th` library

### Changes

* Implemented a workaround for entering the Galaxy Map not generating a dashboard event when on foot

### Bug Fixes

* Fixed an autocompleter bug that was creating blank windows on game startup in some situations
* Fixed bug where EDMC window sometimes didn't grow to fit when form display changed
* Fixed missing next jump tooltip details
* Fixed bug where current system wasn't always added to the top of the source systems menu

## v2.1.2 2026-10-06

### Changes

* The API now emits a  event when a route is plotted or cancelled.

### Bug Fixes

* Found an edge case where ships weren't being identified on startup.

## v2.1.1 2026-09-16

### Bug Fixes

* Fixed bug with saving carrier data

## v2.1.0 2026-09-15

### New Features

* Added an experimental Boxel Surveyor route type
* Added an api interface so plugins like Root Scoop will be able to show Neutron routes

### Changes

* Finally made it so current ship appears in Galaxy plotter on first login (famous last words)
* Made session queries more responsive to Spansh delays
* Added a default star icon on routes

### Bug Fixes

* Fixed carrier cooldown timing error

## v2.0.1 2026-08-28

### Bug Fixes

* Fixed bug in overlay processing that caused it to not show distances etc.
* Fixed a timeout issue when Spansh is busy
* Fixed issue where the autoupdate didn't clear out old files which could cause conflicts

## v2.0.0 2026-08-25

### New Features

* Added support for directly plotting:
  * Road to Riches
  * Exobiology (Expressway to Exomastery)
  * Trade Routes
  * Tourist Routes
  * Fleet Carrier Routes
* Added "Via" hops to the Neutron plotter, and migrated the Tourist plotter's stop list to the same +/- row UI
* Next stop button, tooltip, and overlay support route-specific metrics
* Made the directory for importing and exporting routes configurable in the preferences
* Carrier routes track speed and distance
* Road to Riches, Exobiology, and Trade routes track credits

### Changes

* Refactored the plot UI and plot initiation to support more route types
* Refactored ship loadout storage to be more efficient
* Ensured that on login the current ship is added to the ships dropdown list

### Bug Fixes

* Fixed bug with autocompleter dropdown being behind the main EDMC window if "always on top" is enabled.

## v1.10.0 2026-07-25

### New Features

* Added customizable progress text to overlay
* Added optional progress bar to the jump overlay
* Refuel reminder is automatically removed once you've refueled
* Added alert overlays for Refuel and Neutron boost

### Changes

* Checking for new versions is now done at most daily to prevent GitHub API overload
* Stop copying "End of the Road" to the clipboard
* Modified to use EDMC dynamic themes
* Added more unittests
* Improved and updated `help.md` and `README.md` documentation

### Bug Fixes

* Improved tracking of jump statistics
* Corrected miscalculation of jumps to refuel

## v1.9.0 2026-04-24

### Changes

* Added route icon to indicate neutron star
* Added waypoint progress to next stop button
* Now (re-)copies next jump to clipboard on entry to Galaxy Map
* If a route is cleared once completed the source and destination are reversed
* Improved release build process to include `virustotal`
* Updated `github` automated unit tests to exclude slow tests
* Added `flake8` checks to `github` automated unit tests

### Bug Fixes

* Addressed failure to pickup changes to source and destination if not matched with dropdown list
* Fixed bug where source or destination could be incorrectly reported in the busy frame
* Made the router handle cargo changes more intelligently
* Fix for [Issue 35](https://github.com/dwomble/EDMC-NeutronDancer/issues/35) fuel reserve not being sent correctly to Spansh
* Fix for [Issue 40](https://github.com/dwomble/EDMC-NeutronDancer/issues/40) error accessing jumpcount value

## v1.8.1 2026-03-11

### Bug Fixes

* Hotfix for Linux clipboard [Issue 23](https://github.com/dwomble/EDMC-NeutronDancer/issues/23)

## v1.8.0 2026-03-09

### New Features

* Overlay improvements [Issue 24](https://github.com/dwomble/EDMC-NeutronDancer/issues/24)
  * Added carrier jump countdown and cooldown overlay
  * Added configuration option to not display the cooldown popup
  * Added Galaxy Map route overlay
  * Made overlays UI context sensitive

* Hotkey support
  * Added support for next, previous and copy to clipboard Hotkeys using the [EDMC Hotkeys](https://github.com/SweetJonnySauce/EDMCHotkeys) plugin [Issue 13](https://github.com/dwomble/EDMC-NeutronDancer/issues/13)

### Bug Fixes

* Hopefully fixed cooldown popup notice problem on Linux [Issue 25](https://github.com/dwomble/EDMC-NeutronDancer/issues/25)
* Further reworked Linux clipboard to try every possible combination [Issue 23](https://github.com/dwomble/EDMC-NeutronDancer/issues/23)
* Fixed problem with old overlay breaking the plugin [Issue 21](https://github.com/dwomble/EDMC-NeutronDancer/issues/21)
* Reworked offset (step) calculations to address inconsistencies

## v1.7.0 2026-02-12

### New Features

* Added `!nd` chat commands for `next`, `previous`, and `copy`. [Issue 14](https://github.com/dwomble/EDMC-NeutronDancer/issues/14)
* Added overlay support [Issue 6](https://github.com/dwomble/EDMC-NeutronDancer/issues/6)

### Changes

* Lots of test suite enhancements.
* Test suite now runs live neutron and galaxy plots and compares the results against direct routes from Spansh

### Bug Fixes

* Addressed change to Spansh api that caused boost multiplier to be ignored [Issue 16](https://github.com/dwomble/EDMC-NeutronDancer/issues/16)
* Fixed error parsing Road to Riches files [Issue 17](https://github.com/dwomble/EDMC-NeutronDancer/issues/17)

## v1.6.2 2026-01-21

### Changes

* Improved layout especially for dark mode
* Switched up the busy animation
* Improved handling of src & dest systems between Neutron and Galaxy plotters
* Added current system at the top of the source dropdown

### Bug Fixes

* Ensured current system is always set and saved [Issue 11](https://github.com/dwomble/EDMC-NeutronDancer/issues/11)
* Fixed runtime with changing optionmenu menu items that occurred in dark mode

## v1.6.1 2026-01-18

### Bug fixes

* Removed erroneous import statement

## v1.6.0 2026-01-16

### New Features

* Improved fleetcarrier support with jump cooldown notification
* More detailed help
* Added a refuel reminder icon

### Bug Fixes

* Fixed error with displaying booleans on imported routes [Issue 8](https://github.com/dwomble/EDMC-NeutronDancer/issues/8)
* Yet another go at Linux copy to clipboard [Issue 8](https://github.com/dwomble/EDMC-NeutronDancer/issues/8)
* Made ship menus update dynamically

## v1.5.3 - 2026-01-03

### Bug fixes

* Fixed bug with True/False vs 1/0 which confused the API.

## v1.5.2 - 2026-01-03

### Bug fixes

* Fixed typo that caused Galaxy Plotter to use the Neutron Plotter's destination

## v1.5.1 - 2025-12-31

### Bug Fixes

* Fixed galaxy router error in dark mode when ships hadn't been switched
* Addressed more dark and transparent mode craziness

## v1.5.0 - 2025-12-30

### New Features

* Spansh Galaxy Plotter [Issue #3](https://github.com/dwomble/EDMC-NeutronDancer/issues/3)
* Route export to CSV
* Progress bar [Issue #4](https://github.com/dwomble/EDMC-NeutronDancer/issues/4)
* Jump and distance per hour progress statistics
* Accurate ship range calculation

### Changes

* Modified to determine supercharge multiplier via the Caspian's v2 FSD rather than just the ship [Issue #2](https://github.com/dwomble/EDMC-NeutronDancer/issues/2)
* Refactored route and ship data to support new functionality
* Modified updater to check the latest release tag instead of the version file in the master
* Made the route window highlight the current jump location
* Switched to treeview plus for improved route window text formatting
* Added progress summary to the route window
* Modified so clicking on a system in the route window copies that system name to the clipboard
* Added tooltips for previous & next waypoint
* Added a busy view while plotting

## v1.0.0 - 2025-12-23

### Changes

* Switched to a threaded implementation for the Spansh plot calls
* Modified to support just about any CSV as long as it has a system name column
* The UI now works properly with transparent and dark modes
* Code cleanup and consistency improvements
* Modified the update checker to work asynchonrously to not delay EDMC startup

## v0.5.0 - 2025-12-18

## New Features

* Added distance remaining to the system tooltip
* Switched copy to clipboard to Tk's native for all platorms
* Improved validation and error reporting for plot entry form
* Enabled auto-updating

## Changes

* Improved plot entry data validation and error reporting

## v0.4.0 - 2025-12-15

### New Features

* Added CSV importing of various formats

### Bug Fixes

* Fixed Linux copy to clipboard

## v0.3.1 - 2025-12-14

### Bug Fixes

* Fixed the updater and version identification

## v0.3.0 - 2025-12-13

### Changes

* Manual updater implemented
* Added current system to source menu list
* Update source system after jump onboard a carrier
* Added jumps remaining to the route view

## v0.2.0 - 2025-12-12

### Changes

* Work on the autoupdater

### Bug Fixes

* Autocreation of data directory
* Clearing of placeholder text on click

## v0.1.0 – 2025-12-12

### New Features

* Support for Caspian's 6x jump multiplier

### Changes

* Largely rewritten
* UI has been updated
* Does not currently support csv import or export
* Does not currently support fleetcarrier or roadtoriches
