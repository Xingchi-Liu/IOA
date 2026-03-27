from .tool_base import toolbase
import re
import Agently
import requests
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import logging
from config.config import agent_factory, operationAnalysis_url

class OperationAnalysis(toolbase):
    def __init__(self, agent):
        super().__init__(agent)
        self.description = "查询并分析经营情况"
        self.intention = "经营分析"
        self.toolcode = "ai.assistant.operationState"
        self.args = [
            {
                "参数名": "日期",
                "中文描述": "需要查询经营情况的时间范围，可以是具体的日期、月份或其他时间描述",
            },
            {
                "参数名": "查询指标",
                "中文描述": "和物业相关的经营指标"
            }
        ]

    def run(self, history, chat_request):
        super().run(history, chat_request)
        logging.debug(f"运行 OperationAnalysis 工具，用户ID: {chat_request.user_id}, 会话ID: {chat_request.session_id}")
        token = chat_request.token
        logging.debug(f"封装的实体类: {chat_request}")
        arg_string = "; ".join(", ".join(f'{key}: {value}' for key, value in arg.items())for arg in self.args)
        project_id = chat_request.project_id
        user_query = chat_request.user_query
        headers = {
            "Content-Type": "application/json",
            "Authorization": token,
        }
        logging.debug(f"请求头: {headers}")
        workflow = Agently.Workflow()
        tool_agent = agent_factory.create_agent()

        @workflow.chunk(
            chunk_id="Start",
            type="Start"
        )


        @workflow.chunk(
            chunk_id="args_completion",
        )
        def args_completion(self, storage):
            nonlocal history
            nonlocal chat_request

            logging.debug("进入 args_completion 函数")

            user_inputs = [item['user_input'] for item in history]

            logging.debug(f"组合的 user_inputs: {user_inputs}")

            prompt = (
                f"以下是所需参数：{arg_string}\n"
                f"请根据历史用户对话和当前用户对话 {user_inputs} 提取相应的参数，包括“日期”和“查询指标”。\n"
                f"对于“日期”参数，当前日期为 {datetime.now().strftime('%Y-%m-%d')}，请将提取到的时间转换为标准格式：\n"
                f"- 如果用户提到具体的日期，请转换为“yyyy-MM-dd”格式。\n"
                f"- 如果用户提到某个月份（如“上个月”或“6月”），请转换为“yyyy-MM”格式。\n"
                f"- 如果用户提到某一年（如“去年”或“2023年”），请转换为“yyyy”格式。\n"
                f"示例：\n"
                f"- “上个月” → { (datetime.now() - relativedelta(months=1)).strftime('%Y-%m') }\n"
                f"- “昨天” → { (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d') }\n"
                f"- “去年” → {datetime.now().year - 1}\n"
                f"对于“查询指标”参数，请提取用户提到的在预定义列表中的经营指标。\n"
                f"如果无法提取出有效的参数，请返回 None。\n"
                f"注意：如果历史记录中的参数与当前用户对话不一致，务必优先考虑当前用户对话中的内容。"
            )

            logging.debug(f"发送给工具的 prompt: {prompt}")
            arguments = tool_agent.input(user_inputs).instruct(prompt).output({"日期": "", "查询指标": ""}).start()

            # 如果参数是列表，取最后一个值
            if isinstance(arguments.get('日期'), list):
                arguments['日期'] = arguments['日期'][-1]
            if isinstance(arguments.get('查询指标'), list):
                arguments['查询指标'] = arguments['查询指标']

            logging.debug(f"提取到的参数结构: {type(arguments)} - {arguments}")
            logging.debug(f"提取到的参数: {arguments}")
            logging.debug(f"处理后的日期参数: {arguments.get('日期')}")
            logging.debug(f"处理后的查询指标参数: {arguments.get('查询指标')}")

            storage.set("arguments", arguments)
            return arguments


        @workflow.chunk(
            chunk_id="fetch_data",
        )
        def fetch_data(self, storage):
            logging.debug("进入 fetch_data 函数")
            arguments = storage.get("arguments")
            project_id = chat_request.project_id  # 确保使用ChatRequest中的项目ID
            date_str = arguments.get("日期")
            if date_str is None:
                raise ValueError("日期参数缺失")

            current_year = datetime.now().strftime("%Y")  # 当前年份
            current_month = datetime.now().strftime("%Y-%m")  # 当前月份
            current_date = datetime.now().strftime("%Y-%m-%d")

            if len(date_str) == 10:  # 当天查询 格式为“yyyy-MM-dd”
                begin_date = (datetime.strptime(date_str, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
                end_date = date_str
                statistic_type = "1"
            elif len(date_str) == 7:  # 月查询 格式为“yyyy-MM”
                begin_date = f"{date_str}-01"
                if date_str == datetime.now().strftime("%Y-%m"):  # 查询的是当前月
                    end_date = current_date  # 设置截止日期为当前日期
                else:
                    end_date = (datetime.strptime(begin_date, "%Y-%m-%d") + timedelta(days=32)).strftime("%Y-%m") + "-01"
                    end_date = (datetime.strptime(end_date, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
                statistic_type = "1"
            elif len(date_str) == 4:  # 年查询 格式为“yyyy”
                begin_date = f"{date_str}-01"  # 设置为年份的第一个月
                if date_str == current_year:  # 如果查询的是当前年份
                    end_date = current_month  # 设置为当前月份
                else:
                    end_date = f"{date_str}-12"  # 设置为年份的最后一个月
                statistic_type = "2"
            else:
                raise ValueError("日期格式不正确，应为 yyyy-MM-dd 或 yyyy-MM 或 yyyy")

            payload = {
                "entity": {
                    "projectId": project_id,  # 项目ID
                    "statisticType": statistic_type # 统计类型：按天或按月
                },
                "beginDate": begin_date,  # 开始日期
                "endDate": end_date  # 结束日期
            }
            logging.debug(f"发送请求到API: {operationAnalysis_url}，请求体: {payload}")
            response = requests.post(operationAnalysis_url, json=payload, headers=headers)
            logging.debug(f"API响应: {response.status_code}, 响应内容: {response.json()}")

            data = response.json().get("data", {})
            if not data:
                logging.warning(f"没有找到{date_str}的经营数据")
                storage.set("operation_data", None)
                return {f"没有找到{date_str}的经营数据"}
            storage.set("operation_data", data)
            logging.debug(f"API 返回的 data: {data}")
            options = [key for key in data.keys() if key != 'prompt']
            storage.set("options", options)
            logging.debug(f"API 返回的 options: {options}")
            return data
        
        @workflow.chunk(
            chunk_id="get_arguments",
        )
        def get_arguments(self, storage):
            logging.debug("进入 get_arguments 函数")
            arguments = storage.get("arguments", {})
            options = storage.get("options", [])
            query_indicators = arguments.get('查询指标')
            logging.debug(f"查询指标参数: {query_indicators}")        
            if arguments.get('日期') is None:
                logging.debug("日期参数缺失，返回 No")
                return "No"
            elif query_indicators is None:
                logging.debug("查询指标参数缺失，返回 No")
                return "No"       
            else:
                prompt = f"""
                    请检查[INPUT]中的指标是否存在于以下选项列表中：{options}。
                    - 如果所有指标都存在，请严格按照选项列表中的指标名称返回匹配的指标，并以数组形式返回。
                    - 如果[INPUT]为空或有任何不匹配的指标，请返回 "No"。

                    输出要求：
                    1. 所有指标匹配时：
                    - 返回options列表内容构成的数组，例如：
                        [指标1, 指标2, 指标3]或[指标1]
                    2. 存在不匹配的指标时：
                    - 返回字符串 `"No"`。"""

                logging.debug(f"发送给工具的 prompt: {prompt}")
                arguments_detection_result = tool_agent.input(query_indicators).instruct(prompt).output({"分析结果": ""}).start()
                logging.debug(f"参数检测结果: {arguments_detection_result}")
                indicators = arguments_detection_result.get("分析结果")
                logging.debug(f"参数检测结果: {indicators}")
                if indicators == "No":
                    logging.debug("参数检测结果为 No，返回 No")
                    return "No"
                else:
                    storage.set("indicators", indicators)
                    logging.debug("参数检测结果为指标全部存在，返回 arguments")
                    return arguments

        @workflow.chunk(
            chunk_id="ask_user_choice",
        )
        def ask_user_choice(self, storage):
            logging.debug("进入 ask_user_choice 函数")
            options = storage.get("options")
            arguments = storage.get("arguments", {})
            date_str = arguments.get("日期")
            if not options:
                question = f"很抱歉，未能找到{date_str}的经营数据。可能该日期的数据尚未生成或暂时无法获取。请您检查日期或稍后再试。"
            else:
                question = f"请在支持的以下指标中，手动输入一个或多个您需要进行经营情况分析的项目：\n {options}。\n 请在下方对话框中输入您的选择。"
            storage.set("question", question)
            logging.debug(f"发送给用户的 question: {question}")
            return question

        def format_data_for_analysis(data, n):
            """
            将字典格式的数据转换为紧凑的单行字符串格式，每个指标中每十天记录一次。
            """
            lines = []
            for key, entries in data.items():
                # 选取每十天的数据记录（例如，1, 10, 20, 30...）
                filtered_entries = [entry for i, entry in enumerate(entries) if i % n == 0]
                entry_strings = [f"{entry['time']}:{entry['value']}" for entry in filtered_entries]
                line = f"{key}: " + ", ".join(entry_strings)
                lines.append(line)
            return "; ".join(lines)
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
            markdown = re.sub(r"\'", '', markdown)
            markdown = re.sub(r'(?<=\S):', ': ', markdown)
            markdown = re.sub(r'(?<=\S)(,)(?=\S)', '', markdown) 
            markdown = re.sub(r'_', '', markdown)
            return markdown
          
        @workflow.chunk(
            chunk_id="generate_report",
        )
        def generate_report(self, storage):
            logging.debug("进入 generate_report 函数")
            arguments = storage.get("arguments")
            date_str = arguments.get("日期")
            data = storage.get("operation_data")  # 这里应该是 data 字段内的具体数据
            if data is None:
                logging.info(f"{date_str} 没有经营数据，生成空报告")
                report = f"### {date_str} 经营情况分析\n\n很抱歉，暂时没有找到{date_str}的经营数据。"
                storage.set("report", report)
                return report
            
            user_choice = storage.get('indicators')
            logging.debug(f"用户选择的项目: {user_choice}")
            if not user_choice:
                logging.info(f"用户没有选择有效的项目，生成空报告")
                report = f"### {date_str} 经营情况分析\n\n很抱歉，您没有选择任何有效的项目，无法生成经营情况分析报告。"
                storage.set("report", report)
                return report
            
            selected_data = {key: data[key] for key in user_choice}
            logging.debug(f"选中的数据: {selected_data}")

            api_prompt = data.pop("prompt", None)

            # 动态解析表头
            headers = ["日期"]  # 日期列为固定列
            for key, value_list in selected_data.items():
                if key not in headers:
                    headers.append(key)

            header_line = '| ' + ' | '.join(headers) + ' |'
            separator_line = '|-' + '-|-'.join(['-' * len(header) for header in headers]) + '-|'

            report = f"### {date_str} 的 {user_choice}经营情况分析\n"
            report += header_line + '\n' + separator_line + '\n'

            date_dict = {}
            for key, value_list in selected_data.items():
                for value in value_list:
                    if value['time'] not in date_dict:
                        date_dict[value['time']] = {}
                    date_dict[value['time']][key] = value['value']
            
            for date in sorted(date_dict.keys()):
                row_data = date_dict[date]
                row_values = [date] + [str(row_data.get(header, 'N/A')) for header in headers[1:]]
                report += '| ' + ' | '.join(row_values) + ' |\n'

            if len(date_str) == 7:  
                formatted_data = format_data_for_analysis(selected_data, 10)  
            else:
                formatted_data = format_data_for_analysis(selected_data, 1)

            prompt = f"{api_prompt}\n{formatted_data}"
            logging.debug(f"发送给工具的 prompt: {prompt}")
            analysis_result = tool_agent.input(formatted_data).instruct(prompt).output({"分析结果": ""}).start()   
            logging.debug(f"数据分析结果: {analysis_result}")
            formatted_analysis_result = format_analysis_result(analysis_result)
            logging.debug(f"格式化后的分析结果: {formatted_analysis_result}")
            report += formatted_analysis_result
            storage.set("report", report)
            return report


        workflow.chunks["Start"].connect_to(
            workflow.chunks["args_completion"]
        ).connect_to(
            workflow.chunks["fetch_data"]
        ).connect_to(
            workflow.chunks["get_arguments"])
        (
            workflow.chunks["get_arguments"].if_condition(lambda return_value, storage: return_value == "No").connect_to(
            workflow.chunks["ask_user_choice"]).connect_to("END").
            else_condition().connect_to(workflow.chunks["generate_report"]).connect_to("END")
        )


        workflow.start()
        question = workflow.storage.get("question")
        logging.debug(f"工具执行结果: {question}")
        if question:
            return question
        
        report = workflow.storage.get("report")
        return report