import json,sys
for l in open(sys.argv[1]):
    r=json.loads(l); print('##',r['oven'],r['side'],r['kitchen'],'mass',round(r['mass'],1),'solid',r['solid'],{k:r['settings'][k] for k in('integrator','cone','impratio','timestep')})
    for t in r['touch']: print('   touch',t['first'],t['last'],t['deepest_mm'],t['other']['body'],[ (t[x]['kind'],t[x]['size'],t[x]['friction'][0],t[x]['margin'],t[x]['solref'],t[x]['solimp'][:3]) for x in('door','other')] if len(sys.argv)>2 else '')
    for n in('slow','slow_with_the_other_settings'): print('  ',n,r[n]['reached'],'most',r[n]['most_torque'],{k:v for k,v in r[n]['torque_by_angle'].items() if v>10},r[n]['press'])
