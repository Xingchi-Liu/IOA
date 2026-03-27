import re

def json_to_markdown(data, level=1):
    markdown = ""  
    if isinstance(data, dict):
        for key, value in data.items():
            if level == 1:
                markdown += f"## {key}\n"
            elif level == 2:
                markdown += f"### {key}\n"
            
            if isinstance(value, (dict, list)) and level <= 2:
                markdown += json_to_markdown(value, level + 1)
            elif level > 2:
                markdown += f" **{key}**: {value}\n"
            else:
                markdown += f"{value}\n"
    
    elif isinstance(data, list):
        for item in data:
            markdown += f"{item}\n"
    
    else:
        markdown += f"{data}\n"
    return markdown


def format_analysis_result(data):
    markdown = json_to_markdown(data)
    markdown = re.sub(r'["{}]', '', markdown)
    markdown = re.sub(r"\'", '', markdown)  # 删除所有的单引号
    markdown = re.sub(r'(?<=\S):', ': ', markdown)  # 删除key后面的空格（格式化键值对）
    markdown = re.sub(r'(?<=\S)(,)(?=\S)', '', markdown)  # 删除键值对中的逗号 
    return markdown



data = {
    "分析结果": {
        "设备维修数": [
            {"日期": "2024-11-07", "维修数": 10},
            {"日期": "2024-11-08", "维修数": 6}
        ],
        "出租率": [
            {"日期": "2024-11-07", "出租率": 83.32},
            {"日期": "2024-11-08", "出租率": 85.27}
        ],
        "描述性统计": {
            "设备维修数": {"均值": 8, "中位数": 8, "标准差": 2},
            "出租率": {"均值": 84.295, "中位数": 84.295, "标准差": 0.975}
        },
        "同期对比": {
            "设备维修数": {"2024-11-08": {"差异": -4, "变化率": -40}},
            "出租率": {"2024-11-08": {"差异": 1.95, "变化率": 2.34}}
        },
        "趋势分析": {"设备维修数": "减少", "出租率": "增加"},
        "相关性分析": {"设备维修数与出租率": "弱相关"}
    },
    "结论与建议": {
        "结论": [
            "设备维修数在2024-11-08相对2024-11-07减少了40%，出租率增加了2.34%。",
            "设备维修数与出租率之间存在弱相关性，说明两者可能受到不同因素的影响。"
        ],
        "建议": [
            "调查设备维修数减少的原因，以确保设备维护不会影响出租率。",
            "对出租率上升的原因进行分析，以期优化策略进一步提升出租率。"
        ]
    }
}


print(format_analysis_result(data))
