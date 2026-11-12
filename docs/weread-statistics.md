# 微信读书统计接入

官方 Skill：https://github.com/Tencent/WeChatReading 。当前同步脚本遵循 Skill 1.0.5 的 `/readdata/detail` 文档。

## 配置

推荐使用本地配置入口：运行 `python scripts/preview_reading.py`，打开 http://localhost:18768/reading/，点击右上角「配置与同步」，或直接访问 http://localhost:18768/_local/weread/。输入 Key 并保存，再点击「同步阅读数据」。程序只监听本机回环地址，表单不回显 Key，Key 保存到 Git 已忽略的 `.env`，同步后自动重新构建本地预览。这个入口属于本地辅助服务，不会被 Hugo 打包到正式网站。

没有账号数据时，本地预览展示明确标注的示例。示例存于 `assets/data/reading-demo.json`，只在 `local-preview` 构建环境使用；正式构建不会发布示例数据或本地配置入口。

1. 在 https://weread.qq.com/r/weread-skills 登录并获取自己的 API Key。
2. 本地在仓库根目录 `.env` 写入 `WEREAD_API_KEY=你的Key`（已被 Git 忽略），或者使用同名环境变量。不要写入 Hugo 配置、页面脚本或数据文件。
3. 执行 `python scripts/sync_weread.py`。只使用 Python 标准库，不需要安装依赖。
4. 自动同步需要在 GitHub 仓库 Settings → Secrets and variables → Actions 添加名为 `WEREAD_API_KEY` 的 repository secret。不要把本地 `.env` 上传到 GitHub。
5. `.github/workflows/sync-weread.yml` 每六小时检查一次，也支持手动运行。没有 Secret 时跳过同步；有变化才提交 `data/weread.json` 并触发现有 Cloudflare Pages 部署。

## 导出范围与统计口径

- 只读接口，一次请求本周、本月、本年、累计四个自然周期。
- 导出字段限定为：各周期总阅读/收听秒数、有效阅读天数、自然日均秒数、分桶趋势，以及阅读时长前十的书籍/有声内容标题、作者和时长。
- 按用户要求，另行导出个人笔记本概览，以及最近有笔记的六本书的划线和想法/点评全文，供博客公开展示。保存书名、作者、章节和日期来源，不读取他人的热门划线或评论。
- 笔记本概览按 `count` / `lastSort` 遍历完整分页；想法按 `synckey` 翻页；游标重复或内容接口失败则保留之前的整个快照。划线数对应 `noteCount`，想法数对应 `reviewCount`，书签数仅作数量统计，不伪装为划线内容。
- 热力图为当前自然年的真实日级时长。优先读取年度 `dailyReadTimes`；未提供时，按月请求日级 `readTimes`，核对明细与官方总量后才生成日历。不把月总量平摊到每天；未来日期为空。
- 接口可能用零值补齐未来日期；在所请求的自然周期内忽略这些占位，导出时未来日期仍为空。未来非零时长、跨年 / 跨月和非午夜分桶继续拒绝。日历校验失败会在同步日志中显示固定原因，不输出 Key 或接口原始回包。
- 书籍元数据可保留公开 HTTPS 封面链接，仅允许腾讯微信读书图片域名。首页卡片只展示居中的短划线和出处信息，不展示封面或个人想法；句子首行缩进两字符，每次访问随机选择。
- 不导出 API Key、用户身份、昵称或好友，不保存 API 完整原始回包。
- `totalReadTime` 是周期总量的来源；`readTimes` 仅用于图表，不能反过来覆盖总量。
- 所有时长均为秒，展示时才转换小时与分钟。`dayAverageReadTime` 按自然日计算，不按阅读天数计算。有效阅读日的官方门槛是每天满一分钟。
- `annually` 为当前自然年，`overall` 为累计，不混用为「本年」或任意跨年区间。
- 未提供的可选字段保持缺省，不能将其伪造为零。没有真实同步前不创建假账户数据。
- 任一周期失败或统计字段校验失败，均保留上一次完整快照，不进行部分覆盖。
- `updated_at` 表示数据内容最后变化时间；没有变化不更新此字段，也不创建无意义的部署。
- 接口返回 `upgrade_info` 时停止同步。需先检查官方 Skill 更新、字段口径和版本，再调整脚本重试。

## 当前验证范围

`python -m unittest discover -s tests -p test_sync_weread.py`：17 项测试覆盖秒数和总量口径、自然日均、字段白名单、可选字段缺省、跨年明细校验、失败保留、无变化不提交、日历覆盖、年度 / 月度未来零值占位、未来非零值拒绝、日历失败保留快照、按月补齐日级数据、笔记分页、笔记类型区分和封面域名校验。

真实 API 请求需要用户 Key；未配置 Key 时，上述测试只证明转换与归档逻辑，不代表已经完成账号联调。
