from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (
    CONF_COUNTRY,
    CONF_REGION,
    PROPERTY_DEFINITIONS,
    READABLE_PROPERTIES,
)
from .coordinator import MovaLitterboxCoordinator

DEVICE_INFO_TO_REDACT = {
    "accessToken",
    "access_token",
    "birthDate",
    "customName",
    "deviceId",
    "device_id",
    "did",
    "email",
    "id",
    "mac",
    "masterUid",
    "name",
    "nickName",
    "password",
    "petAvatar",
    "petId",
    "petName",
    "refreshToken",
    "refresh_token",
    "serialNo",
    "serialNumber",
    "serial_no",
    "serial_number",
    "sn",
    "token",
    "uid",
}
REDACTED_PROPERTY_IDS = {
    (1, 5),  # Serial number
    (3, 6),  # Do Not Disturb schedule
}


def _describe_schema(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _describe_schema(item) for key, item in value.items()}
    if isinstance(value, list):
        item_schemas = [_describe_schema(item) for item in value]
        if not item_schemas:
            return {"type": "list", "items": None}
        if all(schema == item_schemas[0] for schema in item_schemas[1:]):
            item_schema = item_schemas[0]
        else:
            item_schema = item_schemas
        return {"type": "list", "items": item_schema}
    if value is None:
        return "null"
    return type(value).__name__


def _build_property_diagnostics(
    coordinator: MovaLitterboxCoordinator,
) -> list[dict[str, Any]]:
    data = coordinator.data or {}
    properties = data.get("properties", {})
    results = {
        (result.get("siid"), result.get("piid")): result
        for result in coordinator.client.last_property_results
    }

    diagnostic_properties = []
    for siid, piid in READABLE_PROPERTIES:
        key, name, writable = PROPERTY_DEFINITIONS[(siid, piid)]
        result = results.get((siid, piid), {})
        value = result.get("value", properties.get((siid, piid)))
        has_value = value is not None
        if (siid, piid) in REDACTED_PROPERTY_IDS:
            value = "**REDACTED**" if has_value else None

        diagnostic_properties.append(
            {
                "siid": siid,
                "piid": piid,
                "key": key,
                "name": name,
                "writable": writable,
                "returned": (siid, piid) in results,
                "has_value": has_value,
                "result_code": result.get("code"),
                "value": value,
            }
        )
    return diagnostic_properties


async def async_get_config_entry_diagnostics(
    _hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    del _hass
    coordinator: MovaLitterboxCoordinator = entry.runtime_data
    data = coordinator.data or {}

    diagnostics = {
        "config": {
            "domain": entry.domain,
            "version": entry.version,
            "region": entry.data.get(CONF_REGION),
            "country": entry.data.get(CONF_COUNTRY),
        },
        "device_info": async_redact_data(
            coordinator.device_info, DEVICE_INFO_TO_REDACT
        ),
        "requested_property_ids": [
            {"siid": siid, "piid": piid} for siid, piid in READABLE_PROPERTIES
        ],
        "properties": _build_property_diagnostics(coordinator),
        "payload_schemas": {
            "pet_info": _describe_schema(coordinator.pet_info),
            "visit_summary": _describe_schema(data.get("visit_summary")),
            "consumables": _describe_schema(data.get("consumables")),
            "visit_details": _describe_schema(data.get("visit_details")),
        },
    }
    return diagnostics
