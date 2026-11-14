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

导航「音乐」对应 `/music/`。上方按顺序展示推荐专辑，桌面端左侧为高清封面、右侧为完整曲目，下方为推荐理由；手机端改为纵向排列。封面悬停会抽出缓慢旋转的黑胶唱片，点击可展开该专辑的 QQ 音乐与 Apple Music 入口；手机点按同样可用。再次点击、点击外部或按 Escape 收起，键盘 Enter / 空格也可操作。唱片旋转仅为装饰效果，不代表歌曲正在播放。下方单曲按歌单分类展示，可切换分类；点击曲名跳转到配置的音乐平台，不在站内自动播放。

曲目可以额外配置数字 `qq_id`（QQ 音乐 songid，不是 songmid），显示页内播放器入口；点击后才加载 QQ 音乐官方外链 iframe，不预先请求第三方播放器。切换歌曲会卸载上一首，关闭浮窗会移除播放器并恢复按钮焦点。曲名和浮窗始终保留平台收听链接，无 JavaScript 时也可外跳。iframe 的加载完成不代表音频已播放，页面不会伪造播放中状态；是否能播放、试听长度及账号要求由 QQ 音乐决定。当前《yes》两首实测显示歌曲信息，但匿名浏览器点击后仍停在 00:00，尚未验证成功出声。

推荐内容维护在 `data/music.yaml`，封面放在 `static/images/music/`。例如：

```yaml
albums:
  - id: my-album
    title: "专辑名"
    artist: "音乐人"
    year: "2026"
    genre: "INDIE"
    cover: "/images/music/my-album.jpg"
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

当前专辑保存在 `data/music.yaml`，共有八张用户指定专辑，已移除最初的示例专辑；单曲区展示 QQ 音乐公开歌单 `share`（9805630979）的十三首歌曲，按原歌单顺序排列，封面缓存在 `static/images/music/singles/`。推荐理由保留为「待补充」，可直接编辑各专辑的 `reason`。每张专辑支持独立配置 `qq_url`、`apple_url`，平台入口放在点击封面后展开的区域；曲目列表底部不再重复展示。专辑可单独平滑折叠，默认展开第一张，另有全部展开 / 收起；无 JavaScript 时完整展示所有专辑。不同平台的上架曲目可能不同，以各平台页面为准。尚未填写真实单曲歌单时，`hugo server -D` 或 `local-preview` 环境会从 `assets/data/music-demo.json` 加载明确标注的单曲布局示例，正式构建不会包含这些歌单。填写 `playlists` 后，单曲示例自动退出。动画尊重系统的「减少动态效果」设置；不启用 JavaScript 时直接展示所有歌单，封面链接仍可跳转到音乐平台。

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
