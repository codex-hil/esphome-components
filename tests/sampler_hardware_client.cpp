// SPDX-License-Identifier: MIT
#include "fabric_client.h"
#include <array>
#include <cassert>
#include <vector>
using namespace sinara::fabric;
struct BusModel : Bus {
  uint32_t control=1,completed=65534,last=0,depth=64;
  std::vector<uint32_t> queued,reads;
  unsigned index=0,write_count=0,fail_write=0;
  bool corrupt=false,queue_fault=false;
  bool read(uint32_t a,uint32_t &v) override {
    switch(a) {
      case 0x104:v=queue_fault?32:0;break;
      case 0x110:v=uint32_t(queued.size()) | uint32_t(reads.size()-index)<<16;break;
      case 0x13c:v=depth;break;
      case 0x128:v=completed|last<<16;break;
      case 44:v=0;break;
      case 0x10c:assert(index<reads.size());v=reads[index++];if(corrupt&&index==8)v^=1<<8;break;
      default:assert(false);
    }
    return true;
  }
  bool write(uint32_t a,uint32_t v) override {
    if(++write_count==fail_write)return false;
    if(a==0x100) {
      control=v;
      if(v) {
        assert(queued.size()==3);
        assert(queued[0]>>28==PULSE && (queued[0]&65535)==4);
        assert(queued[1]>>28==DELAY && (queued[1]&65535)==45);
        assert(queued[2]>>28==READ && (queued[2]&65535)==16);
        for(auto w:queued)assert(((w>>24)&15)==0);
        last=(queued[2]>>16)&255;completed=uint16_t(completed+3);
        for(unsigned i=0;i<16;++i)reads.push_back(i|(last<<8)|(i==15?65536:0));
        queued.clear();
      }
    } else {assert(a==0x108 && control==0);queued.push_back(v);}
    return true;
  }
  uint32_t now_ms() override{return 0;}
  void idle() override{}
};
int main() {
  assert(Client::cycles_for_ns(100000000,30)==3);
  assert(Client::cycles_for_ns(125000000,30)==4);
  assert(Client::cycles_for_ns(62500000,30)==2);
  assert(Client::cycles_for_ns(62500000,450)==29);
  BusModel b;Client c(b);std::array<uint8_t,16> frame{};
  assert(c.sampler_capture(0,4,45,frame.data()));
  for(unsigned i=0;i<16;++i)assert(frame[i]==i);
  assert(b.completed==1 && b.index==16);
  // Every failed staging/start write poisons the client; never replay.
  for(unsigned step=1;step<=5;++step) {
    BusModel m;m.fail_write=step;Client driver(m);frame.fill(42);
    assert(!driver.sampler_capture(0,4,45,frame.data()));
    const auto writes=m.write_count;
    assert(!driver.sampler_capture(0,4,45,frame.data()) && m.write_count==writes);
    for(auto byte:frame)assert(byte==42);
  }
  BusModel corrupt;corrupt.corrupt=true;Client broken(corrupt);frame.fill(42);
  assert(!broken.sampler_capture(0,4,45,frame.data()));
  for(auto byte:frame)assert(byte==42);
  BusModel shallow;shallow.depth=8;Client short_fifo(shallow);
  assert(!short_fifo.sampler_capture(0,4,45,frame.data()) && shallow.write_count==0);
  BusModel tripped;tripped.queue_fault=true;Client abort(tripped);
  assert(!abort.sampler_capture(0,4,45,frame.data()) && tripped.write_count==0);
}
