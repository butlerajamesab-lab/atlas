"""Rule tests for the address match. Run: python3 -I test_match.py"""
import importlib.util,os,collections
sp=importlib.util.spec_from_file_location('m',os.path.join(os.path.dirname(os.path.abspath(__file__)),'match.py')); m=importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
def tie(city,hud,cz='',hz=''):
    m.I.clear(); a,b,s=m.split(city); m.add('chi',int(a),int(b) if b else None,s,cz,city); return bool(m.find('chi',hud,hz)[1])
T=[('12B MAIN ST','12A MAIN ST',False),('12A MAIN ST','12A MAIN STREET',True),('12 MAIN ST','12A MAIN ST',False),('12A MAIN ST','12 MAIN ST',False),('12 1/2 MAIN ST','12 MAIN ST',False),('12 1/2 MAIN ST','12 1/2 MAIN ST',True),
 ('10-20 MAIN ST','14 MAIN ST',True),('10-20 MAIN ST','15 MAIN ST',False),('10-20 MAIN ST','14A MAIN ST',False),('12 N MAIN ST','12 MAIN ST',True),('12 N MAIN ST','12 S MAIN ST',False),('12 MAIN ST','12 MAIN ST APT 4',True),('12 MAIN AVE','12 MAIN ST',False)]
bad=[t for t in T if tie(t[0],t[1])!=t[2]]; assert m.num('12A')==(12,'A') and m.num('0012')==(12,'') and m.num('12 1/2')==(12,'1/2') and m.num('REAR')==(None,'')
Z=[('10001','10001',True),('10001','10002',False),('10001','',False),('','10001',True)]; assert all(tie('12 MAIN ST','12 MAIN ST',c,h)==w for c,h,w in Z),'ZIP rule'
m.I.clear(); m.add('chi',12,None,'N MAIN ST','','n'); m.add('chi',10,20,'S MAIN ST','','s'); assert not m.find('chi','12 MAIN ST','')[1],'two directions fit'
m.I.clear(); m.add('chi',12,None,'N MAIN ST','','n'); m.add('chi',11,21,'S MAIN ST','','s'); assert m.find('chi','12 MAIN ST','')[1]==['n'],'other side of the street'
m.I.clear(); m.add('chi',12,None,'MAIN ST','','exact'); m.add('chi',10,20,'MAIN ST','','range'); assert m.find('chi','12 MAIN ST','')[1]==['exact'] and m.held('chi','12 MAIN ST','',['exact'])==['range'],'a range beside an exact address is held'
m.I.clear(); m.add('chi',10,20,'N MAIN ST','','r'); assert m.find('chi','14 N MAIN ST','')[1]==['r'] and m.find('chi','14 MAIN ST','')==('not tied: direction and range would both be inferred',[])
m.I.clear(); m.add('chi',10,20,'MAIN ST','','r1'); m.add('chi',8,18,'MAIN ST','','r2'); assert m.find('chi','10 MAIN ST','')==('inside a city range',['r1','r2']),'the first number of a range is not an exact address'
m.I.clear(); m.add('chi',10,20,'N MAIN ST','','r'); assert m.find('chi','10 MAIN ST','')[1]==[],'direction plus range, first number'
m.I.clear(); m.add('chi',12,None,'MAIN ST','','exact'); m.add('chi',12,20,'MAIN ST','','own range'); m.add('chi',10,20,'MAIN ST','','other'); assert m.find('chi','12 MAIN ST','')[1]==['exact','own range'] and m.held('chi','12 MAIN ST','',['exact','own range'])==['other']
m.I.clear(); m.add('chi',10,None,'MAIN ST','','k'); assert m.find('chi','10-20 MAIN ST','')==("same address, first number of HUD's range",['k']) and m.find('chi','10 MAIN ST','')[0]=='same address'
print(len(T)-len(bad),'of',len(T),'passed',bad); raise SystemExit(bool(bad))
