# 扫码了 Saomale

刷题软件：导入 PDF / Word(.docx) / TXT，自动按题号切题，星级标记掌握程度。
刷过的题自动离开「未刷」，进入「已会」或对应星级，关掉重开也记得。
全部本地运行，不联网、不登录，数据只存在自己设备上。

## 三个版本

| 平台 | 版本 | 说明 |
|---|---|---|
| iPhone | v1.05 | 未签名 IPA，需自签（企业证书等）后安装 |
| Windows | v1.2 | 双击 exe 直接用 |
| Android | v1.01 | APK 直接安装 |

## 怎么导入题库

- **iPhone**：在微信/QQ 里长按文件 → 用其他应用打开 → 扫码了，直接进导入预览；也可以在 App「导入」页选文件
- **Windows / Android**：App 里点导入，选 PDF/Word/TXT，预览确认后保存

切题规则：识别行首题号（1. / 1、/ 1) / （1）/ 一、），「答案：」「解析：」后面的内容自动拆到答案区。
扫描版 PDF（图片）提取不到文字，请用文字版文件。

## 刷题逻辑

- 左滑 / 下一题 = 过题；没点星 = 已会，点 1/2/3 星 = 对应掌握等级
- 「我的」里四个等级卡片可单独复习；「重刷」可重置进度
- 可切换/重命名/删除多个题库；可设置一直显示答案解析

## 源码结构

- `Saomale/` iOS（SwiftUI）
- `desktop/` Windows（Python + CustomTkinter）
- `android/` Android（Kivy）
- 打包走 GitHub Actions（`.github/workflows/build-ipa.yml`，在 fork 仓库运行）
