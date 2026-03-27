from .tool_base import toolbase
import logging
import time  # 导入 time 模块

class ChitChatTool(toolbase):
    def __init__(self, agent):
        super().__init__(agent)
        self.description = "用于处理与智能物业系统无关的闲聊问题"
        self.intention = "闲聊"
        self.toolcode = "ai.assistant.chitchat"

    def run(self, history, chat_request):
        start_time = time.time()  # 记录开始时间
        try:
            logging.debug(chat_request)
            # 时长计算 
            logging.debug(f"运行 ChitChatTool 工具，用户ID: {chat_request.user_id}, 会话ID: {chat_request.session_id}")
            result = "请不要问与工作内容无关的内容，我们的系统支持以下应用场景：设备运维, 三维展示, 知识库, 经营分析， web搜索。"
            return result
        finally:
            end_time = time.time()  # 记录结束时间
            execution_time = end_time - start_time  # 计算执行时间
            logging.debug(f"ChitChatTool run方法执行时间: {execution_time:.6f} 秒")
