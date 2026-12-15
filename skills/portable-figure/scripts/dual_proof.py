"""Two *independent* renderers for a local figure generated here. Optional Inkscape + Playwright/Chromium (already available, no downloads)."""
import sys,json,hashlib,subprocess,argparse,shutil,math
from pathlib import Path
from draw import render, require
from audit import screen, css_review
from playwright.sync_api import sync_playwright

def write(path,data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
def run(parts):
    return subprocess.run(list(map(str,parts)),capture_output=True,check=True,timeout=45).stdout

def font_inventory(spec):
    fams=sorted({(q[5],q[6],q[9])for _,_,items,*_ in spec['groups']for q in items if q[0]=='t'})
    out=[]
    for name,wt,st in fams:
        row=dict(requested=name,weight=wt,slant=st)
        if shutil.which('fc-match'):
            # A candidate, not proof that every character in both engines used this font.
            for key,family in [('firstChoice',name.split(',')[0].strip()),('stack',','.join(s.strip()for s in name.split(',')))]:
                pattern=family+(':weight=bold'if wt>=600 else ':weight=light'if wt<400 else':weight=regular')+(':slant=italic'if st=='italic'else'')
                row[key]=run(['fc-match','-f','%{family} / %{style}',pattern]).decode('utf-8','replace')
        out.append(row)
    return out

class Proof:
    def __init__(self,chrome):
        self.exe=str(chrome)
    def __enter__(self):
        self.ink=run(['inkscape','--version']).decode().strip()
        self.pw=sync_playwright().start()
        self.browser=self.pw.chromium.launch(executable_path=self.exe,headless=True,args=['--disable-background-networking','--disable-component-update','--disable-sync','--disable-gpu','--no-default-browser-check'])
        self.ctx=self.browser.new_context(viewport={'width':1600,'height':1800},device_scale_factor=1,offline=True,service_workers='block')
        self.pg=self.ctx.new_page()
        self.pg.route('**/*',lambda r:r.abort())
        self.net=[]
        self.pg.on('request',lambda req:self.net.append(req.resource_type))
        return self
    def __exit__(self,*_):
        self.ctx.close()
        self.browser.close()
        self.pw.stop()
    def one(self,spec,truth,out,other=85,dpi=180):
        require(type(dpi)is int and 90<=dpi<=400,'dpi must be 90..400')
        out.mkdir(parents=True,exist_ok=False)
        canonical=render(spec)
        svg=out/'proof.svg'
        svg.write_bytes(canonical)
        widths=list(dict.fromkeys((spec['mm'],other)))
        for v in widths:
            require(type(v)in(int,float)and 10<=v<=400 and math.isfinite(v),'width must be 10..400 mm')
            require(v*dpi/25.4*spec['view'][1]/spec['view'][0]<11000,'too tall; reduce proof DPI for preview')
        raw=run(['inkscape',svg.resolve(),'--query-all']).decode('utf-8')
        (out/'ink.csv').write_text(raw,encoding='utf-8',newline='')
        outdata=screen(spec,truth,canonical,raw,widths)
        outdata.update({'renderer1':self.ink,'renderer2':'Chromium '+self.browser.version,'DPI':dpi,
            'fontconfigCandidates':font_inventory(spec),'views':[]})
        for mm in widths:
            px=round(mm*dpi/25.4)
            ink=out/f'ink-{mm}.png'
            run(['inkscape',svg.resolve(),'--export-width='+str(px),'--export-filename='+str(ink.resolve())])
            # Never load a supplied SVG document in a browser. Only place canonical output from draw.render.
            body=canonical.split(b'?>',1)[1].decode('utf-8')
            html='<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'"><style>body{margin:0;padding:0;background:white}svg{width:'+str(px)+'px;height:auto;display:block}</style>'+body
            self.net.clear()
            self.pg.set_content(html,wait_until='load')
            self.pg.evaluate('document.fonts.ready')
            img=out/f'chromium-{mm}.png'
            self.pg.locator('svg').screenshot(path=str(img),animations='disabled')
            require(not self.net,'unwanted network request during display')
            measured=self.pg.evaluate("""() => {
                const svg=document.querySelector('svg'), b=svg.getBoundingClientRect(), w=svg.viewBox.baseVal.width;
                const scale=w/b.width;
                return Array.from(svg.querySelectorAll('text'),el=>{
                    let r=el.getBoundingClientRect();
                    return [el.id,(r.left-b.left)*scale,(r.top-b.top)*scale,(r.right-b.left)*scale,(r.bottom-b.top)*scale,el.textContent];
                });
            }""")
            require(len(measured)==outdata['counts']['labels'],'browser label count differs')
            write(out/f'browser-text-{mm}.json',measured)
            w,h=spec['view']
            bounds=[k for k,x,y,x2,y2,s in measured if x<-.01 or y<-.01 or x2>w+.01 or y2>h+.01]
            # CSS text boxes can include ascenders and descent beyond actual paint.
            data={'mm':mm,'pixelWidth':px,'browserTextOutside':bounds,'requests':len(self.net),
                  'inkSHA256':hashlib.sha256(ink.read_bytes()).hexdigest(),'browserSHA256':hashlib.sha256(img.read_bytes()).hexdigest()}
            data['cssReview']=css_review(spec,truth,measured)
            outdata['views'].append(data)
        outdata['scope']+=' Chromium box flags are nominal CSS extents. Inspect both PNGs and the final print manually. A clean run is not user acceptance.'
        write(out/'screen.json',outdata)
        return outdata

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('spec',type=Path)
    p.add_argument('--truth',type=Path,required=True)
    p.add_argument('--chrome',type=Path,required=True,help='Your trusted local Chromium executable')
    p.add_argument('--out',type=Path,required=True,help='A new directory, never a previously used proof')
    p.add_argument('--other-mm',type=float,default=85.)
    p.add_argument('--dpi',type=int,default=180)
    a=p.parse_args(argv)
    read=lambda f:json.loads(f.read_text(encoding='utf-8'))
    with Proof(a.chrome)as job:
        data=job.one(read(a.spec),read(a.truth),a.out,int(a.other_mm)if a.other_mm.is_integer()else a.other_mm,a.dpi)
    print(data['screen'],'; browser text boxes outside page:',[len(v['browserTextOutside'])for v in data['views']])
    flags=[{k:len(x)for k,x in v['cssReview'].items()}for v in data['views']]
    print('Nominal browser boxes needing inspection:',flags)
    return int(data['screen']!='clear-for-visual-review'or any(v['browserTextOutside']for v in data['views'])
               or any(any(x.values())for x in flags))
if __name__=='__main__':sys.exit(main())
