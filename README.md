# Junjie 的个人博客

Hugo Extended + PaperMod，部署到 Cloudflare Pages。

博客地址：https://junjie-blog-b6a.pages.dev/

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

样式放在 `assets/css/extended/custom.css`，模板通过根目录的 `layouts/` 覆盖。不要直接修改 `themes/PaperMod`。
