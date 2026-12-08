# V23 可旋转三维白模

本轮用户指定层高2600mm，按图上标注和已确认值构造统一毫米布局候选，缺失和冲突标为暂定。已按用户需求补充白模物件及可隐藏遮光顶板，无装修材质。

查看器：http://127.0.0.1:8765/viewer/ 。服务关闭时在项目根目录运行 `.venv312/bin/python scripts/serve_white_model.py`。

![毫米布局](metric-plan.png)

## 实际步骤

1. 冻结读取V21，不覆盖像素墙、OCR、历史房间环和确认记录。
2. 按外廓、顶/底/左右尺寸链建立毫米墙边平面；相邻识别线归并共面，未知端点分段插值。平面配对均保留候选状态。
3. V21卫生间原点注册到全局[5340,280]，W05上/下边2240/2370，W19止于2240；W20从2370到3610。W11分界X10380，右端X12520，长2140。
4. 在同一毫米输入上重做六区闭合与连续多边形面积；不沿用旧像素面积。卧室半门槛宽从局部134.375变为全局140，干区面积有小幅变化。
5. 按窗台、门顶、各窗顶及墙顶的实际高度带对实体取并集，避免墙角及共用墙重复。窗高按用户确认值；窗台900与门顶2100仍为暂定，窗顶由两者推导。
6. 使用本地固定Three.js 0.180.0、OrbitControls及OBJExporter制作查看器。旋转/缩放/平移、俯视、剖切、暂定定位和OBJ导出均可操作。

## 当前尺寸约束

| 约束 | 标注mm | 模型mm | 状态 |
| --- | ---: | ---: | --- |
| 统一层高 | 2600 | 2600 | confirmed |
| 外廓总宽 | 12800 | 12800 | numeric_confirmed_plane_assignment_provisional |
| 外廓总深 | 6930 | 6930 | numeric_confirmed_plane_assignment_provisional |
| 卧室净深 | 3050 | 3050 | numeric_confirmed_plane_assignment_provisional |
| 卫生间净宽 | 1720 | 1720 | user_identified_dimension |
| 卫生间净深 | 1960 | 1960 | numeric_confirmed_plane_assignment_provisional |
| W05厚度 | 130 | 130 | confirmed |
| W11右段长度 | 2140 | 2140 | confirmed |
| N02宽度 | 1440 | 1440 | numeric_confirmed_plane_assignment_provisional |
| N03宽度 | 820 | 820 | numeric_confirmed_plane_assignment_provisional |
| W01窗内侧净长 | 1200 | 1200 | drawing_numeric_dimension_plane_assignment_provisional |
| 顶墙第二段 | 3300 | 3300 | drawing_numeric_dimension_plane_assignment_provisional |
| 卫生间窗左距 | 430 | 430 | drawing_numeric_dimension_plane_assignment_provisional |
| 卫生间窗宽 | 540 | 540 | drawing_numeric_dimension_plane_assignment_provisional |
| 卫生间窗右距 | 750 | 750 | drawing_numeric_dimension_plane_assignment_provisional |
| 下部左净跨度 | 3930 | 3930 | drawing_numeric_dimension_plane_assignment_provisional |
| W13水平跨度 | 3320 | 3320 | drawing_numeric_dimension_plane_assignment_provisional |
| W14竖向跨度 | 970 | 970 | drawing_numeric_dimension_plane_assignment_provisional |
| N05竖向跨度 | 1460 | 1460 | drawing_numeric_dimension_plane_assignment_provisional |
| W15竖向跨度 | 610 | 610 | drawing_numeric_dimension_plane_assignment_provisional |
| 厨房右侧净深 | 1810 | 1810 | drawing_numeric_dimension_plane_assignment_provisional |
| W11下边至底墙上边 | 950 | 950 | drawing_numeric_dimension_plane_assignment_provisional |
| 上链水平跨度 | 4550 | 4550 | drawing_numeric_dimension_plane_assignment_provisional |
| 卫生间窗高 | 1440 | 1440 | user_confirmed_numeric_height |
| 客厅/餐厅区窗高 | 1430 | 1430 | user_confirmed_numeric_height |
| 厨房窗高 | 1430 | 1430 | user_confirmed_numeric_height |
| 卧室窗高 | 1410 | 1410 | user_confirmed_numeric_height |
| 次卧窗高 | 1410 | 1410 | user_confirmed_numeric_height |

数字满足不代表端点墙边已经用户确认。未用约束、原OCR和旧参考尺寸完整保存在model.json的source_dimensions。旧150/940、700凸起及330/240不用于补墙。

## 暂定与冲突

### P1 卫生间 / 干区墙边暂定

沿用V21的U1～U3方案：W05上边距顶墙内边1960，厚130；干区主体960，保留280下侧带。墙边关联仍待确认。

### P2 窗台标高及门高暂定

窗高已确认：N04/N05两卧室1410，N01卫生间1440，N02客厅/餐厅区与N03厨房1430。窗台仍暂按900，窗顶相应2310/2340/2330；门顶2100及平面门洞未确认。

### P4 入口连接与厨房门洞暂定

入口水平连接只作为地面分析边界，未增实体墙；厨房门口沿已接受分区跨度示意，未确认门净宽。

### P5 870尺寸链相差80

按上链4550定位W11左端X9890，下链870对应的跨度为950，相差80。保留4550布局、870标注作冲突，W11左段490暂定。

### P6 未绑定墙位与厚度暂定

未被尺寸直接约束的端点按相邻尺寸平面插值；邻近1～数像素线归并共面，主体多处厚280仍属墙边关联候选。全部平面几何均非完整实测。

## 面积与数据

| 区域 | 本版候选面积㎡ |
| --- | ---: |
| 卧室 | 14.525625 |
| 卫生间 | 3.371200 |
| 干区/过道 | 2.360117 |
| 次卧 | 12.168527 |
| 餐厅/玄关 | 13.706416 |
| 厨房 | 3.602379 |

六区合计49.734265㎡。另有1处未归属碎片约0.000272㎡，单列；总外包面积62.9524㎡包含实体、窗带和分析排除带。V21报告保留为历史，非本版算量依据。

- [model.json](model.json)：本版权威毫米墙体、房间环、分高实体并集、尺寸来源、残差与暂定项。
- [recognition.json](recognition.json)：原像素识别及历史字段保留；white_model指向本版，旧floor_plan_candidate仍属V21。
- [provisional-dimensions.json](provisional-dimensions.json)：暂定项和尺寸约束单独导出。
- [white-model-metres.obj](white-model-metres.obj)：查看器导出的白模，单位米、Y向上；数据JSON单位毫米、Z为竖向。
- [白模预览](white-model.png)：浏览器渲染导出；模型无装修贴图。

## 检查与复现

```sh
.venv312/bin/python scripts/connect_bathroom_partition.py
.venv312/bin/python -m unittest discover -s tests -q
.venv312/bin/python scripts/serve_white_model.py
```

56项检查通过，包括确认约束、W05净长、父墙排除、六区毫米环面积、面积收支、地面与实体不重叠、D02不切墙及原V21不修改。浏览器验证渲染、自动旋转、俯视、暂定定位、1200剖切与2600恢复、OBJ导出。
OBJ/预览通过查看器导出后归档到本目录；重建数据后如几何变化，重新导出。Python运行依赖不变，Three.js运行文件已本地存放，可离线查看；Playwright安装依赖冲突，交互验证改用已连接浏览器。

剖切只裁剪显示，不改变数据和OBJ墙高。2600暂按地面至墙顶，无楼板/吊顶构造厚度；未做完整实体拓扑定稿、最终墙面面积或施工算量。

## 本轮隔墙连接修正

按用户截图将卧室与卫生间之间W17/W23的细缝连接，新增W25实体，厚280mm沿用相邻墙，层高2600mm。原CL-BATH-SLIT由地面分析封口改为实体，不再在analysis_closures中重复保留。W17/W23原ID和卧室正常门口D01保留；D02只作旧符号，不另切洞。连接关系CON-W17-W23单独保存，P3移入resolved_issues，其余5项暂定不变。原像素墙作为历史证据不覆盖，本版实际几何见model.json。

六区地面轮廓和面积与V22相同：补墙位置此前已排除为分析封口。实体足迹增加的面积与分析排除带减少的面积相等，保持总账守恒。V22归档保持，当前查看器加载V23。

## 顶部遮光修正（V23-lighting-1）

用户确认增加不透光顶板，可隐藏查看。顶板覆盖外包轮廓，名义高2600mm，显示面上偏2mm避免共面闪烁，厚度未指定。隐藏只关闭颜色/主视图深度写入，物体仍参与阴影深度渲染，因此不会重新变成露天采光。采用RGBA阴影深度，墙面接收阴影；半球补光从1.8降为0.28，主方向光2.8，模拟从门窗进入的直射光。环境补光仅保证暗部可读，不是精确日照或多次反射模拟。

顶板是独立采光示意面，不参与已确认结构实体、地面面积及结构OBJ算量。model.json.rendering保存显示/遮光约定；浏览器已验证显示开关、隐藏后遮光保留，预览按隐藏表面保留遮光归档。

## 窗高确认（V23-window-heights-1）

两卧室N04/N05窗高1410；卫生间N01窗高1440；客厅/餐厅区N02、厨房N03窗高1430，单位毫米，均为用户确认。客厅按现有客厅/餐厅区外窗N02对应，不更改ROOM-04次卧名称。窗台900仍暂定，因此窗顶分别2310、2340、2330为派生暂定标高，不表示窗台已确认。旧CH/LD原始识别保留历史。

高度带按0、900、2100、2310、2330、2340、2600动态取并集，保证每扇窗洞与上方实体正确。地面轮廓和面积不变；OBJ及预览重新导出。修改前快照保存于history/before-confirmed-window-heights/。

## 红标室内光源（V23-indoor-lights-1）

按用户截图补入12处灯光：卧室2、卫生间2、干区4、次卧1、餐厅/玄关2、厨房1。红色粗圆圈/圆角矩形作为灯位，原图细红墙线和家具不参与。截图位置经锚点和原毫米平面映射估算；卫生间单独使用已纠正的局部深度。灯高暂按2500mm，光色/亮度/120度光束均为预览暂定。

使用带阴影的向下聚光近似，圆形/矩形仅示意标记形状，不指定灯具产品；墙面阻挡灯光，顶板持续遮光。可开关室内灯、调整总亮度和隐藏灯位标记。灯光与标记不计结构OBJ及地面面积。配置与截图位于references/lighting，模型rendering.indoor_lighting保存副本。修改前预览/数据保存在history/before-indoor-lights/。

## 柔和光照修正（V23-soft-lighting-1）

针对顶部和上半墙面过暗、射灯光斑过强，调整为柔和直射加间接反射近似：半球补光0.65、暖中性漫反射补光0.45，室外方向光1.8；12处原灯位不变，直射强度乘0.7、光束140度、边缘完全柔化，ACES曝光1.05。顶板仍完整投影遮光，未取消顶部遮挡；上部提亮来自模拟墙顶漫反射的环境补光，不是重新开放天光。此为实时预览近似，非路径追踪。查看器可调柔和补光。修改前预览保存于history/before-soft-lighting/。

## 按用户要求补充白模物件（V23-white-fixtures-1）

新增7项：卫生间马桶、干区台面、厨房半开双轨移门、L形台面、水槽和油烟机、餐厅冰箱。位置参考原图符号，尺寸、安装高度、半开状态及预留距离均为候选；采用白色素面，无装修贴图。台面高850、移门高2100、冰箱高1850、马桶背水箱高800；水槽真实留孔、盆体深200和白模龙头；油烟机底1770、顶部2500。详见references/fixtures/white-fixtures.json。

物件为独立fixture_layout，不新增墙、不扣地面面积；原结构OBJ保留，完整白模另导出white-model-furnished-metres.obj。显示开关可隐藏物件，重新计算阴影；导出完整模型始终包含物件。修改前快照保存在history/before-white-fixtures/。

## 厨房三扇玻璃移门修正（V23-white-fixtures-2）

用户确认三扇、玻璃、靠冰箱收拢；F03保留原门洞位置，三片透明玻璃配白框，收拢在平面Y较小的F07冰箱侧。当前以三扇叠放开启示意，折叠/联动五金及具体开启角度仍暂定；门高2100及洞口尺寸沿用候选。玻璃透光为实时近似，玻璃面不投不透明阴影，边框仍投影。完整OBJ包含三扇几何，但OBJ不保存玻璃透射外观。结构、地面和其他物件不变；修改前归档history/before-kitchen-glass-door/。

## 卫生间墙砖预览（V23-bathroom-tiles-1）

参考assets/weishengjian.jpg：马桶F01背后的W19室内侧铺浅绿色亮面小方砖，卫生间其余实体墙面铺暖白大砖；满高2600，保留窗洞及实际墙体空隙。绿砖100×100、白砖300×600、缝2mm均为视觉暂定规格。以程序化釉面、砖缝和轻微色差近似照片，不投影照片中的洁具/反光。配置references/finishes/bathroom-tiles.json，模型wall_finishes保留副本。材质表面跟随剖切，不计结构OBJ/地面面积；OBJ仍导出白模几何。修改前归档history/before-bathroom-tiles/。

## 墙砖范围与白砖规格纠正（V23-bathroom-tiles-2，替代上一轮）

用户确认白砖400×800mm竖铺，只保留大砖接缝；绿色仅在与马桶同侧、靠窗的淋浴段，水箱背后恢复白砖。W19内侧Y280～1110暂作830深淋浴段，准确分界待实测，方向与范围语义已确认；其他三侧全白。移除白砖凹凸贴图，调整阴影偏移消除细条纹伪影。结构和面积保持，旧预览归档history/before-shower-tile-correction/。

## 真实瓷砖PBR与亮釉（V23-bathroom-glossy-pbr-1）

使用Poly Haven Interior Tiles（Charlotte Baglioni，CC0）的1K diffuse/normal/roughness本地素材，仅采样砖面并按参考图重新调色、重排毫米网格，不沿用素材的菱形缝。白400×800竖铺、绿100×100及830淋浴段保持。亮釉clearcoat=1，低粗糙度、微法线与砖缝差异；在卫生间中心以完整墙高和不透光顶板捕获一次房间环境，PMREM作为瓷砖反射。不是商品同款测量材质，也不是动态光线追踪。配置及来源见references/finishes和assets/materials/interior-tiles/source.json，离线可用。结构/面积/OBJ保持，修改前history/before-glossy-pbr/。

## 真实感校验：物理渲染对照（V23-bathroom-cycles-1）

上一轮实时预览仍呈平涂感，不能把PBR接入等同照片真实感。本轮导入相同结构/白模物件，使用Blender Cycles固定视角渲染；实际砖片、窄倒角、凹入砖缝与釉面起伏参与反射，顶板不透光，N01窗光和两处原卫生间灯位提供面光，多次反射计算间接光。白400×800竖铺、淋浴段绿色及所有原几何保持；9mm渲染表皮、倒角、光功率均暂定，不回写结构和面积。

配置references/finishes/bathroom-cycles.json，入口scripts/render_bathroom_cycles.py，图像及可编辑blend见photoreal/。实时预览和高清固定视角分别提供，未声称网页已有同等动态渲染质量。

## 卫生间精细渐进预览（V23-bathroom-progressive-1）

独立入口/ viewer/bathroom /（实际路径无空格），导入与Cycles同源的bathroom-detail.glb，含356网格、绿234片/裁片、白68片/裁片，饰面真实倒角/凹缝。Noise釉面起伏从Blender烘焙为两张512px高度图。保持原全屋墙体白模作为遮挡上下文，精细材质只用于卫生间。

拖动时渲染同一精细场景的快速预览；停止250ms后WebGPU路径追踪累积32/96/256采样并用本地OIDN降噪，相机变化清空旧采样。原不透光顶板继续参与光线遮挡。两种参考相机从Blender导出实际视场角和位置，可同视角滑动对比Cycles。进入手动旋转退出固定对比，避免错位图误作一致结果。材质转换、色调和积分器仍有差异。所有代码/模型/降噪权重本地部署；版本和数据见references/finishes/bathroom-progressive.json。

## 卫生间双模式可旋转预览（V23-bathroom-baked-1）

按用户最新要求暂缓烘焙，默认快速32采样、手动开始的可旋转渐进模式，移动视角后清空并暂停；烘焙脚本、已有试验光照和手动切换入口保留，但不自动执行烘焙或加载烘焙资产。两种模式切换不复位相机。移除两查看器中固定Cycles图入口及滑动覆盖图，历史物理场景和图像只保留复现档案。烘焙使用独立UV1及2048²线性HDR，不烘入高光/色调映射；基础色乘归一化光照，实时釉面反射单独计算，避免重复漫反射补光。结构、房间面积、窗洞、物件和已确认铺贴保持。光照/墙体改变需重新烘焙；单一局部探针不等于精确光线追踪。配置references/finishes/bathroom-baked.json，脚本scripts/bake_bathroom_lighting.py，阶段性状态见bathroom-baked-validation.json；最终效果与性能对比未验收，完整步骤见主文档最新补充。

## 近墙穿透观察（V23-bathroom-progressive-4）

默认开启穿透近墙，房间内不裁切；相机在卫生间外侧时按观察侧自动建立临近墙/顶板裁切面，视觉内偏12mm跨过9mm饰面。快速预览使用clipShadows=false的ClippingGroup，渐进模式只前移相机首条射线；完整实体、阴影和反射射线保持。不使用材质透明或删除墙体。新增外侧观察预设及开关，变更后清空采样、等待手动开始。烘焙仍暂缓、不自动加载。

## 其他房间地面补齐（V23-bathroom-progressive-5）

原卫生间精细GLB只有卫生间地面，其他房间地面缺失。本轮按model.rooms毫米轮廓在运行时补入其余5区不透明地面，顶面0、向下90mm为沿用白模的展示厚度，不是结构板厚确认。其他地面独立于近墙裁切组；首条射线若先撞到卫生间以外地面，保留原起点，避免穿墙逻辑跳过地面。GLB、毫米实体及面积不变，不启动烘焙。

## 网页实时增强（V23-bathroom-realtime-1）

默认enhanced，独立精细光栅场景，带阴影聚光灯近似原面光源、GTAO、SSR与完整房间局部反射；不烘焙、不读取光照资产。正常拖动内部70%分辨率，停下100%；同路径性能测试固定100%尺寸。保留渐进32采样手动切换/开始及近墙穿透，其他房间地面不透明。反射仅运行时捕获六个方向，主视图裁切不影响阴影和环境捕获；间接光仍是补光近似。配置bathroom-realtime.json，效果/性能/限制见docs/卫生间网页实时增强.md。

## 莱姆石大砖表面150mm方格（2026-12-08）

用户澄清“一块大砖上小块分隔”，并确认150。按大砖表面150×150mm装饰小方格处理，不是将地面全部改铺150mm独立小砖。原600×600mm整砖继续作为未确认候选，每块对应4×4格；整砖边界实体2mm缝保持。新增decorative_grid_mm=150及确认语义，decorative_joint_mm=1.5、装饰缝色#9e988b仍为外观候选。

surfaces.js在莱姆石本地DataTexture上按毫米尺度叠加浅色差分隔和轻微高度变化，使用像素覆盖抗锯齿，不制造深槽、不增加150mm实体拼接。增强/渐进共用；结构、面积、原600mm网格实体、吊顶/马桶/浴帘不变。配置同步model.rendering与preview-scene.surface_preview；离线固定入口offline/bathroom-offline.html已重新打包。无渲染或烘焙。

离线资源一致性、原五组Node通过；新增检查150mm内部线位实际写入纹理且600mm实体规格保持。独立包经HTTP实际渲染，控制台无应用错误，证据output/v23-connected-partition/bathroom-150mm-divided-floor.jpg。file协议仍未由工具实测，沿用前述限制。此前600mm地砖说明仅指整砖候选，不能将用户回复150解释为整砖尺寸。

## 空格平移与室内漫游（2026-12-08）

用户选择空格拖动与室内漫游，并要求操作提示。新增共享navigation.js接入HTTP app.js和离线offline.js，避免两套快捷键行为分叉。普通模式左键旋转、按空格把左键映射为OrbitControls平移，松开恢复；右键、方向键平移及滚轮缩放保持。空格不触发页面滚动，表单/按钮的普通快捷键不被劫持。

点击“进入室内漫游”从室内预设开始，WASD沿水平视线方向连续移动，Q升/E降，Shift加速，左键拖动仅改变朝向、不围绕物件旋转；空格拖动仍可平移。普通速度0.4m/s、加速1.2m/s为交互候选，使用每帧时间并限制后台时间跳变，斜向归一化。漫游暂停滚轮轨道缩放以免混用，Esc或按钮退出后恢复旋转/缩放；退出保留当前位置。自由观察，不含碰撞、人体高度约束或自动导航，不代表人体净空校验。

按键松开、窗口失焦或页面隐藏会清除移动/空格状态，防止持续漂移。转头使用pointer capture，垂直视角限制避免翻转；画布底部随模式显示当前操作，侧栏保留完整提示。网页移动继续触发原相机变化流程，暂停渐进采样并取消未完成对比；不启用自动采样、不改模型/照明/面积。离线包已在offline/bathroom-offline.html重建，manifest.features记录space_drag_pan、first_person_walk和navigation_hints。

验证：六组Node（含navigation.test.mjs）及离线嵌入一致性测试通过。导航测试覆盖空格映射/恢复、移动速度、Shift、松键、blur/hidden清理、原地转头及Esc退出。浏览器实际确认独立包与HTTP网页W/D移动使相机/目标共同平移；转头相机位置保持、目标改变；Esc恢复普通模式，侧栏及底部提示切换，无应用错误，渐进仍显示待手动开始。自动化输入在拖动前会释放按键，故空格和拖动的组合未在浏览器端完成可靠验证，空格按下/松开提示与状态切换已观察、映射行为由测试覆盖，不将普通旋转误报为平移成功。file协议仍受既有工具策略限制。截图output/v23-connected-partition/bathroom-navigation-preview.jpg。
