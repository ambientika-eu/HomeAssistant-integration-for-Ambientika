"""Platform for climate control integration."""

from __future__ import annotations

from ambientika_py import FanSpeed, HumidityLevel, OperatingMode

from homeassistant.components.climate import ClimateEntity
from homeassistant.components.climate.const import (
    ClimateEntityFeature,
    HVACMode,
    HVACAction,
    FAN_LOW,
    FAN_MEDIUM,
    FAN_HIGH,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
# from homeassistant.util.percentage import (
# ordered_list_item_to_percentage,
# percentage_to_ordered_list_item,
# )

from .compat import is_compat_member, strict_enum_lookup, writable_members
from .const import (
    DOMAIN,
    LOGGER,
    # ORDERED_NAMED_FAN_SPEEDS,
    # ORDERED_NAMED_HUMIDITY_LEVELS,
)
from .entity import AmbientikaEntity
from .hub import AmbientikaHub
from .logic import snake
from .unique_ids import unique_id

FAN_SPEED_AMBIENTIKA_TO_HVAC = {
    FanSpeed.Low: FAN_LOW,
    FanSpeed.Medium: FAN_MEDIUM,
    FanSpeed.High: FAN_HIGH,
}
FAN_SPEED_HVAC_TO_AMBIENTIKA = {
    value: key for key, value in FAN_SPEED_AMBIENTIKA_TO_HVAC.items()
}
HUMIDITY_LEVEL_TO_INT = {
    HumidityLevel.Dry: 1,
    HumidityLevel.Normal: 2,
    HumidityLevel.Moist: 3,
}
HUMIDITY_INT_TO_LEVEL = {value: key for key, value in HUMIDITY_LEVEL_TO_INT.items()}


def _operating_mode_name(preset_mode: str) -> str | None:
    """Return the operating mode for a preset key ("manual_heat_recovery")."""
    return next(
        (
            mode.name
            for mode in writable_members(OperatingMode)
            if snake(mode.name) == preset_mode
        ),
        None,
    )


def _number(value) -> float | int | None:
    """Return a measured value only if it is a real number."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return value


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create the `climate` entities for each device."""
    hub: AmbientikaHub = _hass.data[DOMAIN][entry.entry_id]

    # TODO: should we not mount the slave devices?
    # The hub has read the status of every unit before the entities are created.
    async_add_entities(AmbientikaClimate(device, hub) for device in hub.devices)


class AmbientikaClimate(AmbientikaEntity, ClimateEntity):
    """Representation of an Ambientika device."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_translation_key = "climate"
    _attr_max_humidity = 3
    _attr_min_humidity = 1
    # _attr_icon = "mdi:air-conditioner"
    # _attr_device_class = "climate"

    @property
    def unique_id(self) -> str:
        """Return a unique ID."""
        return unique_id(self._device.serial_number, "climate")

    @property
    def supported_features(self) -> ClimateEntityFeature:
        """Returns the features supported by this device."""
        return (
            ClimateEntityFeature.TARGET_HUMIDITY
            | ClimateEntityFeature.FAN_MODE
            | ClimateEntityFeature.PRESET_MODE
            | ClimateEntityFeature.TURN_ON
            | ClimateEntityFeature.TURN_OFF
        )

    @property
    def is_on(self) -> bool | None:
        """Return true if device is on."""
        if not self._status:
            return

        return (self._view or self._status)["operating_mode"] != OperatingMode.Off

    @property
    def fan_modes(self) -> list[str] | None:
        """Return the list of available fan modes."""
        # Night and Turbo are chosen by the unit itself and cannot be set.
        return [
            FAN_SPEED_AMBIENTIKA_TO_HVAC[fan_speed]
            for fan_speed in writable_members(FanSpeed)
            if fan_speed in FAN_SPEED_AMBIENTIKA_TO_HVAC
        ]

    @property
    def fan_mode(self) -> str | None:
        """Returns the current fan mode."""
        if not self._status:
            return

        fan_speed = self._status["fan_speed"]
        if fan_speed in FAN_SPEED_AMBIENTIKA_TO_HVAC:
            return FAN_SPEED_AMBIENTIKA_TO_HVAC[fan_speed]
        # Read-only step reported by the unit (night, turbo).
        name = getattr(fan_speed, "name", None)
        return name.lower() if name and name != "None" else None

    @property
    def native_temperature_unit(self) -> str:
        """Return the temperature unit."""
        return UnitOfTemperature.CELSIUS

    # Home Assistant up to 2026 reads temperature_unit and current_temperature,
    # newer versions read the native_ names. The entity provides both.
    temperature_unit = native_temperature_unit

    @property
    def preset_modes(self) -> list[str] | None:
        """Returns the list of available operating modes."""
        # Presets use the state keys of the mode select, so they are translated.
        return [snake(mode.name) for mode in writable_members(OperatingMode)]

    @property
    def preset_mode(self) -> str | None:
        """Returns the current operating mode."""
        if not self._status:
            return

        mode = (self._view or self._status)["operating_mode"]
        if is_compat_member(OperatingMode, mode) and mode.name == "None":
            return None
        return snake(mode.name)

    @property
    def current_humidity(self) -> int | None:
        """Return the current humidity."""
        if not self._status:
            return

        return _number((self._view or self._status)["humidity"])

    @property
    def target_humidity(self) -> int | None:
        """Return the target humidity."""
        if not self._status:
            return

        return HUMIDITY_LEVEL_TO_INT.get(self._status["humidity_level"])

    @property
    def native_current_temperature(self) -> float | None:
        """Return the current temperature."""
        if not self._status:
            return

        return _number((self._view or self._status)["temperature"])

    current_temperature = native_current_temperature

    @property
    def hvac_modes(self) -> list[HVACMode]:
        """List the valid HVAC modes."""
        return [HVACMode.OFF, HVACMode.FAN_ONLY]

    @property
    def hvac_mode(self) -> HVACMode | None:
        """Set the HVAC operating mode. Does nothing for this device."""
        if not self._status:
            return

        if (self._view or self._status)["operating_mode"] == OperatingMode.Off:
            return HVACMode.OFF
        else:
            return HVACMode.FAN_ONLY

    @property
    def hvac_action(self) -> str | None:
        """Return the current HVAC action."""
        if not self._status:
            return

        if (self._view or self._status)["operating_mode"] == OperatingMode.Off:
            return HVACAction.OFF
        else:
            return HVACAction.FAN

    async def async_set_hvac_mode(self, hvac_mode: HVACMode):
        """Set the new HVAC Mode."""
        if not self._status:
            return

        if hvac_mode == HVACMode.OFF:
            await self.async_set_device(operation_mode="Off")
        else:
            await self.async_set_device(operation_mode="Auto")

    async def async_set_preset_mode(self, preset_mode: str):
        """Set the fan operation mode."""
        if not self._status:
            return

        operation_mode = _operating_mode_name(preset_mode)
        if operation_mode is None:
            LOGGER.error("Unknown operating mode %r", preset_mode)
            return

        await self.async_set_device(operation_mode=operation_mode)

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        """Set the fan mode."""
        if not self._status:
            return

        await self.async_set_device(fan_mode=fan_mode)
        # self.async_write_ha_state()

    async def async_set_humidity(self, humidity: int) -> None:
        """Set the humidity."""
        if not self._status:
            return

        await self.async_set_device(humidity=humidity)

    async def async_turn_on(self) -> None:
        """Turn device on."""
        if not self._status:
            return

        await self.async_set_hvac_mode(hvac_mode=HVACMode.FAN_ONLY)

    async def async_turn_off(self) -> None:
        """Turn device off."""
        if not self._status:
            return

        await self.async_set_hvac_mode(hvac_mode=HVACMode.OFF)

    async def async_set_device(
        self,
        fan_mode: str | None = None,
        operation_mode: str | None = None,
        humidity: int | None = None,
    ) -> None:
        """Make changes to the device."""
        if not self._status:
            return

        # Only the values named here are set. The hub fills in the others from
        # the status of the unit and never sends a value the cloud does not
        # accept (fan step Night or Turbo, unknown values).
        values = {}
        if operation_mode:
            target_mode = strict_enum_lookup(OperatingMode, operation_mode)
            if target_mode is None:
                LOGGER.error("Unknown operating mode %r", operation_mode)
                return
            values["operating_mode"] = target_mode
        if fan_mode:
            if fan_mode not in FAN_SPEED_HVAC_TO_AMBIENTIKA:
                LOGGER.error("Unknown fan mode %r", fan_mode)
                return
            values["fan_speed"] = FAN_SPEED_HVAC_TO_AMBIENTIKA[fan_mode]
        if humidity:
            target_humidity = HUMIDITY_INT_TO_LEVEL.get(int(humidity))
            if target_humidity is None:
                LOGGER.error("Unknown humidity level %r", humidity)
                return
            values["humidity_level"] = target_humidity
        if not values:
            return
        # The hub reads the unit again after the command, and all its entities
        # show what it reports then.
        await self._hub.async_command(self._device, values)
