from .tool_base import toolbase  # 假设 toolbase 是正确的工具基类
import Agently  # 假设 Agently 是正确的引擎模块
import requests
from config.config import agent_factory
from .kg_cypher import query_devices_pmsid
import logging 

url = "http://192.168.2.104/pms/api/v1/web/feiyan/pms/intelligenceAssistant/getDeviceStatusByDeviceIds/"

class Knowlegde_graph(toolbase):
    def __init__(self, agent):
        super().__init__(agent)
        self.description = "查询设备状态"
        self.intention = "查询设备状态"
        self.toolcode = "ai.assistant.deviceAnalysis"
        self.args = [
            {
                "参数名": "楼层数",
                "中文描述": "目标设备所在的楼层数。取用户提到的最后一个楼层数。",
                #"样例信息": "5",
                #"数据类型": "int",
            },
            {
                "参数名": "房间号(名)",
                "中文描述": "目标设备所在的房间号或者房间名称。注意机房也是一种房间，卫生间也是一种房间。取用户提到的最后一个房间号(名)。",
                #"样例信息": "120501",
                #"数据类型": "int",
            },
            {
                "参数名": "设备名称",
                "中文描述": "目标设备名称，例如：电梯、空调、热水器、温度、湿度等。取用户提到的最后一个设备。",
            },
        ]
        
    def run(self, history, chat_request):
        super().run(history, chat_request)
        arg_string = "; ".join(", ".join(f'{key}: {value}' for key, value in arg.items())for arg in self.args)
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
            arguments = tool_agent.input(user_inputs).instruct(f'{arg_string}这是所需要的参数，请你从历史用户对话和当前用户对话{user_inputs}提取上述参数的取值，每个参数只针对用户提到的最后一个信息，不要自己编用户没有说的参数。用户未提到的数据项，请填"None"，请以json格式输出，只输出一条json，不要输出其他任何额外信息或解释。').start()
            # if isinstance(arguments['设备名称'], list):
            #     arguments['设备名称'] = arguments['设备名称'][-1]
            print(arguments)
            logging.debug(f"提取的参数: {arguments}")
            storage.set("arguments", arguments)

            # indicator_1 = tool_agent.input(arguments).instruct(f'根据给你的参数，检查这些参数是否有None的项，如果有请输出Yes，如果没有请输出No，注意你只能输出Yes或No，不要输出其他任何额外信息或解释。').start()
            # print(indicator_1)
            # storage.set("indicator_1", indicator_1)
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
            json_string = tool_agent.input(data).instruct(f'根据参数 {arguments}，填写上述json块，并将填写完的json输出。某一项为null或者none时，就保持空值。不要输出其他任何额外信息或解释，每一项值都要用双引号包裹。只抽取最后一条json的信息，只生成一条json。').output({
            "项目名称": "",
            "楼层数": "",
            "房间号(名)": "",
            "设备名称": "",
        }).start()
            # if "温" in user_inputs[0] or "湿" in user_inputs[0]:
            #     json_string['设备名称'] = '温湿度探测器'
            if isinstance(json_string['设备名称'], list):
                json_string['设备名称'] = json_string['设备名称'][-1]
            print(json_string)
            logging.debug(f"构造的json块: {json_string}")
            # indicator_2 = tool_agent.input(json_string).instruct(f'检查上述json块中是否还有值未None的元素，如果有请输出Yes，没有则输出No。注意你只能输出Yes或No，不要输出其他额外解释。').start()
            # print(indicator_2)
            # storage.set("indicator_2", indicator_2)
            kg_output = query_devices_pmsid(json_string, tool_agent)
            print("kg_output:", kg_output)
            logging.debug(f"图谱输出: {kg_output}")
            target_id = kg_output[0]
            print("target_id", target_id)
            storage.set("target_id", target_id)
            indicator_2 = kg_output[1]
            logging.debug(f"是否缺参数：{indicator_2}")
            storage.set("indicator_2", indicator_2)
            return indicator_2

        @workflow.chunk(
            chunk_id="device_status_explanation"
        )
        def device_status(self, storage):
            target_id = storage.get("target_id")
            
            params = {
                "pmsDeviceIds": [target_id]
            }
            print(params)
            print("---所查询的设备状态目前为---" + "\n")
            headers={
                "Content-Type": "application/json",
                "authorization": chat_request.token
            }
            api_response = requests.post(url, json=params, headers=headers)
            print(api_response.json())
            #device_status = tool_agent.input(api_response.json()['data'][0]['devicePointValuePojos']).instruct(f'这是根据设备id查询出来的当前设备状态，请你根据给你的数据给所有设备出一份状态简报。').start()
            #device_status = api_response.json()['data'][0]['devicePointValuePojos']
            logging.debug(f"设备状态代码: {api_response.json()}")
            storage.set("api_response", api_response)

        @workflow.chunk(
            chunk_id="quit",
        )
        def quit_executor(self, storage):
            indicator_2 = storage.get("indicator_2")
            user_input = history[-1]['user_input']
            print(user_input)
            if "No" not in indicator_2:
                arguments = storage.get("arguments")   
                print("---开始向用户提问补全数据---" + "\n")
                question = tool_agent.input(arguments).instruct(f'{arg_string} 是全部所需的参数，{arguments} 是目前有的参数，请你向用户提问取值为None的参数').start()
                print(question)
                logging.debug(f"向用户的提问: {question}")
                return question
            else:
                api_response = storage.get("api_response")
                status = api_response.json()['data'][0]['status']
                if api_response.json()['data'][0]['errorInfo'] == '设备不存在该项目':
                    conclusion = "未查询到当前设备，请检查所选项目或输入信息是否有误。"
                    return conclusion
                else:
                    if status == 2:
                        conclusion = tool_agent.input(api_response.json()['data'][0]['deviceAlarmInfo']).instruct(f'这是根据设备id查询出来的当前设备状态，请你根据给你的数据获取告警信息并返回告警信息，并给所有设备出一份状态简报。').start()
                    elif status == 3:
                        conclusion = tool_agent.input(api_response.json()['data'][0]['deviceMaintenanceWorkOrder']).instruct(f'这是根据设备id查询出来的当前设备状态，请你根据给你的数据获取设备告警信息并返回维修信息，并给所有设备出一份状态简报。').start()
                    elif status == 4:
                        conclusion = tool_agent.input("请你告知用户查询的设备目前处于离线状态。").start()
                    elif status == 5:
                        conclusion = tool_agent.input("请你告知用户查询的设备目前处于禁用状态。").start()
                    elif status == 1:
                        current_status = api_response.json()['data'][0]['devicePointValuePojos']
                        conclusion = tool_agent.input(current_status).instruct(f'{device_status}这是根据设备id查询出来的当前设备状态，请你回答用户提问{user_input}。注意，对于开关问题来说，1代表开，0代表关。在提及温度、湿度或电表度数时，请注意单位使用公制单位。请只根据用户提问回答，不要自己补充其他内容。').start()
                logging.debug(f"最终回答: {conclusion}")
                return conclusion

        # @workflow.chunk(
        #             chunk_id="conclusion",
        #         )
        # def quit_executor(self, storage):
        #     device_status = storage.get("device_status")
        #     user_input = history[0]['user_input']
        #     conclusion = tool_agent.input(device_status).instruct(f'{device_status}这是根据设备id查询出来的当前设备状态，请你回答用户提问{user_input}。').start()

        # 连接执行块
        workflow.chunks["Start"].connect_to(workflow.chunks["args_completion"]).connect_to(workflow.chunks["knowledge_graph"])
        (
            workflow.chunks["knowledge_graph"]
                .if_condition(lambda return_value, storage: return_value == "No").connect_to(workflow.chunks["device_status_explanation"]).connect_to(workflow.chunks["quit"])
                .else_condition().connect_to(workflow.chunks["quit"])
        )
        workflow.chunks["quit"].connect_to("END")
        #print(workflow.draw())  # 调试输出流程图
        reply = workflow.start()
        print(reply)  # 调试输出执行结果

        return reply['default']