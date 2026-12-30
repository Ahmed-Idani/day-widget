#!/usr/bin/env python3
"""Writes docs/design/logo/index.html: the five ideas, then the chosen set in use. One file, loads nothing."""
import base64, io, os
import art, build
from build import image, placed, tray, COLOR, ONE, STATES

OUT = os.path.join(build.ROOT, 'docs', 'design', 'logo')
IDEAS = [art.camel, art.lamp, art.gate, art.clock, art.tent]
PICK = getattr(art, build.CHOICE)

def img(im, px, cls='', alt=''):
    b = io.BytesIO(); im.save(b, 'PNG', optimize=True)
    return f'<img class="{cls}" width="{px}" height="{im.height*px//im.width}" alt="{alt}" src="data:image/png;base64,{base64.b64encode(b.getvalue()).decode()}">'
def small(idea, size):
    n, m, k = build.SIZES[size]; return image(placed(idea, n, m))
def icon(size, idea=PICK, cls=''): return img(small(idea, size), size, cls, idea.name)
def bar_icon(state, kind, px=16):
    b, l = COLOR[state] if kind == 'color' else (ONE[kind],)*2
    return img(image(tray(PICK, state, 22 if px % 22 == 0 else 16, b, l)), px, '', state)

G = {'wifi': '<path d="M1 6a10 10 0 0 1 14 0M3.5 8.7a6.4 6.4 0 0 1 9 0M6 11.3a2.8 2.8 0 0 1 4 0" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="8" cy="13.4" r="1.2" fill="currentColor"/>',
     'sound': '<path d="M1.5 6v4h2.7L8 13.4V2.6L4.200 6z" fill="currentColor"/><path d="M10.500 5.500a3.500 3.500 0 0 1 0 5M12.500 3.500a6.300 6.300 0 0 1 0 9" fill="none" stroke="currentColor" stroke-width="1.5"/>',
     'power': '<path d="M5 3.200a6 6 0 1 0 6 0M8 1.500v6" fill="none" stroke="currentColor" stroke-width="1.700"/>',
     'battery': '<rect x="1" y="4.500" width="12" height="7" rx="1.500" fill="none" stroke="currentColor" stroke-width="1.400"/><rect x="3" y="6.500" width="6" height="3" fill="currentColor"/><path d="M14.500 6.500v3" stroke="currentColor" stroke-width="1.500"/>',
     'up': '<path d="M4 10l4-4 4 4" fill="none" stroke="currentColor" stroke-width="1.500"/>'}
def glyph(n): return f'<svg width="16" height="16" viewBox="0 0 16 16">{G[n]}</svg>'

def gnome(states, kind, px=16):
    return ('<div class="bar gnome"><span class="dots"><i></i><b></b><b></b></span><span class="mid">Tue 29 Dec &nbsp;14:05</span><span class="right">'
            + ''.join(bar_icon(s, kind, px) for s in states)+glyph('wifi')+glyph('sound')+glyph('power')+'</span></div>')
def windows(mode, state, kind):
    blank = ''.join(f'<u style="background:{c}"></u>' for c in ('#7d8a99', '#a59a86', '#8797a0'))
    return (f'<div class="bar win {mode}"><span class="mid"><u class="round"></u>{blank}<span class="run">{icon(24)}</span></span>'
            f'<span class="right">{glyph("up")}{bar_icon(state, kind)}{glyph("wifi")}{glyph("sound")}{glyph("battery")}<small>14:05<br>29/12/2026</small></span></div>')
def tab(mode):
    return f'<div class="tabs {mode}"><span class="tab on">{icon(16)} {build.NAME} <em>&times;</em></span><span class="tab"><u></u> Notes <em>&times;</em></span><span class="tab"><u></u> Timetable <em>&times;</em></span></div>'
def phone():
    m = PICK.motif(64); b = m.box(); dx, dy = (108-b[2]-b[0])//2, (108-b[3]-b[1])//2
    g = PICK.ground(108, b[3]+dy).over(m, dx, dy).crop((18, 18, 90, 90)); mono = art.Grid(108).over(PICK.mono('5A2A1C'), dx, dy).crop((18, 18, 90, 90))
    apps = ''.join(f'<span><u style="background:{c}"></u>{n}</span>' for c, n in (('#5c7f8c', 'Mail'), ('#8c7a5c', 'Maps'), ('#6d6a94', 'Music'), ('#7f8c5c', 'Notes'), ('#94706a', 'Photos'), ('#5f8c78', 'Weather'), ('#80808c', 'Files')))
    def one(cls): return f'<div class="phone"><p>14:05</p><div class="apps"><span>{img(image(mono if cls == "mono" else g), 72, cls, build.NAME)}{build.NAME}</span>{apps}</div></div>'
    return one('circle')+one('squircle')+one('mono')

CSS = '''body{margin:0;background:#17151c;color:#eadfca;font:17px/1.5 system-ui,sans-serif}main{max-width:1800px;margin:auto;padding:32px 20px 80px}
h1{font-size:30px;margin:0}h2{font-size:26px;margin:56px 0 14px;color:#ffb24a}h3{font-size:22px;margin:44px 0 10px}h3 b{color:#ffb24a;font-size:30px;margin-right:8px}h3 span{font-weight:400;opacity:.7;font-size:17px;margin-left:10px}
p{margin:4px 0 14px;max-width:56em}img{image-rendering:pixelated;display:block}.r{display:flex;flex-wrap:wrap;gap:20px;align-items:flex-start}
.g{display:flex;gap:28px;padding:28px;border-radius:14px;background:#0c0b10}.g.l{background:#f4f2ee;color:#222}.g .c{display:flex;flex-direction:column;gap:26px;justify-content:space-between}.g .s{display:flex;gap:16px;align-items:flex-end}
.over{display:flex;gap:44px;margin:24px 0}.over div{display:flex;flex-direction:column;align-items:center;gap:12px;font-weight:700}
figure{margin:0 0 26px}figcaption{opacity:.65;font-size:14px;padding-top:6px}
.bar{position:relative;display:flex;align-items:center;width:860px;box-sizing:border-box;font-size:13px}.bar .mid{position:absolute;left:50%;transform:translateX(-50%);display:flex;gap:10px;align-items:center;white-space:nowrap}.right{margin-left:auto;display:flex;gap:12px;align-items:center}
.gnome{background:#000;color:#f2f2f2;height:32px;padding:0 14px;font-weight:600}.dots{display:flex;gap:6px;align-items:center}.dots i{width:28px;height:8px;border-radius:4px;background:#f2f2f2}.dots b{width:8px;height:8px;border-radius:4px;background:#777}
.big{zoom:3}.big .bar{width:220px}.big .dots,.big .gnome .mid{display:none}.big .gnome{justify-content:flex-end}
.win{height:48px;padding:0 14px}.win.dark{background:#1f1f24;color:#f2f2f2}.win.light{background:#eceff4;color:#262626}.win small{font-size:12px;line-height:15px;text-align:right}.win u{width:24px;height:24px;border-radius:5px}.win u.round{border-radius:12px;border:3px solid #6b87b0;box-sizing:border-box}.run{border-bottom:3px solid #e07a3a;padding:3px 3px 1px;border-radius:3px}
.tabs{display:flex;width:860px;padding:8px 8px 0;box-sizing:border-box;gap:2px;font-size:13px;border-radius:10px 10px 0 0}.tab{display:flex;gap:9px;align-items:center;width:190px;padding:8px 12px;border-radius:9px 9px 0 0}.tab em{margin-left:auto;font-style:normal;opacity:.6}.tab u{width:14px;height:14px;border-radius:7px;background:#8b8b95}
.tabs.dark{background:#2a2a31;color:#eee}.tabs.dark .on{background:#44444e}.tabs.light{background:#d9dce3;color:#222}.tabs.light .on{background:#fff}
.phone{width:380px;height:310px;box-sizing:border-box;border:6px solid #000;border-bottom:0;border-radius:34px 34px 0 0;background:linear-gradient(#8fa7a8,#c9b79c);padding:14px 20px}.phone{color:#20242a}.phone p{margin:0 0 26px;font-size:13px;font-weight:600}
.apps{display:grid;grid-template-columns:repeat(4,72px);gap:24px 14px;font-size:12px;text-align:center}.apps span{display:block}.apps u,.apps img{display:block;width:72px;height:72px;margin:0 0 5px;border-radius:36px}.apps img.squircle{border-radius:20px}.apps img.mono{background:#ffd9b8}'''

def ideas():
    h = '<div class="over">'+''.join(f'<div>{icon(128, i)}{icon(16, i)}{i.letter}</div>' for i in IDEAS)+'</div>'
    for i in IDEAS:
        h += f'<h3><b>{i.letter}</b>{i.name}<span>{i.line}</span></h3><div class="r">'
        for ground in ('', ' l'):
            h += f'<div class="g{ground}">{icon(512, i)}<div class="c">{icon(128, i)}<div class="s">'+''.join(icon(s, i) for s in (48, 32, 24, 16))+f'</div><figure style="margin:0">{img(small(i, 16), 160)}<figcaption>16, enlarged</figcaption></figure></div></div>'
        h += '</div>'
    return h

def fig(x, cap): return f'<figure>{x}<figcaption>{cap}</figcaption></figure>'
def file(name, w): 
    from PIL import Image
    return img(Image.open(os.path.join(build.HERE, name)), w)

def vector(name, height):
    with open(os.path.join(build.HERE, name), 'rb') as f: return f'<img height="{height}" style="align-self:flex-start" alt="{build.NAME}" src="data:image/svg+xml;base64,{base64.b64encode(f.read()).decode()}">'

def used():
    h = f'<h2>{PICK.letter} in use</h2><div class="r">'
    h += '<div>'+fig(gnome(['running'], 'light'), 'Linux top bar, one colour')+fig(gnome(['running'], 'color'), 'Linux top bar, coloured')+fig(gnome(STATES, 'light'), 'All four: idle, running, paused, break')+fig(gnome(STATES, 'color'), 'The same, coloured')+'</div>'
    h += '<div>'+fig(windows('dark', 'running', 'light'), 'Windows taskbar, dark')+fig(windows('light', 'running', 'dark'), 'Windows taskbar, light')+fig(windows('light', 'break', 'color'), 'Windows taskbar, light, coloured: a break')+'</div></div>'
    h += '<div class="r">'+fig(f'<div class="big">{gnome(STATES, "light")}</div>', 'Idle, running, paused, break. Three times larger')+fig(f'<div class="big">{gnome(STATES, "color")}</div>', 'Coloured')+'</div>'
    h += '<div class="r">'+fig(tab('light'), 'Browser tab')+fig(tab('dark'), 'Browser tab, dark')+'</div>'
    h += '<div class="r">'+fig(f'<div class="r">{phone()}</div>', 'Phone home screen: round, rounded square, one colour')+'</div>'
    for c, n in (('', 'light'), (' l', 'dark')):
        w = f'wordmark-wide-{n}.png'; one = vector(f'wordmark-one-colour-{n}.svg', 72)
        h += (f'<div class="g{c}" style="align-items:center;margin-bottom:20px;width:fit-content"><div class="c">{file(w, 660)}{one}</div>'
              f'<div class="c">{file(w, 264)}{file(w, 132)}{vector(f"wordmark-one-colour-{n}.svg", 24)}</div>{file(f"wordmark-square-{n}.png", 512)}</div>')
    h += '<p>The name: large, then 48 and 24 pixels high, as in a page head.</p>'
    h += '<div style="margin-top:26px">'+fig(file('social-1200x630.png', 1200), 'Picture for links, 1200 x 630')+'</div>'
    return h

def main():
    os.makedirs(OUT, exist_ok=True)
    page = lambda body: f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{build.NAME}: the logo</title><style>\n{CSS}\n</style><main>{body}</main></html>\n'
    with open(os.path.join(OUT, 'index.html'), 'w') as f:
        f.write(page(f'<h1>A sign for {build.NAME}</h1><p>Five ideas in real size. {PICK.letter} is chosen.</p>{ideas()}{used()}'))
    tmp = os.environ.get('SHEET_TMP')      # the two halves alone, to take ideas.png and use.png from
    for name, body in (('ideas', ideas()), ('use', used())) if tmp else ():
        with open(os.path.join(tmp, name+'.html'), 'w') as f: f.write(page(body))


if __name__ == '__main__': main()
