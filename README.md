<img alt="Virgin Modem Status" src="images/logo.svg" width="320">

# Virgin Modem Status

Unofficial Home Assistant integration that reads the DOCSIS event log from a Virgin Media Hub at
`http://192.168.100.1/getRouterStatus`. Its entities are useful in dashboards and automations, for example to restart a misbehaving modem.

- Polls the hub locally with no cloud service and no password
- Shows a problem sensor when the latest event is a known fault (T3/T4 time-outs, partial service, loss of sync and so on)
- Records each new modem event in the Home Assistant logbook and fires an event you can trigger automations from

Requires Home Assistant 2025.2 or newer.

## Installation

### HACS

1. In HACS, add `https://github.com/paganl/Virgin-Modem-Status` as a custom repository (category: Integration) and install **Virgin Modem Status**.
2. Restart Home Assistant.
3. Go to **Settings → Devices & services → Add integration** and search for **Virgin Modem Status**.

### Manual

Copy `custom_components/virgin_modem_status/` into your Home Assistant `config/custom_components/` folder, restart, then add the integration as above.

## Configuration

Setup asks for the hub's **host**. The default is `192.168.100.1`, which is the hub's address in modem mode.

Under **Configure** on the integration you can change the **polling interval**. The default is 90 seconds and the minimum is 30.

## Entities

Entity IDs depend on the device name Home Assistant assigns, so yours may differ.

| Entity | Type | Description |
| --- | --- | --- |
| DOCSIS problem | Binary sensor (problem) | On when the latest DOCSIS event is a known fault. |
| Modem reachable | Binary sensor (connectivity, diagnostic) | Off when the last poll of the hub failed. |
| Last DOCSIS event | Sensor | Text of the latest event. Attributes: `priority`, `level`, `problem` and `recent_events` (the last 10 events, newest first; not stored in history). |
| Last DOCSIS event time | Sensor (timestamp) | When the latest event happened, in Home Assistant's time zone. |

## Events

Each new entry in the modem's log fires a `virgin_modem_status_event` with this data:

```yaml
host: 192.168.100.1
time: "2026-11-30T10:35:05+00:00"
priority: critical # emergency, alert, critical, error, warning, notice, information, debug
level: 3
message: "No Ranging Response received - T3 time-out"
problem: true
```

Entries that are already in the log when Home Assistant starts are not fired again.

## Example automation

```yaml
automation:
  - alias: Power-cycle the Virgin hub on DOCSIS trouble
    triggers:
      - trigger: state
        entity_id: binary_sensor.virgin_modem_docsis_problem
        to: "on"
        for: "00:02:00"
    actions:
      - action: switch.turn_off
        target:
          entity_id: switch.virgin_modem_plug
      - delay: "00:00:20"
      - action: switch.turn_on
        target:
          entity_id: switch.virgin_modem_plug
```

To include the latest event in a notification, use `{{ states('sensor.virgin_modem_last_docsis_event') }}`.

## Troubleshooting

- **Cannot connect:** check that `http://192.168.100.1/getRouterStatus` opens from the network your Home Assistant host is on.
- **Entities unavailable:** see **Settings → System → Logs** for messages from `custom_components.virgin_modem_status`. If the hub is slow to respond, raise the polling interval.
- **Diagnostics:** download them from the integration's ⋮ menu. MAC addresses are removed from event messages.

## Upgrading from 0.2.x

- The *Modem reachable*, *Last DOCSIS event* and *Last DOCSIS event time* entities keep their IDs.
- *DOCSIS problem* is new. Earlier versions of this README described a `docsis_healthy` sensor, but the code never created it.
- *Last DOCSIS event time* is now a timestamp, not text.
- Event messages no longer include the trailing `;CM-MAC=…;CMTS-MAC=…` details.
- The `priority` attribute is now a name such as `critical`. Earlier versions treated a higher DOCSIS level as more severe, which is the wrong way round.

## Disclaimer

This integration is unofficial and provided as-is. Virgin Media may change or remove the `getRouterStatus` endpoint at any time. All requests stay on your local network.

## License

MIT
