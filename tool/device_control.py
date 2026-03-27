from .tool_base import toolbase  # 假设 toolbase 是正确的工具基类
import Agently  # 假设 Agently 是正确的引擎模块
import requests
from config.config import agent_factory
from .kg_cypher import query_devices_pmsid
import json
import logging 

url_retrieve = "http://192.168.2.104/pms/api/v1/web/feiyan/pms/intelligenceAssistant/getDeviceStatusByDeviceIds/"
url_control = "http://192.168.2.104/pms/api/v1/web/feiyan/pms/iotApi/putDevicePointValue"

class Device_Control(toolbase):
    def __init__(self, agent):
        super().__init__(agent)
        self.description = "设备控制"
        self.intention = "设备控制"
        self.toolcode = "ai.assistant.deviceControl"
        self.args = [
            {
                "参数名": "楼层数",
                 "中文描述": "目标设备所在的楼层数，取用户提到的最后一个楼层数。",
                #"样例信息": "5",
                #"数据类型": "int",
            },
            {
                "参数名": "房间号(名)",
                "中文描述": "目标设备所在的房间号或者房间名称，如果有机房字样则直接填机房，如果有卫生间字样则直接填卫生间。取用户提到的最后一个房间号(名)。",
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
            arguments = tool_agent.input(user_inputs).instruct(f'{arg_string}这是所需要的参数，请你从历史用户对话和当前用户对话{user_inputs}提取上述参数的取值，不要自己编用户没有说的参数，用户未提到的数据项，请填None，请以json格式输出，只输出一条json，不要输出其他任何额外信息或解释。').start()
            print(arguments)
            logging.debug(f"提取的参数: {arguments}")
            storage.set("arguments", arguments)

            # indicator_1 = tool_agent.input(arguments).instruct(f'根据给你的参数，检查这些参数是否有None的项，如果有请输出Yes，如果没有请输出No，注意你只能输出Yes或No，不要输出其他任何额外信息或解释。').start()
            # print(indicator_1)
            return arguments

        @workflow.chunk(
            chunk_id="knowledge_graph",
        )
        def knowledge_graph(self, storage):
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
            storage.set("json_string", json_string)
            print (json_string)
            logging.debug(f"构造的json块: {json_string}")
            # indicator_2 = tool_agent.input(json_block).instruct(f'检查上述json块中是否还有值未None的元素，如果有请输出Yes，没有则输出No').start()
            # storage.set("indicator_2", indicator_2)
            # print(indicator_2)
            kg_output = query_devices_pmsid(json_string, tool_agent)
            print("kg_output:", kg_output)
            logging.debug(f"图谱输出: {kg_output}")
            target_id = kg_output[0]
            print("target_id", target_id)
            storage.set("target_id", target_id)
            indicator_2 = kg_output[1]
            storage.set("indicator_2", indicator_2)
            return indicator_2
        
        @workflow.chunk(
            chunk_id="device_control"
        )
        def device_control(self, storage):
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
            response_json = requests.post(url_retrieve, json=params, headers=headers)
            #print(response_json.json()['data'])
            storage.set("response_json", response_json)
            logging.debug(f"设备状态: {response_json.json()}")
            status = response_json.json()['data'][0]['status']
            device_status = None
            if response_json.json()['data'][0]['errorInfo'] == "设备不存在该项目":
                conclusion = "未查询到当前设备，请检查所选项目或输入信息是否有误。"
                return conclusion
            else:
                if status == 2:
                    device_status = tool_agent.input(response_json.json()['data'][0]['deviceAlarmInfo']).instruct(f'这是根据设备id查询出来的当前设备状态，请你根据给你的数据给所有设备出一份状态简报。').start()
                elif status == 3:
                    device_status = tool_agent.input(response_json.json()['data'][0]['deviceMaintenanceWorkOrder']).instruct(f'这是根据设备id查询出来的当前设备状态，请你根据给你的数据给所有设备出一份状态简报。').start()
                elif status == 4:
                    device_status = tool_agent.input("请你直接告知用户当前设备离线。").start()
                elif status == 5:
                    device_status = tool_agent.input("请你直接告知用户当前设备禁用。").start()
                elif status == 1:
                    control_data = {
                        "entity": {
                            "property": response_json.json()['data'][0]['devicePointValuePojos'][0]['property'],
                            "putDownValue": None
                        },
                        "pmsDeviceId": target_id
                    }
                    current_status = response_json.json()['data'][0]['devicePointValuePojos'][0]['value']
                    print(history)
                    user_input = history[0]['user_input']
                    device_status = tool_agent.input(f"{user_input}这是用户需求。").instruct(f'请你按照用户需求{user_input}，补全{control_data}json块中的putDownValue值，开启为1，关闭为0。不要添加新的元素，不要改变其他元素的值。').output({
                    "entity": {
                        "property": "",
                        "putDownValue": "",
                    },
                    "pmsDeviceId": target_id
                }).start()
                #device_status = tool_agent.input(response_json.json()['data'][0]['deviceAlarmInfo']).instruct(f'这是根据设备id查询出来的当前设备状态，请你根据给你的数据给所有设备出一份状态简报。').start()
                print(device_status)
                logging.debug(f"设备状态: {device_status}")
                api_response = requests.post(url_control, data=json.dumps(device_status), headers=headers)
                print(api_response.json())
                logging.debug(f"api返回数据: {api_response.json()}")
                storage.set("api_response", api_response.json())
            return response_json.json()

        @workflow.chunk(
                    chunk_id="quit",
                )
        def quit_executor(self, storage):
            indicator_2 = storage.get("indicator_2")
            if "No" not in indicator_2:
                print("---开始向用户提问补全数据---" + "\n")
                arguments = storage.get("arguments")
                question = tool_agent.input(arguments).instruct(f'{arg_string} 是全部所需的参数，{arguments} 是目前有的参数，请你向用户提问取值为None的参数').start()
                print(question)
                logging.debug(f"向用户的提问: {question}")
                return question
            else:
                response_json = storage.get("response_json")
                if response_json.json()['data'][0]['errorInfo'] == "设备不存在该项目":
                    conclusion = "未查询到当前设备，请检查所选项目或输入信息是否有误。"
                    return conclusion
                else:
                    api_response = storage.get("api_response")
                    if "成功" in api_response['msg']:
                        # json_string = storage.get("json_string")
                        # result = "成功控制" + json_string['楼层数'] + "层，" + json_string['房间号(名)'] + '房间的' + json_string['设备名称'] + "。"
                        user_input = history[-1]['user_input']
                        result  = tool_agent.input(user_input).instruct(f'设备已经成功控制，请你根据用户指令{user_input}，给出一个回复。请只根据用户指令回答，不要自己补充其他内容。').start()
                        logging.debug(f"最终回答: {result}")
                        return result
                    else:
                        return api_response
            
        # 连接执行块
        workflow.chunks["Start"].connect_to(workflow.chunks["args_completion"]).connect_to(workflow.chunks["knowledge_graph"])
        (
            workflow.chunks["knowledge_graph"]
                .if_condition(lambda return_value, storage: return_value == "No").connect_to(workflow.chunks["device_control"]).connect_to(workflow.chunks["quit"])
                .else_condition().connect_to(workflow.chunks["quit"])
        )
        workflow.chunks["quit"].connect_to("END")
        #print(workflow.draw())  # 调试输出流程图
        reply = workflow.start()
        print(reply)  # 调试输出执行结果
        return reply['default']