"""角色定稿图：全片共用的关节纸片 + 表情/嘴型替换片。"""
from PIL import Image, ImageDraw
import chars as C, sets as S
from paper import font, FONT_SANS, FONT_SERIF
W,H=2400,1500
im=S.sky((244,222,186),(236,206,164),C.sd("sheetbg"),w=W,h=H)
d=ImageDraw.Draw(im)
d.text((60,40),"《熊家婆》角色定稿 · 毛毡剪纸关节纸片",font=font(FONT_SERIF,54),fill=(110,60,40))
d.text((62,112),"每个角色只剪一套纸片，全片共用；换装、表情、嘴型都用替换纸片；毛边用固定随机种子，每个镜头都一样。",font=font(FONT_SANS,28),fill=(120,84,60))
J,O=C.PERSON_JOINTS,C.PERSON_ORDER
G=900
C.draw_rig(im,C.person("jie"),J,O,(260,G-136*0.62),{"arm_f":15,"arm_b":-8},k=0.62)
C.draw_rig(im,C.person("mei","open","smile"),J,O,(520,G-136*0.52),{"arm_f":-10},k=0.52)
C.draw_rig(im,C.person("mom","open","smile"),J,O,(820,G-136*0.66),{"arm_f":20},k=0.66,flip=True)
C.draw_rig(im,C.bear("half","smirk",0,False,False),C.BEAR_JOINTS,C.BEAR_ORDER,(1260,G-142*0.66),{"arm_f":15},k=0.66)
C.draw_rig(im,C.bear("half","grin",1.0,True,True),C.BEAR_JOINTS,C.BEAR_ORDER,(1760,G-142*0.66),{"arm_f":35},k=0.66)
for x,t,s in [(260,"阿姊","蓝大襟衫·盘扣·双辫"),(520,"老妹","红大襟衫·双发髻"),(820,"阿妈","客家凉帽·围裙·竹篮"),(1260,"熊家婆（原形）","华南黑熊·胸前月牙白毛"),(1760,"熊家婆（乔装）","锅底灰抹脸·头帕·大襟衫")]:
    d.text((x,G+40),t,font=font(FONT_SERIF,36),fill=(90,50,36),anchor="mm")
    d.text((x,G+84),s,font=font(FONT_SANS,24),fill=(120,84,60),anchor="mm")
# 替换片：嘴型、眼睛
y0=1080
d.text((60,y0),"替换纸片：嘴型（闭 / 笑 / 张 / O）与眼睛（睁 / 半闭 / 闭 / 惊）",font=font(FONT_SANS,30),fill=(110,60,40))
x=80
for e,m,sc in [("open","closed",False),("open","smile",False),("open","open",False),("open","O",False),("half","closed",False),("closed","smile",False),("open","O",True)]:
    p=C._big_head("jie",e,m,"worried" if sc else "normal",sc).scaled(0.5)
    im.alpha_composite(p.img,(x,y0+50)); x+=p.img.width-10
for e,m in [("half","smirk"),("half","grin"),("wide","open"),("squint","chew")]:
    p=C._bear_head_big(e,m,0.0,False).scaled(0.46)
    im.alpha_composite(p.img,(x,y0+70)); x+=p.img.width-30
im.convert("RGB").save("out/角色定稿图.png")
print(x)
