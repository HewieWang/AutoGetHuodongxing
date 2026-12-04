#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
活动行活动数据同步脚本
- 从活动行公开接口抓取组织下的所有活动
- 自动去重，upsert 到 MySQL 数据库
- 用于 GitHub Actions 定时运行
"""

import requests
import pymysql
import os
import re
import time
from datetime import datetime

# ========== 配置（从环境变量读取） ==========
ORG_ID = os.getenv('HDX_ORG_ID', '981418749601')
PAGE_SIZE = 10
MAX_PAGES = 10  # 最多抓10页，防止死循环

# 数据库配置
DB_HOST = os.getenv('DB_HOST', '127.0.0.1')
DB_PORT = int(os.getenv('DB_PORT', 3306))
DB_USER = os.getenv('DB_USER', 'root')
DB_PASSWORD = os.getenv('DB_PASSWORD', '')
DB_NAME = os.getenv('DB_NAME', '')
DB_CHARSET = os.getenv('DB_CHARSET', 'utf8mb4')

TABLE_NAME = 'huodongxing_activities'

API_URL = 'https://www.huodongxing.com/org/moreevents'
HEADERS = {
    'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36',
}


def fetch_activities():
    """从活动行抓取所有活动"""
    all_activities = []
    page = 1

    while page <= MAX_PAGES:
        payload = f'oid={ORG_ID}&type=5&pi={page}&ps={PAGE_SIZE}&contentType=json'
        print(f'正在获取第 {page} 页...')

        try:
            resp = requests.post(API_URL, headers=HEADERS, data=payload, timeout=30)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            print(f'请求失败: {e}')
            break

        if not isinstance(data, list):
            # 可能返回了错误
            if isinstance(data, dict) and data.get('AjaxErrStatus'):
                print(f'活动行返回错误: {data.get("AjaxErrMsg")}')
            break

        if len(data) == 0:
            break

        all_activities.extend(data)
        print(f'  本页 {len(data)} 条，累计 {len(all_activities)} 条')

        # 最后一页不足 PAGE_SIZE 条，结束
        if len(data) < PAGE_SIZE:
            break

        page += 1
        time.sleep(1)  # 慢点爬

    return all_activities


def parse_dotnet_date(date_str):
    """解析 .NET 日期格式 /Date(1797485400000)/"""
    if not date_str:
        return None
    m = re.search(r'\((\d+)\)', date_str)
    if not m:
        return None
    timestamp = int(m.group(1)) / 1000
    return datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')


def upsert_to_db(activities):
    """把活动数据 upsert 到数据库"""
    if not activities:
        print('没有数据需要同步')
        return 0

    conn = pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        charset=DB_CHARSET,
    )
    cursor = conn.cursor()

    count = 0
    for act in activities:
        activity_id = act.get('Id')
        if not activity_id:
            continue

        title = act.get('Title', '')
        logo_raw = act.get('Logo', '')
        logo = f'https://cdn.huodongxing.com/logo/{logo_raw}' if logo_raw else ''

        start_time = parse_dotnet_date(act.get('Start', ''))
        end_time = parse_dotnet_date(act.get('End', ''))

        province = ''
        if act.get('Setting') and isinstance(act['Setting'], dict):
            province = act['Setting'].get('Province', '')
        if not province:
            province = act.get('Province', '')

        city = act.get('City', '')
        address = act.get('Address', '')
        addr = (province + city).strip()

        max_instance = act.get('MaxInstance', 0) or 0
        instance_number = act.get('InstanceNumber', 0) or 0
        follows = act.get('Follows', 0) or 0

        # 状态判断
        status = 1  # 默认进行中
        hdx_status = act.get('Status', 0)
        if hdx_status == 4:
            status = 3  # 已结束
        if end_time:
            end_dt = datetime.strptime(end_time, '%Y-%m-%d %H:%M:%S')
            if end_dt < datetime.now():
                status = 3

        url = f'https://www.huodongxing.com/event/{activity_id}'

        sql = f"""
        INSERT INTO {TABLE_NAME}
            (activity_id, title, addr, address, city, start_time, end_time,
             url, logo, `max`, num, status, follows, created_at, updated_at)
        VALUES
            (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
        ON DUPLICATE KEY UPDATE
            title = VALUES(title),
            addr = VALUES(addr),
            address = VALUES(address),
            city = VALUES(city),
            start_time = VALUES(start_time),
            end_time = VALUES(end_time),
            url = VALUES(url),
            logo = VALUES(logo),
            `max` = VALUES(`max`),
            num = VALUES(num),
            status = VALUES(status),
            follows = VALUES(follows),
            updated_at = NOW()
        """

        try:
            cursor.execute(sql, (
                activity_id, title, addr, address, city,
                start_time, end_time, url, logo,
                max_instance, instance_number, status, follows
            ))
            count += 1
        except Exception as e:
            print(f'插入活动 {activity_id} 失败: {e}')

    conn.commit()
    cursor.close()
    conn.close()

    return count


def main():
    print('=' * 50)
    print(f'活动行活动同步开始 - {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    print(f'组织ID: {ORG_ID}')
    print('=' * 50)

    # 1. 抓取数据
    activities = fetch_activities()
    print(f'\n共抓取到 {len(activities)} 条活动')

    # 2. 去重（按Id）
    seen = {}
    unique_activities = []
    for act in activities:
        aid = act.get('Id')
        if aid and aid not in seen:
            seen[aid] = True
            unique_activities.append(act)
    print(f'去重后 {len(unique_activities)} 条')

    # 3. 入库
    if unique_activities:
        count = upsert_to_db(unique_activities)
        print(f'\n成功同步 {count} 条活动到数据库')
    else:
        print('没有数据需要同步')

    print('=' * 50)
    print('同步完成')
    print('=' * 50)


if __name__ == '__main__':
    main()
