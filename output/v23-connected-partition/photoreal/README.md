# 卫生间物理渲染对照

本目录用于检查亮面墙砖的真实感。可旋转查看器仍是实时近似；本目录输出由现有毫米模型驱动的Blender Cycles固定视角渲染，不是现场照片。

- `bathroom-cycles.png`：卫生间室内视角。
- `bathroom-tiles-closeup.png`：绿白交界处近景。
- `bathroom-cycles.blend`：可继续编辑的Blender场景，使用米制。
- `render-settings.json`：输入模型、渲染引擎、砖数及确认/暂定范围。

结构及白模物件导入现有含物件OBJ；绿色仍是W19同侧靠窗淋浴段，暂按830mm深，白砖400×800mm竖铺。真实砖片与凹入的砖缝分别建模：亮釉不覆盖砖缝；砖边倒圆、微小釉面起伏参与反射。渲染表皮厚9mm、倒角、窗边收口、灯功率仅用于材质验证，不回写结构尺寸或地面面积。地面仍为原白模材质。

复现（需要本机Blender 4.1+，不加入Python识别依赖）：

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b -t 8 --python scripts/render_bathroom_cycles.py
```
