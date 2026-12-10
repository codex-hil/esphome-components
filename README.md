# esphome-components

Public ESPHome external components for MODULIQ and Sinara.
The earlier component collection remains on
[`feature/mixed-signal-head`](https://github.com/codex-hil/esphome-components/tree/feature/mixed-signal-head)
and [`collection/initial-import`](https://github.com/codex-hil/esphome-components/tree/collection/initial-import).
This `main` branch provides the Sinara Sampler driver and shared GPIO endpoint.

## Sinara Sampler

The ADC uses **hardware FPGA SPI plus a local CNV pulse/conversion/read queue**.
PGIA gain programming uses GPIO bitbang. The previous ADC bitbang backend is
rejected. One capture returns all eight signed16 channels with gain/reference
conversion; incomplete results publish NaN and stop acquisition.

```yaml
external_components:
  - source:
      type: git
      url: https://github.com/codex-hil/esphome-components
      ref: main  # Pin the tested commit for deployment.
    components: [sinara_fpga, sinara_sampler]
```

Examples: [STM](examples/sinara-sampler-hardware-stm_ecp5.yaml),
[Kasli](examples/sinara-sampler-hardware-kasli.yaml).
They require compatible SCF5 gateware and reviewed platform pin directions;
the shipped logical profiles deliberately remain unreviewed.
[Usage, migration and hardware limitations](docs/sinara-sampler.md).

**ESPHome host transport and native BSP/runtime integration are separate.**
Native STM32/Kasli ESPHome runtime and physical Sampler testing remain pending.

## Reproduce software checks

Requires Linux, Python 3.12+, Git, a C++20 compiler and Cargo.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-sinara-test.txt
PATH="$PWD/.venv/bin:$PATH" bash scripts/test-sinara.sh
```

Tests cover the hardware capture client, actual MiSoC SPI/CNV waveforms,
ESPHome2026.9.0 validation/codegen and generated component C++ syntax.
All ADC values and waveforms are synthetic. No physical ports or boards are
accessed. [Current results](reports/sampler-hardware-20261210.json).

Licenses: [GPL-3.0-only for C++ runtime; MIT for Python/Rust/docs](LICENSE.md).

## Sinara Urukul

[Urukul CPLD8 support and STM/Kasli pinmux](support/sinara-urukul): Python host
code, portable Migen pinmux, simulation examples and offline tests. This is
controller integration support, not a native ESPHome C++ component. No hardware
validation or DDS/frequency/RF-enable support is claimed.

## Native ZeroTier on ESP32-P4

[External component and configuration](docs/zerotier.md),
[example YAML](examples/zerotier-p4-ethernet.yaml),
[HIL results and remaining checks](docs/zerotier-blockers.md).
The ESP-IDF node uses system lwIP and persistent NVS identity. Build, Ethernet,
controller join, encrypted API over LAN and ZeroTier, and OTA through ZeroTier
passed. The 24-hour test completed: LAN 1440/1440, ZeroTier 1439/1440 (one startup
failure). API from a second site also passed; production checks remain open. No production-readiness claim.
