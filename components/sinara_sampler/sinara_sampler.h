// SPDX-License-Identifier: GPL-3.0-only
#pragma once
#include "esphome/core/component.h"
#include "esphome/components/sensor/sensor.h"
#include "esphome/components/sinara_fpga/sinara_fpga.h"
#include <array>

namespace esphome::sinara_sampler {
class SamplerComponent : public PollingComponent {
 public:
  void set_fpga(sinara_fpga::FPGAComponent *fpga,uint8_t slot,uint32_t hz) {fpga_=fpga;slot_=slot;adc_hz_=hz;}
  void set_revision(bool corrected) {corrected_=corrected;}
  void set_gains(uint16_t a,uint16_t b,uint16_t c,uint16_t d,uint16_t e,uint16_t f,uint16_t g,uint16_t h) {gains_={a,b,c,d,e,f,g,h};}
  void set_pinmux(uint8_t a,uint8_t b,uint8_t c,uint8_t d,uint8_t e,uint8_t f,uint8_t g,uint8_t h) {pins_={a,b,c,d,e,f,g,h};}
  void set_sensor(uint8_t channel,sensor::Sensor *sensor) {sensors_[channel]=sensor;}
  float get_setup_priority() const override {return setup_priority::DATA;}
  void setup() override;
  void update() override;
  void dump_config() override;
 protected:
  std::array<uint16_t,8> gains_{};
  std::array<uint8_t,8> pins_{};
  std::array<sensor::Sensor *,8> sensors_{};
  sinara_fpga::FPGAComponent *fpga_=nullptr;
  uint8_t slot_=0;
  uint32_t adc_hz_=10000000;
  bool corrected_=true;
  bool initialize_hardware();
};
}  // namespace esphome::sinara_sampler
