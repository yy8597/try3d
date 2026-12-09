# 户型图识别与装修预览验证

当前为 **V23：卧室与卫生间隔墙已接通**。层高2600mm已确认；全屋使用统一毫米布局候选，缺失和冲突按P1、P2、P4～P6标为暂定，P3已解决。已补入用户指定的7项卫浴/厨房/冰箱白模；卫生间已按参考图增加墙砖预览；已增加可隐藏的遮光顶板，隐藏显示仍保留顶部遮光。

## 默认入口：三维白模

[打开在线三维白模](https://yy8597.github.io/try3d/) · [本地三维白模](http://127.0.0.1:8765/) · [离线默认入口](/Users/yy/Code/try3d/offline/index.html)

默认全屋白模，包含卫生间花洒、挡水条、抬高后的收拢浴帘、吊顶分板和地砖几何；与其他房间物件一起显示/导出。空格＋左键拖动平移，点击“进入室内漫游”后WASD移动、左键转头、Q/E升降、Shift加速、Esc退出。侧栏“进阶：卫生间精细预览”提供材质与光照模式。墙砖参考默认关闭。

离线文件固定放在 `offline/`：先打开 `index.html`（全屋白模，约8.6MiB），需要材质效果时点击进阶入口打开同目录 `bathroom-offline.html`（约7.3MiB）。`npm --prefix viewer/bathroom run build:offline` 同时更新两者。

白模与厨房精细预览均已补入窗右侧墙挂热水器，400×650×220mm、底高1500mm均暂定。

白模最新：顶吸烟机最低处距锅架暂按700mm，集烟罩下移177mm，顶部烟管保持2300mm；具体型号安装要求待定。厨房右侧双灶与油烟机已一起向窗台移280mm，靠窗边与窗下台面外沿基本对齐；吊顶暂按窗框上沿（卧室2310、卫生间/干区2340、餐厅/厨房2330mm），默认隐藏但遮光，顶灯在其下40mm。浴帘整体降低80mm，杆高2300。点击“厨房”可查看局部；精细预览仍沿用原吊顶与帘高。详见[本轮记录](docs/卫生间网页实时增强.md#白模厨房灶台窗顶吊顶与灯位2026-12-09)。

## 厨房精细预览

[打开厨房精细预览](http://127.0.0.1:8765/viewer/kitchen/) · [厨房单文件离线版](/Users/yy/Code/try3d/offline/kitchen-offline.html)。下部150mm白色方砖，上部暂按400×800mm竖铺至2330mm吊顶，分界约1357mm；地面已按用户样砖拟合暖棕色不规则木纹，替换原程序条纹，长边已旋转90°，暂按120～240mm宽窄混铺、长1200mm；已修复共面灰块和裁砖纹理拉伸，可点“地面近景”核对。灶面及台面右侧已延伸贴墙、不留空隙；灶面为白色玻璃、台面为带细拉丝与柔和方向性高光的哑光不锈钢，灶后小砖前叠加白色珐琅板，居中覆盖该墙净宽95%（约1720mm）；油烟机、热水器和灶面各自可切换不锈钢/白玻/黑玻；前两者默认不锈钢，灶面默认白玻。材质切换已统一反射环境，修复切换后周边反光基准跳变。窗光扩大且降低亮度；顶灯保持原500×280mm尺寸、降低亮度，压低集中亮点；实时面光阴影仍为近似。默认实时增强，支持旋转、平移、漫游与保留光照的近墙穿透；规格、起算面及材质候选详见[厨房记录](docs/厨房精细预览.md)。离线构建现同时生成三份HTML。

## 卫生间 EEVEE 桌面实时预览

新增独立 [EEVEE 场景](/Users/yy/Code/try3d/output/v23-connected-partition/eevee/bathroom-eevee.blend)，可用 [启动脚本](/Users/yy/Code/try3d/scripts/open_bathroom_eevee.command) 在独立 Blender 窗口打开。复用现有精细砖片/马桶/灯位，原网页预览保留，不执行光照烘焙；默认实时Rendered，16采样、2像素预览尺寸。中键旋转，Shift＋中键平移，滚轮缩放；室内步行用Shift＋`。本机1816×1482视口、2像素预览下连续小幅转动实测约35次重绘/秒（非全分辨率或所有视角保证）。本机为Blender4.1 EEVEE，间接光为补光近似，尚有软阴影/SSR伪影；原网页近墙穿透尚未迁移。

[使用说明、效果与实测](/Users/yy/Code/try3d/docs/卫生间EEVEE实时预览.md) · [室内效果](/Users/yy/Code/try3d/output/v23-connected-partition/eevee/bathroom-eevee.png) · [实际视口测量](/Users/yy/Code/try3d/output/v23-connected-partition/eevee/viewport-benchmark.json)

## 卫生间单文件离线预览

操作新增：按住空格＋左键拖动平移；点击“进入室内漫游”后WASD移动、左键拖动转头、Q升/E降、Shift加速、Esc退出。页面与画布底部提供操作提示。漫游不含墙体碰撞，网页和离线版共用导航逻辑。

最新增加白色铝扣板吊顶与莱姆石质感地砖，网页及离线包已同步。暂按吊顶300×600mm/完成高2590mm、暖灰米色大砖600×600mm为候选；用户确认砖面分隔为150×150mm小方格，暂按每块4×4分隔，颜色及缝宽为候选。

进阶精细预览可双击 [bathroom-offline.html](/Users/yy/Code/try3d/offline/bathroom-offline.html)，或在支持WebGPU的新版Chrome/Edge中打开。约7.3MiB，包含当前模型、纹理、代码与样式，无需启动服务或联网。保留实时增强、拖动旋转、方向键平移、四个视角和近墙穿透；保存图片改为下载PNG。原HTTP网页及其渐进/烘焙功能保持。

固定交付目录为 `offline/`，每次打包更新同名文件。重新打包：`npm --prefix viewer/bathroom run build:offline`；离线包是生成时的快照，修改场景后需重建。验证：`npm --prefix viewer/bathroom run test:offline`。独立文件经HTTP验证渲染、拖动、穿透及实际PNG下载；自动化浏览器禁止file协议，因此双击file路径未在该工具中实测。[实现、验证范围及说明](/Users/yy/Code/try3d/docs/卫生间网页实时增强.md)。

## 卫生间网页实时增强（当前默认）

[打开可旋转卫生间](http://127.0.0.1:8765/viewer/bathroom/)：默认实时增强，结合带阴影直接光、GTAO、SSR和完整房间局部反射；不做烘焙、不默认读取旧光照资产。正常拖动内部70%尺寸，停止后100%。保留方向键平移和近墙穿透，其他房间地面不透明。

渐进模式手动切换，默认快速32、手动开始；相机变化后暂停。旧烘焙试验保留在折叠区。保存对比生成增强/渐进同视角实际画面；流畅度测试固定两种光栅模式内部尺寸，不把快速预览当路径追踪帧率。本机560×658画布测得增强约119fps、原快速预览114.5fps，接近刷新上限，不能据此宣称增强更快；32档近景渐进约4.83秒完成。增强的间接光和面光源阴影为近似，效果与渐进仍有差别。

[使用、实现及验证](/Users/yy/Code/try3d/docs/卫生间网页实时增强.md) · [同视角效果对比](/Users/yy/Code/try3d/output/v23-connected-partition/bathroom-realtime-comparison.png) · [增强配置](/Users/yy/Code/try3d/references/finishes/bathroom-realtime.json) · [性能记录](/Users/yy/Code/try3d/output/v23-connected-partition/bathroom-realtime-benchmark.json)

精细预览已将原7mm深槽改为近齐平填缝（暂留0.2mm，浅暖灰树脂效果候选），保留缝宽和釉面起伏。瓷砖已按用户确认调整为**亮面珍珠釉**，实时增强与渐进共用材质定义，珠光强度暂按柔和效果拟合。白砖400×800竖铺，马桶侧墙绿白各980mm（1:1）；马桶向干区移50mm，居中白砖段，摆位仍为候选。原毫米结构/面积保持。当前仍需支持硬件加速WebGPU；独立EEVEE预览和旧渐进/烘焙资产保留。

## 打开白模

[打开可旋转三维白模](http://127.0.0.1:8765/viewer/)；本地服务已启动。若之后关闭，在项目根目录运行：

```sh
.venv312/bin/python scripts/serve_white_model.py
```

支持拖动旋转、滚轮缩放、右键平移、俯视、自动旋转、墙高剖切查看、暂定项定位、OBJ和图片导出，以及遮光顶板显示开关。剖切不改变实际2600mm墙高或导出数据。查看器源文件：[viewer/index.html](/Users/yy/Code/try3d/viewer/index.html)，需通过HTTP打开。

![三维白模](/Users/yy/Code/try3d/output/v23-connected-partition/white-model.png)

## 当前数据与暂定项

- [毫米模型数据](/Users/yy/Code/try3d/output/v23-connected-partition/model.json)：本版三维与面积的几何依据。
- [原图识别及版本指针](/Users/yy/Code/try3d/output/v23-connected-partition/recognition.json)：保留V21像素结构与历史面积，新增white_model。
- [白模OBJ，单位米](/Users/yy/Code/try3d/output/v23-connected-partition/white-model-metres.obj)。
- [隔墙连接、剩余暂定项与步骤](/Users/yy/Code/try3d/output/v23-connected-partition/review.md)。
- [毫米布局与暂定项总图](/Users/yy/Code/try3d/output/v23-connected-partition/metric-plan.png)。

采用12800×6930总外廓、卧室净深3050、卫生间1720×1960、W05厚130、W11右段2140等尺寸；数值确认与具体墙边关联分开。未绑定端点按毫米尺寸平面插值。窗高已确认：两卧室1410、卫生间1440、客厅/餐厅区及厨房1430。窗台900和门顶2100仍暂定，窗顶随窗高推导。新增W25连接W17与W23，形成2600mm高连续隔墙；D02不切W17，其余分析封口保持非实体。

P1湿区墙边、P2窗台标高及门高、P3隔墙连接已解决、P4入口连接/厨房入口、P5下链870对应950（差80）、P6其余插值墙位/厚度。模型和清单均可查看，详见本版review。

| 区域 | V23候选面积㎡ |
| --- | ---: |
| 卧室 | 14.5256 |
| 卫生间 | 3.3712 |
| 干区/过道 | 2.3601 |
| 次卧 | 12.1685 |
| 餐厅/玄关 | 13.7064 |
| 厨房 | 3.6024 |

六区约49.7343㎡，另有未归属碎片约0.000272㎡，均按本版毫米环重算。V21干区约2.3554㎡等历史报告保留；本轮全局尺寸平面归并、门槛宽度调整会改变面积。仍是候选模型，尚非全部实测布局或最终施工算量。

## 文档、复现与验证

- [方案与二十三轮验证记录](/Users/yy/Code/try3d/docs/户型图识别方案与验证记录.md)：完整过程、约定和复现。
- [AGENTS.md](/Users/yy/Code/try3d/AGENTS.md)：项目目的和后续编辑入口。
- [V21历史湿区毫米候选](/Users/yy/Code/try3d/output/v21-wet-metric-layout/review.md)：U1～U3仍待核对，本轮纳入P1。

```sh
.venv312/bin/python scripts/connect_bathroom_partition.py
.venv312/bin/python -m unittest discover -s tests -q
```

56项Python检查及近墙观察Node检查通过。浏览器已验证白模渲染、自动旋转、俯视、暂定项定位、剖切/恢复、OBJ导出。Python依赖沿用requirements.txt；Three.js 0.180.0及两个addons已本地固定在viewer/vendor，含MIT许可证。JSON用mm、Z向上；OBJ用m、Y向上，平面居中。重建毫米几何后应重新导出OBJ及预览，历史目录不覆盖。

顶部采光已修正：顶板名义高2600，作为无厚度遮光示意面；降低环境补光，主光从门窗方向进入。顶板隐藏只影响显示，不取消遮光；结构OBJ仍沿用原实体范围。渲染约定保存在model.json.rendering，详见本版review。

已按红色标记布置12处室内光源：卧室2、卫生间2、干区4、次卧1、餐厅/玄关2、厨房1。可开关、调节总亮度和隐藏灯位；安装高2500mm、光色/亮度暂定。位置配置及标注证据见[灯光配置](/Users/yy/Code/try3d/references/lighting/indoor-lights.json)，灯光不改变地面面积或结构OBJ。

光照已改为柔和直射＋漫反射补光近似，改善墙顶和墙面上部过暗、射灯光斑过强的问题。新增“柔和补光”滑块，默认45%；不透光顶板保持。配置rendering.revision=V23-soft-lighting-1，修改前预览位于history/before-soft-lighting/。

白模物件：卫生间马桶、干区台面、厨房靠冰箱侧收拢的三扇玻璃移门/L形台面/水槽/油烟机、餐厅冰箱。位置和尺寸均为候选，可单独隐藏；[物件配置](/Users/yy/Code/try3d/references/fixtures/white-fixtures.json)。使用“导出含物件”获取[完整白模OBJ](/Users/yy/Code/try3d/output/v23-connected-partition/white-model-furnished-metres.obj)，原结构OBJ及地面面积保持。

厨房移门已按确认改为玻璃三扇、靠冰箱收拢；具体折叠或联动机构仍暂定，以三扇叠放示意。透明外观在查看器中显示，OBJ仅导出几何。

卫生间墙砖参考assets/weishengjian.jpg：同侧靠窗淋浴段绿色小方砖，马桶背后及其他墙为400×800mm白砖竖铺；同侧绿白宽度已确认1:1，各980mm；绿砖规格及马桶居中位置暂定。查看器“卫生间”按钮可聚焦局部，“显示参考墙砖”可恢复白模。材质不计结构OBJ和面积，配置见references/finishes/bathroom-tiles.json。

[卫生间墙砖局部预览](/Users/yy/Code/try3d/output/v23-connected-partition/bathroom-tiles.png)。

卫生间已升级为真实瓷砖PBR素材（Poly Haven CC0）＋亮釉层＋房间环境反射，保留确认的竖铺规格和淋浴段范围。素材本地保存，属于参考效果而非同款产品实测。

[外侧穿墙观察实际画面](/Users/yy/Code/try3d/output/v23-connected-partition/bathroom-cutaway.png)。

## 保留的烘焙功能与复现

烘焙当前暂缓，没有自动运行任务。脚本保留了线性HDR直接/间接光、独立UV、光照降噪及局部反射的实现；最后一次改善UV分配的烘焙已按用户要求停止。此前试验资产仍保留，未完成效果与流畅度验收。

以下命令仅供后续明确恢复烘焙时手动执行，当前不需要运行：

```sh
/Applications/Blender.app/Contents/MacOS/Blender -b output/v23-connected-partition/photoreal/bathroom-cycles.blend -t 8 --python scripts/bake_bathroom_lighting.py
.venv312/bin/python scripts/denoise_bathroom_lightmap.py
npm --prefix viewer/bathroom ci --ignore-scripts
npm --prefix viewer/bathroom run build
```

只重建数据与验证不触发烘焙：

```sh
.venv312/bin/python scripts/connect_bathroom_partition.py
.venv312/bin/python -m unittest discover -s tests -q
```

旧Cycles图、可编辑场景和旧对比保留为历史资料；当前查看器不再提供固定图入口。若尺寸或灯光改变，恢复烘焙前需先更新离线场景及原渐进GLB；仅重建model.json不会更新光照资产。

卫生间实时增强的窗外天光已改为四点窗面采样和柔化阴影，降低硬切投影；保留遮光墙顶和手动渐进模式。实现与限制见网页实时增强文档“窗外天光柔化”。

绿白比例核对请使用卫生间“墙面正视”；已修复旧GLB缓存导致仍显示830mm绿砖的问题，当前资产随几何签名加载。

卫生间精细预览已加花洒设备、40mm挡水条与靠马桶墙端收拢的浴帘白模，安装尺寸暂定；配置见references/fixtures/bathroom-shower.json。
