"""Create a five-region review packet from V9; no recognition data is changed."""
from pathlib import Path
import json,math
from PIL import Image,ImageDraw
from calibrate_dimensions import ROOT,font

OUT=ROOT/'output/v9-associated/regional-review'
REGIONS=[
 {'id':'A','title':'卧室左侧窗与下方横墙','file':'A-bedroom.png',
  'issue_numbers':[1,2,3,11,12,13,22,24,25,44,45,51,52,53],
  'questions':[
   {'id':'A1','question':'左侧竖窗旁，室内墙面基准是否是图中 A1 指向的靠房间侧白线，而非窗框内轨？','recommendation':'建议按室内墙面延续线解释；窗框内轨不作墙面。需要你确认具体这条线。','answer_hint':'是 / 不是这条线 / 不确定'},
   {'id':'A2','question':'3050 是否量到下方横墙上侧；其下的 280 是否量该横墙上下两面之间？','recommendation':'从标注位置看建议这样解释；280 数字已确认，这次只确认它对应哪两条墙边。','answer_hint':'两项都对 / 只3050对 / 只280对 / 需调整'}],
  'agent_work':'570、610 及重复 280 的刻度合并、1—4px 偏移和窗框内轨排除由算法继续处理，不要求重确认已确认数值。'},
 {'id':'B','title':'卫生间右侧尺寸链','file':'B-bathroom.png','issue_numbers':list(range(26,35)),
  'questions':[
   {'id':'B1','question':'830、1130、150、940 对应的横向位置，现状是否仍有实体短墙/隔断？还是这些标注属于改动前布局或非墙构件？','recommendation':'当前 V8 缺少对应墙面，建议先作参考，不据尺寸补墙；你已删除的 W18 保持删除。请确认这些标注是否仍约束现状墙体。','answer_hint':'仍有墙，需要补结构 / 旧标注不约束现状 / 部分仍有效 / 不确定'},
   {'id':'B2','question':'右侧外排读数是否为 1960？','recommendation':'原图看起来为1960，且830+1130=1960；OCR误成1966等。此前尚未明确确认这一项。','answer_hint':'1960正确 / 其他数值 / 看不清'}],
  'agent_work':'同一尺寸内外排重复匹配及缺少墙边的状态由算法处理；不恢复 W18，也不将浴室家具边线当作墙。'},
 {'id':'C','title':'厨房上侧与两处横窗','file':'C-kitchen-top.png',
  'issue_numbers':[46,47,48,49,50,54,55,56,57,58,59,60,61,62],
  'questions':[
   {'id':'C1','question':'1440 和 820 是否分别对应图中两处横窗的墙洞口宽度，而非窗框内部玻璃宽度？','recommendation':'建议分别关联 N02、N03 的洞口两侧墙边；当前只识别到窗外包框，尚不能把框线直接当墙边。','answer_hint':'两者都是洞口宽 / 仅1440是 / 仅820是 / 其他解释'},
   {'id':'C2','question':'上方250、460、2380等尺寸是否还适用于你调整后的厨房门口/墙体布局？','recommendation':'部分刻度在当前结构中找不到墙边，可能关联原门口凸起、错位或其他构件。建议暂不驱动当前平墙，请确认适用性。','answer_hint':'仍适用现状墙体 / 属旧布局仅参考 / 部分适用 / 不确定'}],
  'agent_work':'4550、700、1100 等投影较远或像素偏差，由算法保留多候选并继续核对；先不要求你按像素逐条定位。'},
 {'id':'D','title':'厨房下侧330/240与右侧缺字','file':'D-kitchen-bottom.png',
  'issue_numbers':[8,9,10,17,18,19,20,36,37,38,39,40,41,42,43],
  'questions':[
   {'id':'D1','question':'已确认330和240的中间界点②③，在现状中是什么：墙体转角、门洞边，还是旧凸起/柜体位置？','recommendation':'②③只是尺寸刻度投影，当前绿色平墙上没有对应转角。建议保留数值、暂不绑定，不能凭它们把墙改出凸起。','answer_hint':'现状墙角 / 门洞边 / 旧凸起或柜体，仅参考 / 需另行说明'},
   {'id':'D2','question':'图中右侧外排缺字和右下遮挡读数，是否分别应为280、280、950、280、280（见D2条带）？','recommendation':'从对应内排、原图及尺寸链推测为这些值；它们是尚未明确确认的 S37、S46、S53、S54、S20，不重复询问已确认的S51等。','answer_hint':'这5项都正确 / 按S编号更正 / 有些看不清'}],
  'agent_work':'右侧1810已确认，无需重确认。2140起点和330/240分段的像素定位，在D1解释明确后由算法继续处理。'},
 {'id':'E','title':'客餐厅下部白色竖框与转角','file':'E-living-dining.png',
  'issue_numbers':[4,5,6,7,14,15,16,21,23,35],
  'questions':[
   {'id':'E1','question':'图中E1白色竖框是实体墙，还是邻近“保留”柜体文字对应的柜体/装饰框？','recommendation':'该处邻近红色柜体及保留说明，建议先不当实体墙，需你确认。3930/280端点不能因同一x坐标就绑到远处卧室门旁。','answer_hint':'实体墙 / 柜体或装饰框，忽略 / 部分是墙 / 不确定'},
   {'id':'E2','question':'下方左右两个E2绿色小框，是否均为实体墙转角并应计入相邻墙体？','recommendation':'建议是；对应 R01、R02 自动补全，需确认这两处轮廓属于实体墙。中间R03暂随E1判断，不一并确认。','answer_hint':'两处都是 / 仅左侧 / 仅右侧 / 需调整'}],
  'agent_work':'总长12800、6930与3930已经确认，不重复询问。远处共面墙段误投影、3320/4470对应的转角引用由算法修正。'}
]


def annotate(crop,box,marks,scale):
    d=ImageDraw.Draw(crop)
    for label,point,offset in marks:
        x=(point[0]-box[0])*scale;y=(point[1]-box[1])*scale
        xx=x+offset[0];yy=y+offset[1]
        d.ellipse((x-5,y-5,x+5,y+5),outline='#ffcf63',width=2)
        d.line((x,y,xx,yy+10),fill='#ffcf63',width=2)
        d.rectangle((xx-3,yy-2,xx+max(30,len(label)*12),yy+23),fill='#101921')
        d.text((xx,yy),label,font=font(18),fill='#ffcf63')


def panel(canvas,source,box,xy,scale,title,marks=()):
    crop=source.crop(box);crop=crop.resize((round(crop.width*scale),round(crop.height*scale)))
    annotate(crop,box,marks,scale)
    canvas.paste(crop,xy)
    dr=ImageDraw.Draw(canvas);dr.text((xy[0],xy[1]-25),title,font=font(16),fill='#c7d9e8')


def build():
    OUT.mkdir(parents=True,exist_ok=True)
    raw=Image.open(ROOT/'20261207-101707.jpg').convert('RGB')
    im=Image.open(ROOT/'output/v8-w08-corner/structure.png').convert('RGB')
    structure=im.crop((0,95,im.width,im.height))
    association=json.loads((ROOT/'output/v9-associated/dimension-associations.json').read_text())
    expected={int(q['id'][1:]) for q in association['issues']}
    supplied=[q for region in REGIONS for q in region['issue_numbers']]
    assert set(supplied)==expected and len(supplied)==len(set(supplied)),(expected-set(supplied),len(supplied))
    for region in REGIONS:
        rid=region['id'];height=850 if rid in ('A','B') else 800
        canvas=Image.new('RGB',(1100,height),'#101921');dr=ImageDraw.Draw(canvas)
        dr.text((22,17),f"{rid}  {region['title']}",font=font(27),fill='white')
        dr.text((22,58),'绿色是V8当前结构；底图白线可能属旧布局或构件，不能据颜色直接确认墙体。',font=font(17),fill='#a9bed0')
        if rid=='A':
            panel(canvas,structure,(96,145,425,510),(25,130),1.55,'结构与左侧标注',
                  [('A1',(250.5,310),(35,-20)),('A2',(275,477),(40,15))])
            panel(canvas,raw,(210,20,405,102),(575,130),2.2,'顶部280 / 1200 / 280')
            dr.text((575,355),'A1：靠房间侧墙面延续线？',font=font(21),fill='#ffcf63')
            dr.text((575,397),'A2：3050到横墙上面；',font=font(21),fill='#ffcf63')
            dr.text((575,434),'其下280量横墙厚度？',font=font(21),fill='#ffcf63')
        elif rid=='B':
            panel(canvas,structure,(680,145,925,498),(25,130),1.65,'卫生间当前结构（W18保持删除）',
                  [('B1',(850,258),(-80,5)),('B1',(850,363),(-80,10))])
            panel(canvas,raw,(1420,145,1518,498),(545,130),1.65,'对应原尺寸带（与左图同高）',
                  [('B2',(1493,272),(-85,0))])
            dr.text((765,160),'830 + 1130 = 1960',font=font(20),fill='#ffcf63')
            dr.text((765,210),'150、940所在位置',font=font(19),fill='#c7d9e8')
            dr.text((765,250),'目前缺少对应墙边。',font=font(19),fill='#c7d9e8')
        elif rid=='C':
            panel(canvas,raw,(895,20,1425,103),(25,125),1.85,'原始顶部尺寸（此处不更改读数）')
            panel(canvas,structure,(890,430,1425,700),(25,340),1.35,'两处横窗及厨房门口',
                  [('C1-1440',(1010,477),(-55,-45)),('C1-820',(1245,477),(-35,-45)),('C2',(1143,493),(-20,30))])
        elif rid=='D':
            panel(canvas,structure,(1110,620,1425,810),(25,130),1.8,'厨房下侧现状平墙',
                  [('①',(1135.5,671),(0,-45)),('②',(1167,671),(0,-45)),('③',(1187.7,671),(0,28)),('④',(1385.5,671),(-15,-45))])
            panel(canvas,raw,(1110,825,1425,910),(25,520),1.8,'330/240与2140原始标注；①②③④仅为刻度投影')
            # Individual missing-readout crops stay upright and retain source IDs.
            dr.text((655,110),'D2：请核对以下尚未确认读数',font=font(19),fill='#ffcf63')
            dims={d['id']:d for d in json.loads((ROOT/'output/v9-associated/recognition.json').read_text())['dimensions']}
            for i,(qid,value) in enumerate([('S37',280),('S46',280),('S53',950),('S54',280),('S20',280)]):
                a,b,c,d=dims[qid]['box'];crop=raw.crop((a-3,b-3,c+3,d+3))
                if dims[qid]['rotation']:crop=crop.rotate(-90,expand=True)
                crop=crop.resize((crop.width*2,crop.height*2));crop.thumbnail((180,55))
                yy=160+i*100;canvas.paste(crop,(655,yy))
                dr.text((835,yy+6),f'{qid} → 建议 {value}',font=font(17),fill='#c7d9e8')
        else:
            panel(canvas,structure,(285,610,1080,810),(25,130),1.3,'客餐厅下部当前结构',
                  [('E1',(694,700),(-70,-25)),('E2左',(315,786),(15,-45)),('E2右',(1040,786),(-60,-45))])
            panel(canvas,raw,(285,825,1080,910),(25,450),1.3,'原下部3930 / 280 / 3320与4470（数字不重复询问）')
            panel(canvas,raw,(670,620,740,785),(25,610),.8,'E1原图细节')
            dr.text((150,630),'E1 白色竖框邻近柜体及“保留”说明。',font=font(20),fill='#ffcf63')
            dr.text((150,675),'请先判定是墙还是柜体，再决定是否补结构。',font=font(20),fill='#c7d9e8')
        dr.text((22,height-43),'标记和文字仅用于提问；未改动V9数据，建议尚未作为确认结果写入。',font=font(17),fill='#a9bed0')
        canvas.save(OUT/region['file'])
    data={'baseline':'output/v9-associated/recognition.json','purpose':'regional_user_review_only',
          'geometry_changed':False,'pending_questions':sum(len(r['questions']) for r in REGIONS),
          'regions':REGIONS,'note':'Suggestions are not confirmations; existing confirmed numbers are not reopened.'}
    (OUT/'review-plan.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    lines=['# V9 分区域人工核对包','',
           '共62条关联疑点按5个区域归并为10个确认问题；不必逐条审核62个Q编号。毫米、总长和前述确认数字不再重复询问。建议没有写回确认数据，V9识别结果保持不变。','']
    for r in REGIONS:
        lines += [f"## {r['id']} {r['title']}",'',f"![{r['title']}]({r['file']})",'',
                  '| 问题 | 需要确认 | 建议判断 |','| --- | --- | --- |']
        for q in r['questions']:lines.append(f"| {q['id']} | {q['question']} | {q['recommendation']} |")
        lines += ['',f"由算法继续处理：{r['agent_work']}",'',
                  '覆盖原疑点：'+', '.join(f'Q{i:02}' for i in r['issue_numbers'])+'。','']
    lines += ['## 回复格式','',
              '可按 A1、A2、B1、B2、C1、C2、D1、D2、E1、E2 回复；不清楚的直接写“不确定”。不需要猜测像素坐标。','',
              'D2建议读数的依据是重复内排、图像外观和尺寸链，仍是新建议，不代表此前已确认。E1需区分柜体和墙体，继续遵守忽略家具的范围。','',
              '复现：`.venv312/bin/python scripts/build_regional_review.py`。','']
    (OUT/'review.md').write_text('\n'.join(lines))
    print(json.dumps({'regions':len(REGIONS),'questions':data['pending_questions'],'covered_issues':len(supplied),'output':str(OUT)},ensure_ascii=False))


if __name__=='__main__':build()
