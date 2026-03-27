from flask import Flask, request, jsonify
from datetime import datetime
import logging
import os
import sys

# sys.path.append(os.path.join(os.path.dirname(__file__), '.'))

project_root = os.path.abspath(os.path.dirname(__file__))
sys.path.insert(0, project_root)
# 导入日志配置
from config.logging_config import *      # 如果在同级目录下，保持不变
from main import process_input  # 使用包的绝对路径
from entities import ChatRequest


app = Flask(__name__)

def validate_request(data):
    required_fields = ['user_id', 'session_id', 'message_id', 'user_query']
    for field in required_fields:
        if field not in data:
            return False, f"缺少必填参数: {field}"
    return True, None

@app.route('/chat', methods=['POST'])
def chat():
    try:
        data = request.json
        logging.debug(f"接收到请求数据： {data}")

        is_valid, error_message = validate_request(data)  # 验证请求数据
        if not is_valid:
            logging.warning(f"验证错误: {error_message}")
            return jsonify({
                "status": {
                    "status_code": 400,
                    "status_message": error_message
                }
            }), 400
        
        original_ruler_list = [item['tool_code'] for item in data.get('ruler').get('items')]
        logging.debug(f"原始 ruler_list: {original_ruler_list}")
        if "ai.assistant.chitchat" not in original_ruler_list:
            updated_ruler_list = original_ruler_list + ["ai.assistant.chitchat"]
            logging.debug(f"更新后的 ruler_list: {updated_ruler_list}")
        else:
            updated_ruler_list = original_ruler_list

        # 创建 ChatRequest 实例
        chat_request = ChatRequest(
            user_id=data.get('user_id'),
            session_id=data.get('session_id'),
            message_id=data.get('message_id'),
            project_id=data.get('project_id'),
            ruler_list=updated_ruler_list,
            is_stream=data.get('is_stream', False),
            user_query=data.get('user_query'),
            token = data.get('user_token')
        )

        logging.debug(f"创建ChatRequest实体: {chat_request}")
        logging.debug(f"user_id type: {type(data.get('user_id'))}")
        logging.debug(f"session_id type: {type(data.get('session_id'))}")
        logging.debug(f"message_id type: {type(data.get('message_id'))}")
        logging.debug(f"project_id type: {type(data.get('project_id'))}")
        logging.debug(f"ruler_list type: {type(data.get('ruler_list'))}")
        logging.debug(f"token type: {type(data.get('token'))}")

        response_text = process_input(chat_request)  # 调用主处理函数

        create_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        response = {
            "user_id": chat_request.user_id,
            "message_id": chat_request.message_id,
            "create_time": create_time,
            "response_text": {
                "Intention": response_text.get("Intention", ""),  # 错误时默认为空字符串
                "Response": response_text.get("Response", "")     # 错误时默认为空字符串
            },
            "status": {
                "status_code": response_text.get("status_code", 500),
                "status_message": response_text.get("status_message", "网络服务错误。")
            }
        }


        # logging.debug(f"Response: {response}")
        return jsonify(response)

    except Exception as e:
        logging.error(f"Error occurred: {e}", exc_info=True)
        return jsonify({
            "status": {
                "status_code": 500,
                "status_message": "网络服务错误。"
            }
        }), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
