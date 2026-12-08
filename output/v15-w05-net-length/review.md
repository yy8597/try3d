# V15 W05长度估算登记

几何基线V13；纠正V14含交接区的1114mm估算，用户确认长度不含垂直墙体W19厚度，数值仍为估算、待确认。

- 当前横向跨度x=802至879.0，量至W19左侧墙面，不含W19厚度；实体仍贯通交接区以保持材料不重算。
- 计算：(879.0−802) × 10.76534182618736 = 828.931321mm；展示为约829mm。
- `length_mm_candidate`保留计算精度；`length_mm_estimate_rounded`为829；`length_status`为`estimated_pending_confirmation`。活动墙与毫米候选墙记录同步。
- 原含交接区跨度103.5px约1114.21mm；扣除W19厚26.5px约285.28mm，净长77px约828.93mm。W19厚度也是图像估算，不能视为确认280mm。
- W05厚130mm仍为已确认值；该确认不延伸至长度。未新增已确认长度或原图OCR尺寸。
- 像素几何、墙体合并掩膜、门窗、尺寸关联和此前确认均沿用V13。历史V13保留。
- `junction-detail.png`及未重绘的审核裁片是沿用的V13历史材料；当前长度查看下方新局部图。

[W05长度局部图](w05-length-detail.png) · [完整叠加图](association-overlay.png) · [完整数据](recognition.json) · [估算依据](wall-length-estimate.json)

复现：`.venv312/bin/python scripts/record_w05_length.py`
