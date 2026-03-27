import logging
from config.config import agent, INTENTION_SCENARIOS, VALID_TOOL_CODES, INTENTION_EXPLANATIONS
from services.history import store_history, get_history, HISTORY_CHAR_LIMIT
from tool.loader import TOOLS
logging.debug(f"主程序中 TOOLS 的工具代码列表: {list(TOOLS.keys())}")
from entities import ChatRequest

def process_input(chat_request: ChatRequest):
    tried_intentions = set()
    tool_output = "很抱歉，我们目前无法处理您的请求。"
    max_attempts = 5  # 防止无限循环
    attempts = 0

    try:
        logging.info("开始处理用户请求")
        
        try:
            history = get_history(chat_request)
            logging.debug(f"获取到的历史记录: {history}")

            total_chars = sum(len(record['user_input']) + sum(len(str(value)) for value in record['model_output'].values()) for record in history)
            logging.debug(f"历史记录字符数: {total_chars}")

            
            if total_chars > HISTORY_CHAR_LIMIT:
                logging.warning(f"历史记录字符数超过限制：{total_chars} > {HISTORY_CHAR_LIMIT}")
                result = {
                    "Intention": "未知场景",
                    "Response": "字数过长了",
                    "status_code": 200,
                    "status_message": "处理成功"
                }
                return result
    
        except Exception as e:
            logging.error(f"获取历史记录出错: {e}")
            return {"status_code": 500, "status_message": "服务器内部错误：无法获取历史记录"}

        try:
            context = build_context(history, chat_request.user_query)
            logging.debug(f"构建的上下文: {context}")
        except Exception as e:
            logging.error(f"构建上下文出错: {e}")
            return {"status_code": 500, "status_message": "服务器内部错误：无法构建上下文"}
        while attempts < max_attempts:
            attempts += 1
            try:
                tool_codes, intentions = get_intentions(chat_request, tried_intentions)
                logging.debug(f"提取到的工具代码: {tool_codes} 和意图: {intentions}")
            except Exception as e:
                logging.error(f"提取工具代码和意图出错: {e}")
                return {"status_code": 500, "status_message": "服务器内部错误：提取工具代码和意图失败"}

            try:
                analysis_intention = intentions_analysis(agent, context)
                logging.debug(f"意图分析结果: {analysis_intention}")
            except Exception as e:
                logging.error(f"意图分析出错: {e}")
                return {"status_code": 500, "status_message": "服务器内部错误：意图分析失败"}
            
            try:
                instruction = generate_instruction(intentions)
                logging.debug(f"生成的指令: {instruction}")
            except Exception as e:
                logging.error(f"生成指令出错: {e}")
                return {"status_code": 500, "status_message": "服务器内部错误：生成指令失败"}

            try:
                result = recognize_intention(agent, analysis_intention, chat_request.user_query, instruction)
                logging.debug(f"意图识别结果: {result}")
            except Exception as e:
                logging.error(f"意图识别出错: {e}")
                return {"status_code": 500, "status_message": "服务器内部错误：意图识别失败"}

            response = result.get('分析结果')
            if response is None:
                logging.error("在agent回答结果中未能找到意图")
            if response  == "No":
                format_result = {
                    "Intention": "未知场景",
                    "Response": "您不存在权限执行该操作。",
                    "status_code": 200,
                    "status_message": "处理成功"
                }
                logging.error("不存在匹配的权限")
                return format_result
            
            if not response:
                logging.error("在agent的回复中没有识别到意图")
                return {"status_code": 404, "status_message": "权限异常：当前用户没有能执行的工具"}

            logging.info(f"识别出的意图: {response}")

            if response in tried_intentions:
                logging.warning(f"意图 '{response}' 已尝试过且失败，跳过")
                continue

            tried_intentions.add(response)
            question_scenario = INTENTION_SCENARIOS.get(response, "未知场景")
            logging.debug(f"对应的问题场景: {question_scenario}")

            tool_output = "很抱歉，我们目前无法处理您的请求。"
            temp_history = history + [{"user_input": chat_request.user_query, "model_output": response}]
            
            tool_found = False
            for tool_code in tool_codes:
                tool = TOOLS.get(tool_code)
                if tool:
                    logging.debug(f"找到工具: {tool} 对应的意图: {tool.intention}")
                    if tool.intention in response:
                        tool_found = True
                        try:
                            logging.debug(f"意图匹配，执行工具: {tool}")
                            tool_output = tool.run(temp_history, chat_request)
                            logging.debug(f"this is the result of the tool: {tool_output}")
                            if tool_output is None:
                                    logging.warning("工具执行后返回了None，将tool_output设置为默认提示")
                                    tool_output = "执行过程中出现了问题，未能返回预期的结果。"

                            if response == "获取外部知识":
                                logging.debug("检测到意图为 '获取外部知识'，处理 source")
                                if tool.source == "本地知识库":
                                    question_scenario = "知识库"
                                elif tool.source == "网页检索":
                                    question_scenario = "web搜索"
                                else:
                                    logging.warning("未能识别工具的source，使用默认场景")
                                    question_scenario = "未知场景"
                            else:
                                # 对于其他工具，使用 INTENTION_SCENARIOS 进行映射
                                question_scenario = INTENTION_SCENARIOS.get(response, "未知场景")
                                logging.debug(f"对应的问题场景: {question_scenario}")
                            formatted_result = {
                                "Intention": question_scenario,
                                "Response": tool_output,
                                "status_code": 200,
                                "status_message": "处理成功"
                            }
                            history_store = {
                                "用户意图": response,
                                "系统回复": tool_output,
                            }
                            logging.debug(f"最终返回结果: {formatted_result}")
                            try:
                                store_history(chat_request, history_store)
                                logging.info("存储历史记录成功")
                            except Exception as e:
                                logging.error(f"存储历史记录出错: {e}")
                                return {"status_code": 500, "status_message": "服务器内部错误：存储历史记录失败"}

                            return formatted_result
                                
                        except Exception as e:
                            logging.error(f"工具执行出错: {e}")
                            logging.info(f"由于工具执行失败，意图 '{response}' 将被移除并重新识别")
                            break
                    else:
                        logging.warning(f"未找到对应的工具: {tool_code}")
                        continue
                if not tool_found:
                    logging.warning(f"未找到匹配意图 '{response}' 的工具")
                    logging.info(f"意图 '{response}' 没有对应的工具，将被移除并重新识别")
                    continue
                
        logging.error("所有意图均尝试失败，无法处理用户请求")
        return {"status_code": 500, "status_message": "抱歉，无法处理您的请求，请尝试重新表述。"}
    except Exception as e:
        logging.error(f"处理输入出错: {e}", exc_info=True)
        return {"status_code": 500, "status_message": "服务器内部错误：处理输入失败"}


def build_context(history, user_query):
    context_lines = ["历史对话信息："]
    for record in history:
        context_lines.append(f"用户输入: {record['user_input']}\n模型回复: {record['model_output']}\n")
    context_lines.append(f"当前用户输入: {user_query}")
    return '\n'.join(context_lines)


def intentions_analysis(agent, context):
    logging.debug("开始执行意图分析")
    prompt = """
    请严格按照以下步骤操作：
    1. 基于[INPUT]信息，判断当前用户输入的意图，并明确该系统背景为物业管理。因此，请优先识别与物业管理相关的意图（如设备管理、报修、租赁咨询等），并将与物业无关的对话视为“闲聊”。
    2. 不要输出其他任何额外信息或解释。
    3. 请以"当前用户输入"作为主要判断依据，"历史对话信息"作为辅助判断依据。
    """

    response = (
        agent
        .input(context)
        .set_role("意图识别专家")
        .instruct(prompt)
        .output({"意图为": ""})
        .start()
    )
    logging.debug(f"意图分析结果: {response}")
    result = response.get('意图为')
    return result

    

def get_intentions(chat_request, tried_intentions):
    tool_codes = chat_request.ruler_list
    logging.debug(f"接收到的工具代码列表: {tool_codes}")
    
    valid_tool_codes = [tool_code for tool_code in tool_codes if tool_code in VALID_TOOL_CODES]  
    logging.debug(f"有效的工具代码: {valid_tool_codes}")
    
    invalid_tool_codes = set(tool_codes) - set(valid_tool_codes)
    if invalid_tool_codes:
        logging.warning(f"检测到非法的工具代码，将被忽略: {invalid_tool_codes}")
    
    logging.debug(f"TOOLS 中的工具代码: {list(TOOLS.keys())}")
    
    intentions = []
    for tool_code in valid_tool_codes:
        if tool_code in TOOLS:
            intention = TOOLS[tool_code].intention
            intentions.append(intention)
            logging.debug(f"工具 {tool_code} 的意图: {intention}")
        else:
            logging.warning(f"工具代码 {tool_code} 不在 TOOLS 中")

    intentions = [intent for intent in intentions if intent not in tried_intentions]
    logging.debug(f"过滤后的意图: {intentions}")
    return valid_tool_codes, intentions


def generate_instruction(intentions):
    prompt = "请根据[INPUT]的内容，判断其与以下意图列表中的某一项最为接近，并仅从意图名称中选择一个完全匹配或最相似的。请参考意图的解释来帮助做出准确判断。\n\n"
    for idx, intent in enumerate(intentions, 1):
        explanation = INTENTION_EXPLANATIONS.get(intent, '无解释')
        prompt += f"{idx}. 意图： {intent}  \n   解释： {explanation}\n\n"

    prompt += """请严格按照以下要求输出：
- 如果[INPUT]中的“所分析的意图”与上述列表中的某个意图名称或其解释最为相符，可将[INPUT]中的“用户初始输入”作为辅助参考，请返回该意图的名称（仅返回意图名称本身）。
- 如果[INPUT]为空或与上述任何一个意图及其解释都不匹配，请返回"No"。

注意：
- 输出必须严格是上述意图名称之一，或者"No"。
- 不要输出任何额外的文字、解释、编号或标点符号。
"""
    return prompt

def recognize_intention(agent, analysis_intention, user_input, instruction):
    logging.debug("开始执行意图矫正")
    input_text = f"用户初始输入：{user_input}\n所分析的意图为：{analysis_intention}"
    result = (
        agent
        .input(input_text)
        .set_role("意图判别专家")
        .instruct(instruction)
        .output({"分析结果": ""})
        .start()
    )
    logging.debug(f"意图分析结果: {result}")
    return result
