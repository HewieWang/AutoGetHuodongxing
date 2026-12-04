# AutoGetHuodongxing

自动同步活动行（huodongxing.com）组织活动数据到 MySQL 数据库的工具，基于 GitHub Actions 定时运行。

## 功能

- 自动抓取活动行组织下的所有活动列表
- 自动去重，Upsert 到 MySQL 数据库
- 每天北京时间 22:00 自动同步（可自定义）
- 支持手动触发同步

## 文件结构

```
├── .github/
│   └── workflows/
│       └── huodongxing-sync.yml   # GitHub Actions 定时任务配置
├── scripts/
│   └── huodongxing_sync.py        # 同步脚本
└── requirements.txt               # Python 依赖
```

## 快速开始

### 1. Fork 本仓库

点击右上角的 Fork 按钮。

### 2. 配置 Secrets

在仓库的 `Settings` → `Secrets and variables` → `Actions` → `New repository secret` 中添加：

| Secret 名称 | 说明 | 示例 |
|-------------|------|------|
| `HDX_ORG_ID` | 活动行组织ID | `981418749601` |
| `DB_HOST` | 数据库主机地址 | `123.45.67.89` |
| `DB_PORT` | 数据库端口 | `3306` |
| `DB_USER` | 数据库用户名 | `root` |
| `DB_PASSWORD` | 数据库密码 | `your_password` |
| `DB_NAME` | 数据库名 | `your_database` |
| `DB_CHARSET` | 字符集 | `utf8mb4` |

### 3. 准备数据库表

确保数据库中有 `huodongxing_activities` 表，建表 SQL：

```sql
CREATE TABLE `huodongxing_activities` (
  `id` bigint unsigned NOT NULL AUTO_INCREMENT,
  `activity_id` bigint NOT NULL COMMENT '活动行活动ID',
  `title` varchar(255) DEFAULT NULL COMMENT '活动标题',
  `addr` varchar(255) DEFAULT NULL COMMENT '活动地区',
  `address` varchar(255) DEFAULT NULL COMMENT '详细地址',
  `city` varchar(100) DEFAULT NULL COMMENT '城市',
  `start_time` datetime DEFAULT NULL COMMENT '开始时间',
  `end_time` datetime DEFAULT NULL COMMENT '结束时间',
  `url` varchar(500) DEFAULT NULL COMMENT '活动链接',
  `logo` varchar(500) DEFAULT NULL COMMENT '海报图',
  `max` int DEFAULT 0 COMMENT '名额',
  `num` int DEFAULT 0 COMMENT '已报名人数',
  `status` tinyint DEFAULT 0 COMMENT '状态：1进行中 3已结束',
  `follows` int DEFAULT 0 COMMENT '粉丝数',
  `desc` text DEFAULT NULL COMMENT '活动详情',
  `remind` text DEFAULT NULL COMMENT '注意事项',
  `murl` varchar(500) DEFAULT NULL COMMENT '地图链接',
  `comments` int DEFAULT 0 COMMENT '评论数',
  `created_at` timestamp NULL DEFAULT NULL,
  `updated_at` timestamp NULL DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `idx_activity_id` (`activity_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

### 4. 开放数据库远程访问

确保你的数据库允许 GitHub Actions 的 IP 访问（3306 端口）。

### 5. 手动运行测试

进入 `Actions` → 「活动行数据同步」→ 「Run workflow」→ 选择 main 分支 → 运行。

## 定时配置

默认每天北京时间 22:00（UTC 14:00）运行。如需修改，编辑 `.github/workflows/huodongxing-sync.yml` 中的 cron 表达式。

## 本地运行

```bash
pip install -r requirements.txt

export HDX_ORG_ID=981418749601
export DB_HOST=127.0.0.1
export DB_PORT=3306
export DB_USER=root
export DB_PASSWORD=your_password
export DB_NAME=your_database
export DB_CHARSET=utf8mb4

python scripts/huodongxing_sync.py
```

## 说明

- 使用活动行公开接口 `/org/moreevents`，无需 API Key
- GitHub Actions 运行在海外 IP，不会被活动行风控拦截
- 数据使用 `ON DUPLICATE KEY UPDATE` 自动去重更新
