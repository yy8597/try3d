# 离线预览固定目录

先双击 `index.html`，默认打开全屋三维白模。卫生间新增花洒、挡水条、浴帘、吊顶和地砖几何已同步。需要材质与光照效果时，从侧栏进阶链接打开同目录的 `bathroom-offline.html`，或厨房的 `kitchen-offline.html`。各HTML都内嵌自身所需模型、纹理和程序；进入进阶预览时需保留旁边的对应HTML。

白模使用WebGL；精细预览使用WebGPU，建议用开启硬件加速的新版Chrome/Edge打开。图片与OBJ直接下载。`bathroom-offline.json` 为精细版清单，运行不依赖它。

操作：空格＋左键拖动平移；“进入室内漫游”后WASD移动、左键转头、Q升/E降、Shift加速、Esc退出。自由观察，不含碰撞；页面提供提示，轴测返回全屋。

在项目根目录执行 `npm --prefix viewer/bathroom run build:offline` 同时更新全屋、卫生间、厨房三份同名HTML；`npm --prefix viewer/bathroom run test:offline` 重新打包并验证。每个文件都是生成时的场景快照，场景变化后需重建。原网页和历史模型仍保留。

2026-12-09：默认白模已补右侧双灶/烟机、窗顶高度吊顶及其下40mm顶光，吊顶默认隐藏保留遮光；浴帘整体降低80mm。精细离线仍保留原2590吊顶和原帘高。
