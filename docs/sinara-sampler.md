# Sampler: hardware ADC SPI and FPGA CNV

The main ADC bus must use the FPGA hardware SPI engine. The Sampler hub now
requires `sinara_fpga` (SCF5/ABI5); the former GPIO/bitbang ADC endpoint is
rejected. PGIA gain programming remains GPIO bitbang because its16-bit word
is written only during initialization.

## Local acquisition sequence

The client checks slot ownership, fault state and empty TX/RX queues, then
disables the idle engine and stages these three commands:

1. `PULSE`: active-high CNV for at least30ns.
2. `DELAY`: at least450ns after CNV falls.
3. `READ`:16 bytes /128 SPI clocks, mode0, MSB first, with no physical CS.

Only after staging all three commands does it enable the engine. CNV, the
conversion interval and the entire ADC shift run locally in FPGA, without
host/CPU round trips between them. The FPGA master clocks the ADC, not GPIO
writes. Results are published only after the complete tagged frame succeeds.
A partial/mistagged frame or queue/transport error stops the hub and publishes
NaN, with no automatic replay. Initialization stages an idle-low SCK GPIO
shadow and input-only MISO before enabling the hardware pinmux.

Timing rounds up to FPGA sys-clock cycles:

| FPGA clock | CNV high | Conversion wait |
|---|---:|---:|
|62.5MHz|2 cycles /32ns|29 cycles /464ns|
|100MHz|3 cycles /30ns|45 cycles /450ns|
|125MHz|4 cycles /32ns|57 cycles /456ns|

`adc_clock` requests an SCK rate (default10MHz). The hardware divider rounds
the actual frequency down and must be within its4..257-cycle range. Fast local
ADC readout does not imply continuous MHz sample delivery over UART/TCP; host
transport, polling and application throughput remain separate limits.

## YAML and pinmux

See [Kasli](../examples/sinara-sampler-hardware-kasli.yaml) and
[STM](../examples/sinara-sampler-hardware-stm_ecp5.yaml). Clone the repository
or copy both the YAML and its referenced profile. Examples intentionally use
unreviewed logical profiles and are rejected until physical integration has
been reviewed. They never authorize hardware programming.

The root is `sinara_fpga`; the hub selects its `fpga_id`, `slot`, `adc_clock`,
`hardware_revision`, eight `gains`, and a `pinmux` of `{slot, line}` references.
The build profile must route the hardware ADC clock/MISO, no MOSI or CS,
and an active-high `pulse` output on CNV. This is a build-time FPGA pinmux,
not an assumed dynamic crossbar. The loaded build ID must match the profile.

| Function | Primary EEM line | Backend |
|---|---:|---|
|ADC SCK|0|Hardware SPI output|
|ADC data|1|Hardware SPI input|
|SDR|2|GPIO high|
|CNV|3|FPGA pulse output|
|PGIA SCK|4|GPIO bitbang|
|PGIA data|5|GPIO bitbang|
|PGIA readback|6|Input, not currently read|
|PGIA latch|7|GPIO rising latch|

The profile's ADC route is `clk: 0`, `miso: 1`, `mosi: null`, `mode: none`,
`selects: []`, `pulse: 3`. The slot must have a FIFO of at least16 RX bytes.
The Sampler owns these pins and the hardware slot exclusively. Conflicting
SPI/GPIO consumers, wrong pulse polarity, missing CNV and incompatible pad
capabilities are rejected. Public slots are1..8; line indices are0..15,
not FPGA package pin numbers. Physical LVDS and translator directions still
require platform-specific review; OE does not make a fixed output into input.

PGIA uses gains1/10/100/1000, two bits per channel, and a conservative10ms
settle after latching. It does not read back the physical gain register.
ADC wire order is7..0; sensors publish signed16 values in order0..7:
`raw * span / 65536 / gain`, span20.0V for v2.1 or20.48V for v2.2.
No per-channel calibration is included.

## Endpoint and native integration

The shared hardware fabric and platform integration are maintained in
[Unified Sinara Slow Control](https://github.com/codex-hil/unified-sinara-slow-control/tree/c9607021603a256a1e842d40ef83723b51a65d81).
The required endpoint is SCF5/ABI5, not SCG1, legacy ABI4, or unmodified
ELHEP upstream gateware. Its existing queued SPI, no-CS routing and PULSE
commands are reused; no dedicated ADC bit engine is added by this change.
The old GPIO-only Kasli generator in this repository is historical and does
not implement the current hardware ADC endpoint.

The ESPHome root currently runs on a Linux host: Kasli uses LiteX TCP and STM
requires a deployed SCF5 UART version2 service. The included historical Rust
SCG1/version1 gateway does **not** implement that service. It must not be used
as a substitute. Its previous software results remain historical only.

The portable C++ client also works with the native providers in
[firmware/hal](../firmware/hal): STM32H7 HAL QSPI and uncached/fenced Kasli MMIO.
BSP GPIO/RCC, framing/service integration, runtime startup and native ESPHome
platform support remain separate unfinished work. QSPI bridge SCK is bounded
by FPGA sys/16 and is distinct from the main ADC SPI clock.

## Validation and migration

Targeted C++ and real MiSoC/Migen SPI/pinmux simulations passed, including128
continuous clock edges, exact16-byte ADC frames and timing at62.5/100/125MHz.
The client tests disabled staging, completion-counter wrap, failed writes,
partial-frame rejection and no replay. Station2's pinned Nix ESPHome2026.9.0
validated17 cases and syntax-checked the generated actual component C++ for
STM and Kasli. Full upstream offline regression passed77 tests on Dell after
correcting the job-local Python path; its first failed attempt is retained.
These are software/RTL results, not physical measurements or native firmware
qualification. No board was reset, programmed or measured.

Migration from the former driver: replace `endpoint_id` with `fpga_id`, add a
SCF5 root and a reviewed compatible FPGA build/profile, and map CNV to `pulse`.
The old bitbang simulation examples and runtime harness are superseded.
Historical reports refer to their original commits; current validation is in
[reports/sampler-hardware-20261210.json](../reports/sampler-hardware-20261210.json).
