# SPDX-License-Identifier: MIT
"""Run inside station2 pinned Nix ESPHome closure. No hardware connections."""
from pathlib import Path
import copy,json,os,subprocess,sys
import yaml
ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'work/hardware-sampler-schema';WORK.mkdir(parents=True,exist_ok=True)
results=[]
for target in ('kasli','stm_ecp5'):
    source=ROOT/f'examples/sinara-sampler-hardware-{target}.yaml'
    base=yaml.safe_load(source.read_text())
    profile=yaml.safe_load((ROOT/f'profiles/sampler-{target}.yaml').read_text())
    profile['reviewed']=True  # Synthetic compile fixture only; never executed.
    base['external_components'][0]['source']['path']=str(ROOT/'components')
    base['esphome']['build_path']=str(WORK/target/'build')
    for case in ('valid','no_pulse','wrong_polarity','cs_bus','clock_route','gpio_conflict','shallow','shared_spi'):
        cfg=copy.deepcopy(base);p=copy.deepcopy(profile)
        if case=='no_pulse':del p['slots'][0]['route']['pulse']
        elif case=='wrong_polarity':p['slots'][0]['route']['pulse_active_low']=True
        elif case=='cs_bus':p['slots'][0]['route'].update(mode='direct',selects=[7])
        elif case=='clock_route':cfg['sinara_sampler']['pinmux']['adc_clk']['line']=8
        elif case=='gpio_conflict':p['slots'][0]['route']['trigger']=4
        elif case=='shallow':p['fifo_depth']=8
        elif case=='shared_spi':cfg['spi']={'id':'other','fpga_id':'fabric','slot':1,'selector':0,'miso_pin':'profile'}
        folder=WORK/target/case;folder.mkdir(parents=True,exist_ok=True)
        pp=folder/'profile.yaml';pp.write_text(yaml.safe_dump(p));cfg['sinara_fpga']['profile']=str(pp)
        path=folder/'config.yaml';path.write_text(yaml.safe_dump(cfg))
        cmd=[sys.executable,'-m','esphome','compile','--only-generate',str(path)] if case=='valid' else [sys.executable,'-m','esphome','config',str(path)]
        run=subprocess.run(cmd,capture_output=True,text=True,timeout=60)
        (folder/'log.txt').write_text(run.stdout+run.stderr)
        assert (run.returncode==0)==(case=='valid'),(target,case,run.stdout,run.stderr)
        if case=='valid':
            generated=WORK/target/'build/src'
            # Syntax-check the actual generated C++ component sources using Nix GCC.
            for name in ('sinara_fpga','sinara_sampler'):
                cpp=generated/f'esphome/components/{name}/{name}.cpp'
                check=subprocess.run(['c++','-std=c++20','-DUSE_HOST','-fsyntax-only','-I'+str(generated),str(cpp)],capture_output=True,text=True,timeout=60)
                (folder/(name+'-cpp.log')).write_text(check.stdout+check.stderr)
                assert check.returncode==0,check.stderr
        results.append({'target':target,'case':case,'result':'PASS'})
# Guard against the old hardware ADC GPIO fallback while retaining simulations.
legacy=yaml.safe_load((ROOT/'tests/fixtures/sampler-bitbang-obsolete.yaml').read_text())
legacy['external_components'][0]['source']['path']=str(ROOT/'components')
legacy['sinara_gpio_endpoint'].update(mode='hardware',electrical_profile_reviewed=True,serial_path='/dev/DO_NOT_OPEN',lock_path=str(WORK/'unused.lock'))
path=WORK/'reject-bitbang.yaml';path.write_text(yaml.safe_dump(legacy))
r=subprocess.run([sys.executable,'-m','esphome','config',str(path)],capture_output=True,text=True,timeout=30)
assert r.returncode and ('fpga_id' in r.stdout+r.stderr or 'sinara_fpga' in r.stdout+r.stderr),r.stdout+r.stderr
results.append({'case':'hardware_bitbang_rejected','result':'PASS'})
(ROOT/'reports').mkdir(exist_ok=True)
(ROOT/'reports/sampler-hardware-schema.json').write_text(json.dumps({'hardware_tested':False,'native_cpp_syntax':True,'results':results},indent=2)+'\n')
print(json.dumps(results,indent=2))
