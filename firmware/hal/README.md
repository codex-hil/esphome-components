# Native SCF5 bus providers

`fabric_buses.h` binds the portable `fabric_client.h` to bounded QSPI callbacks
or uncached/fenced MMIO. `stm32_qspi_hal.h` uses the real STM32H7 HAL interface.
Include the reviewed board HAL header first and add `components/sinara_fpga`
to the include path. GPIO/RCC/QSPI bank setup, bus-fault handling, ownership
and application startup are BSP responsibilities, not guessed here.

The Sampler capture client uses this same bus interface for local hardware
SPI/CNV. These headers are not linked native ESPHome firmware. Historical ARM/
RV32 compile-only results live in the upstream Unified Sinara project; they
are not current hardware or runtime validation.

The old `firmware/sinara-stm-gateway` is SCG1 UART version1. A host SCF5 Sampler
needs version2 or a native QSPI bus binding; the old gateway is incompatible.
