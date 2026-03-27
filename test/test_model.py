import Agently
agent_factory = (
    Agently.AgentFactory()
        .set_settings("current_model", "OAIClient")
        .set_settings("model.OAIClient.auth.api_key", "nothing")  # 如果不需要 API key，可以为空
        #.set_settings("model.OAIClient.options", {"model": "Qwen2-7B-Instruct"})  # 设置您的模型标识
        .set_settings("model.OAIClient.options", {"model": "Qwen2-72B-Instruct-GPTQ-Int8"})  # 设置您的模型标识
        .set_settings("model.OAIClient.url", "http://192.168.2.105:8888/v1")  # 您本地模型的URL--vllm
        # .set_settings("model.OAIClient.url", "http://localhost:11434/v1")   #您本地模型的URL--ollama
)

tool_agent = agent_factory.create_agent()

test = tool_agent.input("{'property': 'WD', 'propertyName': '温度', 'valueType': 'string', 'value': 25.0, 'updateTime': '2024-09-06 16:03:00', 'description': None}, {'property': 'SD', 'propertyName': '湿度', 'valueType': 'double', 'value': 51.0, 'updateTime': '2024-09-06 16:03:00', 'description': None},这是根据设备id查询出来的当前设备状态，请你回答用户提问:帮我查一下今天环贸大厦机房当前温度。").start()

print(test)