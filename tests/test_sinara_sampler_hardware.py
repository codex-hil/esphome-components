# SPDX-License-Identifier: MIT
"""Hardware ADC/CNV queue simulation and portable client; no physical access."""
from pathlib import Path
import sys,unittest,subprocess,tempfile
ROOT=Path(__file__).resolve().parents[1]
for p in ('gateware','references/migen','references/litex','references/misoc','work/upstream-stm/deps/misoc'):
    sys.path.insert(0,str(ROOT/p))
from migen import Module
from migen.sim import run_simulation
from queued_spi import QueuedSPI,command,PULSE,DELAY,READ
from fabric_pinmux import FabricPinMux

class HardwareSamplerTests(unittest.TestCase):
    def test_client_stages_complete_capture_and_rejects_partial_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            output=str(Path(tmp)/'client')
            subprocess.run(['c++','-std=c++17','-Wall','-Wextra','-Werror',
                '-I'+str(ROOT/'components/sinara_fpga'),
                str(ROOT/'tests/sampler_hardware_client.cpp'),'-o',output],check=True)
            subprocess.run([output],check=True,timeout=10)

    def test_cnv_and_128_clocks_run_without_host_intervention(self):
        for hz in (100000000,125000000,62500000):
            with self.subTest(sys_clk_hz=hz):self.check_waveform(hz)

    def check_waveform(self,hz):
        cnv=(hz*30+999999999)//1000000000
        wait=(hz*450+999999999)//1000000000
        divisor=(hz+10000000-1)//10000000
        d=Module();d.submodules.adc=q=QueuedSPI(depth=64,mode='none',selects=0)
        d.submodules.pins=pins=FabricPinMux(q,dict(clk=0,mosi=None,miso=1,mode='none',selects=[],pulse=3))
        raw=[-32768,-16384,-1,0,1,16384,32767,1234]
        payload=b''.join((n&65535).to_bytes(2,'big') for n in reversed(raw))
        def bench():
            yield q.divider.eq(divisor-2)
            yield pins.spi_enable.eq(1);yield pins.gpio_output.eq(4);yield pins.gpio_oe.eq(4)
            # Queue while disabled, deliberately idle between host writes.
            for w in (command(PULSE,length=cnv,tag=1),command(DELAY,length=wait,tag=2),command(READ,length=16,tag=3)):
                yield q.tx_data.eq(w);yield q.tx_write.eq(1);yield
                yield q.tx_write.eq(0)
                for _ in range(10):
                    self.assertFalse((yield pins.output)&9);yield
            yield q.enable.eq(1)
            index=0;previous_clk=0;high=[];edges=[]
            for t in range(3000):
                yield pins.input.eq(((payload[min(index,127)//8]>>(7-min(index,127)%8))&1)<<1)
                output=(yield pins.output);clk=output&1
                if output&8:high.append(t)
                if clk and not previous_clk:edges.append(t)
                if previous_clk and not clk:index+=1
                previous_clk=clk
                self.assertTrue(output&4)  # SDR remains GPIO high.
                self.assertFalse(output&0xb0)  # ADC never clocks PGIA pins.
                if (yield q.completed)==3:break
                yield
            else:self.fail('autonomous ADC frame did not complete')
            self.assertEqual(len(high),cnv);self.assertEqual(len(edges),128)
            self.assertTrue(all(b-a==divisor for a,b in zip(edges,edges[1:])),edges)
            self.assertGreaterEqual(edges[0]-(high[-1]+1),wait)
            received=[]
            for i in range(16):
                v=(yield q.rx_data);received.append(v&255)
                self.assertEqual((v>>8)&255,3);self.assertEqual(bool(v&65536),i==15)
                yield q.rx_read.eq(1);yield;yield q.rx_read.eq(0);yield
            self.assertEqual(bytes(received),payload)
        run_simulation(d,bench())
