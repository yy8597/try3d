# 第八轮墙端纳入与尺寸确认记录

用户已确认毫米单位、墙面边缘之间的标注口径、总尺寸与前述建议数字。绿色小框一般为墙体转角；这是总体线索，不把每个小框自动确认成独立结构。

墙边到墙边不等于所有尺寸都是房间净尺寸；内侧边、外侧边及跨墙厚区间需逐条关联。

## 已确认数值

| 尺寸框 | 毫米值 |
| --- | --- |
| S09 | 330 + 240 |
| S12 | 280 |
| S15 | 3930 |
| S18 | 330 + 240 |
| S21 | 12800 |
| S25 | 6930 |
| S26 | 280 |
| S45 | 6930 |
| S47 | 280 |
| S49 | 1810 |
| S51 | 280 |
| S56 | 280 |

S09、S18 的 330、240 是两个数值，尚未确定其各自像素端点。原 OCR 继续保留在尺寸原字段；人工确认另见 `confirmation`。

原 34 处疑点中，7 处数字疑点已解决，27 处仍有读数或绑定问题。所有具体墙边/端点关联仍未获逐项确认。

## 尺寸链复核

| 尺寸链 | 当前和 mm | 总长 mm | 差值 mm |
| --- | ---: | ---: | ---: |
| top_outer | 12800 | 12800 | 0 |
| top_inner | 12800 | 12800 | 0 |
| bottom_inner | 12800 | 12800 | 0 |
| bottom_outer | None | 12800 | None |
| left_inner | 6930 | 6930 | 0 |
| right_inner | 6930 | 6930 | 0 |

成对读数在链中仅算术相加。未确认的 OCR 和尺寸链成员仍是候选，算术相符不等于所有组成项都已确认。

## 剩余疑点

| 原编号 | 尺寸框 | 待处理原因 |
| --- | --- | --- |
| C01 | S01 | ocr_ambiguous |
| C02 | S07 | ocr_ambiguous |
| C03 | S09 | multi_span_label |
| C05 | S14 | ocr_ambiguous |
| C07 | S18 | multi_span_label |
| C08 | S19 | unbound |
| C09 | S20 | ocr_ambiguous, unbound, missing_numeric_value |
| C10 | S21 | unbound |
| C11 | S24 | ocr_ambiguous |
| C13 | S32 | ocr_ambiguous |
| C14 | S37 | ocr_ambiguous, missing_numeric_value |
| C15 | S39 | ocr_ambiguous, missing_numeric_value |
| C16 | S41 | ocr_ambiguous |
| C17 | S43 | ocr_ambiguous |
| C18 | S44 | ocr_ambiguous |
| C19 | S46 | ocr_ambiguous, missing_numeric_value |
| C21 | S48 | ocr_ambiguous |
| C24 | S53 | ocr_ambiguous, missing_numeric_value |
| C25 | S54 | ocr_ambiguous, missing_numeric_value |
| C26 | S55 | ocr_ambiguous |
| C28 | S57 | scale_fit_outlier |
| C29 | S60 | ocr_ambiguous |
| C30 | S66 | inferred_cross_band |
| C31 | S67 | inferred_cross_band |
| C32 | S72 | ocr_ambiguous |
| C33 | S77 | ocr_ambiguous |
| C34 | S79 | ocr_ambiguous |

## 文件与复现

[确认后叠加图](calibration-overlay.png) · [完整数据](recognition.json) · [确认依据](confirmations.json) · [第六轮原始疑点裁片](../v6-calibrated/calibration-review.png)

```sh
.venv312/bin/python scripts/extend_w08_corner.py
```

横向 10.765341826 mm/px、纵向 10.761702151 mm/px 沿用 V6 拟合候选。没有把总长反推到未确认的像素端点，也没有改变墙体或执行三维。

## 本轮墙体修正

W08-R 纳入原图右侧墙端框 `[694,461,719,495]`，保留长墙主体原厚度及墙端上下凸出。`polygon` 是实体轮廓，`box` 仅为外接框，不能整体填充。父墙组仍不参与实体计量，房间归属保持待确认。像素变化仅在该墙端框内，尺寸和比例不变。

[墙端前后对比](correction-details.png)
