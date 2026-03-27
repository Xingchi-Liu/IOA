from .tool_base import toolbase
import Agently
import requests
import logging
from config.config import agent_factory
from .kg_cypher import query_devices_path
#https://192.168.0.102:9000/index.html?ifcId=3.wexBIM&&objectIds=123123,12312312,12312

class BuildingView(toolbase):
    def __init__(self, agent):
        super().__init__(agent)
        self.description = "建筑结构三维可视化查询"
        self.intention = "建筑结构三维可视化查询"
        self.toolcode = "ai.assistant.building.visualInfo"
        self.args = [
            {
                "参数名": "楼层数",
                "中文描述": "目标设备所在的楼层名称或楼层号",
            },
            {
                "参数名": "房间号(名)",
                "中文描述": "目标设备所在的房间号或者房间名称，例如:机房、卫生间、101等。",
            },
            {
                "参数名": "设备名称",
                "中文描述": "目标设备名称，例如：电梯、空调、热水器、温度、湿度等。取用户提到的最后一个设备。",
            },
        ]
        
    def run(self, history, chat_request):
        super().run(history, chat_request)
        arg_string = "; ".join(", ".join(f'{key}: {value}' for key, value in arg.items()) for arg in self.args)
        workflow = Agently.Workflow()  # 假设 Agently 提供了一个 workflow 类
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
            user_inputs = [item['user_input'] for item in history]
            print("---提取用户输入参数---" + "\n")
            print(user_inputs)
            arguments = tool_agent.input(user_inputs).instruct(f'{arg_string}这是所需要的参数，请你从历史用户对话和当前用户对话{user_inputs}提取上述参数的取值，不要自己编用户没有说的参数，用户未提到的数据项，请填None，请以json格式输出，只输出一条json，不要输出其他任何额外信息或解释。').start()
            print(arguments)
            storage.set("arguments", arguments)
            return arguments
        
        @workflow.chunk(
            chunk_id="knowledge_graph",
        )
        def knowledge_graph(self, storage):
            nonlocal history
            user_inputs = [item['user_input'] for item in history]
            print("---开始填写json块---" + "\n")
            data = {
                "项目名称": chat_request.project_id, 
                "楼层数": None,
                "房间号(名)": None,
                "设备名称": None,
            }
            arguments = storage.get("arguments")
            json_string = tool_agent.input(data).instruct(f'根据参数 {arguments}，填写上述json块，并将填写完的json输出。不要输出其他任何额外信息或解释，每一项值都要用双引号包裹。').output({
            "项目名称": "",
            "楼层数": "",
            "房间号(名)": "",
            "设备名称": "",
        }).start()
            #if "温" in user_inputs[0] or "湿" in user_inputs[0]:
            #    json_string['设备名称'] = '温湿度探测器'
            #print(json_string)
            #print(user_inputs)
            if isinstance(json_string['设备名称'], list):
                json_string['设备名称'] = json_string['设备名称'][-1]
            logging.info(f"json_string: {json_string}")
            
            kg_output = query_devices_path(json_string, tool_agent)
            print("kg_output:", kg_output)
            logging.info(f"kg_output: {kg_output}")
            url = kg_output[0]
            print("url:", url)
            logging.info(f"url:{url}")   
            storage.set("url", url)
            indicator_2 = kg_output[1]
            storage.set("indicator_2", indicator_2)
            return indicator_2

        @workflow.chunk(
            chunk_id="quit",
        )
        def quit_executor(self, storage):
            indicator_2 = storage.get("indicator_2")
            url = storage.get("url")
            user_input = history[-1]['user_input']
            print(user_input)

            if url:
                conclusion = "请点击下面的链接查看建筑结构三维可视化结果：[点击访问链接](" + url + ")"
                print(conclusion)
                logging.info("conclusion:", conclusion)
                return conclusion

            elif "No" not in indicator_2:
                print("---开始向用户提问补全数据---" + "\n")
                arguments = storage.get("arguments")
                question = tool_agent.input(arguments).instruct(f'{arg_string} 是全部所需的参数，{arguments} 是目前有的参数，请你向用户提问取值为None的参数,注意给出示例的时候注意逻辑，不要让用户感到困惑，例如一楼的房间有101、102。').start()
                print(question)
                logging.info("question:", question)
                return question
            else:
                conclusion = "未查询到相关的设备信息，请检查所选项目及相关输入信息是否正确。" 
                print(conclusion)
                return conclusion

        @workflow.chunk(
            chunk_id="finalize_response",
        )
        def finalize_response(self, storage):
            # 这里可以根据之前的处理结果生成最终的响应
            pass

        # 连接执行块
        workflow.chunks["Start"].connect_to(workflow.chunks["args_completion"])
        workflow.chunks["args_completion"].connect_to(workflow.chunks["knowledge_graph"])
        workflow.chunks["knowledge_graph"].connect_to(workflow.chunks["quit"])
        workflow.chunks["quit"].connect_to("END")

        # 启动工作流并返回结果
        reply = workflow.start()
        return reply['default']