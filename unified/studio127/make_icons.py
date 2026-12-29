"""Prepare resource catalog for the approved mascot art. No external files."""
from pathlib import Path
import json,sys,shutil
from PIL import Image,ImageDraw,ImageFilter
root=Path(sys.argv[1])
base=Path(__file__).parent
themes={1:('171020','6D34B1'),4:('0A182D','2D8ACF'),7:('24170E','A66425'),8:('0B2127','459C9C'),9:('102721','338871'),10:('17251B','A88C45'),11:('2B101D','A55169'),12:('281A11','A77436'),13:('2B253B','8F82B9'),14:('102B24','3F9C76'),15:('18191C','B1A384'),16:('29152F','DF7666')}
def rgb(h):return tuple(bytes.fromhex(h))
for n,(b,a) in themes.items():
    sprite=Image.open(base/'sprites'/f'studio-{n}.png').convert('RGBA')
    assert sprite.getchannel('A').getextrema()==(0,255)
    asset=root/'App/Assets.xcassets'/f'StudioMascot{n}.imageset'
    asset.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(base/'sprites'/f'studio-{n}.png',asset/'mascot.png')
    (asset/'Contents.json').write_text(json.dumps({'images':[{'filename':'mascot.png','idiom':'universal'}],'info':{'author':'xcode','version':1}}))
    # A clean opaque icon based on exactly the approved avatar; radial brand color.
    size=1024
    canvas=Image.new('RGB',(size,size),rgb(b))
    light=Image.new('RGB',(size,size),rgb(a))
    mask=Image.new('L',(size,size),0)
    ImageDraw.Draw(mask).ellipse((90,30,934,874), fill=135)
    mask=mask.filter(ImageFilter.GaussianBlur(160))
    canvas.paste(light,(0,0),mask)
    sprite.thumbnail((256,256))
    scale=min(810/sprite.width,790/sprite.height)
    sprite=sprite.resize((round(sprite.width*scale),round(sprite.height*scale)),Image.Resampling.LANCZOS)
    canvas.paste(sprite,((size-sprite.width)//2,(size-sprite.height)//2),sprite)
    icon=root/'App/Assets.xcassets'/f'StudioIcon{n}.appiconset'
    icon.mkdir(parents=True,exist_ok=True)
    canvas.save(icon/'Icon.png',optimize=True)
    (icon/'Contents.json').write_text(json.dumps({'images':[{'filename':'Icon.png','idiom':'universal','platform':'ios','size':'1024x1024'}],'info':{'author':'xcode','version':1}}))
    # In-app icon preview identical to the iOS alternate icon, smaller resource.
    preview=root/'App/Assets.xcassets'/f'StudioPreview{n}.imageset'
    preview.mkdir(parents=True,exist_ok=True)
    canvas.resize((160,160),Image.Resampling.LANCZOS).save(preview/'Icon.png',optimize=True)
    (preview/'Contents.json').write_text(json.dumps({'images':[{'filename':'Icon.png','idiom':'universal'}],'info':{'author':'xcode','version':1}}))
print('Verified 12 transparent avatar assets, 12 opaque alternate icons and previews.')
