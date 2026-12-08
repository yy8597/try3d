# 离线预览固定目录

双击本目录的 `bathroom-offline.html`，使用支持WebGPU并开启硬件加速的新版Chrome/Edge查看。

HTML内嵌模型、材质和程序，可单独复制到其他位置；同名JSON为版本清单，运行时不依赖它。保留实时增强、旋转、平移、近墙穿透与PNG下载。

在项目根目录执行以下命令，始终更新本目录中的同名文件：

```sh
npm --prefix viewer/bathroom run build:offline
```

验证并重新打包：`npm --prefix viewer/bathroom run test:offline`。

此文件为打包时的场景快照，修改模型或材质后需要重新打包。源数据与历史验证图片仍保存在 `output/v23-connected-partition/`；原HTTP网页保持。

操作：空格＋左键拖动平移；“进入室内漫游”后，WASD前后左右、左键拖动转头、Q升/E降、Shift加速、Esc退出。自由观察，不设墙体碰撞；页面与画布底部都有提示。
