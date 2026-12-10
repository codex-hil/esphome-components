# SPDX-License-Identifier: MIT
"""Sampler ADC uses SCF5 hardware SPI/CNV; PGIA uses GPIO."""
import esphome.codegen as cg
import esphome.config_validation as cv
import esphome.final_validate as fv
from esphome.const import CONF_ID
from esphome.components.sinara_fpga import FPGAComponent
AUTO_LOAD=['sensor']
DEPENDENCIES=['sinara_fpga']
MULTI_CONF=True
ns=cg.esphome_ns.namespace('sinara_sampler')
SamplerComponent=ns.class_('SamplerComponent',cg.PollingComponent)
PINS=['adc_clk','adc_miso','sdr','cnv','pgia_clk','pgia_mosi','pgia_miso','pgia_latch']
GPIO_REFERENCE_SCHEMA=cv.Schema({cv.Required('slot'):cv.int_range(min=1,max=8),cv.Required('line'):cv.int_range(min=0,max=15)})
def validate(c):
    if len(set((p['slot'],p['line']) for p in c['pinmux'].values()))!=8:
        raise cv.Invalid('Sampler requires eight distinct logical EEM lines')
    return c
CONFIG_SCHEMA=cv.All(cv.Schema({
    cv.GenerateID():cv.declare_id(SamplerComponent),
    cv.Required('fpga_id'):cv.use_id(FPGAComponent),
    cv.Optional('slot',default=1):cv.int_range(min=1,max=8),
    cv.Optional('adc_clock',default='10MHz'):cv.All(cv.frequency,cv.Range(min=100000,max=25000000)),
    cv.Optional('hardware_revision',default='v2.2'):cv.one_of('v2.1','v2.2'),
    cv.Optional('gains',default=[1]*8):cv.All(cv.ensure_list(cv.one_of(1,10,100,1000,int=True)),cv.Length(min=8,max=8)),
    cv.Required('pinmux'):cv.Schema({cv.Required(k):GPIO_REFERENCE_SCHEMA for k in PINS}),
}).extend(cv.polling_component_schema('1s')),validate)
async def to_code(c):
    var=cg.new_Pvariable(c[CONF_ID]);await cg.register_component(var,c)
    cg.add(var.set_fpga(await cg.get_variable(c['fpga_id']),c['slot']-1,int(c['adc_clock'])))
    cg.add(var.set_revision(c['hardware_revision']=='v2.2'))
    cg.add(var.set_gains(*c['gains']))
    cg.add(var.set_pinmux(*[c['pinmux'][k]['line'] for k in PINS]))
def final_validate(c):
    return validate_hardware(c,fv.full_config.get())

def validate_hardware(c,full):
    roots=full.get('sinara_fpga',[])
    if isinstance(roots,dict):roots=[roots]
    root=next(r for r in roots if r[CONF_ID]==c['fpga_id'])
    profile=root['_profile'];slot=profile['slots'][c['slot']-1];route=slot['route']
    if profile['fifo_depth']<16:raise cv.Invalid('Sampler requires RX FIFO capacity for all 16 bytes')
    if any(p['slot']!=c['slot'] for p in c['pinmux'].values()):raise cv.Invalid('Sampler GPIO slot must match ADC hardware slot')
    pins={k:p['line'] for k,p in c['pinmux'].items()}
    if (route['clk']!=pins['adc_clk'] or route['miso']!=pins['adc_miso'] or
        route['mosi'] is not None or route['mode']!='none' or route['selects'] or
        route.get('pulse')!=pins['cnv'] or route.get('pulse_active_low',False)):
        raise cv.Invalid('ADC profile requires hardware SCK/MISO, no MOSI/CS, and active-high CNV pulse pin')
    if any(route.get(k) in pins.values() for k in ('trigger','ready','ready_input','interlock') if k in route):
        raise cv.Invalid('PGIA/SDR GPIO overlaps another FPGA special function')
    for key,line in pins.items():
        mask=slot['input_capable'] if key in ('adc_miso','pgia_miso') else slot['output_capable']
        if not (mask>>line)&1:raise cv.Invalid('Sampler pinmux violates physical capabilities')
    divisor=(profile['sys_clk_hz']+int(c['adc_clock'])-1)//int(c['adc_clock'])
    if not 4<=divisor<=257:raise cv.Invalid('ADC clock is outside hardware divider range')
    hubs=full.get('sinara_sampler',[])
    if isinstance(hubs,dict):hubs=[hubs]
    if sum(h.get('fpga_id')==c['fpga_id'] and h.get('slot')==c['slot'] for h in hubs)!=1:
        raise cv.Invalid('Sampler requires exclusive hardware slot ownership')
    buses=full.get('spi',[])
    if isinstance(buses,dict):buses=[buses]
    if any(b.get('fpga_id')==c['fpga_id'] and b.get('slot')==c['slot'] for b in buses):
        raise cv.Invalid('Sampler ADC slot cannot also serve an SPI bus')
    def walk(v):
        if isinstance(v,dict):
            if v.get('sinara_fpga')==c['fpga_id'] and 'number' in v:
                coord=str(v['number']).split('_')
                if len(coord)==2 and int(coord[0])==c['slot'] and int(coord[1]) in pins.values():
                    raise cv.Invalid('GPIO consumer conflicts with Sampler-owned pins')
            for child in v.values():walk(child)
        elif isinstance(v,list):
            for child in v:walk(child)
    walk(full)
    return c


FINAL_VALIDATE_SCHEMA=final_validate
