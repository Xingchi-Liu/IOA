# 项目简介

这个项目使用 Agently 框架和本地部署的大模型来处理用户输入，根据模型的输出调用不同的工具，并返回结果给用户。该项目还包含一个 Flask 应用，用于处理前端和后端的交互。

## 文件结构

- project/
  - main.py # 主程序入口，处理用户输入和调用其他模块
  - app.py # Flask 应用，处理前端和后端的交互
  - tools/
    - weather_tool.py # 定义天气相关的工具功能
    - datetime_tool.py # 定义获取当前时间的工具功能
  - services/
    - model.py # 包含与大模型交互的功能
    - history.py # 管理对话历史的存储和检索
  - config.py # 配置 Agently 代理
  - requirements.txt # 项目所需的所有依赖项


## 使用说明

### 在`192.168.2.105`服务器上启动本地模型服务

终端开启虚拟环境：IOA

运行以下命令来启动本地模型服务：

首先需要在一个终端开启controler(controller.service)：


```bash
python -m fastchat.serve.controller
```

然后，再在另一个终端开启模型推理服务部署(vllm_worker.service)：

```bash
python -m fastchat.serve.vllm_worker --model-path /home/shanghaiyuan/IOAAgent/Qwen2-72B-Instruct-GPTQ-Int8 --trust-remote-code --num-gpus 4 --gpu_memory_utilization 0.95 --max-model-len 4096 --speculative-model "[ngram]" --num-speculative-tokens 5 --ngram-prompt-lookup-max 10 --enforce-eager
```

$model_path换成本地模型路径；--num-gpus代表使用显卡数；--gpu_memory_utilization代表显卡显存可用占比，最大为1，也就是100%；--max-model-len代表最大支持输入上下文长度，数值越大显存占用越高。

现在105服务器中，model_path为：

```bash
/home/shanghaiyuan/project_IOAAgent/pretrained_model/Qwen2-72B-Instruct-GPTQ-Int8
```

然后，在第三个终端上开启REST API服务器(api_server.service)：

```bash
python -m fastchat.serve.openai_api_server --host 0.0.0.0 --port 8888
```

运行以下命令来启动本地嵌入模型服务：

    curl http://localhost:11434/api/embeddings -d '{"model": "milkey/m3e", "keep_alive": -1}'

### 在`192.168.2.101`服务器上启动 Flask 应用

终端开启虚拟环境：midApi

运行以下命令来启动 Flask 应用：

```bash
python app.py
```

Flask 应用将在 0.0.0.0:5000 上运行，并接受来自前端的请求。

### API 端点

Flask 应用提供了一个 /chat 端点，您可以通过 POST 请求与之交互。请求格式如下：
采用Postman等应用进行请求：
请求格式：

```json
{
    "user_id": 111,
    "session_id": 25,
    "message_id": 94,
    "project_id": 2,
    "ruler": {
        "items": [
            {
                "tool_code": "ai.assistant.operationAssistant",
                "tool_url": null
            },
            {
                "tool_code": "ai.assistant.building.visualInfo",
                "tool_url": null
            },
            {
                "tool_code": "ai.assistant.operationState",
                "tool_url": null
            },
            {
                "tool_code": "ai.assistant.deviceAnalysis",
                "tool_url": null
            },
            {
                "tool_code": "ai.assistant.knowledgeRetrieval",
                "tool_url": null
            },
            {
                "tool_code": "ai.assistant.deviceControl",
                "tool_url": null
            },
            {
                "tool_code": "ai.assistant.knowledgeLibrary",
                "tool_url": null
            }
        ]
    },
    "is_stream": false,
    "user_query": "保安都有那些岗位职责",
    "user_token": "6c4afbf7b4684cbfb1b6ffdd8ac25129"
}
```

响应格式：

```json
{
    "user_id": "user123",
    "message_id": "message123",
    "create_time": 1672531199,
    "response_text": {
            "Intention": "建筑结构三维可视化查询",    # 定义在config中的场景名称
            "Response": tool_output                  # 调用工具的输出结果
    },
    "status":{
        "status_code": 200,
        "status_message": "agent各模块正常工作，成功返回答案。"
    }
}
```

采用curl格式发送请求：
```bash
curl -X POST http://192.168.2.101:5001/chat 
-H "Content-Type: application/json" 
-d '

{
    "user_id": 111,
    "session_id": 25,
    "message_id": 94,
    "project_id": 2,
    "ruler": {
        "items": [
            {
                "tool_code": "ai.assistant.operationAssistant",
                "tool_url": null
            },
            {
                "tool_code": "ai.assistant.building.visualInfo",
                "tool_url": null
            },
            {
                "tool_code": "ai.assistant.operationState",
                "tool_url": null
            },
            {
                "tool_code": "ai.assistant.deviceAnalysis",
                "tool_url": null
            },
            {
                "tool_code": "ai.assistant.knowledgeRetrieval",
                "tool_url": null
            },
            {
                "tool_code": "ai.assistant.deviceControl",
                "tool_url": null
            },
            {
                "tool_code": "ai.assistant.knowledgeLibrary",
                "tool_url": null
            }
        ]
    },
    "is_stream": false,
    "user_query": "保安都有那些岗位职责",
    "user_token": "6c4afbf7b4684cbfb1b6ffdd8ac25129"
}
'
```

响应格式：

```json
{
    "user_id": "user123",
    "message_id": "message123",
    "create_time": 1672531199,
    "response_text": {
            "Intention": "建筑结构三维可视化查询",    # 定义在config中的场景名称
            "Response": tool_output                  # 调用工具的输出结果
    },
    "status":{
        "status_code": 200,
        "status_message": "agent各模块正常工作，成功返回答案。"
    }
}
```

## 错误码与对应关系

### 500 - Internal Server Error

- **说明**: 服务器内部错误，表示服务器在处理请求时遇到未预料的情况。
- **场景**:
  - 获取历史记录失败。
  - 构建上下文失败。
  - 提取工具代码和意图失败。
  - 生成指令失败。
  - 意图识别失败。
  - 存储历史记录失败。
  - 处理输入失败。

### 400 - Bad Request

- **说明**: 客户端请求错误，表示服务器无法处理该请求。
- **场景**:
  - 在 `agent` 回答结果中未能找到 `response` 字段。
  - 请求的 `ruler_list` 中包含 非法的工具代码。

### 404 - Not Found

- **说明**: 请求的资源未找到，表示服务器找不到所请求的资源。
- **场景**:
  - 在 `agent` 的回复中没有识别到意图。

### 502 - Bad Gateway

- **说明**: 错误的网关，表示服务器作为网关或代理，从上游服务器收到无效响应。
- **场景**:
  - 工具执行失败。

### 503 - Service Unavailable

- **说明**: 服务不可用，表示服务器暂时无法处理请求，通常是因为它超载或正在维护。
- **场景**:
  - 未找到对应的工具。

```

```