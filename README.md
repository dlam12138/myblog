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

## 关于页与相册

关于页直接编辑 `content/about.md`，把斜体提纲换成自己的文字即可。

相册在 `/photos/`，独立于日志列表。把照片复制到 `content/photos/`（与 `index.md` 同级）即可显示，默认按文件名排序；可用 `001-xxx.jpg`、`002-xxx.jpg` 控制顺序。推荐上传压缩后的 JPG、PNG 或 WebP，避免超大的原图。点击缩略图会打开原图，浏览器返回即可回到相册。

若要添加配文与图片描述，在 `content/photos/index.md` 的最后一个 `+++` **之前**添加下面内容，每张照片一组：

```toml
[[resources]]
src = '001-sunset.jpg'
[resources.params]
alt = '傍晚的天空和远处的树影'
caption = '那天回家路上的晚霞。'
```

`src` 必须与照片文件名一致；`alt` 描述照片内容，`caption` 是照片下方的配文。照片将公开可访问，上传前请自行去除不想公开的 GPS 等 EXIF 信息。

本地预览满意后，和文章一样通过 Git 提交、推送发布。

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
