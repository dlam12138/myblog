# 不好的事也好

Hugo Extended + PaperMod，部署到 Cloudflare Pages。

博客地址：https://buhaodeshiyehao.pages.dev/

## 本地预览

安装 Hugo Extended 0.168.0 和 Git，然后运行：

```powershell
git submodule update --init --recursive
hugo server -D
```

打开 http://localhost:1313 。

## 写文章

```powershell
hugo new content posts/2026-10-26.md
```

编辑文章，将 `draft` 改为 `false` 后发布：

```powershell
git add .
git commit -m "Add new diary"
git push
```

## 关于页与摄影

关于页直接编辑 `content/about.md`，把斜体提纲换成自己的文字即可。

摄影页在 `/photos/`，按你指定的主题展示。每次打开页面时所有主题默认折叠，点击主题标题或右侧索引才展开；手机上索引改为顶部横向排列。照片保留原比例、横向拼成满宽的行，单独成行的竖图会居中并限制高度，点击可查看大图。

将照片复制到 `content/photos/`（可按主题建立子文件夹）。在 `content/photos/index.md` 最后一个 `+++` **之前**添加主题与照片，例如：

```toml
[[exhibitions]]
id = 'evening'                  # 唯一标识，用于时间线和链接，建议设定后不再改动
title = '你的第一个主题'
date = '2026.10'                # 也可以写成日期范围；不填则不显示日期
description = '写下这组作品的背景或拍摄感受。' # 可省略
rows = [2]                     # 可选：每行照片数量；这里将下面两张排在同一行

[[exhibitions.photos]]
src = 'evening/001-sunset.jpg'
alt = '傍晚的天空和远处的树影'
caption = '那天回家路上的晚霞。'

[[exhibitions.photos]]
src = 'evening/002-street.jpg'
alt = '夕阳下的街道'

[[exhibitions]]
id = 'another-theme'
title = '你的下一个主题'
date = '2026.09'
# 没添加照片的主题会显示“作品正在整理中”。
```

主题、照片都按配置中的顺序展示，时间线日期不会自动排序。`src` 是相对于 `content/photos/` 的文件路径，`alt` 描述画面内容，`caption` 为可选配文。推荐上传 JPG、PNG 或 WebP；宽幅照片会自动生成适合屏幕的缩略图。照片将公开可访问，上传前请自行去除不想公开的 GPS 等 EXIF 信息。

`rows = [2, 1, 2]` 表示依次安排双图、单张大图、双图，每行内按原比例等高展示，手机上依次纵向展开。数组总和必须等于该主题照片数，不填时自动排布。

当前六组作品从本地 `摄影/` 导入；原片目录不纳入 Git。`content/photos/` 中保存长边不超过 2560px 的高清 JPG 副本，保留原构图与色彩配置，供网页展示和点击查看大图。原片不受修改。

尚未配置主题、也没有照片时，`hugo server` 会显示三个**仅供本地查看**的占位主题，以便预览排版和动画；正式构建不会包含它们。配置自己的主题后，占位主题自动消失。未分组的旧照片仍会自动汇入“影像集”。

先本地预览，确认满意、决定发布后再提交并推送。不要为了查看样式而反复推送。

## Cloudflare Pages

- GitHub 仓库：`dlam12138/myblog`
- 生产分支：`main`
- 框架：Hugo
- 构建命令：`hugo -b "$CF_PAGES_URL"`
- 输出目录：`public`
- 根目录：留空
- 环境变量：`HUGO_VERSION=0.168.0`（生产和预览环境）

当前 `hugo.toml` 的 `baseURL` 已设置为生产网址。以后推送到 `main` 分支会自动构建并发布。

## 自定义主题

首页使用 PaperMod 的个人主页模式，头像、名字、简介在 `hugo.toml` 的 `[params.profileMode]` 中修改。文章列表从顶部「博客」进入。

头像文件为 `static/images/avatar.jpg`；显示时裁剪为圆形，保留原图比例，不拉伸。`assets/css/extended/profile.css` 的 `object-position` 可以调整裁剪位置。工作区的 `头像/` 原图目录不纳入 Git。

样式放在 `assets/css/extended/custom.css`，模板通过根目录的 `layouts/` 覆盖。不要直接修改 `themes/PaperMod`。
