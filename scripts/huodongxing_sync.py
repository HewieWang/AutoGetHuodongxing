#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
活动行活动数据同步脚本
- 从活动行公开接口抓取组织下的所有活动
- 保存为 JSON 文件，供 PHP 端拉取
- 用于 GitHub Actions 定时运行
"""

import requests
import os
import re
import time
import json
from datetime import datetime

# ========== 配置（从环境变量读取） ==========
ORG_ID = os.getenv('HDX_ORG_ID', '981418749601')
PAGE_SIZE = 10
MAX_PAGES = 10  # 最多抓10页，防止死循环

OUTPUT_FILE = os.getenv('OUTPUT_FILE', 'data/activities.json')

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
            if isinstance(data, dict) and data.get('AjaxErrStatus'):
                print(f'活动行返回错误: {data.get("AjaxErrMsg")}')
            break

        if len(data) == 0:
            break

        all_activities.extend(data)
        print(f'  本页 {len(data)} 条，累计 {len(all_activities)} 条')

        if len(data) < PAGE_SIZE:
            break

        page += 1
        time.sleep(1)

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


def process_activities(activities):
    """处理活动数据，格式化字段"""
    result = []
    seen = set()

    for act in activities:
        activity_id = act.get('Id')
        if not activity_id or activity_id in seen:
            continue
        seen.add(activity_id)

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

        result.append({
            'activity_id': activity_id,
            'title': title,
            'addr': addr,
            'address': address,
            'city': city,
            'start_time': start_time,
            'end_time': end_time,
            'url': url,
            'logo': logo,
            'max': max_instance,
            'num': instance_number,
            'status': status,
            'follows': follows,
        })

    return result


def main():
    print('=' * 50)
    print(f'活动行活动同步开始 - {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    print(f'组织ID: {ORG_ID}')
    print('=' * 50)

    # 1. 抓取数据
    activities = fetch_activities()
    print(f'\n共抓取到 {len(activities)} 条活动')

    # 2. 处理数据
    processed = process_activities(activities)
    print(f'去重处理后 {len(processed)} 条')

    # 3. 保存为 JSON
    output = {
        'updated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'count': len(processed),
        'activities': processed,
    }

    # 确保目录存在
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)

    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f'\n数据已保存到 {OUTPUT_FILE}')
    print('=' * 50)
    print('同步完成')
    print('=' * 50)


if __name__ == '__main__':
    main()
