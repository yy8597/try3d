# 卫生间 EEVEE 实时预览

2026-12-08，V23-bathroom-eevee-1。基于现有卫生间精细场景增加独立 Blender 实时预览；原网页及暂缓的烘焙入口保留。本次没有运行光照贴图或探针烘焙，没有改用 Cycles 生成新图。

## 打开与操作

双击 [打开 EEVEE 预览](../scripts/open_bathroom_eevee.command)，或在 Blender 4.1 打开 [bathroom-eevee.blend](../output/v23-connected-partition/eevee/bathroom-eevee.blend)。启动脚本使用独立实例，避免替换已打开的 Blender 文档；文件已保存为 EEVEE、Rendered 着色、室内起始视角，打开无需点击“开始采样”。首次进入仍可能短暂编译材质。

- 鼠标中键拖动旋转，Shift＋中键平移，滚轮缩放。触控板操作取决于 Blender 本机偏好设置。
- 需要站在房间内查看时，鼠标置于三维区域按 Shift＋` 进入步行导航，W/A/S/D 前后左右，E/Q 升降，鼠标转头，左键确认，Esc 退出。
- 迷失视角可关闭后重新打开文件，或不保存修改恢复室内初始视角。
- 本次未把网页的方向键绑定和“近墙穿透、仍保留照明”迁移到 Blender。外部旋转仍会被实体墙/顶板挡住；应从室内观察，或继续使用 [原网页预览](http://127.0.0.1:8765/viewer/bathroom/)。不要删除墙或隐藏顶板来冒充相同光照条件。

## 场景与画质

输入为 `photoreal/bathroom-cycles.blend`，保留234片绿色砖、68片白砖及原倒角/程序釉面、砖缝、马桶、窗框、完整墙与遮光顶板。白砖400×800mm竖铺、同侧靠窗淋浴段绿色及原确认尺寸不变。绿砖100×100、淋浴深830mm、灯功率和饰面厚度仍是原暂定项。其他区域地面保持不透明；只隐藏其他区域物件，不删除结构。原 `.blend`、GLB、OBJ不覆盖。

使用本机 Blender 4.1.0 的 `BLENDER_EEVEE`，不是4.2以后重写的 EEVEE Next。启用屏幕空间反射、环境遮蔽、实时阴影与 AgX；关闭接触阴影以减少本场景表面的伪影。保持原窗外170W、两盏24W面光源，另加16W宽面补光模拟缺失的间接漫反射；补光不投射阴影、不制造额外高光。这是艺术近似，不是动态全局光照或实际照度标定。

实时视口使用16个抗锯齿采样、2像素预览尺寸（降低内部渲染分辨率，界面尺寸不变），只将每个工作区最大的三维区域设为Rendered，避免多个区域重复实时着色。EEVEE仍有自动时域抗锯齿/软阴影累积，但并非原网页多次光线反弹的路径追踪，也不需要手动启动。室内与近景导出使用128采样，和16采样实时拖动的细节质量应区分。

已目视核对 [室内效果](../output/v23-connected-partition/eevee/bathroom-eevee.png)、[釉面近景](../output/v23-connected-partition/eevee/bathroom-eevee-closeup.png) 及 [视口导出](../output/v23-connected-partition/eevee/bathroom-eevee-viewport.png)。亮釉可看到窗口/灯具反射、砖边和细缝；顶面/地面软阴影仍有条带，部分砖缝和边缘有屏幕空间伪影，低分辨率拖动会损失锐度，不能标为照片级效果或等同 Cycles。关掉软阴影虽能消除部分条带，但会产生过硬的窗影，本版保留软阴影并公开局限。

SSR只能利用画面中已有深度信息，移出画面的物体或被遮挡物体可能不出现在反射里。未做任何反射探针、光照贴图或间接光体积烘焙。

## 流畅度验证

数值见 [实际视口测量](../output/v23-connected-partition/eevee/viewport-benchmark.json)，最终一次1816×1482像素视口、2像素预览、16采样下，实际重绘约35.29次/秒，平均间隔28.34ms、P95为38.03ms，记录260次重绘/7.34秒。此前1410×1258窗口曾测得38.18次/秒，不能跨尺寸直接比较。连续小幅室内转动，计数真正的POST_PIXEL重绘回调；预热5秒，之后测量约8秒，驱动请求上限120Hz。统计包含UI调度，不是纯GPU耗时，也不是任意复杂视角的帧率保证。初始着色器编译不计入稳态均值；原始测量文件保留尺寸、采样和P95。

首次大Retina视口2973×1947、全分辨率下约8.71次重绘/秒，说明桌面引擎也受分辨率影响。调整窗口和2像素预览后另行测量，不能把两次不同分辨率直接当作引擎等条件加速比。静态图渲染耗时见 `validation.json.images`，其中包含初始化/保存，绝不换算成视口FPS。

视口配图通过Blender原生OpenGL视口导出生成，位于计时之外，不是桌面截图；实际重绘计时与它分开。早期Metal直接读帧缓冲得到无效黑图，已舍弃，未将其作为效果证据。

## 配置、数据与复现

`references/finishes/bathroom-eevee.json`保存独立预览配置，构建毫米模型时复制到`model.json.rendering.bathroom_eevee_preview`。只增加渲染元数据，原walls、solids、rooms、openings、fixture_layout和面积不变；卫生间仍为3.3712㎡。`validation.json`保存原场景SHA256和砖片计数，原文件不得被预览构建覆盖。常规毫米模型/网页构建不会启动 Blender、图片渲染或烘焙。

```sh
# 重建独立场景及两张EEVEE图，约数秒；不烘焙。
/Applications/Blender.app/Contents/MacOS/Blender -b -t 8 --python scripts/preview_bathroom_eevee.py
# 如只需要场景、不需要导出图片：在上一命令末尾添加 -- --no-images

# 普通打开，不运行自动转动测试。
scripts/open_bathroom_eevee.command

# 可选：另开窗口测量真实视口，结束后恢复起始视角，保留窗口。
/Applications/Blender.app/Contents/MacOS/Blender -p 80 80 1100 850 output/v23-connected-partition/eevee/bathroom-eevee.blend --python scripts/preview_bathroom_eevee.py -- --benchmark

# 同步渲染配置与检查，均不会执行上述渲染。
.venv312/bin/python scripts/connect_bathroom_partition.py
.venv312/bin/python -m unittest discover -s tests -q
```

原网页入口、默认快速32/手动开始、近墙穿透和烘焙暂缓策略全部保留。EEVEE试验尚未替代网页，也不意味着以后必须迁移到桌面；后续应由实际画质和交互体验决定是否继续用此路线或评估更新引擎。

验证完成：56项Python检查通过；原场景SHA256与结构/房间/洞口/物件逐字段保持，配置副本一致。最终两张128采样EEVEE图片分别耗时约2.34/2.13秒（包含初始化和保存，已运行过引擎后的本机结果，不代表首次启动时间或视口帧率）。
