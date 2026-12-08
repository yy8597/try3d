# V14 W05长度估算登记

基线V13；用户要求补记约1114mm，状态为估算、待确认。

- 当前横向跨度x=802至905.5，包含归W05的完整W19交接区。
- 计算：(905.5−802) × 10.76534182618736 = 1114.212879mm；展示为约1114mm。
- `length_mm_candidate`保留计算精度；`length_mm_estimate_rounded`为1114；`length_status`为`estimated_pending_confirmation`。活动墙与毫米候选墙记录同步。
- W05厚130mm仍为已确认值；该确认不延伸至长度。未新增已确认长度或原图OCR尺寸。
- 像素几何、墙体合并掩膜、门窗、尺寸关联和此前确认均沿用V13。历史V13保留。
- `junction-detail.png`及未重绘的审核裁片是沿用的V13历史材料；当前长度查看下方新局部图。

[W05长度局部图](w05-length-detail.png) · [完整叠加图](association-overlay.png) · [完整数据](recognition.json) · [估算依据](wall-length-estimate.json)

复现：`.venv312/bin/python scripts/record_w05_length.py`
