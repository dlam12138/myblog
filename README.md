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

## 文章标记

文章中可用 `**文字**` 加粗、`*文字*` 斜体、`~~文字~~` 删除线。下划线使用 `{{< u >}}文字{{< /u >}}`，高亮使用 `{{< mark >}}文字{{< /mark >}}`；这些标记保存在 Markdown 文件中，构建后会显示在网页上。编辑器的临时选中、搜索高亮或未写入文件的批注不会发布。下划线和高亮通过 Hugo shortcode 渲染，无需开启原始 HTML。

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

## 书影时间线

导航「书影」对应 `/records/`，按日期倒序展示影视与书籍，可筛选类型和年份。记录保存在 `data/records.yaml`，已配置豆瓣账号 `252607676`。同步只读取公开列表与 RSS，不使用登录 Cookie 或密码，只收录「看过 / 读过」。日期为豆瓣标记日期，星级为个人评分。

时间线按「年份 → 月份」两层折叠，默认展开最新年份的最新月份。点击标题平滑展开/收起；右侧横线索引点击后会展开对应年份和月份，再滚动定位。横线长度按当前筛选下各月记录数线性计算，鼠标靠近时以左端为锚点伸长，悬停显示月份与数量。减少动态效果的系统设置下关闭动画。未注明日期的手动条目单独归档；无 JavaScript 时所有记录直接展示。

推送 `.github/workflows/sync-douban.yml` 到主分支后，GitHub Actions 约每六小时检查一次，每天一次扫描可访问的全部历史页。仅当数据或封面实际变化时提交，触发 Cloudflare 部署；无变化不提交。定时任务可能延迟，也可从 Actions 手动运行，勾选 `full_history` 刷新历史。

首次接入时，豆瓣公开电影列表标注 151 条，其中 149 条可读取；读书历史页返回 403，当前仅从最近 10 条活动的 RSS 获得阅读记录。后续抓取会累积历史，但无法保证 RSS 窗口之外的记录都能补齐。遇到访问限制会保留已存记录，只有完整验证的历史列表才能据此删除旧条目。封面缓存在 `static/images/records/`，优先获取更清晰的中等尺寸图；图片节点返回非图片内容时尝试原尺寸和备用公开地址。已缓存的图片不重复下载；升级失败保留旧图，新条目获取失败时暂不显示封面。

公开记录读取超时、连接中断或遇到临时服务错误时，最多尝试三次，重试前分别等待 2 秒、4 秒；403、429 等访问限制和验证页不重试。所有来源持续不可用时任务仍会报错，存档与更新时间保持原样，等待后续定时同步。封面沿用备用地址机制，每个候选地址只尝试一次。

本地同步：

```powershell
python -m pip install -r scripts/requirements-douban.txt
python scripts/sync_douban.py
# 主动重读所有可访问的历史页
python scripts/sync_douban.py --full-history --max-covers 200
```

也可以向 `entries` 添加手动记录；不设置 `source: douban` 的条目会被保留（示例内容请替换）：

```yaml
profile_url: ""  # 可选：你的豆瓣主页
entries:
  - type: movie  # movie 为电影，book 为书籍
    title: "作品名称"
    date: "2026-10-26"  # 你的观看/读完日期；不填会归入「未注明日期」
    rating: 4  # 可省略；个人评分，1–5 星
    creator: "导演或作者"  # 可省略
    comment: "你的短评"  # 可省略
    url: ""  # 可选：豆瓣作品地址
    cover: ""  # 可选：例如 /images/records/cover.jpg，文件放 static/images/records/
```

未配置豆瓣且无真实记录时，本地服务器显示明确标注的布局示例，正式构建不包含示例。页面无需访客登录；记录通过网站构建发布，访客只浏览和筛选。

## 微信读书

导航「阅读」对应 `/reading/`，展示年度阅读热力图、周期统计、书籍排行，以及最近有笔记的六本书的划线和想法。运行 `python scripts/preview_reading.py` 启动本地预览，在 http://localhost:18768/_local/weread/ 保存 API Key 并同步。没有数据时只在本地展示明确标注的布局示例。正式网站的定时同步需要 GitHub Secret `WEREAD_API_KEY`，详见 [接入说明](docs/weread-statistics.md)。

热力图使用蓝色表示时长，阅读越久颜色越深，浅色和深色模式均保留清晰的圆角格子边框。首页 GitHub 图标下方居中展示个人划线摘录，首行缩进两字符，附书名、作者、章节和划线日期；每次打开或刷新首页随机选一句，优先展示较短摘录，不定时轮播。摘录来自已同步的划线，浏览首页无需调用微信读书 API；没有划线数据时不显示卡片。

## 音乐

导航「音乐」对应 `/music/`。专辑按添加顺序摆在 CD 架上。鼠标悬停时盒脊轻抬，点击后内页淡入，可以翻看碟面和曲目册，或切换到「只看曲目」。手机可以直接点按，键盘可用 Enter 或空格打开，用 Escape 合上。曲目册保留曲名、时长和跳转链接，展开页也提供整张专辑的收听入口。

曲目可以额外配置数字 `qq_id`（QQ 音乐 songid，不是 songmid），显示页内播放器入口；点击后才加载 QQ 音乐官方外链 iframe，不预先请求第三方播放器。切换歌曲会卸载上一首，关闭浮窗会移除播放器并恢复按钮焦点。曲名和浮窗始终保留平台收听链接，无 JavaScript 时也可外跳。iframe 的加载完成不代表音频已播放，页面不会伪造播放中状态；是否能播放、试听长度及账号要求由 QQ 音乐决定。当前《yes》两首实测显示歌曲信息，但匿名浏览器点击后仍停在 00:00，尚未验证成功出声。

推荐内容维护在 `data/music.yaml`，封面放在 `static/images/music/`。盒脊插画参考各自的专辑封面，按 Spines 的流程逐张制作。成品裁到透明塑料外缘，竖置后文字从上往下读，统一为 1200 像素高，存入 `static/images/music/spines/<id>.png`。Hugo 读取图像尺寸，按各盒脊的宽度比例排成一排。[Spines 制图流程](https://github.com/stvlynn/spines/blob/main/skills/cd-spine-art/SKILL.md)

新增专辑还没有 PNG 盒脊时，页面会显示 `<id>.webp` 缩略图或原封面，并用 `spine_title` 显示盒脊简称。有实体碟图时可配置 `disc_image` 和 `physical_url`，其余专辑用封面和样式绘制碟面。

```yaml
albums:
  - id: my-album
    title: "专辑名"
    artist: "音乐人"
    year: "2026"
    genre: "INDIE"
    cover: "/images/music/my-album.jpg"
    # spine_title: "盒脊简称"
    # disc_image: "/images/music/discs/my-album.png"
    # physical_url: "https://实体图的来源页面"
    url: "https://你的音乐平台专辑链接"
    qq_url: "https://y.qq.com/n/ryqq_v2/albumDetail/专辑ID"
    apple_url: "https://music.apple.com/地区/album/专辑名/专辑ID"
    reason: "写下你推荐这张专辑的理由。"
    tracks:
      - title: "第一首歌"
        duration: "4:12"
        url: "https://你的音乐平台单曲链接"
        # qq_id: 234665103  # 可选：对应曲目的 QQ 音乐数字 songid
playlists:
  - id: walking
    title: "在路上"
    description: "适合走路时听的歌。"
    songs:
      - title: "歌曲名"
        artist: "音乐人"
        album: "专辑名"
        cover: "/images/music/my-album.jpg"
        duration: "4:12"
        note: "一句简短的推荐。"
        url: "https://你的音乐平台单曲链接"
```

当前有八张专辑，推荐理由可直接编辑 `reason`。单曲区按 QQ 音乐公开歌单 `share`（9805630979）的原顺序展示十三首歌曲，支持按歌单筛选。尚未配置 `playlists` 时，`hugo server -D` 或 `local-preview` 环境会展示带标注的单曲布局示例。动画遵循系统的「减少动态效果」设置。关闭 JavaScript 时，盒脊链接跳到对应专辑，曲目和歌单都可以直接访问。

### 专辑架更新流程

1. 先核对发行版本、曲序和平台链接。用稳定的 `id` 关联数据、图片和 `#album-panel-<id>` 直链。平台曲目有差异时，用 `platform_note` 说明曲目册采用的版本。
2. 按 Spines 制图流程逐张横向制作盒脊，保留透明塑料的两端和边缘，再裁切、转为竖向 PNG。放进架子检查文字方向、裁切与并排效果。找到对应版本的实体图时，配置 `disc_image`、`disc_image_alt` 和 `physical_url`。
3. 修改交互时让盒脊的点击区域留在原位，让盘面的入场动画和悬停旋转各自控制不同属性。运行 `hugo server -D`，在 `/music/` 检查悬停与移出、快速开合和切换、专辑直链、只看曲目、Escape 和焦点恢复。在 320 与 390 像素宽的触屏视口确认展开后能看到标题、控件和盘面，并复核减少动态效果与关闭 JavaScript 两种模式。
4. 点曲序验证 QQ 浮窗创建一个 iframe，换歌时替换它，关闭时移除它并恢复焦点。专辑已收起时，焦点应返回原盒脊，横向滚动的架子应把它带回视野。实际音频播放以听到声音为准。
5. 用生产配置构建，然后核对产物中的盒脊与盘面图片、曲目链接和平台入口。

   ```powershell
   hugo --environment production --minify --destination output/music-check
   ```

跨模块改动由 planner 先定范围与验收项，涉及发行信息或素材来源时由 researcher 核实。coder 修改后，由 tester 实测、reviewer 独立检查。问题交回 coder 修复并复测。同一文件每次交给一个角色修改，提交前核对工作区与实际验证结果。

## 访问统计

首页页脚下方展示「累计访客 / 总访问次数」，使用不蒜子公共计数服务，无需账号或后端配置。脚本在全站正式页面加载，仅统计 `baseURL` 对应域名；本地 `hugo server` 和 Cloudflare 临时预览域名不发送统计请求。修改正式域名时同步更新 `baseURL`。

访客数为第三方服务估算，并非精确的自然人数；访问次数包含重复浏览。数据从接入后开始累计，不能补回历史访问。访客浏览器会向不蒜子发送请求，统计数据由该服务保存；服务不可用或被拦截时显示「—」，不影响页面浏览。可将 `params.visitorStats.enabled` 设为 `false` 关闭统计及展示。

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
