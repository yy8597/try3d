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

## 全屋白模统一物件、导航及默认入口（2026-12-08）

用户要求卫生间新增白模及移动功能同步到“三维白模”，默认显示白模，精细预览作为进阶。网站根index.html跳到viewer/；viewer默认全屋轴测、墙砖参考关闭，侧栏标注进阶材质入口。保留原精细URL及其模式，不把精细渲染作为首次进入条件。

新增viewer/bathroom-white.js读取最新精细GLB，筛选Shower、Aluminium ceiling和Limestone floor共58个网格，统一白色粗糙材质，复用源几何与浴帘230/2330mm标高；不重复引入墙体、马桶或瓷砖墙面。GLB与全屋均Y向上、Z沿平面Y，仅平移[-1.06,0,-1.225]米，禁止额外翻转Z。新增几何并入fixtures，随物件开关和含物件OBJ导出；地面白模用polygonOffset避免与已有结构地面闪烁。吊顶显示沿用顶板开关，隐藏显示面仍保留阴影。原结构/房间/面积数据不变，新增物件为展示几何，不回写结构墙体。

白模使用原Three0.180 WebGL，新增同版本GLTFLoader及BufferGeometryUtils（npm three@0.180.0，MIT），不是把WebGPU精细渲染塞进白模。共享navigation.js改为基础three数学类型，兼容旧OrbitControls无公开pan方法的情况；保留空格拖动、方向键平移、WASD/QE/Shift/Esc及动态提示，进入漫游从卫生间室内候选视角开始，退出保留当前位置，轴测返回全屋。关闭阻碍近距离移动的5米最小距离，漫游无碰撞。渐进模式仍手动开始。

离线新增offline/index.html作为默认白模单文件（约8.6MiB），内嵌权威model、最新GLB、可选墙砖源图、WebGL及导航代码，无旁边数据文件依赖；进阶链接到同目录bathroom-offline.html。build:offline同时生成两份。白模的图片/OBJ/数据在离线和GitHub Pages直接下载，本地普通网页仍保留归档功能；离线文件在localhost测试也不调用归档POST。浏览器file协议自动化限制仍存在，独立包使用HTTP验证加资源内嵌检查。

验证：58项Python、六组Node、精细离线校验及新增white-model.test.mjs通过。新增测试实际加载原GLB，核对58个筛选网格、全屋卫生间边界、帘布高度、白色无贴图、无重复墙/马桶、吊顶隐藏仍castShadow和默认墙砖关闭。浏览器实测网站根入口、白模物件位置、漫游移动与Esc/轴测返回、离线默认白模及含物件下载；下载OBJ含58个新增物件对象。旧缓存的viewer.js曾导致新界面配旧逻辑，已为入口添加版本参数；截图whole-house-bathroom-white.jpg。没有运行Blender、Cycles或烘焙。源码与离线包同步到GitHub，Pages默认入口按本节更新。

## 白模厨房灶台、窗顶吊顶与灯位（2026-12-09）

按用户红线将F06油烟机缩回厨房右侧台面内，范围X12050～12500/Y4490～5290mm，底1770、顶2300；新增F08双灶，台面范围X11950～12470/Y4490～5290，底850、面870mm。红线按右侧台面内沿X11920理解，油烟机与双灶均不越过该线；产品规格/准确安装位置仍候选。F06与F08沿Y共用4890中心，油烟机顶部距厨房吊顶30mm。增加“厨房”观察按钮，60度视角查看灶台与油烟机。

白模新增各房间吊顶，完成面按窗框上沿：ROOM-01/04=2310、ROOM-02/03=2340、ROOM-05/06=2330mm；无窗干区继承卫生间。窗高已确认、窗台900仍候选，因此这些安装标高是派生候选。吊顶厚20mm暂定，不改变2600墙高、墙体和地面面积。新字段model.rendering.white_model_ceiling由build_white_model.py重建，含房间/窗ID、完成面、灯下移40mm及浴帘修正。12处顶光平面位置保持，在白模中由该字段计算为吊顶下40mm；源indoor-lights.json的2500mm保留作旧精细场景输入。

viewer/ceilings.js集中构建6个房间吊顶，默认关闭colorWrite/depthWrite但保留castShadow和双面深度阴影；显示开关不改变遮光。原2600遮光顶板仍在；白模不再显示旧2590卫生间分板，显示新2340完成面。吊顶是展示/光照候选，不计结构OBJ；含物件OBJ加入本轮6区吊顶，并移除旧2590卫生间分板，避免混入旧标高。

用户确认浴帘杆及帘布整体降低80mm，杆高2300，距新吊顶40mm，帘布150～2250mm。白模bathroom-white.js只对Shower_curtain网格矩阵Y平移-0.08m，不动花洒/挡水条/马桶。作用于全屋网页、白模离线及含物件OBJ；本轮按“白模”范围实施，精细GLB/原2590吊顶和旧帘高保留，没有运行Blender/渲染/烘焙。其完整户型签名仍对应history/before-kitchen-ceiling/model.json，厨房独立调整不意味着卫生间GLB失效；测试核对墙、房间、开口和F01与该快照一致。

修改前model及物件配置保存在history/before-kitchen-ceiling/，用户截图references/fixtures/kitchen-hob-ceiling-marks.png。复现：`.venv312/bin/python scripts/connect_bathroom_partition.py`，`npm --prefix viewer/bathroom run test:offline`。58项Python和离线校验通过，新增实际网格检查灶台/烟机在红线右侧且低于吊顶、六区完成面、灯低于吊顶、隐藏保留阴影和浴帘降低80mm。重建两份offline文件；精细资产不改。

浏览器检查：厨房局部可同时看到双灶和烟机，吊顶开关可显示/隐藏；默认隐藏状态和6区高度DOM记录已核对，无应用错误。含物件OBJ实际重导包含F08及6区新吊顶，不含旧Aluminium分板。单文件白模经HTTP载入成功；file协议仍受自动化工具限制。预览图：output/v23-connected-partition/kitchen-hob-ceiling.jpg。六组Node检查全部通过。

## 厨房灶台与烟机向窗台对齐（2026-12-09）

用户要求两者一起向窗台平移，与窗下橱柜外侧基本对齐。以F04窗下台面外沿Y4210mm作为对齐基准（柜体外沿约4192mm，18mm台面挑出），F06/F08同时沿平面Y负方向移动280mm：Y4490～5290改为4210～5010，中心Y4890改为4610；X、宽深、高度保持，靠窗端同齐。不是与窗边墙Y3630对齐，也没有把灶具推入窗下柜体。准确产品及安全安装净距仍候选。

配置revision=V23-white-fixtures-5，placement_basis记录方向、位移、F04和对齐基准。修改前配置/model/review位于history/before-kitchen-window-alignment/。重建model/model-data，重打两份离线包，浏览器检查厨房并实际重导含物件OBJ；截图kitchen-window-alignment.jpg。58项Python及离线检查通过，实际网格新增检查F06/F08靠窗边为Y4210；墙体、窗、吊顶、灯及面积保持。复现仍使用connect_bathroom_partition.py与npm run test:offline，不渲染或烘焙。

缓存核验：首次导出发现旧model-data缓存，入口数据脚本新增?v=kitchen-window-2，离线构建匹配带参数脚本后重新内嵌。刷新后实际OBJ顶点已核对两者Y4210～5010mm，截图已换为新位置。


## 顶吸油烟机安装净距调整（2026-12-09）

用户反馈油烟机过高，参考[老板官方服务说明](https://igw.robam.com/service/category/1.html)中欧式顶吸650～750mm（至灶具锅架）的范围，本白模暂取700mm；不是所有型号通用的施工标准，具体机型、燃气灶说明书及安装要求确定后复核。F08锅架最高890mm，原F06最低1767mm，净距877mm；现最低1590mm，净距700mm，集烟罩下移177mm。F06 bottom_mm=1593为罩体底，原格栅低3mm；顶部2300保持，烟管相应延长，不将整个烟机等比例缩放。平面Y4210～5010和窗台对齐关系、灶台、吊顶、墙体与地面面积保持。

配置revision=V23-white-fixtures-6，installation_height_basis分别记录锅架面、最低点、净距、参考范围/来源及型号待定状态。修改前数据见history/before-hood-height/。重建model/model-data，入口缓存版本hood-height-1，更新两份离线HTML及含物件OBJ。复现：connect_bathroom_partition.py、Python unittest与npm run test:offline；实际网格检查最低烟机面到最高锅架700mm。未执行渲染或烘焙。

本轮验证：58项Python及离线/实际网格检查通过；浏览器查看厨房并重导含物件OBJ，顶点净距实测700mm，烟管顶2300mm。截图output/v23-connected-partition/kitchen-hood-height.jpg。


## 厨房精细预览（2026-12-09）

新增viewer/kitchen/与offline/kitchen-offline.html，全屋白模保持默认、侧栏加入厨房进阶入口。下部150mm白方砖，上部400×800mm竖铺候选至2330mm吊顶；分隔按锅架890至烟机1590mm的2/3，派生1356.6667mm。地面为疏淡、粗细变化、少量小木结木纹砖，200×1200mm/浅自然橡木色/1/3错缝暂定。近齐平浅缝，实体砖裁开N03窗孔；F06/F08位置和700mm净距保持。

配置references/finishes/kitchen.json同步至rendering.kitchen_preview，精细几何/材质与原结构分开，不改地面面积或结构OBJ。采用与卫生间一致的Three0.187/GTAO/SSR及完整房间反射方式，默认实时增强、拖动70%、停止100%，支持近墙穿透保留光照、共享平移和漫游、下载PNG；本轮厨房仅增强/基础模式，卫生间渐进保留。不做烘焙，木纹本地程序生成而非实物扫描。新增实际网格及独立HTML测试，复现与候选口径详见[厨房精细预览](../../../docs/厨房精细预览.md)。

验证结果：58项Python、原离线/白模及新增厨房实际网格检查通过。浏览器实际验证网页与HTTP载入的独立HTML、方向键平移、WASD漫游与Esc退出、增强/基础切换、穿墙开关及PNG下载（kitchen-detail.png）。静止状态曾观测RAF间隔约8.4ms，只是前台刷新间隔，不作为GPU耗时或固定帧率保证。未以工具实测file协议。


## 木纹砖灰块与映射修正（2026-12-09）

用户截图references/fixtures/kitchen-floor-depth-conflict.png出现大片灰色遮挡。实际地砖顶面和floor_grout顶面原均为Y=0，存在共面深度冲突；不是用户指定的砖色拼花。先新增实际几何回归检查（砖面必须高于底板至少0.15mm），原实现稳定失败；再将填缝底板降低0.2mm，砖面仍0，浏览器近景灰块消失。该间隔由kitchen.json的floor.grout_recess_mm驱动，保持浅缝。

补充按实际200×1200mm进行平面UV映射，裁砖只截取原砖纹理、不把整幅纹理拉伸至裁后尺寸；木纹沿长边，适度增加细纹对比并缩小不同砖的底色差异。新增“地面近景”按钮，保留原视角/导航。配置revision=V23-kitchen-detail-2，入口bundle版本kitchen-wood-3；重建model与三份离线HTML。墙体、分界1357、烟机700净距与地面面积不变。纹理仍为程序材质候选，未替换为实物扫描。

验证：厨房实际网格检查增加非共面与米制UV断言，原有离线/白模检查通过；浏览器地面近景截图output/v23-connected-partition/kitchen-wood-fixed.jpg，已看到灰色拼块消失。不运行Blender或烘焙。复现仍为connect_bathroom_partition.py与npm run test:offline。


## 仿木地板混宽与铺向纠正（2026-12-09）

用户明确“宽度大小不一”指木地板外观的板宽变化。将原等宽200mm/沿平面Y方向铺设替换为沿平面X，旋转90°、平行窗下台面。宽窄板按120/200/160/240/160/200/120/240mm序列混铺，长1200mm、1/3错缝；方向改变和混宽为用户要求，具体宽长数值仍暂定。木纹顺板长，裁砖米制UV仍保留；补充少量小木结和柔和板间色差。

配置V23-kitchen-detail-3，floor.plank_widths_mm/plank_length_mm/long_axis分别记录板宽序列、长度及方向；旧floor.tile_mm已由新字段替代。测试验证至少三种实际板宽和纹理沿X轴长边，保留无共面冲突、窗孔、墙砖分界及700mm净距检查。重建model、网页及三份离线HTML，原结构/面积保持。截图kitchen-mixed-width.jpg；浏览器地面近景核对横向板缝及木纹。


## 按样砖重做木纹贴图（2026-12-09）

用户参考references/fixtures/kitchen-wood-sample.jpg为暖棕色、细密不规则纤维/木孔与少量木结。此前正弦程序纹理过于规整，现完全移除woodTexture算法，使用imagegen内置工具生成平直、无黑边/砖边/拍摄阴影的参考色彩贴图assets/materials/kitchen-wood/reference-oak-v1.png（约2.56MiB）。生成是样砖拟合，不是厂家扫描或实物色差认证，提示词和来源记录在同目录README.md。

scene.js接受woodMap，app.js先读取kitchen.json的floor.albedo，sRGB加载后为8组板材偏移采样，保持当前平行窗台长边、混宽及错缝，不把木纹改回竖向。floor.color更新为warm_medium_honey_brown_reference，roughness暂取0.65。配置revision=V23-kitchen-detail-4。木孔由色彩表达，本轮未使用法线/置换或增加深槽。

离线构建内嵌KITCHEN_WOOD_TEXTURE的data URI，不依赖旁边PNG；网页与离线共用同一张纹理。测试验证每块板实际绑定map、独立HTML内嵌参考纹理、原有UV/浅缝/边界关系。网页地面近景观察到不规则纹理替换原规则条纹；输出kitchen-reference-wood.jpg。结构、面积、物件和墙砖分区不变；不渲染Cycles、不做光照烘焙。

本轮离线/白模/厨房实际网格检查通过，独立文件内嵌PNG与当前资产逐字节匹配；浏览器已验证网页及HTTP载入的离线版地面近景。file协议自动化限制沿用。


## 厨房窗光竖向硬影柔化（2026-12-09）

用户截图中烟机左下至灶台的竖向暗带在“灶台正视”复现。原窗光为窗外4个集中点，经过窗框/窗边遮挡，投影被放大成明显硬带。现改为窗面内侧35mm的2×3分布式采样，覆盖85%窗宽高，避免窗框对每个点光形成过强条状投影；总光强从36降至24，半球近似补光从0.85升至1.05，降低直射/阴影反差。此为漫射日光展示近似，不表示真实窗框完全没有投影。

顶光由4点改为2点，合计仍为8盏投影灯，避免增加实时阴影纹理绑定预算；窗光阴影图降至512，顶光保持1024。试验12点窗光＋4点顶光曾导致本机画面空白，已撤回，未交付该配置。配置V23-kitchen-detail-5，参数保存于rendering.window_light/hemisphere_intensity，随模型和离线包同步。结构、烟机/灶台位置、地面材质与面积不变；不做烘焙。

浏览器WebGPU同一“灶台正视”观察，原竖向暗带已明显淡化，保留烟机下方柔和遮蔽。阴影仍是离散光源近似；不以RAF间隔宣称GPU性能。离线、白模和厨房网格/数据一致性检查通过。


## 厨房窗墙热水器（2026-12-09）

用户要求窗这面墙补上热水器，全屋白模与精细预览均显示。新增F09/water_heater，配置references/fixtures/white-fixtures.json更新为V23-white-fixtures-7。暂放N03窗右侧实体墙，机身平面X11600～12000、Y3620～3840mm，宽400、深220、高650mm，机身底1500/顶2150mm，距窗右边180mm；前面板、两个旋钮及向下120mm的两根短水管为外观白模。机型、产品尺寸、安装高度、接管与排烟走向均未确认，本轮不表达实际安装管路。

viewer/fixtures.js的createFixtures统一生成F09，全屋与厨房精细预览复用同一份数据/几何；全屋白色素面，精细入口跟随柜体白色材质及现有实时阴影/反射。机身不挡窗洞、不穿吊顶，物件不计墙体、不扣地面面积。更新model.json/model-data.js、网页缓存版本和三份离线包，重新导出white-model-furnished-metres.obj；结构OBJ保持。

58项Python检查及离线/全屋白模/厨房检查通过。浏览器验证精细入口窗下台面视角可见窗右热水器，全屋剖切轴测可见同一物件，已实际导出含物件OBJ。精细截图output/v23-connected-partition/kitchen-water-heater.jpg。未运行Blender、Cycles或烘焙。


## 厨房设备材质与独立切换（2026-12-09）

用户确认灶面为白色玻璃、橱柜台面为不锈钢；油烟机F06与热水器F09分别提供不锈钢/白玻/黑玻切换，默认均不锈钢。kitchen.json更新为V23-kitchen-detail-6，fixture_finishes保存三套材质参数、默认选项及分配。玻璃为带不透明底色的亮面外壳，非透明机身；不锈钢为metalness=1、roughness=0.28的柔和金属候选，玻璃roughness=0.07/clearcoat=1，实际色泽/拉丝参数未按产品实测。

共享fixtures.js仅给F04台面网格增加surface=countertop语义，白模外观保留。厨房scene.js提供setFixtureFinish(id,key)，两台设备可独立切换；白玻灶面与深色锅架分开，柜门保留原色，热水器显示屏保持深色、旋钮及短管为不锈钢。不锈钢台面沿用水槽实际开孔。材质不改变结构、尺寸和面积。

app.js绑定两个带独立标签的下拉选择框，选项变更后在下一帧重捕获完整房间反射；捕获时临时移除相机裁切及材质自身环境贴图，完成后恢复，避免旧材质残留反射和递归采样。切换不触发烘焙，刷新页面回到配置默认，不写入永久选型。网页与offline/kitchen-offline.html共享代码及配置。

验证：厨房实际场景测试覆盖两设备独立三材质切换、白玻灶面与金属台面/非金属柜体分离，离线/白模/厨房检查通过。浏览器验证黑玻烟机+白玻热水器、白玻烟机+黑玻热水器及默认不锈钢组合；HTTP加载单文件离线包实际切换通过，file协议未工具实测。截图output/v23-connected-partition/kitchen-fixture-finishes.jpg。白模不改装修材质，原含物件OBJ几何无需重导。


## 灶后白色珐琅板（2026-12-09）

按用户要求在灶台后方小砖面前叠加白色珐琅板，原砖网格保留。范围暂按F08沿平面Y4210～5010mm的800mm宽，底部读F04台面850mm，顶部读大小砖分界1356.667mm，高约506.7mm。板厚4mm、距原砖面1mm、边缘0.6mm倒角均为候选，不延伸覆盖上部长砖。材质为不透明白色釉面，roughness=0.16/clearcoat=1，不另加砖缝。

配置references/finishes/kitchen.json的hob_backsplash记录材质、尺寸来源和原砖保留，版本V23-kitchen-detail-7。scene.js新增white_enamel_hob_backsplash，参与实时阴影/反射，原设备独立材质切换保持。仅厨房精细装修层，不改全屋素白结构、OBJ或面积。数据、网页及三份离线包同步，不烘焙。实际网格检查板边界与灶台宽度、台面/分界及砖前非共面间隔；原离线/白模/厨房检查通过。浏览器灶台正视核对覆盖区为连续白板，左右仍有小砖。截图kitchen-enamel-panel.jpg。


## 灶面三材质切换（2026-12-09）

按用户要求，将F08灶面也加入fixture_finishes.switchable，默认white_glass；油烟机和热水器默认不锈钢保持。配置V23-kitchen-detail-8。scene.js仅将F08第一块底板加入可切换表面，所有灶头/锅架继续使用原深色金属，不随灶面改变。app.js为hobFinish复用同一独立切换及完整反射更新流程；网页设备材质区新增“灶面”下拉框，不锈钢、白玻、黑玻三项。刷新回配置默认，切换不写永久选型。

更新model/model-data、厨房网页和三份离线包；原墙、物件尺寸、珐琅板、面积和素白模式保持。实际场景检查覆盖三档灶面、锅架材质不变和烟机不受影响，原离线/白模/厨房检查通过。浏览器灶台正视实际验证黑玻、不锈钢及白玻，最后恢复白玻，截图kitchen-hob-finishes.jpg。不烘焙。


## 材质切换反射基准一致性修正（2026-12-09）

用户报告切换灶面或设备材质后，台面/柜门的反光变化过大。根因之一已复现：首次房间探针捕获含窗外亮面card，首次捕获后却删除并释放了card，后续材质切换重捕获不再含相同窗环境；即使切回原材质，也不能完全恢复原画面。不是用户选择材质时修改了灯光或曝光。

V23-kitchen-detail-9保留card，仅反射捕获时显示，主画面始终隐藏。新增viewer/kitchen/reflection.js的captureRoomReflection，初次与后续捕获共用同一路径：完整墙/顶、同一窗亮面、临时移除旧envMap避免递归反馈、临时取消相机裁切，finally恢复材质环境、裁切和card状态。灯光、曝光、设备位置及SSR强度保持，不以关闭所有反射掩盖问题。rendering.reflection_capture记录约定；先前设备切换记录中“更新反射”的原则保留，但缺失窗亮面的旧实现已被本节替代。

新增回归检查通过同一捕获接口验证连续两次捕获均含card/完整几何、均排除旧环境，并在异常时恢复状态。离线/白模/厨房检查通过，数据和三份离线包已同步，不烘焙。浏览器固定相机/视口/曝光对照：白玻→不锈钢→白玻后，所选台面/柜门/墙面RGB差异均为0；白玻→不锈钢时三处平均绝对差约0.394/0.719/0.166（8bit值）。烟机与热水器同时切黑玻时，柜门/墙面约0.493/0.142，台面约11.198，保留附近金属反射黑色设备的合理变化，不宣称完全物理准确。指标包含JPEG误差，仅用于本机同视角回归，不是光度测量或所有视角保证。

截图和测量：kitchen-reflection-after-initial.jpg、kitchen-reflection-after-steel.jpg、kitchen-reflection-after-return.jpg、kitchen-reflection-after-black-devices.jpg、kitchen-reflection-stable.jpg及kitchen-reflection-check.json，均在output/v23-connected-partition。旧复现截图kitchen-reflection-before-initial/return.jpg保留。单房间探针和屏幕空间反射仍为近似，远处物件与遮挡反射不等同路径追踪。


## 不锈钢台面拉丝与反光增强（2026-12-09）

用户反馈台面像平灰块、缺金属质感。V23-kitchen-detail-10给F04台面独立countertop_brushed材质，不再与烟机等共用均匀不锈钢。metalness=1、roughness=0.22（粗糙度纹理再轻微调制）、anisotropy=0.7，环境反射强度由0.65提升为1.0，基色为银灰#dce1e4。生成512²非颜色法线/粗糙度数据纹理，细纹顺平面X、平行窗下台面，以250mm物理跨度重复；normalScale=0.18，纹理为微表面变化，不是灰色条纹底色或几何深槽。L形台面按连续板同向拉丝候选，实际加工纹路尚待确认。

台面顶面/侧边分别按位置与法向映射UV，避免侧边退化；共享白模仅保留原几何，水槽开孔保持。app.js允许台面单独环境强度，其他材质仍0.65；同一captureRoomReflection捕获流程保留，不改灯光、曝光或主视图穿透。未改油烟机、热水器或灶面的三种选择，未增加烘焙。基色/拉丝强度等是视觉拟合，不是厂家扫描。

数据、网页与三份离线包更新；检查台面绑定法线和粗糙度图、方向性参数、与设备材质分离及切换不影响台面贴图，原离线/白模/厨房检查通过。浏览器观察到银白宽高光和随视角变化的反射层次，灶面黑玻/白玻切回后仍正常。细丝在当前屏幕尺度下较细，不夸大为实拍准确度；截图output/v23-connected-partition/kitchen-brushed-countertop.jpg。结构、面积、OBJ保持。


## 不锈钢高光收敛（2026-12-09）

用户反馈V23-detail-10台面与烟机高光发白。当前V23-kitchen-detail-11将台面roughness由0.22调至0.36，独立环境强度1.0降至0.6，方向性0.7降至0.5、微法线0.18降至0.14，银灰色调整为#c9cfd2；保留拉丝数据纹理及metalness=1。设备/水槽共用不锈钢roughness=0.5、基色#9ca4a8、环境强度0.4，独立于白玻/黑玻。

厨房SSR叠加强度由0.3降至0.14，以抑制已有环境反射上再次叠亮，增强/基础模式光照与曝光不变。该项也会减弱其他光滑表面的屏幕空间反射，并非仅改变不锈钢。反射捕获一致性流程保持，仍为实时近似。参数是预览候选，未作实物光度拟合。数据、网页与三份离线包更新；离线/白模/厨房检查通过，截图kitchen-satin-steel.jpg。无几何/面积变化，无烘焙。


## 珐琅板横向覆盖95%（2026-12-09）

按用户要求，V23-kitchen-detail-12将灶后珐琅板从随灶台800mm宽改为该面东墙净跨度1810mm的95%，宽1719.5mm，居中放置，两端各留45.25mm；平面Y范围3655.25～5374.75mm。高度仍从台面850mm至砖分界1356.667mm，板厚4mm、距砖面1mm及白色釉面参数保持。原800mm覆盖范围仅为历史。

hob_backsplash以width_from=east_wall_net_span、wall_span_fraction=0.95、horizontal_alignment=center记录范围，实际网格读取房间净跨度。仅更新厨房精细装修层，不修改墙体、物件、地面面积或全屋白模。同步model/model-data、网页说明及三份离线HTML；实际场景检查95%覆盖及两端等距，并运行离线构建与检查；未烘焙。


## 大面积低亮度光源（2026-12-09）

用户指出墙面集中亮点过强，要求增大光源、降低亮度。V23-kitchen-detail-13新增RectAreaLight面光源，窗光覆盖窗净宽/高95%、强度3；顶光由500×280mm扩大为900×650mm、强度2.2，灯面显示RGB由3/2.9/2.65降为1.5/1.45/1.325，窗反射亮面由2.6/2.8/3降为1.3/1.4/1.5。窗边六个投影聚光点总强度24降为0.24，顶端两点8.8降为0.08，避免点光主导镜面高光。面光源与点光强度单位不同，不将其相加比较总光通量；本轮参数为视觉候选。

app.js通过Three自带RectAreaLightTexturesLib初始化LTC，新增窗/顶大面光照；同一配置用于初次和切换材质后的完整反射捕获，曝光1.25、环境补光和材质参数保持。当前实时RectAreaLight不投射阴影，弱聚光点仅保留近似阴影，遮挡/间接光仍有近似限制，不能视为路径追踪面光阴影。保留近墙穿透、实时增强/基础切换，不烘焙。同步model/model-data、网页与三份离线包，原墙体、面积、珐琅板95%覆盖不变。

运行test:offline核对资源内嵌、白模/厨房几何与材质切换；浏览器WebGPU实际检查大面光渲染。


## 顶灯尺寸恢复（2026-12-09）

用户明确顶部光源为灯具，不扩大面积。V23-kitchen-detail-14将area_lights.ceiling_size_mm恢复500×280mm，灯具显示几何及对应面光照尺寸共用该字段；上一轮900×650mm已撤回。降低后的顶灯亮度保持，扩大窗光及弱化集中点光保持。仅影响厨房精细预览，不改全屋白模灯具、结构或面积。同步模型、网页、离线包及文档，运行test:offline。


## 灶台右侧贴墙（2026-12-09）

按用户要求，V23-white-fixtures-8将F04不锈钢台面及F08灶面右侧延伸至厨房东墙净边X12520mm：原台面X12500处20mm空隙、原灶面X12470处50mm空隙取消。F08新增burner_center_x_mm=12210，扩大底板不移动原灶头/锅架及烟机。right_edge_connection记录零间隙及用户确认，精细预览墙砖/珐琅板覆盖墙侧接头。原产品规格及安装仍属候选，不改墙体和地面面积。

共享fixtures.js同步全屋白模与厨房精细预览；更新model/model-data、三份离线HTML，浏览器重新导出含物件OBJ并检查F08右边为全屋坐标X6.12m。test:offline通过，包括实际场景台面/灶面右边与墙同坐标检查。截图kitchen-flush-wall.jpg。
