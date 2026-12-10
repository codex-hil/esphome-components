// SPDX-License-Identifier: GPL-3.0-only
#include "sinara_sampler.h"
#include "esphome/core/log.h"
#include <cmath>
namespace esphome::sinara_sampler {
bool SamplerComponent::initialize_hardware() {
  if(fpga_->is_failed()||!fpga_->claim_sampler(slot_))return false;
  uint16_t word=0;
  for(unsigned i=0;i<8;++i) {
    unsigned code=gains_[i]==1?0:gains_[i]==10?1:gains_[i]==100?2:gains_[i]==1000?3:4;
    if(code>3)return false;
    word|=uint16_t(code<<(2*i));
  }
  auto put=[&](uint8_t pin,bool v){return fpga_->gpio(slot_,pin,true,v);};
  // Stage a low SCK shadow and input-only MISO before enabling the pinmux.
  // Sampling clocks and CNV are generated exclusively by the FPGA queue.
  if(!put(pins_[0],false)||!fpga_->gpio(slot_,pins_[1],false,false)||!put(pins_[2],true)||!put(pins_[4],false)||!put(pins_[5],false)||
     !put(pins_[7],true)||!fpga_->gpio(slot_,pins_[6],false,false)||!put(pins_[7],false))return false;
  for(int bit=15;bit>=0;--bit) {
    if(!put(pins_[5],(word>>bit)&1))return false;
    delayMicroseconds(1);
    if(!put(pins_[4],true))return false;
    delayMicroseconds(1);
    if(!put(pins_[4],false))return false;
  }
  if(!put(pins_[7],true))return false;
  delayMicroseconds(10000);
  return true;
}
void SamplerComponent::setup() {
  if(!fpga_||!initialize_hardware())mark_failed();
}
void SamplerComponent::update() {
  if(is_failed()||!fpga_)return;
  uint8_t frame[16];
  if(!fpga_->sampler_capture(slot_,adc_hz_,frame)) {
    for(auto *sensor:sensors_)if(sensor)sensor->publish_state(NAN);
    ESP_LOGE("sinara_sampler","Hardware ADC capture failed; no automatic replay");
    mark_failed();return;
  }
  std::array<float,8> volts{};
  for(unsigned i=0;i<8;++i) {
    const unsigned channel=7-i;
    const uint16_t word=uint16_t(frame[2*i])<<8|frame[2*i+1];
    const int32_t raw=(word&0x8000)?int32_t(word)-65536:word;
    volts[channel]=raw*(corrected_?20.48f:20.0f)/65536.0f/gains_[channel];
  }
  for(unsigned i=0;i<8;++i)if(sensors_[i])sensors_[i]->publish_state(volts[i]);
}
void SamplerComponent::dump_config() {
  ESP_LOGCONFIG("sinara_sampler","Sampler ADC=%s, CNV=%s, PGIA=GPIO, %s reference","hardware SPI","FPGA queue",corrected_ ? "v2.2" : "v2.1");
}
}  // namespace esphome::sinara_sampler
