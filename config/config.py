import Agently


# 初始化 Agently
agent_factory = (
    Agently.AgentFactory()
        .set_settings("current_model", "OAIClient")
        .set_settings("model.OAIClient.auth.api_key", "nothing")  # 如果不需要 API key，可以为空
        #.set_settings("model.OAIClient.options", {"model": "Qwen2-7B-Instruct"})  # 设置您的模型标识
        .set_settings("model.OAIClient.options", {"model": "Qwen2-72B-Instruct-GPTQ-Int8"})  # 设置您的模型标识
        #.set_settings("model.OAIClient.options", {"model": "Qwen2.5-72B-Instruct-GPTQ-Int4"})  # 设置您的模型标识
        .set_settings("model.OAIClient.url", "http://192.168.2.105:8888/v1")  # 您本地模型的URL--vllm
        # .set_settings("model.OAIClient.url", "http://localhost:11434/v1")   #您本地模型的URL--ollama
)

agent = agent_factory.create_agent()
agent.set_settings("is_debug", True)

#一些全局变量
milvus_uri="http://localhost:19530"
milvus_user='root'
milvus_password='zhongjian123'
COLLECTION_NAME = "WuYeKnowledgeLib_acge"
embedding_model_path = "http://192.168.2.105:11434/api/embeddings"
neo4j_uri = "neo4j://192.168.2.101/:7474"
neo4j_user = "neo4j"
neo4j_password = "H8h7IBTMJIWunknGfkU2HQ"

# url配置
operationAnalysis_url = "http://192.168.2.104/pms/api/v1/web/feiyan/pms/intelligenceAssistant/metricStatistic"


# 意图与问题场景的映射关系  
# "tool对应的意图": "tool对应的场景"

INTENTION_SCENARIOS = {
    "设备控制": "设备运维",
    "建筑结构三维可视化查询": "三维展示",
    "查询设备状态": "设备运维",
    "获取外部知识": "知识库",
    "经营分析":"经营分析",
    "闲聊": "未知场景"
}

# 意图与解释的映射关系
# "tool对应的意图": "tool对应的解释"
INTENTION_EXPLANATIONS = {
    "设备控制": "执行远程控制或调整设备设置，以确保设施的正常运作。",
    "建筑结构三维可视化查询": "获取建筑结构的三维可视化视觉信息，以便更直观地查看和分析建筑内部结构。",
    "查询设备状态": "检查当前设备的运行状态，如特定房间的电表读数、温湿度等关键数据。",
    "获取外部知识": "从知识库中搜索物业管理相关知识，回答咨询类问题。包括：查询物业岗位职责、提升物业管理效率的方法、物业管理的法律法规等内容。适用于涉及知识获取或外部参考的信息需求。",
    "经营分析":"对物业经营进行整体分析，仅限于以下特定指标：[退租客户数(个), 签约客户数(个), 合同新签数(个), 空置房源数(个), 设备维修数(个), 出租率(%), 逾期合同(个), 总耗水量(L), 待租面积(m²), 收益（收入）(元), 合同到期数(个), 总耗电量(kW·h), 房源出租均价(元), 在租面积(m²), 招商房源数(个), 逾期租客欠款(元), 安防事件数(个), 租金收缴率(%), 设备告警数(个)]。",
    "闲聊": "涉及与物业管理无关的内容，包括娱乐、社会话题、个人兴趣或不适当的请求等。"
}


# 有效的工具代码
VALID_TOOL_CODES = [
    "ai.assistant",
    "ai.assistant.building.visualInfo",
    "ai.assistant.operationState",
    "ai.assistant.deviceAnalysis",
    "ai.assistant.knowledgeRetrieval",
    "ai.assistant.deviceControl",
    "ai.assistant.chitchat"
    # "ai.assistant.knowledgeLibrary"
]