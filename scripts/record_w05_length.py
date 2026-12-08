"""Record W05's scale-derived length without changing V13 geometry."""
import copy
import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw
from calibrate_dimensions import font

ROOT = Path(__file__).resolve().parents[1]


def export():
    source = ROOT / 'output/v13-w05-thickness'
    out = ROOT / 'output/v15-w05-net-length'
    baseline = json.loads((source / 'recognition.json').read_text())
    result = copy.deepcopy(baseline)
    wall = next(w for w in result['walls'] if w['id'] == 'W05')
    x1, _, material_right, _ = wall['box']
    perpendicular = next(w for w in result['walls'] if w['id'] == 'W19')
    x2 = perpendicular['box'][0]
    scale = result['calibration']['scales']['x']['mm_per_pixel']
    length = (x2 - x1) * scale
    fields = dict(length_mm_candidate=length, length_mm_estimate_rounded=round(length),
                  length_status='estimated_pending_confirmation',
                  length_basis='W05_left_edge_to_W19_left_face_excluding_W19_thickness',
                  length_span_x_px=[x1, x2],
                  length_material_extent_mm_candidate=(material_right-x1)*scale,
                  length_excluded_W19_thickness_mm_candidate=(material_right-x2)*scale)
    wall.update(fields)
    next(w for w in result['metric_geometry_candidate']['walls'] if w['id'] == 'W05').update(fields)
    result.update(version=15, baseline='output/v13-w05-thickness/recognition.json',
                  revision_type='W05_estimated_length_metadata_only')
    result['wall_length_estimation'] = {
        'wall_id': 'W05', **fields, 'span_x_px': [x1, x2], 'mm_per_pixel': scale,
        'source': 'user_requested_recording_of_estimate',
        'numeric_value_confirmed': False, 'geometry_changed': False,
        'raw_reply': '长度应该不不带垂直墙体厚度的',
        'supersedes': 'V14 length estimate including perpendicular wall thickness',
        'length_scope_confirmed': True,
        'previous_length_mm_candidate': (material_right-x1)*scale}
    shutil.copytree(source, out, dirs_exist_ok=True)
    (out / 'recognition.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    (out / 'wall-length-estimate.json').write_text(json.dumps(result['wall_length_estimation'], ensure_ascii=False, indent=2))
    # Reuse frozen V13 images: this revision adds a dimension label, not new geometry.
    for name, offset in [('structure', 95), ('overlay', 95), ('dimensions', 95),
                         ('calibration-overlay', 130), ('association-overlay', 150)]:
        im = Image.open(source / f'{name}.png').convert('RGB')
        dr = ImageDraw.Draw(im)
        dr.rectangle((0, 0, im.width, offset - 2), fill='#101921')
        dr.text((22, 12), 'V15 W05长度约829mm：估算值，待确认', font=font(24), fill='#ffd16f')
        dr.text((22, 51), 'W05厚130mm已确认；W19扣减130mm、既有墙体与尺寸关联保持。', font=font(18), fill='#c8dce9')
        if offset >= 130:
            dr.text((22, 88), '长度扣除W19厚度，量至W19左侧墙面；沿用横向比例10.7653 mm/px，几何未改动。', font=font(17), fill='#c8dce9')
        y = 395 + offset
        dr.line((x1, 348 + offset, x1, y + 5), fill='#ffd16f', width=2)
        dr.line((x2, 348 + offset, x2, y + 5), fill='#ffd16f', width=2)
        dr.line((x1, y, x2, y), fill='#ffd16f', width=2)
        label = 'W05 ≈829 mm（估算·待确认）'
        box = dr.textbbox((930, y - 12), label, font=font(18))
        dr.rectangle((box[0]-4, box[1]-4, box[2]+4, box[3]+4), fill='#101921')
        dr.text((930, y - 12), label, font=font(18), fill='#ffd16f')
        im.save(out / f'{name}.png')
    im = Image.open(out / 'structure.png')
    im.crop((770, 380, 1355, 535)).resize((1170, 310)).save(out / 'w05-length-detail.png')
    (out / 'review.md').write_text(f'''# V15 W05长度估算登记

几何基线V13；纠正V14含交接区的1114mm估算，用户确认长度不含垂直墙体W19厚度，数值仍为估算、待确认。

- 当前横向跨度x={x1}至{x2}，量至W19左侧墙面，不含W19厚度；实体仍贯通交接区以保持材料不重算。
- 计算：({x2}−{x1}) × {scale} = {length:.6f}mm；展示为约829mm。
- `length_mm_candidate`保留计算精度；`length_mm_estimate_rounded`为829；`length_status`为`estimated_pending_confirmation`。活动墙与毫米候选墙记录同步。
- 原含交接区跨度103.5px约1114.21mm；扣除W19厚26.5px约285.28mm，净长77px约828.93mm。W19厚度也是图像估算，不能视为确认280mm。
- W05厚130mm仍为已确认值；该确认不延伸至长度。未新增已确认长度或原图OCR尺寸。
- 像素几何、墙体合并掩膜、门窗、尺寸关联和此前确认均沿用V13。历史V13保留。
- `junction-detail.png`及未重绘的审核裁片是沿用的V13历史材料；当前长度查看下方新局部图。

[W05长度局部图](w05-length-detail.png) · [完整叠加图](association-overlay.png) · [完整数据](recognition.json) · [估算依据](wall-length-estimate.json)

复现：`.venv312/bin/python scripts/record_w05_length.py`
''')
    # Check the exported metadata and unchanged structure against the frozen baseline.
    check = copy.deepcopy(result)
    for collection in (check['walls'], check['metric_geometry_candidate']['walls']):
        target = next(w for w in collection if w['id'] == 'W05')
        for key in fields:
            del target[key]
    for key in ('version', 'baseline', 'revision_type'):
        check[key] = baseline[key]
    del check['wall_length_estimation']
    assert check == baseline
    assert round(length) == 829 and 'length_mm_confirmed' not in wall
    assert (source / 'wall-union.png').read_bytes() == (out / 'wall-union.png').read_bytes()
    print(json.dumps(result['wall_length_estimation'], ensure_ascii=False, indent=2))


if __name__ == '__main__':
    export()
