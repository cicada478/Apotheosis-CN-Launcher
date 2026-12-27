"""Desktop run history. All artwork and translated strings stay in the local game jar."""
import io
import json
import re
import sys
import zipfile
from pathlib import Path

from project_paths import BASE

sys.path.insert(0,str(BASE/'.tools/history_lib'))
try:
    from PIL import Image, ImageTk, ImageOps
except ImportError:
    Image=None
finally:
    sys.path.pop(0)


def norm(s):
    return re.sub('[^a-z0-9]','',s.lower())


# V2.3.4 card variables: damage, block, magic. A pair means base and upgraded.
VALUES={
'Strike_R':((6,9),),'Defend_R':(0,(5,8)),'Bash':((8,10),0,(2,3)),
'Shrug It Off':(0,(8,11)),'Sword Boomerang':(3,0,(3,4)),'Pummel':(2,0,(4,5)),
'Feed':((10,12),0,(3,4)),'Feel No Pain':(0,0,(3,4)),'Fiend Fire':((7,10),),
'Uppercut':(13,0,(1,2)),'Impervious':(0,(30,40)),'Pommel Strike':((9,10),0,(1,2)),
'Warcry':(0,0,(1,2)),'Spot Weakness':(0,0,(3,4)),'Intimidate':(0,0,(1,2)),
'Shockwave':(0,0,(3,5)),'Flame Barrier':(0,(12,16),(4,6)),'Disarm':(0,0,(2,3)),
'Evolve':(0,0,(1,2)),'True Grit':(0,(7,9)),'Reckless Charge':((7,10),),
'Dramatic Entrance':((8,12),),'Offering':(0,0,(3,5)),'Dropkick':((5,8),),
'Ghostly Armor':(0,(10,13)),'Sever Soul':((16,22),),'Power Through':(0,(15,20)),
'Demon Form':(0,0,(2,3)),'Inflame':(0,0,(2,3)),'Burning Pact':(0,0,(2,3)),
'PanicButton':(0,(30,40),2),'Armaments':(0,5),'Bludgeon':((32,42),),
'Clothesline':((12,14),0,(2,3)),'Double Tap':(0,0,(1,2)),'Second Wind':(0,(5,7)),
'Twin Strike':((5,7),),'Blood for Blood':((18,22),),'Headbutt':((9,12),),
'Thunderclap':((4,7),),'Anger':((6,8),),'Cleave':((8,11),),'Iron Wave':((5,7),(5,7)),
'Carnage':((20,28),),'Heavy Blade':(14,0,(3,5)),'Immolate':((21,28),),
'Wild Strike':((12,17),),'Perfected Strike':(6,0,(2,3)),'Flex':(0,0,(2,4)),
'Battle Trance':(0,0,(3,4)),'Berserk':(0,0,(2,1)), 'Metallicize':(0,0,(3,4)),'Reaper':((4,5),),'Limit Break':(),
'Rage':(0,0,(3,5)),'Whirlwind':((5,8),),'Juggernaut':(0,0,(5,7)),
'Dark Embrace':(),'Rupture':(0,0,(1,2)),'Sentinel':(0,(5,8),(2,3)),
'Clash':((14,18),),'Rampage':(8,0,(5,8)),'Fire Breathing':(0,0,(6,10)),
'Bloodletting':(0,0,(2,3)),'Combust':(0,0,(5,7)),'Hemokinesis':((15,20),0,2)
}
RELIC_VALUES={'Burning Blood':6,'Brimstone':(2,1),'PreservedInsect':25,'Self Forming Clay':3,
'Centennial Puzzle':3,'Red Mask':1,'Runic Cube':1,'Torii':5,'Vajra':1,'Red Skull':3,
'MawBank':12,'Bag of Marbles':1,'Calipers':15,'Bag of Preparation':2,'HornCleat':14,
'TungstenRod':1,'MealTicket':15,'TheAbacus':6,'Boot':4,'Mercury Hourglass':3,
'Happy Flower':3,'Toy Ornithopter':5,'Du-Vu Doll':1,'Bird Faced Urn':2,
'Champion Belt':1,'Shuriken':3,'Meat on the Bone':12,'Anchor':10,'Orichalcum':6,
'Lantern':1,'Blood Vial':2,'Smooth Stone':1,'Akabeko':8,'Pantograph':25}
ENCOUNTERS={
'Centurion and Healer':'百夫长与神秘术士','Awakened One':'觉醒者','3 Cultists':'邪教徒 ×3',
'Masked Bandits':'蒙面强盗','Mind Bloom Boss Battle':'心灵绽放 · 首领战','Book of Stabbing':'扎人之书',
'Looter':'抢劫犯','Snecko':'异蛇','Jaw Worm Horde':'大颚虫群','Slavers':'奴隶贩子队伍',
'Large Slime':'大型史莱姆','Slime Boss':'史莱姆老大','Orb Walker':'圆球行者','Reptomancer':'蛇女',
'Automaton':'铜制机械人偶','Cultist and Chosen':'邪教徒与被拣选者','Cultist':'邪教徒',
'Shield and Spear':'尖塔之盾与尖塔之矛','Transient':'倏忽魔','Maw':'巨口怪','Exordium Thugs':'塔底混编敌群',
'Champ':'冠军','Lagavulin':'乐加维林','Spheric Guardian':'圆球守护者','Red Slaver':'红奴隶贩子',
'Hexaghost':'六火亡魂','2 Louse':'虱虫 ×2','2 Fungi Beasts':'真菌兽 ×2','Time Eater':'时间吞噬者',
'3 Shapes':'几何体 ×3','Chosen':'被拣选者','Sentry and Sphere':'哨卫与圆球守护者','3 Darklings':'黑暗之血 ×3',
'Gremlin Leader':'地精首领','Snake Plant':'蛇花','The Heart':'腐化之心','Shell Parasite':'带壳寄生怪',
'Nemesis':'天罚','Gremlin Nob':'地精大块头','Gremlin Gang':'地精群','Spire Growth':'尖塔生长物',
'Writhing Mass':'蠕动团块','3 Louse':'虱虫 ×3','Jaw Worm':'大颚虫','Small Slimes':'小型史莱姆群',
'4 Shapes':'几何体 ×4','2 Orb Walkers':'圆球行者 ×2','Chosen and Byrds':'被拣选者与异鸟',
'Blue Slaver':'蓝奴隶贩子','3 Sentries':'哨卫 ×3'}
ROOMS={'M':('monster','普通战斗'),'E':('elite','精英战斗'),'B':('boss','首领战斗'),
       'R':('rest','营火'),'T':('chest','宝箱'),'$':('shop','商店'),'?':('unknown','事件'),
       None:('bosschest','幕间结算')}
RARITY={'BASIC':'基础','COMMON':'普通','UNCOMMON':'罕见','RARE':'稀有','CURSE':'诅咒','SPECIAL':'特殊'}


def clean(s):
    s=re.sub(r'#[rgbypw]|\*','',s).replace(' NL ','\n')
    s=re.sub(r'\[[ERGBP]\]', ' ⚡ ',s)
    return re.sub(r' +([，。；])',r'\1',s).strip()


class Art:
    def __init__(self,base,w):
        self.w=w
        self.cache={}
        self.cards={}
        self.relics={}
        self.events={}
        self.monsters={}
        self.portraits={}
        self.icons={}
        self.jar=None
        try:
            self.jar=zipfile.ZipFile(base/'lib/desktop-1.0.jar')
            self.load_assets(self.jar)
        except (KeyError,OSError,zipfile.BadZipFile,ValueError):
            pass
        w.bind('<Destroy>',lambda e:self.jar.close() if e.widget==w and self.jar else None,add='+')

    def icon_path(self, key):
        k = norm({'White Beast Statue':'WhiteBeast','WingedGreaves':'WingBoots'}.get(key, key))
        return self.icons.get(k) or self.icons.get(k.removeprefix('the'))

    def load_assets(self, z):
        for k in ('cards','relics','events','monsters'):
            setattr(self, k, json.loads(z.read('localization/zhs/'+k+'.json')))
        self.portraits = {norm(Path(n).stem):n for n in z.namelist()
                          if re.match('images/1024Portraits/(red|colorless|curse)/.*png$', n)}
        self.icons = {norm(Path(n).stem):n for n in z.namelist()
                      if re.fullmatch('images/relics/[^/]+[.]png', n)}
        for n in z.namelist():
            if n.startswith('com/megacrit/cardcrawl/relics/') and n.endswith('.class'):
                match = re.search(rb'([a-zA-Z0-9_]+)[.]png', z.read(n))
                if match and norm(match[1].decode()) in self.icons:
                    self.icons[norm(Path(n).stem)] = self.icons[norm(match[1].decode())]

    def photo(self,name,width,height,style='fit'):
        key=(name,width,height,style)
        if not self.jar or not name or not Image:
            return None
        if key not in self.cache:
            try:
                im=Image.open(io.BytesIO(self.jar.read(name))).convert('RGBA')
                size=(width,height)
                if style=='banner':
                    im=ImageOps.fit(im,size,centering=(.5,.32))
                    mask=Image.new('L',(width,1))
                    mask.putdata([int(215-185*min(1,x/width*1.6)**2+125*(x/width)**5) for x in range(width)])
                    im=Image.composite(Image.new('RGBA',size,'#101b28'),im,mask.resize(size))
                    for k in list(self.cache):
                        if k[-1]=='banner':
                            self.cache.pop(k)
                elif style=='crop':
                    im=ImageOps.fit(im,size)
                else:
                    if 'mapIcons/' in name:
                        im=im.crop(im.getbbox())
                    im.thumbnail(size,Image.Resampling.LANCZOS)
                self.cache[key]=ImageTk.PhotoImage(im,master=self.w)
            except (KeyError,OSError,ValueError):
                return None
        return self.cache[key]

    def portrait(self,item,large=False):
        k=item['id']
        name=self.portraits.get(norm(k.removesuffix('_R')))
        return self.photo(name,260,144,'crop') if large else self.photo(name,54,38,'crop')

    def card(self,c):
        k=c['id']
        entry=self.cards.get(k,{})
        plus=bool(c.get('upgrades') or '+' in c['name'])
        text=(entry.get('UPGRADE_DESCRIPTION') if plus and k!='Body Slam' else None) or entry.get('DESCRIPTION','')
        if k=='Searing Blow':
            n=int(c.get('upgrades') or 0)
            text=text.replace('!D!',str(12+n*(n+7)//2))
        for var,val in zip('DBM',VALUES.get(k,())):
            text=text.replace('!'+var+'!',str(val[int(plus)] if isinstance(val,tuple) else val))
        text=re.sub('![A-Z]!','（数值未知）',text)
        cost={-1:'X',-2:'不可打出'}.get(c.get('cost'),c.get('cost','—'))
        return c['name'],f"{RARITY.get(c.get('rarity'),'')}  ·  费用 {cost}",clean(text),self.portrait(c,True)

    def relic(self,item,icon):
        k=item['id']
        entry=self.relics.get(k,{})
        parts=entry.get('DESCRIPTIONS') or ['']
        text=parts[0]
        if len(parts)>1:
            if k in RELIC_VALUES:
                val=RELIC_VALUES[k]
                for x,s in zip(val if isinstance(val,tuple) else (val,),parts[1:]):
                    text+=str(x)+s
            elif k in ('Cursed Key','Coffee Dripper','Fusion Hammer',"Philosopher's Stone",'Sozu'):
                text=parts[1]+parts[0]
            elif k=='Gremlin Horn':
                text+=parts[1]
            elif text.endswith('#b'):
                text+='（数值未知）'+parts[1]
        return item['name'],clean(text),clean(entry.get('FLAVOR','')),icon

    def floor(self,m,i,room,icon):
        lines=[]
        num=i+1
        def on_floor(k):
            return [v for v in m.get(k,[]) if v.get('floor')==num]
        def card(k):
            return self.cards.get(k.split('+')[0],{}).get('NAME',k)+('+' if '+' in k else '')
        for d in on_floor('damage_taken'):
            key=d['enemies']
            enemy=self.monsters.get(key,{}).get('NAME',ENCOUNTERS.get(key,key))
            lines.append(f"{enemy}  ·  {d['turns']:g} 回合  ·  受伤 {d['damage']:g}")
        for d in on_floor('event_choices'):
            k=d['event_name']
            lines.append(self.events.get(k,{}).get('NAME',k))
        for d in on_floor('campfire_choices'):
            lines.append({'REST':'休息','SMITH':'锻造','RECALL':'回忆','LIFT':'举重','DIG':'挖掘','PURGE':'移除'}.get(d['key'],d['key'])+'  '+card(d.get('data') or ''))
        for d in on_floor('card_choices'):
            k=d['picked']
            lines.append({'SKIP':'跳过选牌','Singing Bowl':'歌唱碗'}.get(k,'选牌  '+card(k)))
        for d in on_floor('relics_obtained'):
            k=d['key']
            lines.append('遗物  '+self.relics.get(k,{}).get('NAME',k))
        for f,k in zip(m.get('item_purchase_floors',[]),m.get('items_purchased',[])):
            if f==num:
                lines.append('购买  '+self.relics.get(k,{}).get('NAME',card(k)))
        stats=[]
        for key,label in [('current_hp_per_floor','生命'),('gold_per_floor','金币')]:
            values=m.get(key,[])
            if i<len(values):
                stats.append(f'{label} {values[i]:g}')
        return f'第 {num} 层   /   {room}','   ·   '.join(stats),'\n'.join(lines),icon


class Hover:
    def __init__(self,w,canvas):
        import tkinter as tk
        self.canvas=canvas
        self.pop=tk.Toplevel(w)
        self.pop.withdraw()
        self.pop.overrideredirect(True)
        self.pop.configure(bg='#b79e65',padx=1,pady=1)
        self.pop.transient(w)
        self.inner=tk.Frame(self.pop,bg='#101d29',padx=12,pady=10)
        self.inner.pack()
        self.img=tk.Label(self.inner,bg='#101d29')
        self.labels=[]
        for color,size in [('#ffd58b',12),('#7dd8c8',10),('#e2e9ed',10)]:
            self.labels.append(tk.Label(self.inner,wraplength=260,justify='left',fg=color,
                bg='#101d29',font=('Microsoft YaHei UI',size)))
        self.tips={}
        self.active=None
        canvas.bind('<Motion>',self.move)
        canvas.bind('<Leave>',self.hide)
        canvas.bind('<MouseWheel>',self.hide,add='+')
        w.bind('<Unmap>',self.hide,add='+')
        w.bind('<FocusOut>',self.hide,add='+')

    def hide(self,event=None):
        self.active=None
        if self.pop.winfo_exists():
            self.pop.withdraw()

    def reset(self):
        self.hide()
        self.tips.clear()

    def add(self,x,y,width,height,fn):
        self.tips[(x,y,x+width,y+height)]=fn

    def move(self,e):
        x,y=self.canvas.canvasx(e.x),self.canvas.canvasy(e.y)
        for rect,fn in self.tips.items():
            a,b,c,d=rect
            if a<=x<c and b<=y<d:
                if rect!=self.active:
                    self.active=rect
                    title,sub,body,img=fn()
                    self.img.pack_forget()
                    for label in self.labels:
                        label.pack_forget()
                    if img:
                        self.img.config(image=img)
                        self.img.pack(pady=(0,6))
                    for label,text in zip(self.labels,(title,sub,body)):
                        if text:
                            label.config(text=text)
                            label.pack(anchor='w',pady=2)
                    self.pop.update_idletasks()
                    self.pop.deiconify()
                    self.pop.lift()
                px,py=e.x_root+18,e.y_root+16
                if px+self.pop.winfo_reqwidth()>self.pop.winfo_screenwidth():
                    px=e.x_root-self.pop.winfo_reqwidth()-16
                py=min(py,self.pop.winfo_screenheight()-self.pop.winfo_reqheight()-50)
                self.pop.geometry(f'+{max(0,px)}+{max(0,py)}')
                return
        if self.active:
            self.hide()
