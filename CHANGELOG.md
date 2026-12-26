# Changelog

## 1.7.0b5 – 2026-12-26 (beta)

- Messages under **Settings > Repairs** (11 languages): the filter of a Master or standalone unit needs cleaning. After cleaning, the message resets the filter counter. Slaves get no message, because the cloud cannot clear their counter.
- Two more messages, off unless switched on under Configure > Messages: a unit has had no connection for more than 30 minutes, and no data from the Ambientika cloud for more than 15 minutes. All messages go away by themselves.
- Every message that appears or goes away fires the event `ambientika_alert`, for notifications on the phone. A message that is still open after a restart of Home Assistant or a reload of the integration is not announced a second time, and an event that comes up while Home Assistant is starting waits until automations listen.
- Firmware version of the controller on the device page, and a diagnostic sensor "Firmware" with the versions of the radio module as attributes, for units whose versions the cloud names. The cloud is not asked more often for this.
- The idea for the messages and the firmware versions comes from [Ambientika Plus](https://github.com/trapassati/ambientika-plus) by Andrea Saino (MIT). Thank you!
- Humidity level (11 languages): the select and the sensor show the threshold of the humidity alarm with each level – Dry (40 %), Normal (60 %), Moist (75 %). Only the texts change; the states `dry`, `normal` and `moist` stay the same, so automations are not affected (#3).
- "Humidity Level" is now called "Humidity Threshold" (11 languages): the select, the sensor and the numeric sensor. The value is the threshold of the humidity alarm, not a measured humidity. Only the names change; the entity IDs of existing installations stay the same, newly added units get IDs based on the new name (#3).

## 1.6.1 – 2026-12-19

Climate entity

- The climate entity no longer reports an HVAC action. It only repeated the HVAC mode (off / fan), so the tile card showed both, for example "Fan (Fan only) - Auto". Thanks to @Cm-8 (#1).

Texts

- Radon option text (11 languages): NeuraCell-X now "controls the fans so that an overpressure zone builds up in the room" – same wording as website and web app, without mode, fan step or priority.

Entities, entity IDs and unique IDs are unchanged. An automation or card that reads the attribute `hvac_action` of the climate entity no longer gets a value; use the HVAC mode or the "Mode" select instead. Going back to 1.6.0 is possible at any time.

## 1.6.0 – 2026-11-23

The integration now works like the Ambientika MQTT Bridge: the same values, the same rules, the same options.

New entities per unit

- Select entities for the mode, the fan speed, the humidity level and the sensitivity of the dusk sensor (off, low, high).
- Sensors for temperature and humidity, and their averages over a sliding window (30 minutes by default).
- Sensors for what the unit reports: mode, fan speed, humidity level, dusk sensor sensitivity, last mode.
- Diagnostics: the unit's own mode and filter status ("raw"), device role, zone, last status packet, failed readings. Disabled until switched on: filter reset status, humidity raw, and a number next to every text value for long-term statistics.

Changed

- Temperature and humidity pass a plausibility check: a single impossible reading (for example 6 % between 55 and 70 %) is held back, a saturated humidity sensor (above 100 %) reads 100 %. This also applies to the values of the climate entity.
- A Slave is shown with the mode of its zone Master, like in the Ambientika app. Its own value is in "Mode raw".
- A unit keeps its last values until three readings in a row have failed. Up to 1.5 a single failed reading made it unavailable.
- The filter reset is sent to the unit and to the Master of its zone and checked against the status of the unit. A filter that already reads good is not reset. The attributes of the button say what the reset does on this unit.
- Commands for the same unit within 0.8 seconds are sent in one call.
- Every command sends the sensitivity of the dusk sensor along as the unit reported it. For this the integration uses ambientika_py 0.0.6.
- "Night Alarm" is named "Night Mode" and has a moon icon. It is the same entity with the same entity ID.

NeuraCell-X

- Radon protection: while a radon sensor you choose is at or above the threshold, every unit runs in Intake; afterwards every unit gets back the mode it had before.
- Dew-point control: while a block entity is on (or four sensors show that ventilating would bring moisture in), the selected units are switched off; afterwards they get their modes back. Radon protection has priority.
- The sources are Home Assistant entities, or the radon meter and the dew-point controller in the Ambientika cloud. Without a source nothing happens and no entities are added.

Options

- Settings → Devices & services → Ambientika → Configure, on three pages. General: reading interval, failed readings until a unit is unavailable, time to collect commands, window and hysteresis of the averaged values (also per unit), and recording the filter maintenance of Slaves. Two more pages for NeuraCell-X.

Entity IDs and unique IDs of the existing entities are unchanged; the new entities are added. Going back to 1.5.1 is possible: the new entities then show as unavailable and can be deleted.

## 1.5.1 – 2026-11-20

Icon and logo

- The integration ships its own icon and logo in the folder `brand`, for the light and the dark theme. Home Assistant shows them wherever the integration appears, for example in the list of integrations and in the setup dialog.

Functions, entities, entity IDs and unique IDs of existing installations are unchanged. Going back to 1.5.0 is possible at any time.

## 1.5.0 – 2026-11-18

Setting up again

- When the integration was deleted and is set up again, its entities take over the entries Home Assistant kept of the earlier setup, also of a setup made with version 1.2 or older. They come back with their entity IDs; current Home Assistant versions also bring back the names, icons, areas and labels you gave them. Home Assistant keeps these entries for 30 days.
- Two units that carry the same name in the Ambientika app get new entities in that case, apart from the climate entity.

Installation

- The README describes the installation with the Marketplace of Home Assistant 2026.11 and newer and with HACS for older versions, and the switch from the previous repository for both.

Functions, entities, entity IDs and unique IDs of existing installations are unchanged. Going back to 1.4.1 is possible at any time.

## 1.4.1 – 2026-11-18

Languages

- The setup dialog, the names of the entities and the states of air quality and filter status are shown in nine more languages: Czech, Danish, Dutch, French, Italian, Polish, Portuguese (Portugal), Spanish and Swedish. English and German stay as they are.
- Home Assistant picks the language from its own settings. Existing installations keep their entity IDs; a new installation builds them from the names in its language.

Functions, entities, entity IDs and unique IDs of existing installations are unchanged. Going back to 1.4.0 is possible at any time.

## 1.4.0 – 2026-11-17

One reading per unit

- The status of a unit is read once every 30 seconds and shared by all its entities: two requests per unit and minute. The values of the climate entity now arrive every 30 seconds, like those of the sensors.
- At the start the integration signs in once and reads the status of every unit once.
- Updating several entities of a unit with `homeassistant.update_entity` asks the cloud once for that unit.

Reliability

- A request the cloud accepts but does not answer ends after 20 seconds. That unit is shown as unavailable until it answers again; the other units are read on time.
- A unit that stops answering, for example because it is switched off, is reported in the log once.

Entities, entity IDs, unique IDs and names are unchanged. Going back to 1.3.0 is possible at any time.

## 1.3.0 – 2026-11-17

Unique IDs

- The unique IDs of all entities are built from the serial number of the unit. Existing entities are moved automatically at the first start with this version: entity IDs, your own names and icons, areas, hidden and disabled entities, dashboards, automations and the history stay as they are.
- Two units with the same name: both get all their entities.
- Renaming a unit in the app: the device takes the new name, the entities stay.

Reliability

- Home Assistant started while the Ambientika cloud could not be reached (for example after a power cut, when the router is not up yet): the integration tries again by itself until the cloud answers.
- The sign-in of the Ambientika cloud expires after a while. The integration signs in again by itself.
- If the cloud does not accept user name and password, Home Assistant shows this as the reason.
- An account that is already set up cannot be added a second time.
- The setup dialog tells a wrong password apart from a cloud that cannot be reached.
- Adapted to the interfaces of current Home Assistant versions (connection class of the setup dialog, temperature properties of the climate entity).

Names

- The climate entity is named like the unit ("Flur"). The filter reset button has a name of its own ("Flur Filter Reset").
- The entity IDs of an existing installation do not change. A new installation gets `climate.flur` and `button.flur_filter_reset`.
- While the status of a unit cannot be read, its binary sensors are shown as unavailable like its other entities.

Note

- Do not go back to 1.2.x after this update without a backup: the old version does not know the new IDs and creates all entities a second time.

## 1.2.1 – 2026-11-16

- Repository maintained by Südwind GmbH under `ambientika-eu`; README rewritten (supported devices, entities, installation, switching from the previous repository).
- Setup dialog: explains that the Ambientika app credentials are used.
- Unified integration name "Ambientika for Home Assistant".

## 1.2.0 – 2026-11-11

- Support for the fan speeds Night and Turbo reported by the Ambientika cloud; every unit is set up with all of its entities.
- Changing the fan speed in SMART mode keeps the SMART mode.
- With an unknown value from the cloud, the entity is shown as unavailable until the next update.
- Entity IDs and unique IDs unchanged.
